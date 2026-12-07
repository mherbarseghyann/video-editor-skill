# Gotchas

Each of these cost us a render or a review. Most are now guarded by vstk; know them anyway.

| Trap | What happens | What to do |
|---|---|---|
| iPhone HDR (HLG) used as it is | washed-out, grey picture after SDR encoding | `vstk sdr` first (Apple's tone mapping on a Mac, FFmpeg zscale + Hable elsewhere) |
| Snap zooms, chroma glitch, white strobe | read as cheap | instant reframes, clean cuts, a soft lift |
| Library sounds | lead with ~100 ms of silence, peaks arrive late | vstk sfx trims and peak-aligns |
| Effects under 160 Hz | sound like breath on the microphone | the palette high-passes them |
| Sharp ticks and hits | inter-sample peaks above -1 dBTP after encoding | vstk sfx limits on the 4x oversampled signal |
| `python3 -I` | hides numpy | run vstk through its launcher |
| Source clips in ~/Downloads | they get cleaned up | copy sources into the workspace's footage/ |
| A mark id ending in -digits ("drop-2") | reads as an offset | name marks with letters (drop, end, logo) |
| Burned-in subtitles in scripts Vision cannot read (Armenian) | OCR returns nothing useful | ask for a subtitle file, or transcribe by hand |
| Words in a script the brand font lacks | empty boxes instead of letters | `vstk check` names the characters: set "font" |
| Another client's brand kit | their fonts and colours in someone else's film | "brand": the person's own kit, or "neutral" |
| `vstk render` or `compose` in the foreground | the shell's time limit stops a long render | run it in the background; it prints one line per shot |
| A long headline | wraps to three lines and covers the subject | keep headlines to 2–4 words, or "size": 0.85 |
