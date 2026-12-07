# Brand kit

The brand kit gives the words their fonts and colours. Set it in edit.json with "brand".

- `"brand": "neutral"` (the default): the starter kit. Inter and Martian Mono, a warm orange accent on a dark ground.
- `"brand": "brand"`: a folder in the workspace with the person's own brand-kit.json and font files.

## Make the person's kit

Ask for: the logo (PNG with transparency, or SVG converted to PNG), the brand colours (hex), and the font files they use.
Then make `brand/` in the workspace:

```
brand/
  brand-kit.json
  fonts/Brand-Display.ttf     (the person's own files; .ttf, .otf or .woff2)
  logo.png
```

```json
{
  "name": "Corner Bakery",
  "colors": {"primary": "#C8452D", "secondary": "#2B3A55", "accent": "#F2B544", "background": "#FFF8EE", "text": "#FFFFFF"},
  "fonts": {
    "display": {"family": "Brand Display", "file": "fonts/Brand-Display.ttf"},
    "body": {"family": "Brand Text", "file": "fonts/Brand-Text.ttf"},
    "caption": {"family": "Brand Text", "file": "fonts/Brand-Text.ttf"},
    "label": {"family": "Brand Mono", "file": "fonts/Brand-Mono.ttf"}
  }
}
```

| Field | Used for |
|---|---|
| colors.text | words without a block (sits on footage: usually white or near white) |
| colors.primary | "block": "accent" background |
| colors.background | the text colour on an accent block |
| colors.accent | the typing caret |
| fonts.display | headline, line, cta |
| fonts.caption | caption, subtitle |
| fonts.label | kicker |

- A variable font gets each style's weight (headline 760, line 650, cta 700, subtitle 620, caption 600, kicker 500).
  A static font draws in its own weight: give the bold file for display.
- No brand fonts? Use the neutral kit's fonts and only the brand colours: copy `assets/library/Brand Kits/neutral.brandkit/assets/fonts`
  into `brand/fonts` with their OFL licences, and point the kit at them.
- `vstk check` fails when a line has characters its font cannot draw.
- Licences (licensing.md): a font the person licensed stays in their workspace. Never copy one client's kit into another's work.
