"""vstk: the video-editor toolkit. Every command prints JSON; exit 0 = ok, 1 = a rule failed, 2 = cannot run.

  vstk doctor                                   FFmpeg, Python packages, the platform
  vstk config [--ffmpeg P] [--ffprobe P]
  vstk probe FILE...                            kind, size, fps, duration, HDR, audio
  vstk sdr IN OUT                               HDR → SDR (Apple's tone mapping on a Mac, FFmpeg elsewhere; keeps the audio)
  vstk sheet FILE OUT.jpg [--every 1] [--start S --end S]   a labelled contact sheet (to read footage)
  vstk subs FILE.srt|.vtt [--edit EDIT [--write] [--words 4]]   subtitle cues; with --edit, subtitle lines per act
  vstk pauses FILE [--min 0.2]                  speech segments and pauses (to time subtitle lines)
  vstk photos OUT.jpg FILE...                   photos side by side, labelled (to read a folder of photos)
  vstk still FILE OUT.png --at S                one full-size frame (of a source, or of the render)
  vstk ocr VIDEO [--every 0.25] [--region x0,y0,x1,y1] [--lang en-US]   burned-in subtitles (macOS only)
  vstk beats MUSIC                              tempo, first beat, drops, silences, final hit
  vstk check EDIT                               audit edit.json (repeats, ranges, reading time, fonts, sound density)
  vstk compose EDIT [--act ID ...]              the picture with its words, per act (out/acts/*.mp4)
  vstk speech EDIT                              the speech chain (out/audio/speech.wav)
  vstk sfx EDIT                                 effects and motion sounds, mastered with music and speech (out/audio/mix.wav)
  vstk render EDIT [--act ID ...]               check → compose → speech → sfx → the finished film (out/render/*.mp4)
  vstk qa VIDEO [--edit EDIT] [--target -14]    measure a render; out/qa/qa.json, sheet.jpg, review.jpg
  vstk deliver EDIT VIDEO [--label final]       copy into deliver/ with a README
"""
import argparse
import json
import os
import sys

if __package__ in (None, ''):  # run as a script: make the package importable
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'vstk'

from .common import VE_HOME, Edit, VstkError, config, find_tool_or_none, save_config  # noqa: E402


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False, indent=1, default=lambda o: o.item())); sys.exit(code)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='vstk', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor')
    c = sub.add_parser('config'); [c.add_argument(f'--{k}') for k in ('ffmpeg', 'ffprobe')]
    c = sub.add_parser('probe'); c.add_argument('files', nargs='+')
    c = sub.add_parser('sdr'); c.add_argument('src'); c.add_argument('dst'); c.add_argument('--bitrate', type=int, default=28_000_000)
    c = sub.add_parser('sheet'); c.add_argument('file'); c.add_argument('out'); c.add_argument('--every', type=float, default=1.0); c.add_argument('--start', type=float, default=0.0); c.add_argument('--end', type=float)
    c = sub.add_parser('subs'); c.add_argument('file'); c.add_argument('--edit'); c.add_argument('--write', action='store_true'); c.add_argument('--words', type=int, default=4)
    c = sub.add_parser('pauses'); c.add_argument('file'); c.add_argument('--min', type=float, default=0.2)
    c = sub.add_parser('photos'); c.add_argument('out'); c.add_argument('files', nargs='+')
    c = sub.add_parser('still'); c.add_argument('file'); c.add_argument('out'); c.add_argument('--at', type=float, required=True)
    c = sub.add_parser('ocr'); c.add_argument('video'); c.add_argument('--every', type=float, default=0.25); c.add_argument('--region', default='0,0.55,1,0.95'); c.add_argument('--lang', default='en-US')
    c = sub.add_parser('beats'); c.add_argument('music')
    for name in ('check', 'speech', 'sfx'):
        c = sub.add_parser(name); c.add_argument('edit')
    for name in ('compose', 'render'):
        c = sub.add_parser(name); c.add_argument('edit'); c.add_argument('--act', action='append')
    c = sub.add_parser('qa'); c.add_argument('video', nargs='?'); c.add_argument('--edit'); c.add_argument('--target', type=float, default=-14.0)
    c = sub.add_parser('deliver'); c.add_argument('edit'); c.add_argument('video'); c.add_argument('--label'); c.add_argument('--qa')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'doctor':
            import platform
            res = {'python': sys.version.split()[0], 'platform': f'{platform.system()} {platform.release()} {platform.machine()}',
                   'ffmpeg': find_tool_or_none('ffmpeg'), 'ffprobe': find_tool_or_none('ffprobe'), 'config': config()}
            try:
                import numpy, PIL  # noqa: F401
                res['packages'] = 'ok'
            except ImportError as e:
                res['packages'] = f'missing: {e.name} (run start.sh, or pip install numpy pillow)'
            from .media import _apple
            res['appleTools'] = _apple()
            res['notes'] = [] if res['appleTools'] else ['HDR conversion uses FFmpeg (zscale); burned-in subtitle reading is macOS only: ask for a subtitle file']
            venv = os.path.join(VE_HOME, 'venv', 'bin', 'python3')
            res['interpreter'] = sys.executable; res['venv'] = venv if os.path.exists(venv) else None
            res['ok'] = bool(res['ffmpeg'] and res['ffprobe'] and res['packages'] == 'ok')
            out(res, 0 if res['ok'] else 1)
        if a.cmd == 'config':
            kv = {k: os.path.abspath(os.path.expanduser(v)) for k, v in {'ffmpeg': a.ffmpeg, 'ffprobe': a.ffprobe}.items() if v}
            out(save_config(**kv))
        if a.cmd == 'probe':
            from .media import probe
            out([probe(f) for f in a.files])
        if a.cmd == 'sdr':
            from .media import sdr
            out(sdr(a.src, a.dst, a.bitrate))
        if a.cmd == 'sheet':
            from .media import sheet
            out(sheet(a.file, a.out, a.every, start=a.start, end=a.end))
        if a.cmd == 'subs':
            if a.edit:
                from .subtitles import subtitle_words
                r = subtitle_words(Edit(a.edit), a.file, a.words, write=a.write); out(r, 0 if r['ok'] else 1)
            from .media import read_subtitles
            out(read_subtitles(a.file))
        if a.cmd == 'pauses':
            from .media import pauses
            out(pauses(a.file, a.min))
        if a.cmd == 'photos':
            from .media import photos
            out(photos(a.out, a.files))
        if a.cmd == 'still':
            from .common import ff
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            ff(['-y', '-ss', f'{a.at:.3f}', '-i', a.file, '-frames:v', '1', a.out]); out({'file': a.out, 'at': a.at})
        if a.cmd == 'ocr':
            from .media import ocr_subtitles
            out(ocr_subtitles(a.video, a.every, tuple(float(x) for x in a.region.split(',')), a.lang))
        if a.cmd == 'beats':
            from .beats import analyse
            out(analyse(a.music))
        edit = Edit(a.edit) if isinstance(getattr(a, 'edit', None), str) and a.cmd not in ('qa', 'subs') else None
        if a.cmd == 'check':
            from .audit import check
            r = check(edit); out(r, 0 if r['ok'] else 1)
        if a.cmd == 'compose':
            from .compose import compose
            out(compose(edit, a.act))
        if a.cmd == 'speech':
            from .audio import speech
            out(speech(edit))
        if a.cmd == 'sfx':
            from .audio import sfx
            out(sfx(edit))
        if a.cmd == 'render':
            from .audit import check
            from .compose import compose
            from .audio import speech, sfx
            from .qa import render
            r = check(edit)
            if not r['ok']:
                out({'ok': False, 'stage': 'check', **r}, 1)
            steps = {'check': {'ok': True, 'warnings': r['warnings']}, 'compose': compose(edit, a.act)}
            if edit.d.get('speech'):
                steps['speech'] = speech(edit)
            steps['sfx'] = sfx(edit)
            steps['render'] = render(edit)
            out({'ok': True, 'file': steps['render'], **steps})
        if a.cmd == 'qa':
            from .qa import qa
            e = Edit(a.edit) if a.edit else None
            if not a.video:
                if not e:
                    raise VstkError('give the video, or --edit EDIT to measure its render')
                import glob
                found = sorted(glob.glob(os.path.join(e.dir, 'out', 'render', '*.mp4')), key=os.path.getmtime)
                if not found:
                    raise VstkError('no render yet: run vstk render EDIT first')
                a.video = found[-1]
            r = qa(a.video, e, a.target)
            out(r, 0 if r['passed'] else 1)
        if a.cmd == 'deliver':
            from .deliver import deliver
            out(deliver(edit, a.video, a.label, a.qa))
    except VstkError as e:
        out({'ok': False, 'error': str(e)}, 2)
    except Exception as e:  # an unexpected failure still answers in JSON, with the cause
        import traceback
        out({'ok': False, 'error': f'{type(e).__name__}: {e}', 'where': traceback.format_exc().strip().splitlines()[-3:]}, 2)


if __name__ == '__main__':
    main()
