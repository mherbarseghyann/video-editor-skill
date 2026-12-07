"""Sound for the edit: music placement (with jumps between matching bars), the speech chain, and sound effects.

Everything is measured, never listened to (Claude cannot hear): levels come from RMS of the loudest 20 ms,
loudness from EBU R128 (ffmpeg ebur128). The QA report lists what a person should listen for.
"""
import json
import os
import re
import shutil

import numpy as np

from .common import LIBRARY, VstkError, ff, ffi, out_dir

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
PALETTE = os.path.join(HERE, '..', '..', 'assets', 'sounds.json')


def _pcm(path, sr=SR, ch=2, t0=None, dur=None, af=None):
    args = []
    if t0 is not None:
        args += ['-ss', f'{t0:.4f}']
    args += ['-i', path]
    if dur is not None:
        args += ['-t', f'{dur:.4f}']
    if af:
        args += ['-af', af]
    raw = ff(args + ['-vn', '-ac', str(ch), '-ar', str(sr), '-f', 'f32le', '-']).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy()


def _edges(x, a=True, b=True, ms=4):
    """Short fades at a part's ends, so joined parts never click. Lengths do not change, so word times stay put."""
    n = min(len(x) // 2, int(ms / 1000 * SR))
    if n:
        r = np.linspace(0, 1, n, dtype=np.float32)
        if x.ndim == 2:
            r = r[:, None]
        if a:
            x[:n] *= r
        if b:
            x[-n:] *= r[::-1]
    return x


def _wav(path, x, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    ff(['-y', '-f', 'f32le', '-ar', str(sr), '-ac', str(x.shape[1]), '-i', '-', '-c:a', 'pcm_s24le', path], data=x.astype(np.float32).tobytes())


def loudness(path_or_pcm):
    """Integrated loudness (LUFS) and true peak (dBTP) with ffmpeg's EBU R128 meter."""
    if isinstance(path_or_pcm, str):
        r = ffi(['-i', path_or_pcm, '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr
    else:
        r = ffi(['-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                data=path_or_pcm.astype(np.float32).tobytes(), text=False).stderr.decode()
    s = r.split('Summary:')[-1]
    i = re.search(r'I:\s*(-?[\d.]+|-inf) LUFS', s); p = re.search(r'Peak:\s*(-?[\d.]+|-inf) dBFS', s); lra = re.search(r'LRA:\s*([\d.]+) LU', s)
    num = lambda m: float(m.group(1)) if m and m.group(1) != '-inf' else None
    return {'LUFS': num(i), 'truePeak_dBTP': num(p), 'LRA': num(lra)}


# ---------- music ----------
def music_segments(edit):
    """Where the track plays: [{'film0', 'film1', 'track0'}] in seconds. music.trackIn = the track time at film 0
    (negative film times are allowed: the track starts later), music.jumps = [{'at': film time, 'to': track seconds}]."""
    m = edit.d.get('music')
    if not m:
        return []
    total = edit.total_frames() / edit.fps
    start = edit.clock.seconds(m.get('filmIn', 0))
    segs = []; film = start; track = float(m.get('trackIn', 0))
    for j in sorted(m.get('jumps', []), key=lambda j: edit.clock.seconds(j['at'])):
        at = edit.clock.seconds(j['at'])
        if at <= film or at >= total:
            raise VstkError(f'music jump at {j["at"]} ({at:.2f} s) is outside the music\'s film time')
        segs.append({'film0': film, 'film1': at, 'track0': track}); track = float(j['to']); film = at
    segs.append({'film0': film, 'film1': total, 'track0': track})
    return segs


# ---------- the footage's own sound ----------
def sync_audio(edit, N):
    """Shots with "audio" (true, or a volume such as 0.5) play their source's sound in sync, under the shot, with 4 ms edges.
    The sound follows the source at normal speed, so such a shot needs speed 1, no srcfps and no freeze."""
    y = np.zeros((N, 2), np.float32); used = 0
    for a in edit.acts():
        for s in a['shots']:
            v = s.get('audio')
            if not v:
                continue
            if s.get('speed', 1) != 1 or 'srcfps' in s or 'freeze' in s:
                raise VstkError(f'act {a["id"]}: a shot with "audio" needs speed 1, no srcfps and no freeze (its sound would not match the picture)')
            vol = 1.0 if v is True else float(v); i = int(round(s['f0'] / edit.fps * SR)); n = int(round((s['f1'] - s['f0']) / edit.fps * SR))
            seg = _pcm(edit.source(s['src']), t0=float(s.get('in', 0)), dur=n / SR)[:n]
            y[i:i + len(seg)] += _edges(seg, True, True) * vol; used += 1
    return y if used else None


# ---------- speech ----------
def speech(edit):
    """The speech chain from our talk edits: cut the source to the kept ranges, high-pass, gentle noise reduction, a leveller
    (quiet passages lifted toward one level, +14/-6 dB, smoothed over 0.6 s), a plosive softener under 150 Hz, line-by-line
    automation to the median line (+/-6 dB, 60 ms ramps), EQ (-2.5 dB at 300 Hz, +2 dB at 3.2 kHz), de-esser, compression,
    two-pass loudness to -14 LUFS with true peaks under -1.5 dBTP. Writes out/audio/speech.wav (film timeline)."""
    sp = edit.d.get('speech')
    if not sp:
        raise VstkError('the edit has no "speech" section')
    src = edit.source(sp['src']); ranges = sp.get('keep') or [[0, None]]
    parts = []
    for a, b in ranges:
        parts.append(_pcm(src, ch=1, t0=float(a), dur=None if b is None else float(b) - float(a), af='highpass=f=85,afftdn=nf=-30')[:, 0])
    x = np.concatenate([_edges(p, i > 0, i < len(parts) - 1) for i, p in enumerate(parts)])
    hop = SR // 20; win = int(0.4 * SR); n = len(x) // hop
    rms = np.array([np.sqrt(np.mean(x[max(0, i * hop - win // 2): i * hop + win // 2] ** 2) + 1e-12) for i in range(n)])
    db = 20 * np.log10(rms); floor = np.percentile(db, 1.5); voiced = db > floor + 9
    target = np.percentile(db[voiced], 70) if voiced.any() else db.max()
    gain = np.where(voiced, np.clip(target - db, -6, 14), 0.0)
    for i in range(1, n):
        if not voiced[i]:
            gain[i] = gain[i - 1] * 0.92
    k = 12; ker = np.hanning(2 * k + 1); ker /= ker.sum()
    gain = np.convolve(np.pad(gain, k, mode='edge'), ker, mode='valid')[:n]
    y = x * np.interp(np.arange(len(x)), np.arange(n) * hop, 10 ** (gain / 20)).astype(np.float32)
    # plosives: pull the band under ~150 Hz down only where it jumps more than 6 dB over its normal level
    Y = np.fft.rfft(y); f = np.fft.rfftfreq(len(y), 1 / SR)
    low = np.fft.irfft(Y * np.clip((180 - f) / 60, 0, 1), len(y)).astype(np.float32); high = y - low
    h = int(0.01 * SR); env = np.sqrt(np.convolve(low ** 2, np.ones(h) / h, mode='same')) + 1e-9
    ref = np.percentile(env[env > np.percentile(env, 40)], 75); red = np.minimum(1, 2.0 * ref / env)
    att, rel = np.exp(-1 / (0.002 * SR)), np.exp(-1 / (0.08 * SR)); g = np.empty_like(red); cur = 1.0
    for i in range(len(red)):
        c = att if red[i] < cur else rel; cur = c * cur + (1 - c) * red[i]; g[i] = cur
    y = high + low * g
    # line automation from the words (film times), when the edit has them
    words = sp.get('words') or []
    if words:
        lines = []; cur_l = [words[0]]
        for w in words[1:]:
            if w['t'] - cur_l[-1]['e'] > 0.08 or len(cur_l) >= 4:
                lines.append(cur_l); cur_l = [w]
            else:
                cur_l.append(w)
        lines.append(cur_l)

        def lvl(a, b):
            seg = y[int(a * SR):int(b * SR)]; hh = int(0.05 * SR)
            bl = [20 * np.log10(np.sqrt(np.mean(seg[i:i + hh] ** 2)) + 1e-12) for i in range(0, max(1, len(seg) - hh), hh)]
            return np.percentile(bl, 70)
        lev = [lvl(l[0]['t'], l[-1]['e']) for l in lines]; tgt = float(np.median(lev))
        envl = np.zeros(len(y), np.float32)
        for i, l in enumerate(lines):
            a = 0 if i == 0 else (lines[i - 1][-1]['e'] + l[0]['t']) / 2
            b = len(y) / SR if i == len(lines) - 1 else (l[-1]['e'] + lines[i + 1][0]['t']) / 2
            envl[int(a * SR):int(b * SR)] = np.clip(tgt - lev[i], -6, 6)
        k = int(0.06 * SR); envl = np.convolve(np.pad(envl, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='valid')[:len(y)]
        y = y * 10 ** (envl / 20)
    tone = 'equalizer=f=300:t=q:w=1:g=-2.5,equalizer=f=3200:t=q:w=1:g=2,deesser=i=0.4:m=0.5:f=0.5:s=o,acompressor=threshold=-24dB:ratio=2.5:attack=8:release=160:makeup=2'
    meas = ffi(['-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', tone + ',loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json', '-f', 'null', '-'],
               data=y.astype(np.float32).tobytes(), text=False).stderr.decode()
    m = json.loads(meas[meas.rindex('{'):meas.rindex('}') + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    total = len(y) / SR; fades = f'afade=t=in:d=0.01,afade=t=out:st={max(0, total - 0.08):.3f}:d=0.08'
    lead = float(sp.get('filmIn', 0))
    dst = os.path.join(out_dir(edit, 'audio'), 'speech.wav')
    ff(['-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f'{tone},{ln},{fades}' + (f',adelay={int(lead * 1000)}' if lead else ''),
        '-ac', '2', '-c:a', 'pcm_s24le', '-ar', str(SR), dst], data=y.astype(np.float32).tobytes())
    return {'file': dst, 'seconds': round(total + lead, 3), **loudness(dst)}


# ---------- effects ----------
class Palette:
    def __init__(self, path=PALETTE, library=None):
        with open(path) as f:
            self.d = json.load(f)
        self.lib = library or os.path.join(LIBRARY, 'sounds'); self.cache = {}

    def _load(self, rel, hp, rev):
        p = os.path.join(self.lib, rel)
        if not os.path.exists(p):
            raise VstkError(f'sound file missing: {p} (the skill\'s assets/library is incomplete: reinstall the skill)')
        af = f'highpass=f={hp}:poles=2,highpass=f={hp}:poles=2' + (',areverse' if rev else '')
        x = _pcm(p, dur=None, af=af)[: int(2.5 * SR)] if not rev else _pcm(p, af=af)
        a = np.abs(x).max(1)
        if a.max() <= 0:
            raise VstkError(f'{rel} is silent')
        on = np.where(a > a.max() * 0.03)[0]; x = x[on[0]:on[-1] + 1]  # trim the silence at both ends (library files lead with ~100 ms)
        n = len(x); fl = min(n // 4, int(0.012 * SR)); e = np.ones(n, np.float32); e[-fl:] = np.linspace(1, 0, fl)
        if rev:
            e[:fl] = np.linspace(0, 1, fl)
        return x * e[:, None]

    @staticmethod
    def body_db(x):
        m = np.mean(x ** 2, 1); h = int(0.02 * SR)
        return 10 * np.log10(np.convolve(m, np.ones(h) / h, mode='valid').max() + 1e-12) if len(m) > h else 10 * np.log10(m.mean() + 1e-12)

    def sound(self, name):
        if name in self.cache:
            return self.cache[name]
        spec = self.d['sounds'].get(name)
        if not spec:
            raise VstkError(f'no sound "{name}" in the palette (names: {", ".join(sorted(self.d["sounds"]))})')
        layers = [self._load(l[0], l[2], bool(l[3]) if len(l) > 3 else False) * 10 ** (l[1] / 20) for l in spec['layers']]
        n = max(len(p) for p in layers); x = np.zeros((n, 2), np.float32)
        for p in layers:
            x[:len(p)] += p
        x *= 10 ** ((spec['level'] - self.body_db(x)) / 20)
        x *= min(1, 10 ** (-3 / 20) / (np.abs(x).max() + 1e-9))  # no single effect above -3 dBFS
        peak = int(np.argmax(np.abs(x).max(1)))
        self.cache[name] = (x, 0 if spec.get('end') else (peak if peak > 0.03 * SR else 0), bool(spec.get('end')))
        return self.cache[name]


PITCH = [1.0, 1.035, 0.97, 1.06, 0.985, 1.02]


def sfx(edit, palette=None):
    """Builds the mastered mix (out/audio/mix.wav: music + speech + the footage's sound + effects), each cue as its own file
    (out/sfx/cues/*.wav, for listening), and a report. Effects come from edit.cues and from the words' motion verbs. Cues: edit.cues = [{'at', 'sound', 'note', 'volume'}].
    A cue's time is where its peak lands (whoosh: the fastest frame); for a riser, where it ends."""
    pal = palette or Palette(); fps = edit.fps; total = edit.total_frames() / fps; N = int(round(total * SR))
    from .words import word_sounds
    cues = list(edit.d.get('cues', []))
    for a in edit.acts():  # the sounds the words' motion verbs play (a tick as a line lands, keys as text types)
        for w in a.get('words', []):
            t0 = edit.clock.in_scene(w['at'], a['start'] / fps)
            cues += [{'at': t0 + dt, 'sound': name, 'note': (w.get('text') or w.get('image', ''))[:24], 'word': True} for dt, name in word_sounds(w)]
    fx = np.zeros((N + 3 * SR, 2), np.float32); placed = []; seen = {}
    for c in cues:
        name = c['sound']; fam = pal.d.get('families', {}).get(name, [name]); k = seen.get(name, 0); seen[name] = k + 1
        x, peak, end = pal.sound(fam[k % len(fam)])
        f = PITCH[k % len(PITCH)]
        if f != 1.0:  # a repeat is never identical: rotate through the family and shift pitch a few per cent
            src = np.arange(0, len(x) - 1, f); x = np.stack([np.interp(src, np.arange(len(x)), x[:, ch]) for ch in (0, 1)], 1).astype(np.float32)
            peak = int(peak / f)
        x = x * float(c.get('volume', 1.0))
        t = edit.clock.seconds(c['at']); i = int(round(t * SR)) - (len(x) if end else peak); i = max(i, 0)
        fx[i:i + len(x)] += x[: len(fx) - i]; placed.append((c, i, x))
    fx = fx[:N]
    # speech first: effects duck 6 dB while someone speaks (60 ms follow, 250 ms release)
    spath = os.path.join(edit.dir, 'out', 'audio', 'speech.wav'); duck = np.ones(N, np.float32)
    sp = None
    if os.path.exists(spath):
        sp = _pcm(spath)[:N]
        h = int(0.06 * SR); lev = np.zeros(N, np.float32); lev[:len(sp)] = np.sqrt(np.convolve(sp[:, 0] ** 2, np.ones(h) / h, mode='same'))
        talk = (20 * np.log10(lev + 1e-9) > -34).astype(np.float32); k = int(0.25 * SR)
        duck = 1 - (1 - 10 ** (-6 / 20)) * np.minimum(1, np.convolve(talk, np.ones(k) / k, mode='same') * 2)
        fx *= duck[:, None]
    # the music
    mus = np.zeros((N, 2), np.float32); m = edit.d.get('music')
    if m:
        vol = float(m.get('volume', 0.8))
        for s in music_segments(edit):
            a = int(round(max(0, s['film0']) * SR)); b = int(round(s['film1'] * SR)); t0 = s['track0'] + max(0, -s['film0'])
            seg = _pcm(edit.p(m['file']), t0=t0, dur=(b - a) / SR)[: b - a]
            mus[a:a + len(seg)] += _edges(seg, True, True) * vol  # a 4 ms fade even at film 0: a step there overshoots after encoding
        fo = int(float(m.get('fadeOut', 0.5)) * SR)
        if fo:
            mus[-fo:] *= np.linspace(1, 0, fo)[:, None]
        for r in m.get('silences', []):  # true silence before the key moment (the app's silence region, 12 ms edges)
            a, b = int(edit.clock.seconds(r['from']) * SR), int(edit.clock.seconds(r['to']) * SR); e = int(0.012 * SR)
            mus[a:b] = 0
            mus[max(0, a - e):a] *= np.linspace(1, 0, a - max(0, a - e), dtype=np.float32)[:, None]
            mus[b:b + e] *= np.linspace(0, 1, len(mus[b:b + e]), dtype=np.float32)[:, None]
    sy = sync_audio(edit, N)
    # Mastering: one gain brings the mix to the target loudness, and one look-ahead limiter envelope (sample peak under
    # -1.5 dBFS, so true peak stays under -1 dBTP) is applied to every stem alike. Only with music, speech or the footage's
    # sound: effects alone have no level to aim at.
    spn = np.pad(sp, ((0, N - len(sp)), (0, 0))) if sp is not None else np.zeros((N, 2), np.float32)
    syn = sy if sy is not None else np.zeros((N, 2), np.float32)
    # The palette's levels assume a bed (music, speech, the footage's sound) at about -14 LUFS. Under a quieter bed the
    # effects come down by the same amount, so mastering does not lift them above the real sound. Never up.
    bed = loudness(mus + spn + syn)['LUFS'] if (m or sp is not None or sy is not None) else None
    fxg = min(1.0, 10 ** ((bed + 14) / 20)) if bed is not None else 1.0
    fx = fx * fxg
    mix = mus + fx + spn + syn
    target = float(edit.d.get('loudness', -14.0)); g = 1.0; env = np.ones(N, np.float32); before = loudness(mix)
    if (m or sp is not None or sy is not None) and before['LUFS'] is not None:
        g = 10 ** ((target - before['LUFS']) / 20)
        for _ in range(3):  # limiting lowers loudness a little: re-aim
            scaled = mix * g; ceil = 10 ** (-1.5 / 20)  # on the 4x oversampled signal: the true peak an encoder and a meter see
            need = np.minimum(1.0, ceil / (_true_peaks(scaled) + 1e-9))
            la = int(0.005 * SR)  # look ahead 5 ms: the gain is already down when the peak arrives
            need = _minfilter(need, la)
            rel = np.exp(-1 / (0.08 * SR)); env = need.copy()
            for i in range(1, N):  # fast down (already done by the look-ahead), slow back up over 80 ms
                if env[i] > env[i - 1]:
                    env[i] = rel * env[i - 1] + (1 - rel) * env[i]
            L_now = loudness(scaled * env[:, None])['LUFS']
            if L_now is None or abs(L_now - target) < 0.2:
                break
            g *= 10 ** ((target - L_now) / 20)
    G = (g * env)[:, None]; mus = mus * G; fx = fx * G; spn = spn * G; syn = syn * G; mix = mus + fx + spn + syn; duck = duck * g * env * fxg
    ad = out_dir(edit, 'audio')
    if m:
        _wav(os.path.join(ad, 'music-stem.wav'), mus)
    if sp is not None:
        _wav(os.path.join(ad, 'speech-mastered.wav'), spn)
    sync_path = os.path.join(ad, 'sync-stem.wav')
    if sy is not None:
        _wav(sync_path, syn)
    elif os.path.exists(sync_path):
        os.remove(sync_path)
    cd = os.path.join(out_dir(edit, 'sfx'), 'cues'); shutil.rmtree(cd, ignore_errors=True); os.makedirs(cd)
    index = []
    for n_, (c, i, x) in enumerate(sorted(placed, key=lambda p: p[1]), 1):
        f0 = int(i / SR * fps); lead = i - int(round(f0 / fps * SR))
        y = np.concatenate([np.zeros((lead, 2), np.float32), x[: max(0, N - i)] * duck[i:i + len(x), None][: max(0, N - i)]])
        name = re.sub(r'[^\w\s+.·-]', '', f'{n_:02d} {c["sound"]} · {c.get("note", "")}', flags=re.UNICODE).strip()
        _wav(os.path.join(cd, f'{name}.wav'), y)
        index.append({'id': f'vs-fx-{n_:02d}', 'file': f'{name}.wav', 'startFrame': f0, 'durationFrames': int(np.ceil(len(y) / SR * fps)) + 1, 'sound': c['sound'], 'note': c.get('note', ''), 'word': bool(c.get('word'))})
    with open(os.path.join(edit.dir, 'out', 'sfx', 'cues.json'), 'w') as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    _wav(os.path.join(edit.dir, 'out', 'audio', 'mix.wav'), mix)
    lim = round(float(20 * np.log10(env.min() + 1e-9)), 2)
    out = {'cues': len(index), 'target': target, 'before': before, 'mix': loudness(mix), 'gain_dB': round(20 * np.log10(g), 2),
           'limited_dB': lim, 'bed_LUFS': bed, 'effectsTrim_dB': round(20 * np.log10(fxg), 2), 'footageSound': sy is not None,
           'effectsAlone': loudness(fx) if len(index) else None,
           'wordSounds': sum(1 for c, _, _ in placed if c.get('word')),
           'note': 'out/audio/mix.wav is the film\'s sound. Listen for: effects that cover words, effects that feel late, the music cut points.'}
    if lim < -4:
        out['warning'] = (f'the limiter pulls {-lim:.1f} dB on the loudest moments: turn down the source of those peaks (a shot\'s "audio" volume, '
                          f'a cue\'s volume, music.volume), or set "loudness" lower (-16) for a film with hard real hits. See audio-mixing.md.')
    return out


def _true_peaks(x, k=4):
    """Per sample, the largest absolute value of the signal between it and the next sample (k-times oversampled, both channels)."""
    n = len(x); out = np.zeros(n, np.float32); blk = 1 << 20; pad = 64
    for a in range(0, n, blk):  # in blocks, so a long film does not need one huge FFT
        lo, hi = max(0, a - pad), min(n, a + blk + pad); seg = x[lo:hi]; m = len(seg)
        F = np.fft.rfft(seg, axis=0); G = np.zeros((m * k // 2 + 1, seg.shape[1]), np.complex64); G[:len(F)] = F
        up = np.fft.irfft(G, m * k, axis=0) * k
        pk = np.abs(up).max(1)[: (m * k // k) * k].reshape(-1, k).max(1)
        out[a:min(n, a + blk)] = pk[a - lo:a - lo + min(blk, n - a)]
    return np.maximum(out, np.abs(x).max(1))


def _minfilter(x, w):
    """Running minimum over the next w samples (look-ahead)."""
    n = len(x); out = x.copy(); step = 1
    while step < w:
        out[:n - step] = np.minimum(out[:n - step], out[step:]); step *= 2
    return out
