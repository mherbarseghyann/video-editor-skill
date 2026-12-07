# Export and delivery

## Formats

| format | Size | For |
|---|---|---|
| vertical | 1080×1920 9:16 | Reels, TikTok, Shorts, Stories |
| portrait | 1080×1350 4:5 | Instagram and LinkedIn feeds |
| horizontal | 1920×1080 16:9 | YouTube, X, presentations |

All: 30 fps (or the edit's fps), H.264 yuv420p BT.709, AAC 256 kbit/s 48 kHz stereo, faststart for the web.
A second format is a re-laid version of the edit (its own edit.json with format, crops and word positions changed), never a crop of the first.

## Steps

1. `vstk render edit.json` (in the background): check → picture with words → sound → out/render/<name>-<format>.mp4.
2. `vstk qa --edit edit.json`: the measurements in qa.md, on that file.
3. Look at out/qa/review.jpg and sheet.jpg, and at frames around every transition (`vstk still out/render/<file>.mp4 f.png --at S`).
4. `vstk deliver edit.json out/render/<file>.mp4 --label final --qa out/qa/qa.json`: deliver/<name>-<format>-vN.mp4 and its README.
   Earlier versions stay in deliver/.

## The delivery README must have

The edit table, the music record (SOURCE.md), the effects' licence (CC0), the fonts, the QA numbers, and "Before publishing":
consent (guardians for children), facts checked, watched on a phone with sound.
