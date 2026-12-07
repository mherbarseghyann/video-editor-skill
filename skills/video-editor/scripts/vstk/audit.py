"""vstk check: audits edit.json before anything is rendered. Fails (exit 1) on rule breaks; warns on taste limits.

Rules (from our films, see references/editing.md and typography.md):
  - every source moment appears once (no repeated shots)
  - every source range exists in its file
  - every on-screen line is readable: at least 0.25 s per word + 0.3 s, at most 7 s
  - sounds: about 1.3 effects per second at most over any 4 s; never two on the same frame
"""
import os

from .common import VstkError
from .compose import uses
from .fonts import BUNDLED, missing, word_font
from .words import check_word


def _probe_cache(edit):
    from .media import probe
    out = {}
    for name, rel in edit.d.get('sources', {}).items():
        p = edit.source(name)
        if not os.path.exists(p):
            out[name] = {'missing': True}
        else:
            try:
                out[name] = probe(p)
            except VstkError as e:
                out[name] = {'error': str(e)}
    return out


def read_time(text):
    return 0.25 * len(text.split()) + 0.3


def check(edit):
    errors, warnings = [], []
    try:
        acts = edit.acts()
    except VstkError as e:
        return {'ok': False, 'errors': [str(e)], 'warnings': []}
    fps = edit.fps; total = acts[-1]['end']
    info = _probe_cache(edit)
    us = sorted(uses(edit))
    pictured = {u[0] for u in us}
    for name, i in info.items():
        if i.get('missing'):
            errors.append(f'source "{name}" is missing: {edit.source(name)}')
        elif i.get('hdr') and name in pictured:  # a source used only for its sound (speech.src, shot audio) needs no conversion
            warnings.append(f'source "{name}" is {i["hdr"]} HDR: convert it with vstk sdr first (FFmpeg tone mapping turns skin red)')
    # 1. no repeats, and every range inside its file
    for a, b in zip(us, us[1:]):
        if a[0] == b[0] and b[1] < a[2] - 0.02:
            errors.append(f'"{a[0]}" {b[1]:.2f}-{b[2]:.2f} s is shown twice (film {a[4]:.2f} s and {b[4]:.2f} s): every source moment appears once')
    for src, t0, t1, act, film in us:
        d = info.get(src, {}).get('duration')
        if d and info[src].get('kind') == 'video' and t1 > d + 0.05:
            errors.append(f'"{src}" ends at {d:.2f} s, but act {act} uses it up to {t1:.2f} s')
    # 2. words: readable, inside their act. Times are rounded to frames, as the film shows them.
    lines = []
    for a in acts:
        for w in a.get('words', []):
            label = w.get('text') or w.get('image') or '?'
            t0 = round(edit.clock.in_scene(w['at'], a['start'] / fps) * fps) / fps
            if 'out' not in w:
                warnings.append(f'act {a["id"]}: "{label}" has no "out": it stays to the end of the act')
                t1 = a['end'] / fps
            else:
                t1 = round(edit.clock.in_scene(w['out'], a['start'] / fps) * fps) / fps
            if w.get('text'):
                try:
                    ffile, how, _ = word_font(edit, w)
                except VstkError as e:
                    errors.append(f'act {a["id"]}: "{label}": {e}'); ffile = None
                if ffile and os.path.exists(ffile):
                    miss = missing(ffile, w['text'])
                    if miss:
                        errors.append(f'act {a["id"]}: "{label}": the font ({how}, {os.path.basename(ffile)}) has no {"".join(miss)}. '
                                      f'Set "font" (bundled: {", ".join(BUNDLED)}) or give an OFL font file that has them.')
                need = read_time(w['text'])
                lines.append({'act': a['id'], 'text': w['text'], 'on': round(t1 - t0, 2), 'need': round(need, 2), 'margin': round(t1 - t0 - need, 2)})
                if t1 - t0 < need - 1e-6:
                    errors.append(f'act {a["id"]}: "{label}" is on screen {t1 - t0:.2f} s; it needs {need:.2f} s (0.25 s per word + 0.3 s)')
                if t1 - t0 > 7.0:
                    warnings.append(f'act {a["id"]}: "{label}" stays {t1 - t0:.1f} s; over 7 s a line goes stale')
            if t0 * fps < a['start'] - 0.5 or t1 * fps > a['end'] + 0.5:
                errors.append(f'act {a["id"]}: "{label}" ({t0:.2f}-{t1:.2f} s) is outside its act ({a["start"] / fps:.2f}-{a["end"] / fps:.2f} s)')
    for a in acts:  # what this renderer draws
        if a.get('scene'):
            errors.append(f'act {a["id"]}: "scene" (a hand-written HTML scene) is not supported here; put the text in "words"')
        for w in a.get('words', []):
            try:
                check_word(w)
            except VstkError as e:
                errors.append(f'act {a["id"]}: {e}')
    # 3. sound density
    cues = sorted(edit.clock.frame(c['at']) for c in edit.d.get('cues', []))
    for x, y in zip(cues, cues[1:]):
        if x == y:
            errors.append(f'two sound cues on frame {x} ({x / fps:.2f} s): pick one')
    win = 4 * fps
    for i, f in enumerate(cues):
        n = sum(1 for g in cues[i:] if g < f + win)
        if n / 4.0 > 1.3:
            warnings.append(f'{n} sound cues in 4 s from {f / fps:.2f} s: more than about 1.3 per second reads as busy; keep the ones that mark a real event')
            break
    # 4. music
    m = edit.d.get('music')
    if m:
        if not os.path.exists(edit.p(m['file'])):
            errors.append(f'music file missing: {m["file"]}')
        if not os.path.exists(os.path.join(os.path.dirname(edit.p(m['file'])), 'SOURCE.md')):
            warnings.append('music/SOURCE.md is missing: record the title, author, page, licence and Content ID state')
    return {'ok': not errors, 'errors': errors, 'warnings': warnings, 'frames': total, 'seconds': round(total / fps, 2),
            'acts': [{'id': a['id'], 'start': round(a['start'] / fps, 2), 'end': round(a['end'] / fps, 2), 'shots': len(a['shots'])} for a in acts],
            'readTime': sorted(lines, key=lambda l: l['margin']),
            'uses': [{'src': u[0], 'from': round(u[1], 2), 'to': round(u[2], 2), 'film': round(u[4], 2)} for u in us]}
