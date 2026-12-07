"""vstk words: draws an act's on-screen words and images onto its frames, with the motion verbs of references/motion-graphics.md.

The compositor calls Overlay.draw(frame, film_frame) for every frame it writes, so the words are part of the picture and
the rendered file is exactly what was checked.

A word:   {"text": "Real people.", "at": "beat:4", "out": "beat:6", "style": "headline", "pos": "lower", "align": "left",
           "block": "dark" | "accent" | "light" | null, "verb": "rise", "outVerb": "fade", "from": "left", "split": false,
           "caret": false, "sound": "tick" | "none", "quiet": false, "font": "Noto Sans Armenian" | "fonts/x.ttf", "size": 0.9}
An image: {"image": "brand/logo.png", "at": "mark:end", "pos": "center", "width": 0.55, "verb": "pop"}
Times: a plain number counts from the act's start; beat, bar and mark times are film times.
In verbs: fade, rise, pop, settle, wipe, type, count. Out verbs: fade, sink, shrink, cut, backspace (typed text).
"""
import math
import os
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .common import SAFE, VstkError

# Sizes in units of 1/1080 of the frame's short side, so an edit reads alike in 9:16, 4:5 and 16:9. track = letter spacing in em.
STYLES = {
    'kicker': dict(role='label', weight=500, size=30, lh=1.1, track=.08, upper=True),
    'headline': dict(role='display', weight=760, size=118, lh=.96, track=-.035),
    'line': dict(role='display', weight=650, size=64, lh=1.06, track=-.02),
    'subtitle': dict(role='caption', weight=620, size=56, lh=1.14, track=0.0),
    'caption': dict(role='caption', weight=600, size=44, lh=1.2, track=0.0),
    'cta': dict(role='display', weight=700, size=54, lh=1.1, track=0.0),
}
# Snap in, glide holds, quick exits: one ease per meaning (cubic-bezier control points).
EASES = {'snap': (.16, 1, .3, 1), 'arrive': (.2, 1.3, .35, 1), 'reveal': (.7, 0, .84, 0), 'exit': (.55, 0, .75, .2)}
IN = {'fade': (.25, 'snap'), 'rise': (.36, 'snap'), 'pop': (.32, 'arrive'), 'settle': (.42, 'arrive'), 'wipe': (.45, 'reveal'),
      'count': (.8, 'snap'), 'type': (0, None)}
OUT = {'fade': (.2, 'exit'), 'sink': (.25, 'exit'), 'shrink': (.28, 'exit'), 'cut': (0, None), 'backspace': (0, None)}
TYPE_CPS, BACKSPACE_CPS, STAGGER = 34, 50, .07
POS = ('top', 'center', 'lower')
BLOCKS = ('dark', 'accent', 'light')
KEYS = {'text', 'image', 'at', 'out', 'style', 'pos', 'align', 'block', 'verb', 'outVerb', 'from', 'split', 'caret', 'sound', 'quiet',
        'font', 'size', 'width', 'auto', 'note', 'fromValue'}


def check_word(w):
    """Raise VstkError for a word entry this renderer cannot draw."""
    label = w.get('text') or w.get('image') or '?'
    bad = set(w) - KEYS
    if bad:
        raise VstkError(f'"{label}": unknown field {", ".join(sorted(bad))} (fields: {", ".join(sorted(KEYS))})')
    if ('text' in w) == ('image' in w):
        raise VstkError(f'"{label}": a word has either "text" or "image"')
    if 'at' not in w:
        raise VstkError(f'"{label}": "at" is missing')
    v = w.get('verb', 'rise'); o = w.get('outVerb', 'fade')
    if v not in IN:
        raise VstkError(f'"{label}": verb must be one of {", ".join(IN)}')
    if o not in OUT:
        raise VstkError(f'"{label}": outVerb must be one of {", ".join(OUT)}')
    if o == 'backspace' and v != 'type':
        raise VstkError(f'"{label}": backspace leaves typed text only (verb "type")')
    if 'image' in w and v in ('type', 'count'):
        raise VstkError(f'"{label}": an image cannot {v}')
    if v == 'count' and not re.search(r'\d', w.get('text', '')):
        raise VstkError(f'"{label}": count needs a number in the text')
    if w.get('split') and v not in ('fade', 'rise', 'pop', 'settle', 'wipe'):
        raise VstkError(f'"{label}": split works with fade, rise, pop, settle or wipe')
    if w.get('style', 'line') not in STYLES and 'text' in w:
        raise VstkError(f'"{label}": style must be one of {", ".join(STYLES)}')
    p = w.get('pos', 'lower')
    if not (p in POS or (isinstance(p, dict) and {'x', 'y'} <= set(p))):
        raise VstkError(f'"{label}": pos must be top, center, lower or {{"x", "y"}} (fractions of the frame)')
    if w.get('block') not in (None,) + BLOCKS:
        raise VstkError(f'"{label}": block must be dark, accent, light or null')
    if w.get('align', 'left') not in ('left', 'center', 'right'):
        raise VstkError(f'"{label}": align must be left, center or right')
    if w.get('from', 'left') not in ('left', 'right', 'up', 'down'):
        raise VstkError(f'"{label}": from must be left, right, up or down')


def word_sounds(w):
    """[(seconds after the word's start, sound)] the word plays: one per line of text, a key on every 2nd typed letter."""
    v = w.get('verb', 'rise')
    if v == 'type':
        name = w.get('sound', 'type')
        return [] if name == 'none' else [(i / TYPE_CPS, name) for i in range(0, len(w['text']), 2)]
    name = w.get('sound') or ('none' if w.get('quiet') or 'image' in w else 'tick' if w.get('style', 'line') in ('headline', 'line', 'cta') else 'none')
    return [] if name == 'none' else [(0.0, name)]


def bezier(p, u):
    """y of a CSS cubic-bezier at progress u (solved for x by Newton steps, then bisection)."""
    u = min(1.0, max(0.0, u))
    if p is None or u in (0.0, 1.0):
        return u
    x1, y1, x2, y2 = p

    def bx(t):
        return 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3

    t = u
    for _ in range(8):
        d = 3 * (1 - t) ** 2 * x1 + 6 * (1 - t) * t * (x2 - x1) + 3 * t * t * (1 - x2)
        if abs(d) < 1e-6:
            break
        t2 = t - (bx(t) - u) / d
        if not 0 <= t2 <= 1:
            break
        t = t2
    if abs(bx(t) - u) > 1e-4:
        lo, hi = 0.0, 1.0
        for _ in range(40):
            t = (lo + hi) / 2
            lo, hi = (t, hi) if bx(t) < u else (lo, t)
    return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def load_font(path, px, weight):
    try:
        f = ImageFont.truetype(path, max(1, int(round(px))))
    except OSError as e:
        raise VstkError(f'cannot read the font {path}: {e}')
    try:
        axes = f.get_variation_axes()
        vals = []
        for a in axes:
            name = a.get('name', b'')
            name = name.decode(errors='ignore') if isinstance(name, bytes) else str(name)
            vals.append(min(a['maximum'], max(a['minimum'], weight)) if name.lower() in ('weight', 'wght') else a.get('default', a['minimum']))
        f.set_variation_by_axes(vals)
    except (OSError, AttributeError, KeyError):
        pass  # a static font: its own weight
    return f


class Item:
    """One word or image: its sprite, where it sits, and how it moves."""

    def __init__(self, edit, act, w):
        check_word(w)
        self.w = w; self.edit = edit; W, H = edit.W, edit.H
        s0 = act['start'] / edit.fps
        self.t_in = edit.clock.in_scene(w['at'], s0)
        self.t_out = edit.clock.in_scene(w['out'], s0) if 'out' in w else act['end'] / edit.fps + 1.0
        self.verb = w.get('verb', 'rise'); self.out = w.get('outVerb', 'fade')
        self.cache = {}
        x0, y0, x1, y1 = SAFE[edit.format]
        u = min(W, H) / 1080
        _, kit = edit.kit(); colors = kit.get('colors', {})
        if 'image' in w:
            im = ImageOps.exif_transpose(Image.open(edit.p(w['image']))).convert('RGBA')
            bw = int(round(W * float(w.get('width', 0.5)))); bh = int(round(im.height * bw / im.width))
            self.base = im.resize((bw, bh), Image.LANCZOS); self.M = 0; self.em = bh * 0.2
            self.box = (bw, bh); self.words = []
        else:
            from .fonts import word_font
            st = STYLES[w.get('style', 'line')]; path, _, weight = word_font(edit, w)
            self.st = st; self.em = st['size'] * u * float(w.get('size', 1.0))
            self.font = load_font(path, self.em, weight)
            text = w['text'].upper() if st.get('upper') else w['text']
            self.text = text; self.track = st['track'] * self.em
            style = w.get('style', 'line'); block = w.get('block')
            if style == 'subtitle' and not block:
                block = 'dark'
            text_rgb = hex_rgb(colors.get('text', '#F4F1EA')); self.radius = 0; self.shadow = 'soft'
            if block == 'dark':
                self.bg = (8, 10, 14, 219); text_rgb = (255, 255, 255)
            elif block == 'light':
                self.bg = (255, 255, 255, 255); text_rgb = (11, 13, 16)
            elif block == 'accent':
                self.bg = hex_rgb(colors.get('primary', '#FF5B2E')) + (255,); text_rgb = hex_rgb(colors.get('background', '#0E0F12'))
            elif style == 'caption':
                self.bg = (0, 0, 0, 184); text_rgb = (255, 255, 255); self.radius = -1
            else:
                self.bg = None
                if style == 'kicker':
                    text_rgb = (255, 255, 255); self.shadow = 'strong'
            if self.bg:
                self.shadow = None
            self.rgb = text_rgb; self.accent = hex_rgb(colors.get('accent', colors.get('primary', '#3DD6B5')))
            em = self.em
            self.pad = (.22 * em, .7 * em, .22 * em) if self.radius == -1 else (.14 * em, .32 * em, .2 * em) if self.bg else (0, 0, 0)
            pos = w.get('pos', 'lower')
            maxw = (x1 - x0) if not isinstance(pos, dict) else W * (1 - pos['x']) - (W - x1)
            self.lines = self._wrap(text, maxw - 2 * self.pad[1])
            self.align = w.get('align', 'center' if style in ('caption', 'subtitle') else 'left')
            asc, desc = self.font.getmetrics(); self.asc = asc; lh = st['lh'] * em
            widths = [self._width(l) for l in self.lines]; tw = max(widths) if widths else 0
            bw = int(math.ceil(tw + 2 * self.pad[1])); bh = int(math.ceil(len(self.lines) * lh + self.pad[0] + self.pad[2]))
            self.M = int(em * .6) + 24; self.box = (bw, bh)
            # every character's pen position (sprite coordinates) and its word number
            self.chars = []; k = 0
            for i, (line, lw) in enumerate(zip(self.lines, widths)):
                x = self.M + self.pad[1] + {'left': 0, 'center': (tw - lw) / 2, 'right': tw - lw}[self.align]
                base = self.M + self.pad[0] + i * lh + (lh - (asc + desc)) / 2 + asc
                for ch in line:
                    if ch == ' ':
                        k += 1
                    self.chars.append((ch, x, base, k))
                    x += self.font.getlength(ch) + self.track
                k += 1
            self.words = sorted({c[3] for c in self.chars if c[0] != ' '})
        bw, bh = self.box
        pos = w.get('pos', 'lower'); align = w.get('align', 'center' if w.get('style') in ('caption', 'subtitle') else 'left')
        if isinstance(pos, dict):
            self.bx, self.by = pos['x'] * W, pos['y'] * H
        else:
            self.bx = {'left': x0, 'center': x0 + (x1 - x0 - bw) / 2, 'right': x1 - bw}[align]
            self.by = {'top': y0, 'center': (H - bh) / 2, 'lower': y1 - bh}[pos]
        if self.verb == 'count':
            m = re.search(r'\d[\d,.\s]*\d|\d', self.text); self.num = m
            digits = re.sub(r'[^\d.]', '', m.group(0)) if ',' in m.group(0) else m.group(0).replace(',', '')
            self.target = float(digits); self.decimals = len(digits.split('.')[1]) if '.' in digits else 0
            self.start_value = float(w.get('fromValue', 0))

    # ---------- text layout ----------
    def _width(self, s):
        return sum(self.font.getlength(c) for c in s) + self.track * max(0, len(s) - 1)

    def _wrap(self, text, maxw):
        lines = []
        for para in text.split('\n'):
            cur = ''
            for word in para.split(' '):
                cand = f'{cur} {word}' if cur else word
                if cur and self._width(cand) > maxw:
                    lines.append(cur); cur = word
                else:
                    cur = cand
            lines.append(cur)
        return lines

    def _count_text(self, e):
        v = self.start_value + (self.target - self.start_value) * e
        s = f'{v:,.{self.decimals}f}' if ',' in self.num.group(0) else f'{v:.{self.decimals}f}'
        return self.text[:self.num.start()] + s + self.text[self.num.end():]

    # ---------- sprites ----------
    def sprite(self, chars=None, block=True, caret=None, text=None):
        """The element as RGBA: block, shadow, the characters in `chars` (indices; None = all), a caret after character `caret`."""
        key = (None if chars is None else tuple(chars), block, caret, text)
        if key in self.cache:
            return self.cache[key]
        if len(self.cache) > 400:
            self.cache.clear()
        if 'image' in self.w:
            arr = np.asarray(self.base); self.cache[key] = arr; return arr
        bw, bh = self.box; M = self.M
        S = Image.new('RGBA', (bw + 2 * M, bh + 2 * M), (0, 0, 0, 0))
        if self.bg and block:
            d = ImageDraw.Draw(S); r = bh / 2 if self.radius == -1 else self.radius
            d.rounded_rectangle((M, M, M + bw, M + bh), radius=r, fill=self.bg)
        mask = Image.new('L', S.size, 0); dm = ImageDraw.Draw(mask)
        chars = self.chars if text is None else self._layout_text(text)
        for i, (ch, x, base, _) in enumerate(chars):
            if ch != ' ' and (key[0] is None or i in key[0]):
                dm.text((x, base), ch, font=self.font, fill=255, anchor='ls')
        if caret is not None and self.chars:
            ch, x, base, _ = self.chars[caret]
            cx = x + self.font.getlength(ch) + .04 * self.em
            dm.rectangle((cx, base + .12 * self.em - self.em, cx + .07 * self.em, base + .12 * self.em), fill=255)
        if self.shadow == 'soft':
            sh = mask.filter(ImageFilter.GaussianBlur(12 * self.em / 118 + 4)).point(lambda v: int(v * .28))
            S.alpha_composite(Image.merge('RGBA', (*[Image.new('L', S.size, 0)] * 3, sh)), (0, int(3 * self.em / 118 + 1)))
        elif self.shadow == 'strong':
            a = mask.filter(ImageFilter.GaussianBlur(2)).point(lambda v: int(v * .9))
            b = mask.filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * .7))
            S.alpha_composite(Image.merge('RGBA', (*[Image.new('L', S.size, 0)] * 3, a)))
            S.alpha_composite(Image.merge('RGBA', (*[Image.new('L', S.size, 0)] * 3, b)), (0, 2))
        S.alpha_composite(Image.merge('RGBA', (*[Image.new('L', S.size, c) for c in self.rgb], mask)))
        arr = np.asarray(S); self.cache[key] = arr
        return arr

    def _layout_text(self, text):
        """Character positions for a changed text on one line (count), aligned like the original."""
        lw = self._width(text); tw = self.box[0] - 2 * self.pad[1]
        x = self.M + self.pad[1] + {'left': 0, 'center': (tw - lw) / 2, 'right': tw - lw}[self.align]
        base = self.chars[0][2] if self.chars else self.M + self.asc; out = []
        for ch in text:
            out.append((ch, x, base, 0)); x += self.font.getlength(ch) + self.track
        return out

    # ---------- motion ----------
    def _in_state(self, t, t0):
        """(alpha, dx, dy, scale, reveal) of the in verb at film time t for an element starting at t0."""
        dur, ease = IN[self.verb]
        if t < t0:
            return None
        u = 1.0 if not dur else (t - t0) / dur; e = bezier(EASES.get(ease), u)
        a = min(1.0, e) if self.verb not in ('type', 'count') else 1.0
        dx = dy = 0.0; sc = 1.0; rev = 1.0; em = self.em
        if self.verb == 'rise':
            dy = (1 - e) * .35 * em
        elif self.verb == 'pop':
            sc = .6 + .4 * e
        elif self.verb == 'settle':
            d = (1 - e) * 1.2 * em; f = self.w.get('from', 'down')
            dx, dy = {'left': (-d, 0), 'right': (d, 0), 'up': (0, -d), 'down': (0, d)}[f]
        elif self.verb == 'wipe':
            rev = max(0.0, min(1.0, e))
        elif self.verb == 'count':
            a = min(1.0, (t - t0) / .12)
        return a, dx, dy, sc, rev

    def _out_state(self, t):
        dur, ease = OUT[self.out]
        if t < self.t_out:
            return 1.0, 0.0, 1.0
        if self.out == 'cut' or (dur and t >= self.t_out + dur):
            return 0.0, 0.0, 1.0
        if self.out == 'backspace':
            return 1.0, 0.0, 1.0
        e = bezier(EASES.get(ease), (t - self.t_out) / dur)
        if self.out == 'sink':
            return 1 - e, e * .25 * self.em, 1.0
        if self.out == 'shrink':
            return 1 - e, 0.0, 1 - .8 * e
        return 1 - e, 0.0, 1.0

    def layers(self, t):
        """[(sprite, x, y, alpha)] to draw at film time t."""
        oa, ody, osc = self._out_state(t)
        if oa <= 0:
            return []
        if self.w.get('split') and 'text' in self.w:
            out = []
            if self.bg:
                st = self._in_state(t, self.t_in)
                if st:
                    out.append(self._place(self.sprite(chars=(), block=True), st[0] * oa, 0, ody, osc, 1.0))
            for j, wd in enumerate(self.words):
                st = self._in_state(t, self.t_in + j * STAGGER)
                if not st:
                    continue
                idx = [i for i, c in enumerate(self.chars) if c[3] == wd]
                spr = self.sprite(chars=idx, block=False)
                xs = [self.chars[i][1] for i in idx]; cx = (min(xs) + max(xs) + self.font.getlength(self.chars[idx[-1]][0])) / 2
                cy = self.chars[idx[0]][2] - self.asc / 2
                a, dx, dy, sc, rev = st
                out.append(self._place(spr, a * oa, dx, dy + ody, sc * osc, rev, centre=(cx, cy)))
            return out
        st = self._in_state(t, self.t_in)
        if not st:
            return []
        a, dx, dy, sc, rev = st
        if self.verb == 'type':
            n = len(self.chars); k = min(n, int(math.floor((t - self.t_in) * TYPE_CPS)) + 1)
            if self.out == 'backspace' and t >= self.t_out:
                k = max(0, k - int(math.floor((t - self.t_out) * BACKSPACE_CPS)) - 1)
                if k == 0:
                    return []
            caret = None
            if self.w.get('caret') and k > 0:
                done = self.t_in + n / TYPE_CPS
                caret = k - 1 if t < done or ((t - done) % 1.06) < .53 else None
            spr = self.sprite(chars=range(k), caret=caret)
        elif self.verb == 'count':
            e = bezier(EASES['snap'], (t - self.t_in) / IN['count'][0])
            spr = self.sprite(text=self._count_text(e))
        else:
            spr = self.sprite()
        return [self._place(spr, a * oa, dx, dy + ody, sc * osc, rev)]

    def _place(self, spr, alpha, dx, dy, sc, rev, centre=None):
        M = self.M; bw, bh = self.box
        if rev < 1.0:  # wipe: the element is revealed from its left edge
            spr = spr.copy(); spr[:, int(M + rev * bw):, 3] = 0; spr[:, :M, 3] = 0
        cx, cy = centre or (M + bw / 2, M + bh / 2)  # scale about the element's centre (CSS transform-origin)
        if abs(sc - 1.0) > 1e-3:
            h, w = spr.shape[:2]; nw, nh = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
            spr = np.asarray(Image.fromarray(spr).resize((nw, nh), Image.BILINEAR))
            x = self.bx - M + cx + dx - cx * sc; y = self.by - M + cy + dy - cy * sc
        else:
            x = self.bx - M + dx; y = self.by - M + dy
        return spr, int(round(x)), int(round(y)), alpha


def blit(frame, spr, x, y, alpha):
    H, W = frame.shape[:2]; h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4].astype(np.float32) * (alpha / 255.0)
    if not a.any():
        return
    reg = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (reg + (s[..., :3].astype(np.float32) - reg) * a + 0.5).astype(np.uint8)


class Overlay:
    """The words of one act, drawn onto the act's frames."""

    def __init__(self, edit, act):
        self.fps = edit.fps
        self.items = [Item(edit, act, w) for w in act.get('words', [])]

    def draw(self, frame, film_frame):
        t = film_frame / self.fps; todo = []
        for it in self.items:
            if it.t_in - 0.5 <= t:
                todo += it.layers(t)
        if not todo:
            return frame
        f = np.array(frame, copy=True)
        for spr, x, y, a in todo:
            blit(f, spr, x, y, a)
        return f
