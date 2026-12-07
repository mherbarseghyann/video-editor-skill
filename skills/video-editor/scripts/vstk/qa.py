"""vstk qa: measures a rendered video against our delivery bar and writes out/qa/qa.json, sheet.jpg and review.jpg.

Bar (references/qa.md): integrated loudness -14 LUFS +/-1 (social),
true peak at most -1 dBTP, dialogue lines within 6 dB of each other, no clicks or clipping, no black or frozen stretch that
was not planned, every big picture jump on a planned cut, audio in sync (|offset| <= 20 ms), mono fold-down loses <= 3 dB.
It cannot judge taste; it ends with what a person should look at and listen for.
"""
import io
import json
import os

import numpy as np
from PIL import Image, ImageDraw

from .audio import SR, _pcm, loudness
from .common import SAFE, ff, ffi, out_dir


def _num(o):
    """numpy numbers in the report as plain JSON numbers."""
    return o.item()


def qa(video, edit=None, target=-14.0):
    R = {'file': video}; issues = []
    from .media import probe
    info = probe(video); R['format'] = info
    L = loudness(video); R['loudness'] = L
    if L['LUFS'] is not None and abs(L['LUFS'] - target) > 1.0:
        issues.append(('must', f'loudness {L["LUFS"]} LUFS; the target is {target} ±1 (raise or lower the music/effects stems, not a limiter on the export)'))
    if L['truePeak_dBTP'] is not None and L['truePeak_dBTP'] > -1.0:
        issues.append(('must', f'true peak {L["truePeak_dBTP"]} dBTP is above -1 dBTP'))
    a = _pcm(video)
    mono = a.mean(1)
    st = np.sqrt(np.mean(a ** 2)) + 1e-12; mo = np.sqrt(np.mean(mono ** 2)) + 1e-12
    R['audio'] = {'samplePeak_dBFS': round(20 * np.log10(np.abs(a).max() + 1e-12), 2), 'clippedSamples': int((np.abs(a) > 0.999).sum()),
                  'monoMinusStereo_dB': round(20 * np.log10(mo / st), 2)}
    if R['audio']['clippedSamples']:
        issues.append(('must', f'{R["audio"]["clippedSamples"]} clipped samples'))
    if R['audio']['monoMinusStereo_dB'] < -3:
        issues.append(('should', f'mono fold-down loses {-R["audio"]["monoMinusStereo_dB"]} dB (phone speakers are mono)'))
    # clicks: what the encode adds to the mastered mix (the mix already holds every intended transient, drums included)
    ref_path = os.path.join(edit.dir, 'out', 'audio', 'mix.wav') if edit else None
    if ref_path and os.path.exists(ref_path):
        ref = _pcm(ref_path).mean(1); n = min(len(ref), len(mono))
        e8, r8 = mono[:n:6], ref[:n:6]  # 8 kHz copies to find the offset (AAC adds a small delay)
        cc = np.fft.irfft(np.fft.rfft(r8, 2 * len(r8)).conj() * np.fft.rfft(e8, 2 * len(e8)))
        lag = (int(np.argmax(np.concatenate([cc[-200:], cc[:201]]))) - 200) * 6
        res = mono[max(0, lag):n] - ref[:n - max(0, lag)] if lag >= 0 else mono[:n + lag] - ref[-lag:n]
        R['audio']['vsReference'] = {'offset_ms': round(lag / SR * 1000, 1), 'residual_dB': round(20 * np.log10(np.sqrt(np.mean(res ** 2)) / (np.sqrt(np.mean(ref[:n] ** 2)) + 1e-12) + 1e-12), 1)}
        d = np.abs(np.diff(res)); thr = 0.05
    else:
        d = np.abs(np.diff(mono)); thr = 0.3  # no reference: only gross discontinuities
    h = int(0.005 * SR); loc = np.sqrt(np.convolve(d ** 2, np.ones(h) / h, mode='same')) + 1e-6
    clicks = sorted({round(i / SR, 2) for i in np.where((d > 12 * loc) & (d > thr))[0]})
    R['audio']['clickCandidates_s'] = clicks[:30]
    if clicks:
        issues.append(('should', f'possible clicks at {", ".join(map(str, clicks[:8]))} s (audio the encode adds; look at the waveform there, listen if you can)'))
    # picture: black and frozen stretches, jumps
    bd = ffi(['-i', video, '-vf', 'blackdetect=d=0.1:pix_th=0.06', '-an', '-f', 'null', '-']).stderr
    R['black'] = [l.split('blackdetect')[1].strip() for l in bd.splitlines() if 'black_start' in l]
    fz = ffi(['-i', video, '-vf', 'freezedetect=n=0.002:d=0.6', '-an', '-f', 'null', '-']).stderr
    R['frozen'] = [l.split(']')[-1].strip() for l in fz.splitlines() if 'freeze_start' in l]
    fps = info.get('fps') or 30
    v = np.frombuffer(ff(['-i', video, '-vf', 'scale=96:-2,format=gray', '-an', '-f', 'rawvideo', '-'], ).stdout, np.uint8)
    w2 = 96; h2 = int(round(96 * info['height'] / info['width'] / 2) * 2); v = v[: (len(v) // (w2 * h2)) * w2 * h2].reshape(-1, h2, w2).astype(np.float32)
    diff = np.abs(np.diff(v, axis=0)).mean((1, 2))
    # a jump is a spike against its own neighbourhood (a pan or a busy shot changes every frame and is not a jump)
    loc = np.array([np.median(diff[max(0, i - 6):i + 7]) for i in range(len(diff))])
    jumps = [round((i + 1) / fps, 2) for i in np.where((diff > 12) & (diff > 3 * loc))[0]]
    R['picture'] = {'frames': len(v), 'jumps': jumps}
    if edit:
        planned = []  # cuts, transition windows, stills changing in a burst, prints landing
        for act in edit.acts():
            for sh in act['shots']:
                t0 = sh['f0'] / edit.fps; planned.append((t0 - int(sh.get('transFrames', 4) if sh.get('trans', 'cut') != 'cut' else 0) / edit.fps - 0.05, t0 + 0.08))
                if sh.get('head'):  # an act's entrance (flash, wipe) runs over its first frames
                    planned.append((t0 - 0.05, t0 + 9 / edit.fps))
                n = sh['f1'] - sh['f0']
                if sh.get('layout') == 'burst':
                    per = max(1, n // len(sh['stills'])); planned += [(t0 + j * per / edit.fps - 0.05, t0 + j * per / edit.fps + 0.08) for j in range(len(sh['stills']))]
                if sh.get('layout') == 'prints':
                    planned += [(t0 + p.get('at', 0) / edit.fps - 0.05, t0 + (p.get('at', 0) + 10) / edit.fps) for p in sh['prints']]
            for w in act.get('words', []):  # words arriving and leaving change the picture on purpose
                t_in = edit.clock.in_scene(w['at'], act['start'] / edit.fps); planned.append((t_in - 0.05, t_in + 0.5))
                if 'out' in w:
                    t_out = edit.clock.in_scene(w['out'], act['start'] / edit.fps); planned.append((t_out - 0.05, t_out + 0.35))
        unplanned = [j for j in jumps if not any(a <= j <= b for a, b in planned)]
        if edit.d.get('footage') == 'screen':  # a screen recording changes state between taps: content, not glitches
            R['picture']['contentChanges'] = unplanned; R['picture']['unplannedJumps'] = []
        else:
            R['picture']['unplannedJumps'] = unplanned
        if R['picture']['unplannedJumps']:
            issues.append(('should', f'picture jumps that are not planned cuts at {", ".join(map(str, R["picture"]["unplannedJumps"][:8]))} s (a glitch, or a shot that drifts)'))
        _speech_checks(edit, mono, R, issues)
        from .audit import check
        rt = check(edit).get('readTime', [])
        R['readTime'] = rt[:5]
        for l in rt:
            if l['margin'] < 0:
                issues.append(('must', f'"{l["text"]}" is on screen {l["on"]} s; it needs {l["need"]} s'))
        sp = os.path.join(edit.dir, 'out', 'audio', 'speech.wav')
        if os.path.exists(sp):  # sync: cross-correlate the export with the cleaned speech
            s8 = _pcm(sp, sr=8000, ch=1)[:, 0]; e8 = _pcm(video, sr=8000, ch=1)[:, 0]; n = min(len(s8), len(e8))
            cc = np.fft.irfft(np.fft.rfft(s8[:n], 2 * n).conj() * np.fft.rfft(e8[:n], 2 * n))
            lag = int(np.argmax(np.concatenate([cc[-400:], cc[:401]]))) - 400; R['syncOffset_ms'] = round(lag / 8, 1)
            if abs(lag / 8) > 20:
                issues.append(('must', f'audio is {lag / 8:+.0f} ms out of sync with the speech'))
    # contact sheet every 0.5 s, and the review sheet (key frames with the safe area drawn)
    od = out_dir(edit, 'qa') if edit else os.path.join(os.path.dirname(os.path.abspath(video)), 'qa')
    os.makedirs(od, exist_ok=True)
    dur = info['duration']; times = list(np.arange(0.25, dur, 0.5))
    _sheet(video, times, os.path.join(od, 'sheet.jpg'), 180)
    if edit:
        key = sorted({round(s['f0'] / edit.fps + 0.4, 2) for act in edit.acts() for s in act['shots']} | {round(dur - 0.3, 2)})
        _sheet(video, key, os.path.join(od, 'review.jpg'), 300, safe=SAFE.get(edit.format), size=(edit.W, edit.H))
    R['issues'] = [{'severity': s, 'text': t} for s, t in issues]
    R['passed'] = not any(s == 'must' for s, _ in issues)
    R['humanChecks'] = ['Watch it once at full speed on a phone, sound on.', 'Listen: every effect lands on its picture event; no effect covers a word; the music cut points are clean.',
                        'Read every line in time on the phone; nothing important sits under the platform buttons.', 'Check names, numbers and claims against the source.']
    with open(os.path.join(od, 'qa.json'), 'w') as f:
        json.dump(R, f, ensure_ascii=False, indent=1, default=_num)
    return R


def _speech_checks(edit, mono, R, issues):
    """Dialogue lines within 6 dB of each other, and no step at the joins where speech.keep removed a pause."""
    sp = edit.d.get('speech')
    if not sp:
        return
    lead = float(sp.get('filmIn', 0)); words = sp.get('words') or []
    if words:
        lines = [[words[0]]]
        for w in words[1:]:
            if w['t'] - lines[-1][-1]['e'] > 0.08 or len(lines[-1]) >= 4:
                lines.append([w])
            else:
                lines[-1].append(w)
        h = int(0.05 * SR); lv = []
        for l in lines:
            seg = mono[int(l[0]['t'] * SR):int(l[-1]['e'] * SR)]
            if len(seg) > h:
                lv.append(np.percentile([20 * np.log10(np.sqrt(np.mean(seg[i:i + h] ** 2)) + 1e-12) for i in range(0, len(seg) - h, h)], 70))
        if len(lv) > 1:
            spread = round(float(max(lv) - min(lv)), 1); R['audio']['dialogueSpread_dB'] = spread
            if spread > 6:
                issues.append(('should', f'dialogue lines spread {spread} dB (more than 6): some lines will sound far away'))
    joins = []; acc = lead
    for a, b in (sp.get('keep') or [])[:-1]:
        acc += float(b) - float(a); joins.append(acc)
    out = []
    for t in joins:
        i = int(t * SR); w = mono[max(0, i - int(0.05 * SR)):i + int(0.05 * SR)]
        if len(w) < 100:
            continue
        d = np.abs(np.diff(w)); c = len(d) // 2; near = d[max(0, c - int(0.006 * SR)):c + int(0.006 * SR)]
        ratio = float(near.max() / (np.median(d) + 1e-6)); out.append({'at': round(t, 2), 'stepRatio': round(ratio, 1)})
        if ratio > 25 and near.max() > 0.02:
            issues.append(('should', f'a step at the speech join {t:.2f} s (x{ratio:.0f} the local level): listen for a click'))
    if out:
        R['audio']['speechJoins'] = out


def render(edit):
    """The finished film: the composed acts (picture and words) joined, with the mastered mix. out/render/<name>.mp4."""
    import re
    from .common import VstkError
    od = out_dir(edit, 'render'); lst = os.path.join(od, 'acts.txt')
    with open(lst, 'w') as f:
        for a in edit.acts():
            p = os.path.join(edit.dir, 'out', 'acts', f'{a["id"]}.mp4')
            if not os.path.exists(p):
                raise VstkError(f'{p} is missing: run vstk compose first')
            f.write(f"file '{p}'\n")
    mix = os.path.join(edit.dir, 'out', 'audio', 'mix.wav')
    slug = re.sub(r'[^a-z0-9]+', '-', edit.d.get('name', 'video').lower()).strip('-') or 'video'
    dst = os.path.join(od, f'{slug}-{edit.format}.mp4')
    args = ['-y', '-f', 'concat', '-safe', '0', '-i', lst]
    if os.path.exists(mix):
        args += ['-i', mix, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-shortest']
    ff(args + ['-c:v', 'copy', '-movflags', '+faststart', dst])
    return dst


def _sheet(video, times, out, width, safe=None, size=None):
    thumbs = []
    for t in times:
        buf = ff(['-ss', f'{t:.3f}', '-i', video, '-frames:v', '1', '-vf', f'scale={width}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], check=False).stdout
        if not buf:
            continue
        im = Image.open(io.BytesIO(buf)).convert('RGB'); dr = ImageDraw.Draw(im)
        if safe and size:
            k = im.width / size[0]; dr.rectangle([safe[0] * k, safe[1] * k, safe[2] * k, safe[3] * k], outline=(255, 64, 64), width=2)
        dr.rectangle((0, 0, 52, 13), fill=(0, 0, 0)); dr.text((3, 1), f'{t:6.2f}s', fill=(255, 255, 255))
        thumbs.append(im)
    if not thumbs:
        return
    cols = 8 if width <= 200 else 6; tw, th = thumbs[0].size; rows = (len(thumbs) + cols - 1) // cols
    s = Image.new('RGB', (cols * (tw + 4), rows * (th + 4)), (24, 24, 24))
    for i, im in enumerate(thumbs):
        s.paste(im, ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
    s.save(out, quality=86)
