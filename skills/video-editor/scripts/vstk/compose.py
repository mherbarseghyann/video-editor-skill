"""The picture: renders each act of edit.json to one video (out/acts/<act>.mp4) from the real footage and photos,
with the act's words drawn on (words.py).

Frames are decoded and composed here, so punch-ins, speed ramps, whips and splits are frame-exact.

Shot fields (all optional except src / layout):
  src, in (source seconds), speed (number or [[u, speed], ...]), srcfps (60 for slow motion from 60 fps clips),
  zoom (1 = fill; number or [[u, zoom], ...] for a slow push), cx, cy (crop centre 0..1, number or keys),
  freeze / freezeAt, trans (cut | whip-left|right|up|down | wipe | flash), transFrames (4), head (flash | wipe on an act's first shot),
  layout: full (default) | split (panels, rows) | burst (stills) | prints (photos landing as prints) | color | hold (the last frame, pushing)
Zoom rule (our practice): a reframe is an instant cut to a tighter crop (10 % or more) on a key word; slow pushes between.
Never an animated snap zoom: it reads as a glitch.
"""
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .common import VstkError, find_tool, out_dir

GRADES = {
    'none': None,
    # A soft S-curve, a touch more colour, shadows leaning to a tint, a light vignette (the event-reel look).
    'film': {'sat': 0.06, 's': 0.10, 'contrast': 1.07, 'tint': [0.0, 0.05, 0.14], 'tintAmount': 0.16, 'vignette': 0.22},
    'clean': {'sat': 0.03, 's': 0.05, 'contrast': 1.03, 'tint': [0, 0, 0], 'tintAmount': 0.0, 'vignette': 0.0},
}


def ease(kind, u):
    u = min(1.0, max(0.0, u))
    if kind == 'linear':
        return u
    if kind == 'out':
        return 1 - (1 - u) ** 3
    if kind == 'in':
        return u ** 3
    if kind == 'expo':
        return 1.0 if u >= 1 else 1 - 2 ** (-10 * u)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def keyed(keys, u, kind='inOut'):
    if isinstance(keys, (int, float)):
        return keys
    if u <= keys[0][0]:
        return keys[0][1]
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if u <= b:
            return va + (vb - va) * ease(kind, (u - a) / (b - a))
    return keys[-1][1]


class Compositor:
    def __init__(self, edit):
        self.e = edit; self.W, self.H, self.FPS = edit.W, edit.H, edit.fps
        g = edit.d.get('grade', 'none')
        self.grade_p = GRADES.get(g, g) if isinstance(g, str) else g
        if isinstance(g, str) and g not in GRADES:
            raise VstkError(f'grade must be one of {", ".join(GRADES)} or an object')
        self._cache = {}; self._vig = {}; self._infos = {}
        self.ffmpeg = find_tool('ffmpeg')

    # ---------- decoding ----------
    def frames(self, name, t0, t1, fps=None, head=4 / 3):
        """Decode at the output size times `head` (at least 1.33, more for a tighter crop), never above the source size."""
        fps = fps or self.FPS; key = (name, round(t0, 3), round(t1, 3), fps, round(head, 3))
        DW, DH = int(self.W * head), int(self.H * head)
        if key in self._cache:
            return self._cache[key]
        p = self.e.source(name)
        if p.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.heic')):
            im = ImageOps.exif_transpose(Image.open(p)).convert('RGB')
            im = im.resize((round(im.width * DH / im.height), DH), Image.LANCZOS)
            arr = np.asarray(im)[None]
        else:
            # Keep the whole frame, scaled to cover the decode size: crop_zoom frames it (cx, cy can pan across a wide shot).
            # Never upscale at decode (a 1080p landscape clip would become 4552x2560 per frame): crop_zoom scales only what it shows.
            info = self._info(name, p); sc = min(1.0, max(DW / info['width'], DH / info['height']))
            w, h = int(round(info['width'] * sc / 2) * 2), int(round(info['height'] * sc / 2) * 2)
            cmd = [self.ffmpeg, '-v', 'error', '-ss', f'{max(0, t0):.3f}', '-i', p, '-t', f'{t1 - max(0, t0) + 0.1:.3f}',
                   '-vf', f'fps={fps},scale={w}:{h}:flags=lanczos', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
            raw = subprocess.run(cmd, capture_output=True, check=True).stdout
            arr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
            if not len(arr):
                raise VstkError(f'source "{name}" has no frames at {t0:.2f}-{t1:.2f} s')
        self._cache.clear(); self._cache[key] = arr
        return arr

    def _info(self, name, path):
        if name not in self._infos:
            from .media import probe
            self._infos[name] = probe(path)
        return self._infos[name]

    def time_map(self, shot, n):
        sp = shot.get('speed', 1.0); out = []; t = 0.0
        for i in range(n):
            out.append(t)
            t += (keyed(sp, i / max(1, n - 1)) if not isinstance(sp, (int, float)) else sp) / self.FPS
        return out

    def sample(self, arr, ts, base, fps):
        f = (ts + base) * fps; i = int(math.floor(f)); a = f - i
        i = min(max(i, 0), len(arr) - 1); j = min(i + 1, len(arr) - 1)
        if a < 0.02 or i == j:
            return arr[i]
        return (arr[i].astype(np.float32) * (1 - a) + arr[j].astype(np.float32) * a).astype(np.uint8)

    # ---------- look ----------
    def grade(self, a):
        g = self.grade_p
        if not g:
            return a
        if not hasattr(self, '_lut'):  # the per-channel S-curve and contrast as a 1024-step table
            u = np.linspace(0, 1, 1024, dtype=np.float32); y = u - g['s'] * (u - u * u) * (2 * u - 1)
            self._lut = (0.5 + (y - 0.5) * g['contrast']).astype(np.float32)
        x = a.astype(np.float32); x *= 1 / 255.0
        l = x @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        if g['sat']:
            x *= 1 + g['sat']; x -= (l * g['sat'])[..., None]
        np.clip(x, 0, 1, out=x)
        x = self._lut[(x * 1023 + 0.5).astype(np.uint16)]
        if g['tintAmount']:
            sh = np.clip(1 - l / 0.42, 0, 1); sh *= sh; sh *= g['tintAmount']
            x *= (1 - sh)[..., None]; x += sh[..., None] * np.array(g['tint'], np.float32)
        if g['vignette']:
            h, w = x.shape[:2]
            if (h, w) not in self._vig:
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); r = ((xx / w - 0.5) ** 2 * 1.4 + (yy / h - 0.5) ** 2) ** 0.5
                self._vig[(h, w)] = (1 - g['vignette'] * np.clip((r - 0.32) / 0.45, 0, 1) ** 1.6)[..., None].astype(np.float32)
            x *= self._vig[(h, w)]
        np.clip(x, 0, 1, out=x); x *= 255; x += 0.5
        return x.astype(np.uint8)

    def crop_zoom(self, img, zoom, cx, cy, out_w=None, out_h=None):
        out_w = out_w or self.W; out_h = out_h or self.H
        ih, iw = img.shape[:2]; base = min(iw / out_w, ih / out_h)
        cw, ch = out_w * base / zoom, out_h * base / zoom
        x0 = min(max(cx * iw - cw / 2, 0), iw - cw); y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
        return np.asarray(Image.fromarray(img).crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((out_w, out_h), Image.LANCZOS))

    # ---------- layouts ----------
    def render(self, shot, n):
        lay = shot.get('layout', 'full')
        if lay == 'full':
            return self.full(shot, n)
        if lay == 'split':
            return self.split(shot, n)
        if lay == 'burst':
            return self.burst(shot, n)
        if lay == 'prints':
            return self.prints(shot, n)
        if lay == 'color':
            c = np.array(shot['color'], np.uint8); return [np.broadcast_to(c, (self.H, self.W, 3)).copy() for _ in range(n)]
        raise VstkError(f'unknown layout "{lay}" (full, split, burst, prints, color, hold)')

    def full(self, shot, n, out_w=None, out_h=None):
        tm = self.time_map(shot, n); t_in = float(shot.get('in', 0)); sf = shot.get('srcfps', self.FPS)
        z = shot.get('zoom', 1.0); zmax = float(z) if isinstance(z, (int, float)) else max(float(k[1]) for k in z)
        arr = self.frames(shot['src'], t_in - 0.05, t_in + tm[-1] + 0.2, sf, max(4 / 3, zmax)); base = 0.05 if t_in >= 0.05 else t_in
        out = []
        for i in range(n):
            u = i / max(1, n - 1)
            ts = shot['freeze'] if 'freeze' in shot and i / self.FPS >= shot.get('freezeAt', 1e9) else tm[i]
            img = arr[0] if len(arr) == 1 else self.sample(arr, ts, base, sf)
            z = keyed(shot.get('zoom', 1.0), u, shot.get('zoomEase', 'inOut'))
            out.append(self.grade(self.crop_zoom(img, z, keyed(shot.get('cx', 0.5), u), keyed(shot.get('cy', 0.5), u), out_w, out_h)))
        return out

    def split(self, shot, n):
        panels = shot['panels']; gap = shot.get('gap', 12); k = len(panels); rows = shot.get('rows', False)
        pw = (self.W - gap * (k - 1)) // k if not rows else self.W
        ph = self.H if not rows else (self.H - gap * (k - 1)) // k
        bg = np.array(shot.get('bg', [8, 11, 16]), np.uint8)
        rendered = [self.full(p, n, pw, ph) for p in panels]; out = []
        for i in range(n):
            f = np.broadcast_to(bg, (self.H, self.W, 3)).copy()
            d0 = 1 - ease('expo', i / max(1, shot.get('inFrames', 6)))
            for j, r in enumerate(rendered):
                sgn = 1 if j % 2 == 0 else -1
                if rows:
                    d = int(d0 * self.W * 0.6) * sgn; y = j * (ph + gap); src = r[i]
                    if d:
                        src = np.roll(src, d, axis=1).copy(); (src[:, :d] if d > 0 else src[:, d:])[:] = bg
                    f[y:y + ph, :] = src
                else:
                    d = int(d0 * self.H * 0.6) * sgn; x = j * (pw + gap); src = r[i]
                    if d:
                        src = np.roll(src, d, axis=0).copy(); (src[:d] if d > 0 else src[d:])[:] = bg
                    f[:, x:x + pw] = src
            out.append(f)
        return out

    def burst(self, shot, n):
        """Stills one after another with a slight push; a soft lift on each change (a shutter, not a strobe)."""
        stills = shot['stills']; per = max(1, n // len(stills))
        imgs = [self.frames(s['src'], s.get('at', 0), s.get('at', 0) + 0.05)[0] for s in stills]; out = []
        for i in range(n):
            j = min(i // per, len(imgs) - 1); k = i - j * per; s = stills[j]
            f = self.grade(self.crop_zoom(imgs[j], s.get('zoom', 1.08) + 0.03 * (k / per), s.get('cx', 0.5), s.get('cy', 0.5)))
            if k == 0 and shot.get('flash', True):
                f = (f.astype(np.float32) * 0.86 + 255 * 0.14).astype(np.uint8)
            out.append(f)
        return out

    def _card(self, src, cw, border=16):
        im = Image.fromarray(self.grade(np.asarray(ImageOps.exif_transpose(Image.open(self.e.source(src))).convert('RGB'))))
        pw = cw - 2 * border; ph = round(pw * im.height / im.width)
        card = Image.new('RGB', (cw * 2, (ph + 2 * border) * 2), (250, 250, 252)); card.paste(im.resize((pw * 2, ph * 2), Image.LANCZOS), (border * 2, border * 2))
        return card.convert('RGBA')

    def prints(self, shot, n):
        """Photos as white-bordered prints landing one after another on a colour (a pile on a table); the whole photo shows."""
        bg = tuple(shot.get('bg', [16, 18, 22])); P = shot['prints']; cards = [self._card(p['src'], p.get('width', 820)) for p in P]; out = []
        for i in range(n):
            f = Image.new('RGB', (self.W, self.H), bg)
            for j, (p, card) in enumerate(zip(P, cards)):
                k = i - p.get('at', 0)
                if k < 0:
                    continue
                e = ease('expo', min(1, k / 9)); later = sum(1 for q in P[j + 1:] if i >= q.get('at', 0))
                rot = p.get('rot', 0) + (1 - e) * p.get('spin', -10); dy = (1 - e) * p.get('from', 900); dx = (1 - e) * p.get('fromx', 0)
                sc = 0.5 * (1.12 - 0.12 * e) * (1 + 0.02 * (i / max(1, n - 1)))
                cs = card.resize((round(card.width * sc), round(card.height * sc)), Image.LANCZOS).rotate(rot, Image.BICUBIC, expand=True)
                a = cs.split()[3]
                shadow = Image.new('RGBA', cs.size, (0, 6, 22, 0)); shadow.putalpha(a.point(lambda v: int(v * 0.55)).filter(ImageFilter.GaussianBlur(26)))
                cx, cy = int(self.W / 2 + p.get('dx', 0) + dx), int(self.H * 0.47 + p.get('dy', 0) + dy)
                f.paste(shadow, (cx - cs.width // 2, cy - cs.height // 2 + 22), shadow)
                if later:
                    cs = Image.blend(cs, Image.new('RGBA', cs.size, (0, 0, 0, 255)), 0.22); cs.putalpha(a)
                f.paste(cs, (cx - cs.width // 2, cy - cs.height // 2), cs)
            out.append(np.asarray(f))
        return out

    # ---------- transitions ----------
    @staticmethod
    def box_blur(img, length, axis):
        L = int(round(abs(length)))
        if L < 2:
            return img
        a = img.astype(np.float32); pad = [(0, 0)] * a.ndim; pad[axis] = (L // 2 + 1, L - L // 2)
        c = np.cumsum(np.pad(a, pad, mode='edge'), axis=axis); n = img.shape[axis]
        return ((np.take(c, np.arange(L, L + n), axis=axis) - np.take(c, np.arange(0, n), axis=axis)) / L).astype(np.uint8)

    @staticmethod
    def shift(img, dy, dx):
        h, w = img.shape[:2]
        return img[np.clip(np.arange(h) - int(dy), 0, h - 1)][:, np.clip(np.arange(w) - int(dx), 0, w - 1)]

    def transition(self, tail, head, kind, k):
        out = []; color = np.array(self.e.d.get('accent', [255, 87, 50]), np.uint8)
        for i in range(k):
            u = (i + 1) / (k + 1)
            if kind.startswith('whip'):
                d = {'whip-left': (-1, 0), 'whip-right': (1, 0), 'whip-up': (0, -1), 'whip-down': (0, 1)}[kind]
                off = ease('inOut', u) * (self.W if d[0] else self.H)
                a = self.shift(tail[i], d[1] * off, d[0] * off)
                b = self.shift(head[i], d[1] * (off - (self.H if d[1] else self.W)), d[0] * (off - (self.W if d[0] else self.H)))
                mix = a if u < 0.5 else b; speed = math.sin(math.pi * u) * 220
                if d[0]:
                    mix = self.box_blur(mix, speed, 1)
                if d[1]:
                    mix = self.box_blur(mix, speed, 0)
                out.append(mix)
            elif kind == 'wipe':  # an accent bar sweeps left to right: old shot, bar, new shot
                e = ease('inOut', u); lead = int(e * self.W * 1.55); tail_x = int(e * self.W * 1.55 - self.W * 0.55)
                f = tail[i].copy(); l, r = max(0, tail_x), min(self.W, lead)
                if tail_x > 0:
                    f[:, :min(self.W, tail_x)] = head[i][:, :min(self.W, tail_x)]
                if r > l:
                    f[:, l:r] = color
                out.append(f)
            elif kind == 'flash':  # a soft lift through white, never a strobe
                w = 0.35 * math.sin(math.pi * u); src = tail[i] if u < 0.5 else head[i]
                out.append((src.astype(np.float32) * (1 - w) + 255 * w).astype(np.uint8))
            else:
                raise VstkError(f'unknown transition "{kind}" (cut, whip-left/right/up/down, wipe, flash)')
        return out

    def head(self, fr, kind):
        if kind == 'flash':
            for i, w in enumerate([0.35, 0.18, 0.07]):  # a soft lift: at most a 35 % white mix
                if i < len(fr):
                    fr[i] = (fr[i].astype(np.float32) * (1 - w) + 255 * w).astype(np.uint8)
        elif kind == 'wipe':
            color = np.array(self.e.d.get('accent', [255, 87, 50]), np.uint8)
            for i in range(min(7, len(fr))):
                x = int(ease('inOut', (i + 1) / 8) * self.W); f = fr[i].copy(); f[:, x:] = color; fr[i] = f
        return fr

    # ---------- an act ----------
    def render_act(self, act, out_path):
        from .words import Overlay
        words = Overlay(self.e, act)
        pipe = subprocess.Popen([self.ffmpeg, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{self.W}x{self.H}', '-r', str(self.FPS), '-i', '-',
                                 '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                                 '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', out_path], stdin=subprocess.PIPE)
        total = 0; prev = None; t_start = time.time()

        def put(frames):  # the act's words go onto every frame as it is written
            nonlocal total
            for f in frames:
                pipe.stdin.write(words.draw(f, act['start'] + total).tobytes()); total += 1

        for idx, s in enumerate(act['shots']):
            print(f'vstk compose: {act["id"]} shot {idx + 1}/{len(act["shots"])} ({s.get("layout", "full")}, {s["f1"] - s["f0"]} frames), '
                  f'{time.time() - t_start:.0f} s so far', file=sys.stderr, flush=True)
            T = s.get('trans', 'cut'); k = int(s.get('transFrames', 4)) if (T != 'cut' and idx > 0) else 0
            n = s['f1'] - s['f0'] + k
            if s.get('layout') == 'hold':
                last = prev[-1]; fr = [self.crop_zoom(last, 1 + s.get('push', 0.03) * (i + 1) / n, 0.5, 0.5) for i in range(n)]
            else:
                fr = self.render(s, n)
            if idx == 0 and s.get('head'):
                fr = self.head(fr, s['head'])
            if prev is not None and k:
                put(prev[:-k] + self.transition(prev[-k:], fr[:k], T, k)); prev = fr[k:]
            else:
                if prev is not None:
                    put(prev)
                prev = fr
        put(prev); pipe.stdin.close(); pipe.wait()
        if pipe.returncode != 0:
            raise VstkError(f'ffmpeg could not write {out_path}')
        if total != act['end'] - act['start']:
            raise VstkError(f'act {act["id"]}: rendered {total} frames, the edit says {act["end"] - act["start"]}')
        return {'act': act['id'], 'file': out_path, 'frames': total, 'seconds': round(total / self.FPS, 3), 'words': len(words.items),
                'renderSeconds': round(time.time() - t_start, 1)}


def compose(edit, only=None):
    c = Compositor(edit); res = []
    for a in edit.acts():
        if only and a['id'] not in only:
            continue
        res.append(c.render_act(a, os.path.join(out_dir(edit, 'acts'), f"{a['id']}.mp4")))
    return res


def uses(edit):
    """Every source moment the edit shows: [(src, from, to, act, film_seconds)] — the input of the no-repeat audit."""
    c = Compositor.__new__(Compositor); c.FPS = edit.fps
    out = []
    for a in edit.acts():
        for s in a['shots']:
            film = s['f0'] / edit.fps; lay = s.get('layout', 'full')
            if lay == 'prints':
                out += [(p['src'], 0.0, 0.01, a['id'], film) for p in s['prints']]
            elif lay == 'burst':
                out += [(st['src'], st.get('at', 0), st.get('at', 0) + 0.01, a['id'], film) for st in s['stills']]
            elif lay == 'split':
                for p in s['panels']:
                    tm = Compositor.time_map(c, p, s['f1'] - s['f0']); out.append((p['src'], p.get('in', 0), p.get('in', 0) + tm[-1] + 1 / edit.fps, a['id'], film))
            elif lay == 'full':
                tm = Compositor.time_map(c, s, s['f1'] - s['f0']); out.append((s['src'], s.get('in', 0), s.get('in', 0) + tm[-1] + 1 / edit.fps, a['id'], film))
    return out
