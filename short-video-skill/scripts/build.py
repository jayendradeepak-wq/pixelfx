#!/usr/bin/env python3
"""Build the finished short video from an edit plan.

Usage:
    python3 build.py plan.json            # full build
    python3 build.py plan.json --only 3,7 # re-render only segments 3 and 7, then re-assemble

Pipeline (same filters as the original workflow):
  pass 1  every segment: slow-mo (setpts) -> optical flow (minterpolate, 25 fps) -> zoom/crop
          -> 1080x1920 -> contrast 1.06 / saturation 1.18 -> light denoise -> two unsharp passes
  concat  segments into base.mp4 (stream copy)
  pass 2  word-by-word captions (Bowlby One, white, soft black shadow) + watermark
          + voiceover + synthetic low "boom" at every cut in plan["cuts"]
          -> loudnorm -14 LUFS, +3.8 dB, limiter  -> final video
Then run finalize.py to land the loudness at -12.7 LUFS.

Needs: ffmpeg (with drawtext, minterpolate, loudnorm, alimiter), Python 3, Pillow.
"""
import json, os, subprocess, sys, concurrent.futures

FPS = 25
MI = 'minterpolate=fps=25:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(' '.join(map(str, cmd))[:500]); print(r.stderr[-3000:]); sys.exit(1)
    return r.stdout


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    plan_path = os.path.abspath(sys.argv[1])
    P = json.load(open(plan_path))
    only = None
    if '--only' in sys.argv:
        only = {int(x) for x in sys.argv[sys.argv.index('--only') + 1].split(',')}

    W = os.path.join(os.path.dirname(plan_path), P.get('workdir', '.'))
    W = os.path.abspath(W) + os.sep
    here = os.path.dirname(os.path.abspath(__file__))
    font = os.path.abspath(os.path.join(W, P.get('font', os.path.join(here, '..', 'assets', 'BowlbyOne.ttf'))))
    wm = P.get('watermark', os.path.join(here, '..', 'assets', 'watermark.png'))
    wm = os.path.abspath(os.path.join(W, wm)) if wm else None
    if wm and not os.path.exists(wm):
        print('note: watermark not found, building without it:', wm); wm = None
    clips = P['clips']                       # {"c1": "c1.mp4", ...}
    vo = os.path.join(W, P.get('vo', 'vo.mp3'))
    words_file = os.path.join(W, P.get('words', 'words.json'))
    DUR = float(P['dur'])
    segs = P['segs']                         # [clip, src_start, out_start, out_end, zoom, (speed)]
    CUTS = P.get('cuts', [])
    Y = int(P.get('caption_y', 1381))
    OUT = os.path.join(W, P.get('out', 'final_build.mp4'))
    wm_x, wm_y = P.get('watermark_xy', [340, 1660])

    # ---- sanity checks on the plan -------------------------------------------------
    t = 0.0
    for i, s in enumerate(segs):
        assert abs(s[2] - t) < 1e-6, f'segment {i} starts at {s[2]}, expected {t} (segments must be contiguous)'
        assert s[3] > s[2], f'segment {i} has non-positive length'
        assert s[0] in clips, f'segment {i} uses unknown clip {s[0]}'
        t = s[3]
    assert abs(t - DUR) < 1e-6, f'last segment ends at {t}, but dur is {DUR}'
    used = {}
    for i, s in enumerate(segs):
        sp = s[5] if len(s) > 5 else 1.0
        a, b = s[1], s[1] + (s[3] - s[2]) * sp
        for j, (a2, b2) in used.get(s[0], []):
            if a < b2 - 0.02 and a2 < b - 0.02:
                print(f'WARNING: segment {i} reuses source {s[0]} {a:.2f}-{b:.2f} (overlaps segment {j}). No repeats allowed.')
        used.setdefault(s[0], []).append((i, (a, b)))

    # ---- pass 1: segments --------------------------------------------------------
    def zoom_filter(z):
        if z == 1 or z == 1.0: return ''
        if isinstance(z, dict):                      # {"crop": [k, x, y]} = keep k of the frame, top-left at (x, y) fractions
            k, x, y = z['crop']; return f',crop=iw*{k}:ih*{k}:iw*{x}:ih*{y}'
        if isinstance(z, str): return ',' + z         # raw ffmpeg filter
        return f',crop=iw/{z}:ih/{z}'                 # centre zoom by factor z

    def rseg(i):
        seg = segs[i]; c, ss, a, b, z = seg[:5]; sp = seg[5] if len(seg) > 5 else 1.0
        nf = round(b * FPS) - round(a * FPS)
        vf = (f'setpts=(PTS-STARTPTS)/{sp},{MI},tpad=stop_mode=clone:stop=15,setpts=N/25/TB{zoom_filter(z)},'
              'scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.18,hqdn3d=1.2:1.2:3:3,'
              'unsharp=5:5:0.95:5:5:0,unsharp=11:11:0.22:11:11:0,setsar=1,format=yuv420p')
        out = W + f'seg{i:02d}.mp4'
        if only is not None and i not in only and os.path.exists(out):
            return out
        run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{ss}', '-t', f'{(b - a) * sp + 0.4}', '-i', os.path.join(W, clips[c]),
             '-an', '-vf', vf, '-frames:v', str(nf), '-r', '25', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', out])
        got = int(run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                       'stream=nb_read_frames', '-of', 'csv=p=0', out]).strip())
        assert got == nf, f'segment {i}: got {got} frames, expected {nf} (source too short at this speed?)'
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
        outs = list(ex.map(rseg, range(len(segs))))
    open(W + 'segs.txt', 'w').write(''.join(f"file '{o}'\n" for o in outs))
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', W + 'segs.txt', '-c', 'copy', W + 'base.mp4'])

    # ---- captions ----------------------------------------------------------------
    words = json.load(open(words_file))['words']    # [[word, start, end], ...]
    cap = []
    for k, (w, s, e) in enumerate(words):
        txt = w.upper()
        txt = txt.rstrip('.,') if k < len(words) - 1 else txt
        txt = txt.replace(',', '').replace("'", '\u2019')
        txt = txt.replace('\\', '').replace(':', '\\:').replace('%', '\\%')
        end = words[k + 1][1] if k + 1 < len(words) else DUR
        cap.append((txt, s, end))
    from PIL import ImageFont
    F = ImageFont.truetype(font, 93)

    def fs(txt):
        w = F.getlength(txt.replace('\\', ''))
        return 93 if w <= 960 else int(93 * 960 / w)

    def dt(txt, s, e, color, dy):
        return (f"drawtext=fontfile='{font}':text='{txt}':fontsize={fs(txt)}:fontcolor={color}:borderw=1:bordercolor={color}:"
                f"x=(w-text_w)/2+{dy * 0.6:.0f}:y={Y + dy}:enable='gte(t,{s:.2f})*lt(t,{e:.2f})'")

    sh = ','.join(dt(t_, s, e, 'black', 4) for t_, s, e in cap)
    wh = ','.join(dt(t_, s, e, 'white', 0) for t_, s, e in cap)

    # ---- pass 2: captions + watermark + audio -------------------------------------
    inputs = ['-i', W + 'base.mp4']
    if wm:
        inputs += ['-loop', '1', '-i', wm]
    inputs += ['-i', vo]
    ai = 2 if wm else 1
    vchain = (f"color=c=black@0:s=1080x1920:r=25:d={DUR},format=rgba,{sh},gblur=sigma=6,colorchannelmixer=aa=1.6[sh];"
              f"[0:v][sh]overlay=format=auto[b1];[b1]{wh}[b2];")
    vchain += (f"[b2][1:v]overlay={wm_x}:{wm_y}:format=auto,format=yuv420p[v];" if wm else "[b2]format=yuv420p[v];")
    n = len(CUTS)
    achain = f"[{ai}:a]aresample=44100,apad=whole_dur={DUR}[vo];"
    if n:
        achain += ("aevalsrc='0.9*sin(2*PI*(70-35*t)*t)*exp(-5*t)+0.15*(random(0)-0.5)*exp(-9*t)':s=44100:d=0.9,lowpass=f=900[boom];"
                   f"[boom]asplit={n}" + ''.join(f'[sx{i}]' for i in range(n)) + ";"
                   + ''.join(f"[sx{i}]adelay={int(t_ * 1000)}|{int(t_ * 1000)},volume=0.35[d{i}];" for i, t_ in enumerate(CUTS))
                   + "[vo]" + ''.join(f'[d{i}]' for i in range(n)) + f"amix=inputs={n + 1}:normalize=0:duration=first,")
    else:
        achain += "[vo]"
    achain += ("loudnorm=I=-14:TP=-1.5:LRA=11,volume=3.8dB,aresample=176400,"
               "alimiter=limit=0.84:attack=3:release=60:level=disabled,aresample=44100[a]")
    open(W + 'fc2.txt', 'w').write(vchain + achain)
    run(['ffmpeg', '-y', '-hide_banner', *inputs, '-filter_complex_script', W + 'fc2.txt', '-map', '[v]', '-map', '[a]',
         '-t', f'{DUR}', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-profile:v', 'high', '-r', '25',
         '-b:v', '8M', '-maxrate', '10M', '-bufsize', '16M', '-c:a', 'aac', '-b:a', '192k', '-ac', '2',
         '-movflags', '+faststart', OUT])
    print('ok', OUT)


if __name__ == '__main__':
    main()
