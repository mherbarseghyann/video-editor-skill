#!/bin/bash
# Install the video-editor skill for Claude Code as a standalone skill, so it runs as /video-editor.
# It links ~/.claude/skills/video-editor to this folder (git pull updates it). Then run /video-editor start in Claude Code.
set -eu
HERE="$(cd -P "$(dirname "$0")" && pwd)"
DST="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}/video-editor"
mkdir -p "$(dirname "$DST")"
if [ -L "$DST" ]; then rm "$DST"; elif [ -e "$DST" ]; then echo "$DST exists and is not a link from this installer: move it away first."; exit 1; fi
ln -s "$HERE/skills/video-editor" "$DST"
chmod +x "$HERE"/skills/video-editor/scripts/bin/* "$HERE/skills/video-editor/scripts/start.sh"
echo "Installed: $DST -> $HERE/skills/video-editor"
echo "Next: open Claude Code and run  /video-editor start"
