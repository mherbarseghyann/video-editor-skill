# Music

## Who picks the track

- The person picks a human-made track. Never generate or compose a score: our generated scores were rejected ("unnatural, too many risers"). Practice.
- Stock "cinematic" tracks read as generic. Ask what the film should feel like and suggest 2–3 candidates the person can audition on the same cut.
- Brand accounts on Instagram may only use Meta's Sound Collection inside the app. For those, also deliver a no-music version at about -18 LUFS. Practice.

## Licence record (never skip)

Write music/SOURCE.md next to the file: title, author, page URL, licence, date, Content ID state (registered or not).
vstk check warns when it is missing; the delivery README copies it.

- Pixabay Content License: commercial use, no attribution; never redistribute a track on its own; some tracks are registered for Content ID
  (clear claims through Pixabay). Practice.
- Never put a track into the skill, a template or another person's work.

## Fitting the track (edit.json "music")

```json
"music": {"file": "music/track.mp3", "bpm": 130, "beat0": 0.31, "trackIn": 8.3, "volume": 0.7,
          "marks": {"drop": "beat:16", "end": "beat:44"}, "silences": [{"from": "beat:15.5", "to": "beat:16"}],
          "jumps": [{"at": "beat:40", "to": 114.50}], "fadeOut": 0.5}
```

- bpm and beat0 come from `vstk beats`; copy them as printed. beat0 is a track time; the toolkit moves the grid with trackIn. Check them on the loudness curve.
- trackIn: the track's time at film 0. Choose it so the track's drop lands on the film's turn.
- jumps: at a film time, continue the track from another time. Jump between bars with the same harmony and rhythm, so the
  track's own final hit lands on the sign-off. Practice.
- silences: true silence (12 ms edges) just before the key moment.
- Words, shots and cues all use the same grid: "beat:12", "bar:4", "mark:drop".
