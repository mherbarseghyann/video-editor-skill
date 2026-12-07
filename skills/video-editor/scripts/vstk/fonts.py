"""Fonts for on-screen words: which file each line renders with, and whether that file has every character.

A word's font: its own "font", else the edit's "font", else the brand kit's font for its style.
"font" is a bundled font name (BUNDLED, OFL, licence next to the file) or a font file path in the workspace.
"""
import json
import os
import unicodedata

from PIL import Image, ImageFont

from .common import VstkError

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.normpath(os.path.join(HERE, '..', '..', 'assets', 'fonts'))
BUNDLED = {'Noto Sans Armenian': 'NotoSansArmenian-VF.ttf'}
KIT_ROLE = {'kicker': 'label', 'caption': 'caption', 'headline': 'display', 'line': 'display', 'cta': 'display'}


def font_file(edit, name):
    """A font name or workspace path → an absolute file path."""
    if name in BUNDLED:
        return os.path.join(FONT_DIR, BUNDLED[name])
    p = os.path.expanduser(edit.p(name))
    if not os.path.exists(p):
        raise VstkError(f'font "{name}" is neither a bundled font ({", ".join(BUNDLED)}) nor a file in the workspace')
    return p


def word_font(edit, w):
    """(file, how it was chosen, weight) for a word entry: its own font, the edit's font, else the brand kit's font for its style."""
    from .words import STYLES
    st = STYLES.get(w.get('style', 'line'), STYLES['line'])
    name = w.get('font') or edit.d.get('font')
    if name:
        return font_file(edit, name), 'edit', st['weight']
    folder, kit = edit.kit(); fonts = kit.get('fonts', {})
    role = st['role']; spec = fonts.get(role) or fonts.get('display') or fonts.get('body')
    if not spec:
        raise VstkError(f'the brand kit {folder} names no font for {role}')
    return os.path.join(folder, spec['file']), f'brand kit {role}', st['weight']


def _shape(f, ch):
    m = f.getmask(ch)
    return m.size, bytes(Image.frombytes('L', m.size, bytes(m)).tobytes()) if m.size[0] and m.size[1] else b''


_cache = {}


def missing(path, text):
    """The characters of text that the font file draws as its 'missing glyph' box."""
    if path not in _cache:
        f = ImageFont.truetype(path, 48)
        _cache[path] = (f, _shape(f, '\U0010FFFD'), {})
    f, notdef, seen = _cache[path]
    out = []
    for ch in dict.fromkeys(text):
        if ch.isspace() or unicodedata.category(ch).startswith('C'):
            continue
        if ch not in seen:
            seen[ch] = _shape(f, ch) == notdef
        if seen[ch]:
            out.append(ch)
    return out
