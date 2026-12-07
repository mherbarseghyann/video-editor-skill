# Editing

How to turn footage into a cut. The cut lives in edit.json (see edit-format.md). vstk check enforces the hard rules.

## Read the footage first

1. `vstk probe` every file. Note size, fps, duration, rotation, HDR, audio.
2. Convert HDR clips: `vstk sdr in.MOV footage/name-sdr.mp4` (it keeps the audio). Never use FFmpeg tone mapping on the Mac: it turned skin red. Practice.
3. Make a contact sheet per clip: `vstk sheet clip.mp4 out/sheets/clip.jpg --every 1`. Read every sheet.
   For a busy moment, make a denser sheet (`--every 0.25 --start 12 --end 16`).
4. Write LOG.md: one line per moment worth using: source, in–out seconds, what happens, why it is good.
   Mark the single most striking moment: it opens the film.
5. Speech: use the person's subtitle file (`vstk subs`), or read burned-in subtitles (`vstk ocr`; it cannot read Armenian and some
   other scripts: ask for a file). The subtitle text is the reference for the words. Practice.
   - `vstk pauses footage/talk.MOV` gives the speech segments: put `speech.keep` cuts inside pauses.
   - `vstk subs ref.srt --edit edit.json --write` turns the subtitle file into subtitle lines per act, through `speech.keep`.
     Line times inside a cue are shared out by characters: check them against `vstk pauses` and a few frames.
   - A subtitled copy of the video is a timing reference: a contact sheet of it shows when each line appears.
6. Photos: `vstk photos out/sheets/photos.jpg footage/*.jpg` puts them side by side, labelled; look for the same moment under two names (a burst, a copy). It counts as a repeat.
7. Read UI text and measure crops on a full-size frame: `vstk still clip.mp4 out/still.png --at 12.5`.

## Hard rules (vstk check fails on these)

- Every source moment appears once. No repeated shot, also not inside a photo burst or a recap. Practice.
- Every source range exists in its file.
- Every on-screen line stays at least 0.25 s per word + 0.3 s. Practice; it is stricter than Netflix's 5/6 s minimum for short lines.
  Research: [Netflix timing](https://backlothelp.netflix.com/hc/en-us/articles/360051554394).
- Acts are back to back; the first act starts at 0.

## Cutting on the music

- Measure the track: `vstk beats music/track.mp3`. Copy bpm and beat0 into edit.json as printed (beat0 is a track time; trackIn moves the grid with the track).
  Coherence above 0.5: a steady grid. 0.3–0.5: use it, and check the drop and two cuts on frames. Under 0.3: set them by hand from the loudness curve.
- Write every cut as a beat time: "beat:12". Changing bpm or beat0 then re-times the whole film. Practice.
- Cut on beats, and on 16ths for fast passages. The reference reels cut within one 16th of the grid. Research (our study of a professional reel).
- To fit a long track to a short film, jump between two places with the same harmony and rhythm: music.jumps (see music.md).

## Rhythm of shots

- Fast passages: one shot per beat or two. Held moments: 2–4 bars. Practice.
- Put one held moment in every film: a reaction, a slow-motion move, a result. It makes the fast parts feel fast.
- Slow motion: from 60 fps sources (srcfps: 60, speed: 0.5). A speed ramp (speed keys) for a move that matters:
  fast in, slow through the key frame, back to normal.
- Never let a shot drift with nothing happening. Cut on action: the hand moves, the piece lands, the head turns.

## Framing

- 9:16 from landscape footage: frame the subject with cx/cy; pan with keys if the action crosses the frame.
- Reframe on a key word: cut to a 10 % or tighter crop of the same shot (a new shot entry with a bigger zoom). Never animate a fast zoom. Practice.
- Slow pushes between: zoom [[0, 1.0], [1, 1.08]] over the shot.
- Keep faces and hands out of the platform's UI zones (see typography.md for the safe area).

## Without music

- Cut in plain seconds on actions, state changes and the ends of sentences. Hold a result long enough to read it.
- A talk: start on the first word, keep the speech in order, remove dead air between sentences.

## Screen recordings

- One recording often holds two screens (a phone and a projector). Use one region per shot; for both at once use a split of two
  different moments, or a wide shot that shows both. The same moment twice counts as a repeat.
- Long static UI stretches: cut them, or hold one frame briefly on purpose. QA lists frozen stretches; with "footage": "screen" UI changes are not errors.

## Photos

- A burst: 2–8 stills, one per few frames, a soft lift on each (layout: burst). Use real photos; if there are none,
  use stills from the 4K clips, and say so in the README.
- Prints: photos landing as white-bordered prints on a colour (layout: prints). The whole photo shows: good for groups.

## Versions

- Each version is its own workspace. v1 stays as it was. Practice.
- A version for another platform (4:5 for LinkedIn and feeds) is re-laid: new crops, new positions; not a crop of the 9:16 export.
