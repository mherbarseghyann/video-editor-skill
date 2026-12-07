# Motion graphics

How things move on screen. Words and images move with a small set of verbs, set in edit.json; vstk compose draws them frame by frame.

## The verbs

| Verb | Moves | Length | Sound (headline, line, cta) |
|---|---|---|---|
| fade | opacity in | 0.25 s, snap | tick |
| rise | up from below (0.35 em), settles | 0.36 s, snap | tick |
| pop | scales up from 0.6 with a small overshoot | 0.32 s, arrive | tick |
| settle | arrives from a side ("from": down by default, 1.2 em), small overshoot | 0.42 s, arrive | tick |
| wipe | revealed from its left edge | 0.45 s, reveal | tick |
| type | letter by letter (34 per second); "caret": true shows a caret | per letter | a key on every 2nd letter |
| count | the number in the text counts up from "fromValue" (0) | 0.8 s, snap | tick |
| out: fade, sink, shrink, cut, backspace | leaving (backspace: typed text, 50 letters per second) | 0.2–0.28 s, exit | none |

"split": true runs the verb word by word, 0.07 s apart. Eases: snap (fast in, long settle), arrive (a small overshoot),
reveal (slow, then all at once), exit (leaves with intent). Kickers, captions and subtitles land silently unless "sound" names one.
For a slow push on the picture, use the shot's zoom keys (editing.md); for a held frame, layout "hold".

## Principles (research: our study of a professional reel; practice: our films)

- A baton crosses each change: one thing in the outgoing shot becomes something in the next (a dot becomes a shape, a word becomes an object, a hand continues the move). The eye never has to search. Research.
- The camera never stops: a slow push on every hold; cuts jump forward on the same axis. Research.
- Arrivals snap, holds glide, masks open fast. Three kinds of ease, each with one meaning. Research.
- One primary motion at a time. Practice.
- Snappy ease-out for entrances; never bounce type. Practice.
- The finished frame of a scene holds for at least 40 % of the scene. Practice.
- Light and dark flips mark chapters (about every 3–5 s in fast reels). Research.

## Technical rules

- Every word starts and ends inside its act; `vstk check` reports the ones that do not.
- One line per position at a time: two words at "lower" with overlapping times draw on top of each other.
- Words are drawn at the film's resolution after the grade, so they stay sharp and in the brand colours.
