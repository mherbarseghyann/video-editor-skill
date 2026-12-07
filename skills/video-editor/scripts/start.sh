#!/bin/bash
# /video-editor start: set up (or repair) the toolkit, then render a 2-second test film.
# Safe to run again. Installs nothing system-wide: everything goes into $VE_HOME (default ~/.video-editor).
# FFmpeg: the computer's own, else pinned builds downloaded into $VE_HOME/tools (checked against SHA-256).
# Options: --no-install (report only), --no-smoke (skip the test render). Environment: VIDEO_EDITOR_HOME (default ~/.video-editor).
# Prints step lines, then one JSON summary line starting with START_RESULT.
set -u
SKILL="$(cd -P "$(dirname "$0")/.." && pwd)"
VE_HOME="${VIDEO_EDITOR_HOME:-$HOME/.video-editor}"
INSTALL=1; SMOKE=1; for a in "$@"; do case "$a" in --no-install) INSTALL=0;; --no-smoke) SMOKE=0;; esac; done
mkdir -p "$VE_HOME/logs"; LOG="$VE_HOME/logs/start-$(date +%Y%m%d-%H%M%S).log"
STEPS="$VE_HOME/logs/steps.jsonl"; : > "$STEPS"
step() { printf '{"step":"%s","ok":%s,"detail":"%s"}\n' "$1" "$2" "$(printf '%s' "$3" | tr '"\n' "' ")" | tee -a "$STEPS"; }
finish() { "${PY:-python3}" - "$STEPS" <<'PY'
import json,sys
steps=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]
print('START_RESULT '+json.dumps({'ok': all(s['ok'] for s in steps), 'steps': steps}))
PY
}
fail_out() { step "$1" false "$2"; finish; exit 1; }

# 1. the platform
OS="$(uname)"
case "$OS" in
  Darwin) step platform true "macOS $(sw_vers -productVersion) $(uname -m)"; HINT="brew install ffmpeg";;
  Linux) step platform true "Linux $(uname -r) $(uname -m)"; HINT="sudo apt install ffmpeg  (Fedora: sudo dnf install ffmpeg; Arch: sudo pacman -S ffmpeg)";;
  *) step platform true "$OS: untested (macOS and Linux are tested; on Windows use WSL)"; HINT="install FFmpeg from https://ffmpeg.org/download.html";;
esac

# 2. Python 3.9+
command -v python3 >/dev/null || fail_out python "python3 is missing (macOS: xcode-select --install; Linux: sudo apt install python3 python3-venv)"
python3 -c 'import sys;sys.exit(0 if sys.version_info>=(3,9) else 1)' || fail_out python "Python $(python3 -V 2>&1): 3.9 or later is needed"
if [ ! -x "$VE_HOME/venv/bin/python3" ]; then python3 -m venv "$VE_HOME/venv" >>"$LOG" 2>&1 || fail_out python "could not make $VE_HOME/venv (Linux: sudo apt install python3-venv)"; fi
PY="$VE_HOME/venv/bin/python3"
"$PY" -c "import numpy, PIL" 2>/dev/null || {
  echo "installing numpy and pillow into $VE_HOME/venv..."
  "$PY" -m pip install --quiet --upgrade pip numpy pillow >>"$LOG" 2>&1 || fail_out python "pip install numpy pillow failed (see $LOG)"; }
step python true "$("$PY" -c 'import sys,numpy,PIL;print(sys.version.split()[0], "numpy", numpy.__version__, "pillow", PIL.__version__)')"

# 3. FFmpeg: the computer's own copy when it has one; else pinned static builds into $VE_HOME/tools, checked against SHA-256
#    (ffmpeg 6.1.1 from github.com/eugeneware/ffmpeg-static, ffprobe from the ffprobe-static 3.1.0 npm package).
VSTK="$SKILL/scripts/bin/vstk"
tools() { "$VSTK" doctor 2>/dev/null | "$PY" -c "import json,sys;d=json.load(sys.stdin);print(d['ffmpeg'] or '');print(d['ffprobe'] or '')" 2>/dev/null; }
sha() { if command -v shasum >/dev/null; then shasum -a 256 "$1" | cut -d' ' -f1; else sha256sum "$1" | cut -d' ' -f1; fi; }
FF="$(tools | sed -n 1p)"; FP="$(tools | sed -n 2p)"
if [ -z "$FF" ] || [ -z "$FP" ]; then
  [ "$INSTALL" = 1 ] || fail_out ffmpeg "FFmpeg is missing. Install it with: $HINT (or run start without --no-install)."
  case "$OS-$(uname -m)" in
    Darwin-x86_64) K=darwin-x64; FSUM=929b375c1182d956c51f7ac25e0b2b0411fb01f6f407aa15c9758efeb4242106;;
    Darwin-arm64) K=darwin-arm64; FSUM=8923876afa8db5585022d7860ec7e589af192f441c56793971276d450ed3bbfa;;
    Linux-x86_64) K=linux-x64; FSUM=bfe8a8fc511530457b528c48d77b5737527b504a3797a9bc4866aeca69c2dffa;;
    *) fail_out ffmpeg "FFmpeg is missing and there is no pinned build for $OS $(uname -m). Install it with: $HINT";;
  esac
  T="$VE_HOME/tools"; mkdir -p "$T"
  if [ -z "$FF" ]; then
    echo "downloading FFmpeg 6.1.1 ($K, about 25 MB) into $T..."
    curl -fsSL -o "$T/ffmpeg.gz" "https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/ffmpeg-$K.gz" >>"$LOG" 2>&1 || fail_out ffmpeg "could not download FFmpeg. Install it with: $HINT"
    [ "$(sha "$T/ffmpeg.gz")" = "$FSUM" ] || { rm -f "$T/ffmpeg.gz"; fail_out ffmpeg "the FFmpeg download does not match its SHA-256"; }
    gunzip -f "$T/ffmpeg.gz" && chmod +x "$T/ffmpeg"; FF="$T/ffmpeg"
  fi
  if [ -z "$FP" ]; then
    echo "downloading ffprobe (the ffprobe-static package, about 130 MB, once) into $T..."
    curl -fsSL -o "$T/ffprobe.tgz" "https://registry.npmjs.org/ffprobe-static/-/ffprobe-static-3.1.0.tgz" >>"$LOG" 2>&1 || fail_out ffmpeg "could not download ffprobe. Install FFmpeg with: $HINT"
    [ "$(sha "$T/ffprobe.tgz")" = 0193bc86ec086edcb7c3198fe8aca944e4a5d748f63d2d1b4603b26892ebb628 ] || { rm -f "$T/ffprobe.tgz"; fail_out ffmpeg "the ffprobe download does not match its SHA-256"; }
    D="${K%-*}/${K#*-}"; tar -xzf "$T/ffprobe.tgz" -C "$T" "package/bin/$D/ffprobe" && mv "$T/package/bin/$D/ffprobe" "$T/ffprobe" && rm -rf "$T/package" "$T/ffprobe.tgz"
    chmod +x "$T/ffprobe"; FP="$T/ffprobe"
  fi
  if [ "$OS" = Darwin ]; then xattr -d com.apple.quarantine "$FF" "$FP" 2>/dev/null || true; fi
  "$VSTK" config --ffmpeg "$FF" --ffprobe "$FP" >/dev/null
fi
"$FF" -hide_banner -encoders 2>/dev/null | grep -q libx264 || fail_out ffmpeg "$FF has no libx264 encoder: install a full FFmpeg build ($HINT)"
"$FP" -version >/dev/null 2>&1 || fail_out ffmpeg "$FP does not run"
step ffmpeg true "$FF ($("$FF" -version | head -1 | cut -d' ' -f3))"

# 4. test render: a 2-second film with a headline and its sound, through the same pipeline as every edit
if [ "$SMOKE" = 1 ]; then
  SM="$VE_HOME/smoke"; rm -rf "$SM"; mkdir -p "$SM"
  cat > "$SM/edit.json" <<'JSON'
{"name": "Smoke test", "format": "vertical", "fps": 30,
 "acts": [{"id": "a1", "shots": [{"from": 0, "to": 2, "layout": "color", "color": [14, 15, 18]}],
           "words": [{"text": "Ready.", "at": 0.2, "out": 1.8, "style": "headline", "pos": "center", "align": "center", "verb": "pop"}]}]}
JSON
  R="$("$VSTK" render "$SM/edit.json" 2>>"$LOG")"
  F="$(printf '%s' "$R" | "$PY" -c "import json,sys;d=json.load(sys.stdin);print(d.get('file',''))" 2>/dev/null)"
  [ -n "$F" ] && [ -f "$F" ] && step smoke true "rendered $F" || step smoke false "the test render failed: $(printf '%s' "$R" | head -c 600)"
fi
finish
