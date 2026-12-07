#!/bin/bash
# End-to-end test of the toolkit: synthetic footage and music → a finished, measured, delivered video. No app needed.
# Usage: tests/e2e.sh [work dir]   Exit 0 = every stage passed. Takes about 3 minutes.
set -u
HERE="$(cd -P "$(dirname "$0")" && pwd)"; export B="$HERE/../skills/video-editor/scripts/bin"
PY="${VIDEO_EDITOR_HOME:-$HOME/.video-editor}/venv/bin/python3"; [ -x "$PY" ] || PY=python3  # numpy and Pillow: run start.sh first
W="${1:-$HERE/out/e2e}"; rm -rf "$W"; mkdir -p "$W"
ok() { echo "PASS $1"; }; no() { echo "FAIL $1: $2"; exit 1; }
"$B/vstk" doctor >/dev/null && ok "vstk doctor" || no "vstk doctor" "$("$B/vstk" doctor)"
"$PY" "$HERE/fixture.py" "$W/ws" >/dev/null && ok "fixture" || no fixture "could not make footage"
"$B/vstk" check "$W/ws/edit.json" >/dev/null && ok "vstk check" || no "vstk check" "$("$B/vstk" check "$W/ws/edit.json" | head -c 600)"
"$PY" - "$W/ws/edit.json" <<'PY' && ok "vstk check fails on a script the font lacks, and on a verb it cannot draw" || no "check" "a bad edit passed"
import json, subprocess, sys, os
def errors(d, name):
    p = os.path.join(os.path.dirname(sys.argv[1]), name); json.dump(d, open(p, 'w'))
    return json.loads(subprocess.run([os.environ['B'] + '/vstk', 'check', p], capture_output=True, text=True).stdout).get('errors', [])
d = json.load(open(sys.argv[1])); del d['acts'][1]['words'][0]['font']
assert any('has no' in e for e in errors(d, 'edit-nofont.json'))
d = json.load(open(sys.argv[1])); d['acts'][0]['words'][0]['verb'] = 'glow'
assert any('verb must be' in e for e in errors(d, 'edit-badverb.json'))
PY
printf '1\n00:00:01,000 --> 00:00:03,000\nReal footage, real moves.\n' > "$W/ws/ref.srt"
"$B/vstk" subs "$W/ws/ref.srt" --edit "$W/ws/edit.json" --words 2 | python3 -c "import json,sys;d=json.load(sys.stdin);assert d['lines']==2,d" && ok "vstk subs --edit" || no "vstk subs --edit" "wrong lines"
R="$("$B/vstk" render "$W/ws/edit.json")" || no "vstk render" "$(printf '%s' "$R" | head -c 800)"
V="$(printf '%s' "$R" | python3 -c "import json,sys;d=json.load(sys.stdin);assert d['ok'] and sum(a['words'] for a in d['compose'])>=8 and d['sfx']['wordSounds']>=4,d;print(d['file'])")" \
  && ok "vstk render (picture, words, word sounds, mix)" || no "vstk render" "$(printf '%s' "$R" | head -c 800)"
Q="$("$B/vstk" qa --edit "$W/ws/edit.json")"
printf '%s' "$Q" | python3 -c "import json,sys;d=json.load(sys.stdin);L=d['loudness']['LUFS'];assert d['passed'] and abs(L+14)<=1,(L,d['issues']);print(L)" >/dev/null && ok "vstk qa (passed, -14 LUFS ±1)" || no "vstk qa" "$(printf '%s' "$Q" | head -c 800)"
"$B/vstk" deliver "$W/ws/edit.json" "$V" --label final --qa "$W/ws/out/qa/qa.json" >/dev/null && grep -q "NotoSansArmenian" "$W/ws/deliver/README.md" && grep -q "Motion sounds" "$W/ws/deliver/README.md" \
  && ok "vstk deliver (README with fonts and sounds)" || no "vstk deliver" "README incomplete"
echo "ALL PASSED  $W/ws/deliver"
