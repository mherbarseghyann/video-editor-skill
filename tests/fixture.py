"""Makes a synthetic workspace for the end-to-end test: footage, a photo, a 120 BPM track with a silence and a drop, edit.json.
Usage: python3 tests/fixture.py <workspace dir>   (FFmpeg from vstk's discovery)"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'skills', 'video-editor', 'scripts'))
import numpy as np  # noqa: E402
from vstk.common import ff  # noqa: E402

ws = os.path.abspath(sys.argv[1])
for d in ('footage', 'music', 'brand'):
    os.makedirs(os.path.join(ws, d), exist_ok=True)
F = lambda *p: os.path.join(ws, *p)
ff(['-y', '-f', 'lavfi', '-i', 'testsrc2=size=1920x1080:rate=30:duration=10', '-f', 'lavfi', '-i', 'sine=f=220:duration=10', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', F('footage', 'wide.mp4')])
ff(['-y', '-f', 'lavfi', '-i', 'mandelbrot=size=1080x1920:rate=60', '-t', '8', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', F('footage', 'tall60.mp4')])
ff(['-y', '-ss', '3', '-i', F('footage', 'wide.mp4'), '-frames:v', '1', F('footage', 'photo.jpg')])
from PIL import Image, ImageDraw  # noqa: E402
logo = Image.new('RGBA', (400, 400), (0, 0, 0, 0)); ImageDraw.Draw(logo).ellipse((20, 20, 380, 380), fill=(255, 91, 46, 255)); logo.save(F('brand', 'logo.png'))
# 120 BPM: a kick on every beat from 0.5 s, a hat on the off-beats after the drop, silence 8.25-8.5 s, drop at 8.5 s
SR = 48000; T = 16.0; x = np.zeros(int(T * SR), np.float32); t = np.arange(int(0.25 * SR)) / SR
kick = (np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9)).astype(np.float32)
hat = (np.random.default_rng(1).standard_normal(int(0.05 * SR)) * np.exp(-np.arange(int(0.05 * SR)) / SR * 80)).astype(np.float32) * 0.25
for k in range(32):
    b = 0.5 + k * 0.5
    if 8.25 <= b < 8.5 or b >= T - 0.3:
        continue
    i = int(b * SR); x[i:i + len(kick)] += kick[: len(x) - i] * (0.5 if b < 8.5 else 0.9)
    if b >= 8.5:
        j = int((b + 0.25) * SR); x[j:j + len(hat)] += hat[: max(0, len(x) - j)]
pad = (0.15 * np.sin(2 * np.pi * 110 * np.arange(len(x)) / SR)).astype(np.float32); pad[int(8.25 * SR):int(8.5 * SR)] = 0
x += pad; x[int(8.25 * SR):int(8.5 * SR)] = 0
ff(['-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-ac', '2', F('music', 'track.wav')], data=(x * 0.6).astype(np.float32).tobytes())
open(F('music', 'SOURCE.md'), 'w').write('track.wav: synthetic test track made by tests/fixture.py. No licence needed (generated).\n')
edit = {
    'version': 1, 'name': 'vstk e2e test', 'format': 'vertical', 'fps': 30, 'grade': 'film',
    'sources': {'wide': 'footage/wide.mp4', 'tall': 'footage/tall60.mp4', 'photo': 'footage/photo.jpg'},
    'music': {'file': 'music/track.wav', 'bpm': 120, 'beat0': 0.75, 'trackIn': 0.25, 'volume': 0.6, 'marks': {'drop': 'beat:16'},
              'silences': [{'from': 'beat:15.5', 'to': 'beat:16'}], 'jumps': [{'at': 'beat:20', 'to': 12.75}], 'fadeOut': 0.5},
    'acts': [
        {'id': 'a-open', 'title': 'Open', 'what': 'A wide shot pans across; the title lands',
         'shots': [{'from': 0, 'to': 'beat:4', 'src': 'wide', 'in': 0.5, 'zoom': [[0, 1.0], [1, 1.1]], 'cx': [[0, 0.3], [1, 0.7]], 'head': 'flash'},
                   {'from': 'beat:4', 'to': 'beat:8', 'src': 'tall', 'in': 0.0, 'speed': 0.5, 'srcfps': 60, 'trans': 'whip-left'}],
         'words': [{'text': 'TEST REEL', 'style': 'kicker', 'pos': 'top', 'at': 0.3, 'out': 'beat:7'},
                   {'text': 'Real footage.', 'style': 'headline', 'block': 'dark', 'at': 'beat:1', 'out': 'beat:4'},
                   {'text': 'Real moves.', 'style': 'headline', 'block': 'accent', 'at': 'beat:4.5', 'out': 'beat:7.5', 'verb': 'wipe'},
                   {'text': 'make it fun', 'style': 'caption', 'pos': 'center', 'at': 'beat:5', 'out': 'beat:7.5', 'verb': 'type', 'caret': True, 'outVerb': 'backspace'}]},
        {'id': 'b-drop', 'title': 'Drop', 'what': 'The drop: a burst of stills, prints, then a hold',
         'shots': [{'from': 'beat:8', 'to': 'beat:16', 'src': 'wide', 'in': 4.0, 'zoom': 1.6, 'trans': 'wipe', 'audio': 0.3},
                   {'from': 'beat:16', 'to': 'beat:18', 'layout': 'burst', 'stills': [{'src': 'wide', 'at': 8.6}, {'src': 'tall', 'at': 6.0}]},
                   {'from': 'beat:18', 'to': 'beat:22', 'layout': 'prints', 'prints': [{'src': 'photo', 'at': 0, 'width': 760, 'rot': -4, 'dy': -120}], 'trans': 'flash'},
                   {'from': 'beat:22', 'to': 'beat:24', 'layout': 'hold', 'push': 0.04}],
         'words': [{'text': 'Պատրաստ է', 'style': 'subtitle', 'font': 'Noto Sans Armenian', 'at': 'beat:9', 'out': 'beat:13'},
                   {'text': 'Ready.', 'style': 'line', 'pos': 'center', 'align': 'center', 'at': 'beat:16', 'out': 'beat:18', 'verb': 'pop'},
                   {'text': '1,200 frames', 'style': 'line', 'pos': 'top', 'at': 'beat:18', 'out': 'beat:21', 'verb': 'count'},
                   {'text': 'Every word moves', 'style': 'line', 'pos': 'lower', 'at': 'beat:19', 'out': 'beat:22', 'verb': 'rise', 'split': True, 'outVerb': 'sink'},
                   {'image': 'brand/logo.png', 'pos': 'center', 'width': 0.3, 'at': 'beat:22', 'verb': 'pop', 'sound': 'pop'}]},
    ],
    'cues': [{'at': 'beat:4', 'sound': 'whoosh', 'note': 'whip'}, {'at': 'beat:8', 'sound': 'swish', 'note': 'wipe'},
             {'at': 'beat:16', 'sound': 'impact', 'note': 'the drop'}, {'at': 'beat:15.9', 'sound': 'riser', 'note': 'into the drop'},
             {'at': 'beat:18', 'sound': 'paper', 'note': 'the print lands'}],
    'beforePublishing': ['This is a test video: do not publish.'],
}
json.dump(edit, open(F('edit.json'), 'w'), indent=1)
print(json.dumps({'ok': True, 'workspace': ws, 'edit': F('edit.json')}))
