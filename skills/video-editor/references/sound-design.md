# Sound design

Sound carries the structure of the film. Plan it with the picture, not after it.

## The arc (research: our study of a professional reel; practice: our films)

- The problem or build-up gets little or no beat: room sound, a few small sounds, a low swell.
- The groove starts on the turn: the brand, the drop, the first big move.
- Fast middle passages ride a steady grid; micro-events (a tool hop, a line landing) sit on 16ths.
- One full silence in the film, just before the key moment (music.silences). Then the hit. Practice.
- The loudest hit is the sign-off (logo or call to action). Nothing earlier is louder. Practice.

## Every event has a sound, or a reason to be silent

- A cut, a line landing, an object arriving, a click: each gets a sound, or you decide it is silent and know why. Practice.
- Not every word: one tick per line, not per word or letter. Practice: the person rejected per-letter ticks.
- About 1.3 effects per second at most over any 4 seconds (vstk check warns). Practice.
- No whoosh on a hard cut that has no movement. A whoosh's peak lands on the fastest frame of the motion. Practice.

## The footage's own sound

- Real sync sound (a voice, a laugh, a door closing, a product's own beep, the room) beats any library effect at its moment.
  Give the shot `"audio": true` (or a volume such as 0.6): its source sound plays in sync under that shot, on the "Footage sound" lane.
- With footage sound, use fewer library effects: only where the footage is silent. A real hit is louder than the palette:
  if `vstk sfx` warns about limiting, turn that shot's audio down rather than pushing everything through the limiter.
- When the footage's loudest moment is not the sign-off, the real sound wins: keep the sign-off clear and short instead of louder.

## Speech films

- No music bed by default under a talk; if there is one, it sits 18–20 dB under the voice. Practice.
- Effects duck 6 dB while someone speaks (vstk sfx does it). Practice.
- An effect never covers a word. Place it in a pause, or drop it.

## What Claude cannot do

Claude cannot hear. Everything is placed by measurement (the frame of the event, the loudness of the loudest 20 ms).
The QA report ends with what a person must listen for. Ask them to listen before publishing.
