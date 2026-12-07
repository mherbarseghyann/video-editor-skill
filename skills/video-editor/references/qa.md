# QA

A film is not done until it is measured, reviewed frame by frame, and the person has a short list of what to watch and hear.

## 1. Measured (vstk check, vstk qa)

| Check | Pass | Tool |
|---|---|---|
| Size, fps, codec, audio, duration | as the format in export.md | vstk qa (format) |
| Loudness | target ±1 LU | vstk qa |
| True peak | ≤ -1 dBTP | vstk qa |
| Clipping | none | vstk qa |
| Clicks | none added by the encode (compared with out/audio/mix.wav) | vstk qa |
| Black or frozen stretches | only where planned | vstk qa |
| Picture jumps | only at planned events (cuts, transitions, bursts, prints, words arriving) | vstk qa |
| A/V sync (speech films) | within 20 ms | vstk qa |
| Mono fold-down | loses ≤ 3 dB | vstk qa |
| Speech joins | no step where speech.keep removed a pause | vstk qa |
| Dialogue lines | within 6 dB | vstk qa |
| Reading time | every line ≥ 0.25 s per word + 0.3 s, with its margin | vstk check, vstk qa |
| Repeats, sound density, glyphs in each font | vstk check passes | vstk check |

A screen recording ("footage": "screen") lists UI changes as content, not jumps.

## 2. Reviewed by eye (Claude does this)

- Read out/qa/review.jpg (a frame after every cut, the safe area drawn): no text under the platform UI, no face cut by a crop.
- Read out/qa/sheet.jpg (every 0.5 s): pacing, light/dark rhythm, nothing repeated.
- Take frames around every whip, wipe, flash, act join and word entrance (`vstk still <render> f.png --at S`) and look at each:
  no ladder copies, no wrap-around, no empty block, no line that wraps badly or touches the frame edge.
- Check every name, number and claim against the source.

## 3. The rubric (severity)

- must fix: a hard rule broken (repeat, unreadable line, loudness out of range, text under the UI, a wrong fact, a missing licence record, a missing consent note).
- should fix: a rejected technique (see creative-direction.md), a sound that covers a word, more than ~1.3 effects per second, a drifting shot.
- taste: anything else worth offering as an option.

Write QA.md (template: templates/QA.md) with findings in this order. Fix must and should in a new version; offer taste items.

## 4. What a person must do (put it in the report)

- Watch once on a phone, sound on.
- Listen: every effect on its picture event, no effect over a word, clean music cut points.
- Confirm consent and facts.
Claude cannot hear and cannot see the platform's own UI: say so plainly.
