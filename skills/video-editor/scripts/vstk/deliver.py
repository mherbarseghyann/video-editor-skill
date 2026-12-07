"""vstk deliver: copies a finished export into deliver/ (earlier versions stay) and writes deliver/README.md."""
import datetime
import glob
import json
import os
import re
import shutil

from .common import VstkError


def deliver(edit, video, label=None, qa_json=None):
    if not os.path.exists(video):
        raise VstkError(f'no video at {video}')
    dd = os.path.join(edit.dir, 'deliver'); os.makedirs(dd, exist_ok=True)
    slug = re.sub(r'[^a-z0-9]+', '-', edit.d.get('name', 'video').lower()).strip('-')
    fmt = edit.format
    n = 1 + len(glob.glob(os.path.join(dd, f'{slug}-{fmt}-v*.mp4')))
    dst = os.path.join(dd, f'{slug}-{fmt}-v{n}{"-" + label if label else ""}.mp4')
    shutil.copyfile(video, dst)
    qa = None
    if qa_json and os.path.exists(qa_json):
        with open(qa_json) as f:
            qa = json.load(f)
    fps = edit.fps; rows = []
    for a in edit.acts():
        words = ' · '.join(w['text'] for w in a.get('words', []) if 'text' in w)
        rows.append(f'| {a["start"] / fps:5.2f}–{a["end"] / fps:5.2f} s | {a.get("title", a["id"])} | {a.get("what", "")} | {words} |')
    m = edit.d.get('music'); music = 'None.'
    if m:
        src = os.path.join(os.path.dirname(edit.p(m['file'])), 'SOURCE.md')
        music = open(src).read().strip() if os.path.exists(src) else f'{m["file"]} — SOURCE.md missing: record the title, author, page and licence before publishing.'
    effects, motion = [], []
    cj = os.path.join(edit.dir, 'out', 'sfx', 'cues.json')
    if os.path.exists(cj):
        with open(cj) as f:
            for c in json.load(f):
                (motion if c.get('word') else effects).append(c['sound'])
    sounds = []
    if effects:
        sounds.append(f'- Effects: {", ".join(sorted(set(effects)))}.')
    if motion:
        sounds.append(f'- Motion sounds (words arriving on screen): {", ".join(sorted(set(motion)))}.')
    sounds.append('- Effects and motion sounds: CC0 sounds from the skill\'s starter library (no attribution required; see LICENSES.csv).' if sounds else '- Effects: none.')
    if any(s.get('audio') for a in edit.acts() for s in a['shots']):
        sounds.append("- The footage's own sound, in sync under its shots.")
    fonts = []; used = set()
    from .fonts import BUNDLED, word_font
    for a in edit.acts():
        for w in a.get('words', []):
            if w.get('text'):
                path, how, _ = word_font(edit, w); used.add((os.path.basename(path), 'brand kit' if how.startswith('brand kit') else how))
    _, kd = edit.kit()
    for name, how in sorted(used):
        if how.startswith('brand kit'):
            fonts.append(f'- {name}: from the brand kit "{kd.get("name", kd.get("id"))}" (licences in the kit\'s folder).')
        elif name in BUNDLED.values():
            fonts.append(f'- {name}: SIL Open Font License 1.1, bundled with the video-editor skill.')
        else:
            fonts.append(f'- {name}: supplied with this edit: check its licence before publishing.')
    lines = [f'# {edit.d.get("name", slug)}', '',
             f'Delivered {datetime.date.today().isoformat()} · {fmt} {edit.W}×{edit.H} · {fps} fps · {edit.total_frames() / fps:.1f} s', '',
             f'File: `{os.path.basename(dst)}` (earlier versions and their READMEs are kept next to it).', '', '## Edit', '',
             '| Time | Act | Picture | Words |', '|---|---|---|---|', *rows, '', '## Sound', '',
             f'- Music: {music}', *sounds,
             f'- Speech: {"cleaned and levelled from the source (vstk speech)" if edit.d.get("speech") else "none"}.', '',
             '## Fonts', '', *(fonts or ['- No words on screen.']), '']
    if qa:
        L = qa.get('loudness', {})
        lines += ['## QA (measured by vstk qa on this file)', '', f'- Loudness {L.get("LUFS")} LUFS, true peak {L.get("truePeak_dBTP")} dBTP.',
                  *[f'- Open {i["severity"]}-fix item: {i["text"]}' for i in qa.get('issues', [])], *([] if qa.get('issues') else ['- No measured issues.']), '']
    own_items = edit.d.get('beforePublishing', []); low = ' '.join(own_items).lower()
    general = [('consent', 'Consent from every recognisable person (a parent or guardian for children).'),
               ('fact', 'Facts, names and numbers checked against the source.'), ('phone', 'Watched once on a phone with sound on.')]
    lines += ['## Before publishing', '', *[f'- [ ] {x}' for x in own_items], *[f'- [ ] {t}' for k, t in general if k not in low], '']
    # one README per delivered file (kept), and README.md = the latest delivery
    own = dst[:-4] + '.md'
    for path in (own, os.path.join(dd, 'README.md')):
        with open(path, 'w') as f:
            f.write('\n'.join(lines))
    return {'file': dst, 'readme': own, 'latest': os.path.join(dd, 'README.md')}
