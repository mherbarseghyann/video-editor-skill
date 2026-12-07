# Creative direction

Read this before you plan any edit. It says what a good film is, and what to refuse.
"Practice" marks rules from our own films (each was stated or approved by the person who ordered the film).
"Research" marks rules from published sources.

## The one idea

- One film carries one idea. Write it as one sentence before you plan a shot. Practice.
  Example: "Fresh bread, every morning, from one oven." Not a list of features.
- If you cannot say the idea in one sentence, ask the person what the viewer must remember.
- Every shot, word and sound serves the idea. Cut what does not.

## The first second

- Frame 0 shows the most striking real footage you have. No logo, no title card, no fade from black. Practice.
- The first words are a hook. The viewer must want the next line.

## Structure

- Short films (15–40 s) use 3–5 acts. A typical shape:
  hook → build-up → turn or drop → proof → sign-off. Practice.
- Put the turn on the music's drop. Put a short silence or a riser before it (see sound-design.md).
- End on the brand or the call to action, on the track's final hit.
- A version for a platform is re-laid for its format, not cropped (see export.md).

## Kinds of footage

- **Raw event or product footage** (many clips): the 3–5 act shape above.
- **One take that is already short** (a talk to camera, a pitch): keep the speech in order. Tighten the pauses, reframe on key words, subtitle it.
  Do not re-order sentences to chase a hook: it breaks the meaning. Practice.
- **A screen recording** (a product demo): show the real UI. Crop to the screen region that matters (cx, cy, zoom); hide developer tools,
  cursors and test panels only with the person's agreement, and say so in the README. Use the product's own sounds in sync
  (shot "audio"). Grade "none", so the UI keeps its true colours. Set "footage": "screen" for QA. Practice.
- **No music**: the film's rhythm comes from the speech or the footage's own sound; cut on actions and state changes, in plain seconds.
- **16:9** (YouTube, LinkedIn): more room for words at the sides; the safe area is the title-safe 90 %. Footage is often already 16:9: crop less.

## Honesty

- Use real footage, real product UI and real numbers. Never mock a product UI. Practice.
- A recreation (a UI rebuilt from source, a re-enacted prompt) is allowed only when the person agrees.
  Say so in the delivery README.
- Never claim what did not happen: no "made by AI" unless it was. Check names, numbers and claims against the source.
- People: recognisable people need consent. Children need a parent's or guardian's consent.
  The README lists this under "Before publishing".

## What we reject

All of these are practice: the person rejected them in our films.

| Rejected | Use instead |
|---|---|
| Animated snap zooms ("punch") | An instant reframe (10 % or more) on a key word, with slow pushes between |
| A box behind a single word, thin white rings, outlines around text | A solid colour block behind a whole line, or no block |
| Heavy dark blur behind titles | A block, a darker part of the frame, or a different shot |
| Chroma glitch cuts, white strobe bursts | A clean hard cut; a soft lift (at most a 35 % white mix) |
| Blueprint, grid or HUD looks on event footage | The footage itself, clean type |
| "Disco" four-on-the-floor music with pumping | A human-made track with a clear drop |
| Generated or "cinematic stock" scores | A track the person picks (see music.md) |
| The same shot twice | Every source moment once (see editing.md) |
| One-word flashes too short to read | Lines that meet the reading time (see typography.md) |
| Monotone slow dollies for a whole film | Contrast: fast cuts, then one held moment |
| Chimes, sparkles, a tick on every letter | Fewer, quieter sounds: one tick per line (see sfx.md) |

## Energy and contrast

- Contrast makes energy: fast cuts against one held moment, loud against silence, light against dark. Practice.
- One effect per idea. If two things happen at once, cut one.
- Calm films are allowed. Match the energy to the footage and the person's brief, not to a template.

## Working with the person

- Show the work as it forms: after each render, send the file and one frame that shows the idea. Practice.
- Each version is its own workspace. Never overwrite an earlier version.
- When you offer options, make them switchable on the same picture (music A or B, with or without words). Do not write long option lists.
- Storyboards are made outside this system (for example in Figma). Do not make or ask for a storyboard here.
  If the person gives you frames or a design, match them.
