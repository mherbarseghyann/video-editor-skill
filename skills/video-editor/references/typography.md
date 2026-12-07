# Typography

On-screen words: what to write, where, how long, how they look. vstk compose draws them onto the picture from edit.json.

## Words

- One or two short lines per beat. One idea per line. A line has 2–5 words. Practice.
- Write the film's words as one sentence spread over the beats ("We built it. · Then we tested it. · Then we shipped it.").
- The words say what the picture cannot. Never caption what the viewer already sees.
- Use the person's language and spelling. Check every name.

## Reading time (vstk check fails on short lines)

- At least 0.25 s per word + 0.3 s on screen. Practice. At most 7 s (research: [Netflix timing](https://backlothelp.netflix.com/hc/en-us/articles/360051554394)).
- Speech subtitles follow the speech; they still need the minimum.

## Hierarchy (word styles in edit.json)

| Style | Use | Size (of 1080 short side) |
|---|---|---|
| kicker | a small label above (event, date, chapter) | 30, mono, upper case, white with a shadow (or on a block) |
| headline | the line that matters | 118, bold |
| line | a supporting line | 64 |
| subtitle | speech subtitles (vstk subs --edit writes them) | 56, on a dark block, centred |
| caption | a small note on a pill | 44 |
| cta | the call to action | 54 |

- One headline on screen at a time. Practice.
- A typical scene: kicker → headline on a block → the next line. The first word arrives with its block, never an empty block. Practice.

## Readability

- White text on bright footage is unreadable: put the line on a solid block (block: "dark" or "accent"). Practice.
- No heavy blur behind text. No box behind a single word. No thin rings. Practice.
- A soft shadow is built in for text without a block.

## Safe area

Platform buttons cover parts of the frame. Text stays inside these rectangles (pixels, x0 y0 x1 y1):

| Format | Safe area | Source |
|---|---|---|
| 9:16 1080×1920 (Reels, TikTok, Shorts) | 65, 230, 886, 1459 | Practice (measured with the Instagram UI) |
| 4:5 1080×1350 (feeds, LinkedIn) | 72, 72, 1008, 1236 | Practice (LinkedIn cut) |
| 16:9 1920×1080 | 96, 54, 1824, 1026 | Title-safe 5 % |

Research: Meta publishes no organic-Reels safe zone; third-party guides keep text out of the top 14 %, the bottom 35 % and 6 % at each side
([Kapwing](https://www.kapwing.com/video-editor/instagram-reels/safe-zone)). Our measured area is a little larger at the bottom. The QA review sheet draws it.

## Fonts

- Use the brand's fonts as files in its brand kit (brand-kit.md). Never rely on system fonts: they differ between computers.
- Bundled: Inter, Martian Mono (in the neutral brand kit) and Noto Sans Armenian (`"font": "Noto Sans Armenian"`), all SIL OFL.
  A licensed font the person owns can be copied into their own workspace for rendering; never into the skill or another person's work.
- Armenian, Cyrillic, Georgian and other scripts need a font that has them. `vstk check` fails on any character the line's font cannot draw.
  Set "font" on the edit or the word: a bundled name, or an OFL font file in the workspace (Google Fonts has Noto for most scripts).
- Long words (Armenian, German): set "size": 0.85–0.95 on the line rather than letting it run past the safe area.
