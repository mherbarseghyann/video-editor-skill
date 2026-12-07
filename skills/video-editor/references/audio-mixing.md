# Audio mixing

vstk sfx masters the whole film's sound into out/audio/mix.wav: one gain to the target loudness, one true-peak limiter on every stem alike. vstk render puts that mix under the picture.

## Targets

| What | Target | Source |
|---|---|---|
| Integrated loudness (social: Reels, TikTok, Shorts, LinkedIn) | -14 LUFS ±1 | Practice; widely reported as the platforms' normalisation level, not published by YouTube or Meta ([Production Advice](https://productionadvice.co.uk/youtube-loudness/)) |
| Every delivered film: music, speech only, or the footage's own sound | -14 LUFS ±1 | Practice |
| A version that gets music added later in a platform app (Instagram brand accounts) | about -18 LUFS | Practice |
| True peak | at most -1 dBTP | Research: EBU R128 s2, AES TD1008 ([EBU](https://knowledgehub.ebu.ch/files/live/sites/tech/files/shared/r/r128s2v2_0.pdf)) |
| Dialogue lines | within 6 dB of each other | Practice |
| Mono fold-down | loses at most 3 dB | Practice (phone speakers) |

Set edit.json "loudness" to change the target.

## How vstk masters (vstk sfx)

1. Music is rendered as it will play: track in-point, jumps, fade-out, silences. Music volume (music.volume) sets its balance.
2. Speech (vstk speech) is already at -14 LUFS. The footage's own sound (shots with "audio") is rendered in sync.
3. Effects are levelled for a bed at about -14 LUFS; under a quieter bed they come down by the same amount (never up).
   Effects duck 6 dB under speech.
4. One gain brings the mix to the target; one look-ahead limiter envelope (sample peak under -1.5 dBFS) is applied to every stem alike.
5. Stems written: out/audio/music-stem.wav, speech-mastered.wav, sync-stem.wav, each cue. The export then lands within about 0.2 LU of the reference (measured).

## Balance (practice)

- Music with a sparse effects stem: music about 0.7, effects as levelled by the palette.
- Under speech: no music, or music 18–20 dB under the voice.
- If the limiter pulls more than about 4 dB (vstk sfx warns), find the peaks' source. A music track: lower music.volume, since heavy limiting flattens the drop.
  The footage's own hits (a buzzer, a slam): turn that shot's "audio" down, or set "loudness": -16 for a film with hard real hits.

## The speech chain (vstk speech; practice from our talk edits)

High-pass 85 Hz → gentle noise reduction → a leveller (quiet passages lifted toward one level, +14/-6 dB, smoothed over 0.6 s) →
a plosive softener under 150 Hz → line-by-line automation to the median line (±6 dB, 60 ms ramps) → EQ (-2.5 dB at 300 Hz, +2 dB at 3.2 kHz) →
de-esser → gentle compression → two-pass loudness to -14 LUFS, true peak under -1.5 dBTP.
