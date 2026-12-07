# edit.json

One file describes the whole film. Every vstk step reads it. Paths are relative to its folder (the workspace).
Times: a number is seconds (film time at the top level; scene time inside "words"); "beat:12", "16th:49", "bar:4",
"mark:drop" and offsets ("+0.5beat", "-2f", "+0.1s") are film times on the music grid.

The example is an invented bakery film. It has // comments for this page only; edit.json itself is plain JSON.

```json
{
  "version": 1,
  "name": "Morning bake",
  "format": "vertical",                       // vertical | portrait | horizontal
  "fps": 30,
  "brand": "neutral",                         // neutral (the starter kit) or a folder with brand-kit.json (brand-kit.md)
  "grade": "clean",                           // none | clean | film | {sat, s, contrast, tint, tintAmount, vignette}
  "accent": [255, 91, 46],                    // the wipe bar's colour
  "loudness": -14,                            // target LUFS for the delivered film
  "font": "Noto Sans Armenian",               // optional: every word in this font (a bundled name or a font file)
  "footage": "camera",                        // camera (default) | screen: a screen recording (QA treats UI changes as content)
  "sources": {"oven": "footage/oven-sdr.mp4", "p-team": "footage/team.jpg"},
  "music": {"file": "music/track.mp3", "bpm": 96.0, "beat0": 0.41, "trackIn": 5.3, "volume": 0.7,
            "marks": {"drop": "beat:8", "end": "beat:35"}, "silences": [{"from": "beat:7.5", "to": "beat:8"}],
            "jumps": [{"at": "beat:27", "to": 59.6}], "fadeOut": 0.5},
  "speech": {"src": "talk", "keep": [[0, 4.8], [5.47, null]], "words": [{"w": "Hello", "t": 0.42, "e": 0.71}]},
  "acts": [
    {"id": "a-open", "title": "Cold open", "what": "The oven door opens on the first tray",
     "shots": [
       {"from": 0, "to": "beat:8", "src": "oven", "in": 4.3, "zoom": [[0, 1.04], [1, 1.16]], "cx": 0.5, "cy": 0.52, "head": "flash", "audio": 0.8},
       {"from": "beat:8", "to": "beat:10", "src": "oven", "in": 12.0, "zoom": 1.25, "trans": "whip-left"}
     ],
     "words": [
       {"text": "Corner bakery", "style": "kicker", "pos": "top", "at": 0.3, "out": "beat:7"},
       {"text": "Bread at six.", "style": "headline", "block": "dark", "at": "beat:3", "out": "beat:7.5"},
       {"image": "brand/logo.png", "pos": "center", "align": "center", "width": 0.4, "at": "beat:8.5", "verb": "pop", "sound": "pop"}
     ]}
  ],
  "cues": [{"at": "beat:8", "sound": "impact", "note": "the drop"}],
  "beforePublishing": ["Consent from the two bakers who face the camera."]
}
```

## Music

| Field | Meaning |
|---|---|
| bpm, beat0 | from `vstk beats`, copied as printed. beat0 is a **track** time; the grid's film times follow from trackIn |
| trackIn | the track time at film 0 |
| filmIn | the film time where the music starts (default 0) |
| jumps | `[{"at": film time, "to": track seconds}]`: jump between places with the same harmony and rhythm (music.md) |
| silences | true silence before a key moment, with 12 ms edges |
| volume, fadeOut | balance before mastering; fade at the end in seconds |

## Shots (vstk compose)

| Field | Meaning |
|---|---|
| from, to | film times; shots in an act are back to back |
| src, in | source name, source seconds where the shot starts |
| audio | `true` or a volume (0.5): the source's own sound plays in sync under this shot. Needs speed 1, no srcfps, no freeze |
| speed | 1 = normal; a number, or keys [[0, 2.6], [0.4, 0.3], [1, 1]] (a ramp) |
| srcfps | 60 for slow motion from 60 fps clips (phones record 59.x: that works) |
| zoom, cx, cy | crop: 1 fills the frame; a number or keys [[u, value]] (a slow push or pan). Decoding follows the largest zoom, so tight crops stay sharp |
| freeze, freezeAt | hold the source time `freeze` from `freezeAt` seconds into the shot |
| trans, transFrames | how this shot comes in: cut, whip-left/right/up/down, wipe, flash; 4 frames |
| head | an act's entrance: flash or wipe |
| layout | full (default), split {panels, rows, gap}, burst {stills: [{src, at, zoom, cx, cy}], flash}, prints {prints: [{src, at (frame), width, rot, dx, dy, spin, from, fromx}], bg}, color {color}, hold {push} |

`vstk compose` (and `vstk render`, which runs it) takes minutes: about 10–20 s of work per second of film. Run it in the background; it prints one line per shot on stderr.

## Words (drawn onto the picture by vstk compose)

`{"text", "at", "out", "style": kicker|headline|line|subtitle|caption|cta, "pos": top|center|lower|{"x","y"}, "align": left|center|right,
"block": dark|accent|light, "verb", "outVerb", "from": left|right|up|down (settle), "split": true (word by word), "caret": true (type),
"sound": "tick"|"none", "quiet": true, "font", "size": 0.9, "fromValue": 0 (count)}`
or an image `{"image": "brand/logo.png", "at", "out", "pos", "align", "width": 0.55, "verb": "pop"}`.

- In verbs: fade, rise (default), pop, settle, wipe, type, count (a number in the text counts up). Out verbs: fade (default), sink, shrink, cut, backspace (typed text).
- Without `out`, a word stays to the end of its act.
- Sounds: a headline, line or cta plays a tick as it lands; typed text plays keys; `"sound"` names another palette sound, `"quiet": true` silences it.
- Colours and fonts come from the brand kit: `"block": "accent"` is the brand's primary colour.

- `font`: a bundled font name (Noto Sans Armenian) or a font file in the workspace; the edit's top-level `font` applies to all words.
  `vstk check` fails when a line has characters its font cannot draw.
- `size` scales the style's size (0.9 for long words).
- `subtitle` is the style for speech subtitles: `vstk subs ref.srt --edit edit.json --write` makes those lines (marked `"auto": "subs"`).

The safe area for words (pixels, measured on Reels and feeds) is in typography.md; `pos` places a line inside it.

## Speech

`speech.src` is a source name: use the original file (an HDR .MOV is fine for sound). `keep` lists the source ranges kept, in order.
`words` are **film** times (after `keep`): `{"w", "t", "e"}`, one entry per word or short phrase. They drive the line levelling.
`vstk pauses footage/talk.MOV` lists the speech segments and pauses, to place `keep` cuts in silence.
