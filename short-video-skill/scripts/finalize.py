#!/usr/bin/env python3
"""Final loudness step: measure the build, then set integrated loudness to -12.7 LUFS.

Usage: python3 finalize.py final_build.mp4 NAME_final.mp4 [target_lufs]
"""
import re, subprocess, sys
src, dst = sys.argv[1], sys.argv[2]
target = float(sys.argv[3]) if len(sys.argv) > 3 else -12.7
def measure(f):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind('Summary:'):]
    I = float(re.search(r'I:\s+(-?[\d.]+) LUFS', tail).group(1))
    pk = re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail)
    return I, float(pk.group(1)) if pk else None
I, pk = measure(src)
gain = round(target - I, 2)
print(f'build: {I} LUFS, peak {pk} dBFS -> applying {gain:+} dB')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-map', '0:v', '-map', '0:a', '-c:v', 'copy',
                '-af', f'volume={gain}dB', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', dst], check=True)
I2, pk2 = measure(dst)
n = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                    'stream=nb_read_frames,width,height', '-of', 'csv=p=0', dst], capture_output=True, text=True).stdout.strip()
print(f'final: {I2} LUFS, peak {pk2} dBFS, video {n}  ->  {dst}')
if pk2 is not None and pk2 > -1.0: print('WARNING: peak above -1 dBFS; lower the gain slightly.')
