"""Shared helpers for vstk: tool discovery, time expressions, the edit file, small media helpers.

Python 3.9+, numpy and Pillow, and FFmpeg. No other dependencies.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HOME = os.path.expanduser('~')
VE_HOME = os.environ.get('VIDEO_EDITOR_HOME', os.path.join(HOME, '.video-editor'))  # venv, compiled tools, config
CONFIG = os.path.join(VE_HOME, 'config.json')
SKILL_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
REPO_DIR = os.path.normpath(os.path.join(SKILL_DIR, '..', '..'))
LIBRARY = os.path.join(REPO_DIR, 'assets', 'library')  # CC0 sounds, OFL fonts, the neutral brand kit (LICENSES.csv)


class VstkError(Exception):
    """A problem the user or Claude can fix; printed without a traceback."""


def config():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(**kv):
    c = config(); c.update(kv)
    os.makedirs(VE_HOME, exist_ok=True)
    with open(CONFIG, 'w') as f:
        json.dump(c, f, indent=2)
    return c


INSTALL_HINT = {'Darwin': 'brew install ffmpeg', 'Linux': 'sudo apt install ffmpeg  (Fedora: sudo dnf install ffmpeg)'}


def find_tool(name):
    """ffmpeg / ffprobe: the environment, vstk config, PATH, then the usual Homebrew folders."""
    env = os.environ.get('VE_' + name.upper())
    cands = [env, config().get(name), shutil.which(name), '/opt/homebrew/bin/' + name, '/usr/local/bin/' + name]
    if name == 'ffprobe':
        ff = find_tool_or_none('ffmpeg')
        if ff:
            cands.append(os.path.join(os.path.dirname(ff), 'ffprobe'))
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    import platform
    hint = INSTALL_HINT.get(platform.system(), 'install FFmpeg from ffmpeg.org')
    raise VstkError(f'{name} not found. Install FFmpeg ({hint}), or run: vstk config --{name} /path/to/{name}')


def find_tool_or_none(name):
    try:
        return find_tool(name)
    except VstkError:
        return None


def run(args, data=None, text=False, check=True):
    r = subprocess.run(args, input=data, capture_output=True, text=text)
    if check and r.returncode != 0:
        err = r.stderr if text else r.stderr.decode(errors='replace')
        raise VstkError(f'{os.path.basename(args[0])} failed: {err.strip()[-800:]}')
    return r


def ff(args, data=None, text=False, check=True):
    return run([find_tool('ffmpeg'), '-hide_banner', '-v', 'error', *args], data=data, text=text, check=check)


def ffi(args, data=None, text=True):
    """FFmpeg at info level, for filters that report on stderr (ebur128, blackdetect, freezedetect). Never raises."""
    return run([find_tool('ffmpeg'), '-hide_banner', '-nostats', *args], data=data, text=text, check=False)


def ffprobe_json(path):
    r = run([find_tool('ffprobe'), '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', path], text=True)
    return json.loads(r.stdout)


# ---------- time expressions (the same grammar as the studio's shared/rhythm.mjs) ----------
# base = beat:N | 16th:N | bar:N | mark:ID | N | Ns | Nf ; offsets (+|-) N (beat|16th|bar|s|f)
_BASE = re.compile(r'^\s*(?:(beat|16th|bar):(-?\d+(?:\.\d+)?)|mark:([A-Za-z0-9][\w-]*?)(?=[+-]\s*\d|\s*$)|(-?\d+(?:\.\d+)?)\s*(s|f)?)')
_OFF = re.compile(r'^\s*([+-])\s*(\d+(?:\.\d+)?)\s*(beat|16th|bar|s|f)')


class Clock:
    """Turns time expressions into film seconds and frames. grid: {'bpm', 'beat0' (film seconds), 'beatsPerBar', 'marks'}."""

    def __init__(self, fps=30, grid=None):
        self.fps = fps; self.grid = grid or {}

    def _unit(self, unit, expr):
        if unit == 's':
            return 1.0
        if unit == 'f':
            return 1.0 / self.fps
        if not self.grid.get('bpm'):
            raise VstkError(f'"{expr}" uses beats, but the edit has no music grid (music.bpm)')
        beat = 60.0 / self.grid['bpm']
        return {'beat': beat, '16th': beat / 4, 'bar': beat * self.grid.get('beatsPerBar', 4)}[unit]

    def seconds(self, expr):
        if isinstance(expr, (int, float)):
            return float(expr)
        m = _BASE.match(str(expr))
        if not m:
            raise VstkError(f'"{expr}" is not a time (examples: 1.5, "beat:12", "bar:4+0.5beat", "mark:drop-2f")')
        if m.group(1):
            t = self.grid.get('beat0', 0.0) + float(m.group(2)) * self._unit(m.group(1), expr)
        elif m.group(3):
            mk = (self.grid.get('marks') or {}).get(m.group(3))
            if mk is None:
                raise VstkError(f'"{expr}": no mark "{m.group(3)}" in music.marks')
            t = self.seconds(mk)
        else:
            n = float(m.group(4)); t = n / self.fps if m.group(5) == 'f' else n
        rest = str(expr)[m.end():]
        while rest.strip():
            o = _OFF.match(rest)
            if not o:
                raise VstkError(f'"{expr}": cannot read "{rest.strip()}"')
            t += (1 if o.group(1) == '+' else -1) * float(o.group(2)) * self._unit(o.group(3), expr)
            rest = rest[o.end():]
        return t

    def frame(self, expr):
        return int(round(self.seconds(expr) * self.fps))

    def in_scene(self, expr, scene_start_s):
        """Film seconds of a time written inside a scene: a plain number ("1.2", "1.2s", "6f") counts from the scene's start;
        beat, bar, 16th and mark times are film times (the studio's scene contract does the same)."""
        e = str(expr).strip()
        if re.match(r'^-?\d+(?:\.\d+)?\s*(s|f)?\s*$', e):
            return scene_start_s + self.seconds(e)
        return self.seconds(e)


# ---------- the edit file ----------
FORMATS = {'vertical': (1080, 1920), 'portrait': (1080, 1350), 'horizontal': (1920, 1080)}
# Text-safe areas in pixels (x0, y0, x1, y1): measured on real Reels and LinkedIn feeds in our films, see references/typography.md.
SAFE = {'vertical': (65, 230, 886, 1459), 'portrait': (72, 72, 1008, 1236), 'horizontal': (96, 54, 1824, 1026)}


class Edit:
    """edit.json, with paths resolved against its folder (the workspace)."""

    def __init__(self, path):
        self.path = os.path.abspath(path); self.dir = os.path.dirname(self.path)
        try:
            with open(self.path) as f:
                self.d = json.load(f)
        except OSError:
            raise VstkError(f'no edit file at {path}')
        except ValueError as e:
            raise VstkError(f'{path} is not valid JSON: {e}')
        d = self.d
        self.fps = int(d.get('fps', 30))
        self.format = d.get('format', 'vertical')
        if self.format not in FORMATS:
            raise VstkError(f'format must be one of {", ".join(FORMATS)}')
        self.W, self.H = FORMATS[self.format]
        music = d.get('music') or {}
        # music.beat0 is a track time, as vstk beats prints it; the grid needs the film time of beat 0.
        self.clock = Clock(self.fps, {'bpm': music.get('bpm'), 'beat0': float(music.get('beat0', 0.0)) - float(music.get('trackIn', 0.0)), 'beatsPerBar': music.get('beatsPerBar', 4), 'marks': music.get('marks', {})})

    def kit(self):
        """(folder, brand-kit.json) of the edit's brand: "brand" is a folder with brand-kit.json (the person's own kit,
        made in the workspace) or "neutral" (the starter kit). Default: neutral."""
        b = self.d.get('brand', 'neutral')
        folder = os.path.join(LIBRARY, 'Brand Kits', 'neutral.brandkit') if b == 'neutral' else os.path.expanduser(self.p(b))
        path = os.path.join(folder, 'brand-kit.json')
        try:
            with open(path) as f:
                return folder, json.load(f)
        except OSError:
            raise VstkError(f'brand "{b}": no brand-kit.json in {folder} (use "neutral", or a folder with brand-kit.json: references/brand-kit.md)')
        except ValueError as e:
            raise VstkError(f'{path} is not valid JSON: {e}')

    def p(self, rel):
        """A workspace path."""
        return rel if os.path.isabs(os.path.expanduser(rel)) else os.path.join(self.dir, rel)

    def source(self, name):
        src = self.d.get('sources', {}).get(name)
        if not src:
            raise VstkError(f'source "{name}" is not in sources')
        return os.path.expanduser(self.p(src))

    def acts(self):
        """Acts with frames: [{'id', 'start', 'end', 'shots': [... with 'f0', 'f1']}] (film frames)."""
        out = []; prev_end = None
        for a in self.d.get('acts', []):
            shots = []
            for s in a.get('shots', []):
                f0, f1 = self.clock.frame(s['from']), self.clock.frame(s['to'])
                if f1 <= f0:
                    raise VstkError(f'act {a["id"]}: a shot ends before it starts ({s["from"]} → {s["to"]})')
                if shots and f0 != shots[-1]['f1']:
                    raise VstkError(f'act {a["id"]}: shots must be back to back ({shots[-1]["to"]} ≠ {s["from"]})')
                shots.append(dict(s, f0=f0, f1=f1))
            if not shots:
                raise VstkError(f'act {a["id"]} has no shots')
            if prev_end is not None and shots[0]['f0'] != prev_end:
                raise VstkError(f'act {a["id"]} must start where the previous act ends (frame {prev_end})')
            out.append(dict(a, start=shots[0]['f0'], end=shots[-1]['f1'], shots=shots)); prev_end = shots[-1]['f1']
        if not out:
            raise VstkError('the edit has no acts')
        if out[0]['start'] != 0:
            raise VstkError('the first act must start at 0')
        return out

    def total_frames(self):
        return self.acts()[-1]['end']


def out_dir(edit, *parts):
    p = os.path.join(edit.dir, 'out', *parts); os.makedirs(p, exist_ok=True); return p


def emit(obj, as_json):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=1))
    return obj


def fail(msg):
    print(f'vstk: {msg}', file=sys.stderr); sys.exit(2)
