"""Ingest: probe clips, convert HDR to SDR (Apple's tone mapping on a Mac, FFmpeg elsewhere), contact sheets, subtitles."""
import json
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw

import platform
import shutil

from .common import VE_HOME, VstkError, ff, ffprobe_json, run

HERE = os.path.dirname(os.path.abspath(__file__))
HDR_TRANSFERS = {'arib-std-b67': 'HLG', 'smpte2084': 'PQ'}
PHOTO = ('.jpg', '.jpeg', '.png', '.heic', '.webp')


def probe(path):
    """One line of facts per file: kind, size (after rotation), fps, duration, HDR, audio."""
    ext = os.path.splitext(path)[1].lower()
    if ext in PHOTO:
        from PIL import ImageOps
        try:
            im = ImageOps.exif_transpose(Image.open(path))
            return {'file': path, 'kind': 'photo', 'width': im.width, 'height': im.height}
        except Exception as e:  # HEIC without a plugin, broken files
            return {'file': path, 'kind': 'photo', 'error': str(e)[:200]}
    j = ffprobe_json(path)
    v = next((s for s in j.get('streams', []) if s.get('codec_type') == 'video'), None)
    a = next((s for s in j.get('streams', []) if s.get('codec_type') == 'audio'), None)
    out = {'file': path, 'kind': 'video' if v else 'audio', 'duration': round(float(j['format'].get('duration', 0)), 3)}
    if v:
        w, h = int(v['width']), int(v['height'])
        rot = 0
        for sd in v.get('side_data_list', []) or []:
            if 'rotation' in sd:
                rot = int(sd['rotation'])
        rot = rot or int((v.get('tags') or {}).get('rotate', 0))
        if abs(rot) % 180 == 90:
            w, h = h, w
        num, den = (v.get('avg_frame_rate') or '0/1').split('/')
        out.update(width=w, height=h, fps=round(float(num) / float(den or 1), 3) if float(den or 1) else 0, codec=v.get('codec_name'),
                   hdr=HDR_TRANSFERS.get(v.get('color_transfer', ''), None), pix_fmt=v.get('pix_fmt'), rotation=rot)
    out['audio'] = {'codec': a.get('codec_name'), 'channels': a.get('channels'), 'rate': int(a.get('sample_rate', 0))} if a else None
    return out


def _swift_tool(name):
    """Compile tools/<name>.swift once into ~/.video-editor/bin/<name> (Apple frameworks; macOS only)."""
    src = os.path.join(HERE, 'tools', f'{name}.swift')
    dst = os.path.join(VE_HOME, 'bin', name)
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        r = subprocess.run(['xcrun', 'swiftc', '-O', src, '-o', dst], capture_output=True, text=True)
        if r.returncode != 0:
            raise VstkError(f'could not build {name} (needs Xcode command line tools: xcode-select --install): {r.stderr[-400:]}')
    return dst


def _apple():
    return platform.system() == 'Darwin' and shutil.which('xcrun') is not None


def sdr(src, dst, bitrate=28_000_000):
    """HDR (HLG or PQ) → SDR BT.709 H.264, keeping the audio. On a Mac: AVFoundation, Apple's own tone mapping (the look of
    the Photos app). Elsewhere: FFmpeg's zscale with the Hable curve (measured 5/255 mean difference from Apple's, a little flatter)."""
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    has_audio = any(st.get('codec_type') == 'audio' for st in ffprobe_json(src).get('streams', []))
    if not _apple():
        vf = ('zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,'
              'zscale=t=bt709:m=bt709:r=tv,format=yuv420p')
        a = ['-map', '0:a:0', '-c:a', 'aac', '-b:a', '256k'] if has_audio else []
        r = ff(['-y', '-i', src, '-map', '0:v:0', '-vf', vf, '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-colorspace', 'bt709',
                '-color_primaries', 'bt709', '-color_trc', 'bt709', *a, dst], check=False)
        if r.returncode != 0:
            err = r.stderr.decode(errors='replace')
            raise VstkError('this FFmpeg has no zscale filter (it needs libzimg): install a full FFmpeg build' if 'zscale' in err else f'sdr failed: {err[-400:]}')
        return {'file': dst, 'audio': has_audio, 'method': 'ffmpeg zscale + hable'}
    tmp = dst + '.video.mp4'
    r = run([_swift_tool('sdr'), src, tmp, str(int(bitrate))], text=True)
    if not r.stdout.startswith('ok'):
        raise VstkError(f'sdr failed for {src}: {r.stdout.strip()}')
    # AVFoundation writes the picture only: put the source's first audio track back, untouched in time.
    if has_audio:
        ff(['-y', '-i', tmp, '-i', src, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', dst])
        os.remove(tmp)
    else:
        os.replace(tmp, dst)
    return {'file': dst, 'audio': has_audio, 'method': 'apple avfoundation', 'result': r.stdout.strip()}


def sheet(path, out, every=1.0, width=240, cols=8, start=0.0, end=None):
    """A contact sheet with a time label on each frame: the way to read footage."""
    if os.path.splitext(path)[1].lower() in PHOTO:
        raise VstkError(f'{os.path.basename(path)} is a photo: use vstk photos OUT.jpg FILE... to see photos side by side')
    info = probe(path)
    dur = info.get('duration') or 0
    end = min(end or dur, dur)
    times = list(np.arange(start + every / 2, end, every)) or [0.0]
    thumbs = []
    for t in times:
        buf = ff(['-ss', f'{t:.3f}', '-i', path, '-frames:v', '1', '-vf', f'scale={width}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-']).stdout
        im = Image.open(__import__('io').BytesIO(buf)).convert('RGB')
        d = ImageDraw.Draw(im); label = f'{t:6.2f}s'
        d.rectangle((0, 0, 7 * len(label), 14), fill=(0, 0, 0)); d.text((3, 1), label, fill=(255, 255, 255))
        thumbs.append(im)
    tw, th = thumbs[0].size; rows = (len(thumbs) + cols - 1) // cols
    s = Image.new('RGB', (cols * (tw + 4), rows * (th + 4)), (24, 24, 24))
    for i, im in enumerate(thumbs):
        s.paste(im, ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); s.save(out, quality=88)
    return {'file': out, 'frames': len(thumbs), 'every': every}


def photos(out, files, width=300, cols=6):
    """Photos side by side, each labelled with its file name: the way to read a folder of photos."""
    from PIL import ImageOps
    thumbs = []
    for p in files:
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert('RGB')
        except Exception as e:
            raise VstkError(f'cannot read {p}: {e} (HEIC: convert it to JPEG first, for example with sips -s format jpeg on a Mac)')
        im.thumbnail((width, width)); t = Image.new('RGB', (width, width), (24, 24, 24)); t.paste(im, ((width - im.width) // 2, (width - im.height) // 2))
        d = ImageDraw.Draw(t); label = os.path.basename(p)[-34:]
        d.rectangle((0, 0, 6 * len(label) + 6, 14), fill=(0, 0, 0)); d.text((3, 1), label, fill=(255, 255, 255)); thumbs.append(t)
    if not thumbs:
        raise VstkError('give at least one photo')
    rows = (len(thumbs) + cols - 1) // cols; s = Image.new('RGB', (cols * (width + 4), rows * (width + 4)), (12, 12, 12))
    for i, t in enumerate(thumbs):
        s.paste(t, ((i % cols) * (width + 4), (i // cols) * (width + 4)))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); s.save(out, quality=88)
    return {'file': out, 'photos': len(thumbs)}


# ---------- subtitles: SRT / VTT files, or burned-in text read from a video ----------
_TS = re.compile(r'(\d+):(\d\d):(\d\d)[,.](\d{1,3})')


def _ts(s):
    m = _TS.search(s); h, mi, se, ms = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(se) + int(ms.ljust(3, '0')) / 1000


def read_subtitles(path):
    """SRT or VTT → [{'start', 'end', 'text'}]."""
    with open(path, encoding='utf-8-sig') as f:
        text = f.read()
    cues = []
    for block in re.split(r'\n\s*\n', text.replace('\r', '')):
        lines = [l for l in block.strip().split('\n') if l.strip()]
        for i, l in enumerate(lines):
            if '-->' in l:
                a, b = l.split('-->')
                words = ' '.join(re.sub(r'<[^>]+>', '', x) for x in lines[i + 1:]).strip()
                if words:
                    cues.append({'start': round(_ts(a), 3), 'end': round(_ts(b), 3), 'text': words})
                break
    return cues


def ocr_subtitles(video, every=0.25, region=(0.0, 0.55, 1.0, 0.95), languages='en-US'):
    """Burned-in subtitles read with Apple's text recognition (Vision), sampled every `every` seconds in a region
    (x0, y0, x1, y1 as fractions). Consecutive identical readings merge into one cue. Languages Vision cannot read
    (Armenian, for example) need a subtitle file instead."""
    if not _apple():
        raise VstkError('reading burned-in subtitles needs macOS (Apple Vision): ask for the subtitle file (.srt or .vtt) instead')
    tool = _swift_tool('ocr')
    info = probe(video); dur = info['duration']
    x0, y0, x1, y1 = region
    readings = []
    tmp = os.path.join(VE_HOME, 'tmp-ocr'); os.makedirs(tmp, exist_ok=True)
    for i, t in enumerate(np.arange(0, dur, every)):
        p = os.path.join(tmp, f'{i:05d}.png')
        ff(['-y', '-ss', f'{t:.3f}', '-i', video, '-frames:v', '1', '-vf', f'crop=iw*{x1 - x0}:ih*{y1 - y0}:iw*{x0}:ih*{y0}', p])
        r = run([tool, p, languages], text=True)
        readings.append((round(float(t), 3), r.stdout.strip()))
    cues = []
    for t, txt in readings:
        if cues and txt == cues[-1]['text']:
            cues[-1]['end'] = round(t + every, 3)
        elif txt:
            cues.append({'start': t, 'end': round(t + every, 3), 'text': txt})
    return [c for c in cues if c['end'] - c['start'] >= 2 * every - 1e-6 or len(c['text']) > 2]


def write_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    return path


def pauses(path, min_silence=0.2, floor_db=None):
    """Speech segments and the pauses between them (FFmpeg silencedetect), to time subtitle lines against real speech.
    The silence floor is the 10th percentile of 50 ms levels + 6 dB unless given."""
    from .audio import SR, _pcm
    x = _pcm(path, ch=1)[:, 0]; h = SR // 20
    lv = 20 * np.log10(np.sqrt(np.convolve(x ** 2, np.ones(h) / h, mode='valid')[::h]) + 1e-9)
    floor = floor_db if floor_db is not None else float(np.percentile(lv, 10) + 6)
    loud = lv > floor; segs = []; i = 0; n = len(loud); gap = int(round(min_silence * 20))
    while i < n:
        if loud[i]:
            j = i
            while j < n and (loud[j] or (j + gap < n and loud[j:j + gap].any())):
                j += 1
            segs.append({'from': round(i * 0.05, 2), 'to': round(j * 0.05, 2)}); i = j
        else:
            i += 1
    return {'file': path, 'floor_dB': round(floor, 1), 'speech': segs,
            'pauses': [{'from': a['to'], 'to': b['from']} for a, b in zip(segs, segs[1:])]}
