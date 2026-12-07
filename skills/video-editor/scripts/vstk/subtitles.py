"""vstk subs FILE --edit EDIT: subtitle lines for edit.json from an SRT or VTT file of the source speech.

Source times go through speech.keep (the kept ranges, in order) to film times; a cue in a removed range is dropped.
Each cue is split into short lines (at most --words words, splitting at punctuation first), with the cue's time shared by
character count. Each line goes to the act that holds its middle, in that act's scene time, and is held long enough to
read (0.25 s per word + 0.3 s) when the next line leaves room. The split is an estimate: check it against vstk pauses.
"""
import re

from .common import VstkError
from .media import read_subtitles


def _film_map(edit):
    sp = edit.d.get('speech')
    if not sp:
        return lambda t: t, 'no speech section: source time = film time'
    lead = float(sp.get('filmIn', 0)); ranges = []; acc = 0.0
    for a, b in sp.get('keep') or [[0, None]]:
        b = 1e9 if b is None else float(b); ranges.append((float(a), b, acc)); acc += b - float(a)

    def f(t):
        for a, b, before in ranges:
            if a - 1e-3 <= t <= b + 1e-3:
                return lead + before + min(max(t, a), b) - a
        return None
    return f, 'mapped through speech.keep'


def _split(text, n):
    words = text.split()
    if len(words) <= n:
        return [text]
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or (len(cur) >= 2 and re.search(r'[,.;:!?։՝]$', w)):
            out.append(' '.join(cur)); cur = []
    if cur:
        if len(cur) == 1 and out:  # no orphan word on its own line
            out[-1] += ' ' + cur[0]
        else:
            out.append(' '.join(cur))
    return out


def subtitle_words(edit, path, max_words=4, style='subtitle', write=False):
    fmap, how = _film_map(edit); fps = edit.fps; acts = edit.acts(); total = acts[-1]['end'] / fps
    lines, dropped = [], []
    for c in read_subtitles(path):
        a, b = fmap(c['start']), fmap(c['end'])
        if a is None or b is None or b <= a:
            dropped.append(c); continue
        parts = _split(c['text'], max_words); chars = sum(len(p) for p in parts); t = a
        for p in parts:
            d = (b - a) * len(p) / chars; lines.append({'text': p, 't0': t, 't1': t + d}); t += d
    for i, l in enumerate(lines):  # hold each line long enough to read, up to the next line
        need = 0.25 * len(l['text'].split()) + 0.3
        nxt = lines[i + 1]['t0'] if i + 1 < len(lines) else total
        l['t1'] = min(max(l['t1'], l['t0'] + need), nxt, total)
    per = {a['id']: [] for a in acts}; short = []
    for l in lines:
        mid = (l['t0'] + l['t1']) / 2
        act = next((a for a in acts if a['start'] / fps <= mid < a['end'] / fps), acts[-1])
        s0, s1 = act['start'] / fps, act['end'] / fps
        at, out = max(l['t0'], s0) - s0, min(l['t1'], s1) - s0
        w = {'text': l['text'], 'at': round(at, 3), 'out': round(out, 3), 'style': style, 'pos': 'lower', 'verb': 'fade',
             'outVerb': 'fade', 'sound': 'none', 'auto': 'subs'}
        if out - at < 0.25 * len(l['text'].split()) + 0.3 - 1e-6:
            short.append(f'{act["id"]}: "{l["text"]}" has {out - at:.2f} s; shorten it or give the speech more room')
        per[act['id']].append(w)
    if write:
        import json
        for a in edit.d['acts']:
            a['words'] = [w for w in a.get('words', []) if w.get('auto') != 'subs'] + per.get(a['id'], [])
        with open(edit.path, 'w') as f:
            json.dump(edit.d, f, ensure_ascii=False, indent=2); f.write('\n')
    if not lines:
        raise VstkError(f'no subtitle lines from {path} landed in the film ({len(dropped)} cues dropped)')
    return {'ok': not short, 'mapping': how, 'lines': len(lines), 'dropped': [d['text'] for d in dropped], 'tooShort': short,
            'written': bool(write), 'acts': per,
            'note': 'Line times are shared out by characters inside each cue: check them on vstk pauses and a few frames. '
                    'Lines marked "auto": "subs" are replaced on each --write; other words stay.'}
