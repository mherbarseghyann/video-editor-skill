# video-editor

A Claude Code skill that works as an experienced video editor and motion designer.
Give it your footage (and a music track, if you want one). It watches every clip, brainstorms three directions,
recommends the strongest, and renders a finished video: cuts on the beat, animated words, sound effects, sound mastered for social.
Then it measures the result, fixes what fails, and delivers the file with a README.

No editing app is needed. Everything runs on your computer.

Say what you want, in your own words:

```
/video-editor make a fun Reel from the clips in ~/Footage, with this song: ~/Music/track.mp3
/video-editor cut this talk to 45 seconds with subtitles from talk.srt
/video-editor check the sound on my last video
/video-editor export it for Instagram and LinkedIn
```

Claude asks only for what it cannot work out (the purpose, the music, consent), and shows you its plan before it renders.

## Install

1. Get [Claude Code](https://claude.com/claude-code).
2. Install the skill, either way:

   As a standalone skill (the command is `/video-editor`):

   ```bash
   git clone https://github.com/mherbarseghyann/video-editor-skill.git ~/video-editor-skill
   ~/video-editor-skill/install.sh
   ```

   Or as a plugin, inside Claude Code (the command is `/video-editor:video-editor`):

   ```
   /plugin marketplace add mherbarseghyann/video-editor-skill
   /plugin install video-editor@video-editor
   ```

3. In Claude Code, run `/video-editor start` once. It sets everything up and renders a 2-second test film.

## Requirements

- macOS or Linux. On Windows, use WSL.
- Python 3.9 or later (macOS: `xcode-select --install` includes it).
- FFmpeg: your own copy, or `start` downloads a pinned build into `~/.video-editor/tools` (Intel and Apple silicon Macs, Linux x86-64),
  checked against its SHA-256. On other Linux machines, install it with your package manager.
- Nothing is installed system-wide. The toolkit's Python packages (numpy, Pillow) go into `~/.video-editor/venv`.

On a Mac, HDR iPhone clips are converted with Apple's own tone mapping, and burned-in subtitles can be read from a video.
On Linux, HDR conversion uses FFmpeg, and subtitles come from a `.srt` or `.vtt` file.

## What it does

| Step | What happens |
|---|---|
| Watch | contact sheets of every clip, a log of the best moments, the music's tempo and drop |
| Brainstorm | three directions with a hook, a shape and the moves, scored on hook, fit, one idea, fun and brief |
| Plan | the recommended direction as an act-by-act plan; Claude stops here for your approval |
| Build | one edit file: cuts on the beat grid, speed ramps, whips, splits, prints, words that rise, pop, type and count |
| Render | the picture from your real footage, the words drawn on, sound effects placed and the mix mastered to −14 LUFS |
| Check | loudness, true peak, clicks, picture jumps, reading time, sync, then a frame-by-frame look; fixes, then renders again |
| Deliver | the file and a README: the edit, the music licence, sounds, fonts, QA numbers and a before-publishing list |

## What is where

| Path | What |
|---|---|
| `skills/video-editor/SKILL.md` | operating instructions and command routing |
| `skills/video-editor/references/` | the method: creative direction, brainstorm, editing, typography, motion, transitions, sound, effects, mixing, music, QA, export, brand kits, gotchas, licensing, the edit file |
| `skills/video-editor/templates/` | edit plan, QA report, music licence record |
| `skills/video-editor/scripts/vstk/` | the toolkit (Python, numpy, Pillow, FFmpeg) |
| `skills/video-editor/scripts/start.sh` | setup and repair |
| `skills/video-editor/assets/library/` | 30 CC0 sound packs, a neutral brand kit with OFL fonts, `LICENSES.csv` |
| `tests/` | the end-to-end test (synthetic footage and music) |

Your things stay in your folders: `~/.video-editor` (the toolkit's Python, FFmpeg, config) and one workspace per film
(footage copies, `edit.json`, `out/render`, `deliver/`). Your source files are never changed.

## Licences

- Code and documents: MIT (see `LICENSE`).
- Sounds: CC0 1.0. Fonts: SIL OFL 1.1. See `skills/video-editor/assets/library/LICENSES.csv` and the licence files next to the fonts.
- Never bundled: music, licensed fonts, brand assets, FFmpeg. Music comes from you, with a licence record the skill writes for you.

## Test

```bash
tests/e2e.sh     # synthetic footage and music → check → render → qa → deliver, about 3 minutes
```
