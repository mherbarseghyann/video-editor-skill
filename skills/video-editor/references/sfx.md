# Sound effects

The palette, how to choose, how vstk places and levels each effect.

## The palette (assets/sounds.json; files in the repository's assets/library/sounds, all CC0)

| Name | Use |
|---|---|
| tick, tick2 | a line of text lands (one per line) |
| pop, pop2 | text or an object appears |
| click | a button press, a selection |
| snap | something lands from a side |
| count, count_b, count_c | digits, counters |
| bong | a number or result lands |
| pickup | a card or object appears |
| confirm | sent, done, the logo lands |
| impact | the one big word or reveal |
| whoosh, swish, swish2, air | whips, things that fly, reveals |
| riser | into the big cut: the cue time is where it ends |
| paper | a print, a card, a page |
| key, type | typing |

Several (count, bong, pickup, confirm) were picked by a client in our films. Add sounds to the palette only from licensed packs in the Library (see licensing.md).

## Cues (edit.json "cues")

`{"at": "beat:16", "sound": "impact", "note": "the drop", "volume": 1.0}`

- "at" is where the sound's peak lands (for riser: where it ends).
- vstk sfx trims the ~100 ms of silence library files start with, high-passes every effect at 160–300 Hz
  (low effects sounded like breath on the microphone), and sets each by the loudness of its loudest 20 ms:
  small sounds about -24 dBFS, motion -23, hits -19. Practice.
- A repeated sound is never identical: it rotates through its family and shifts pitch by up to 6 %. Practice.
- Each cue is also written as its own file (out/sfx/cues/), so the person can audition one. Practice.
- Words play their own small sounds as they land (a tick per line, keys while typing); keep big sounds as cues.

## Taste (practice)

- Fewer and quieter. No chimes, sparkles or "magic" sounds. No per-letter ticks.
- Mechanical and precise for product films (clicks, keys, paper); natural for event films (the room, real sync sound).
