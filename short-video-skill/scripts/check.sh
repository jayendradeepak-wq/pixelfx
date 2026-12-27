#!/usr/bin/env bash
# Check a build.  usage: check.sh WORKDIR FINAL.mp4 "1.10 2.07 2.68 ..."   (all cut times, without 0 and the end)
# Writes in WORKDIR: chk.png (4 fps captioned sheet), d0.png d1.png (dense sheets of base.mp4), cuts.png (4 frames around every cut)
# Prints: frame count of base.mp4, scene cuts found in base.mp4 (compare with the plan), loudness.
set -e
cd "$1"; F=$2; CUTS=$3
FONT=${FONT:-$(cd "$(dirname "$0")" && pwd)/../assets/BowlbyOne.ttf}
echo -n "frames in base.mp4: "; ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames -of csv=p=0 base.mp4
echo -n "scene cuts in base.mp4: "; ffmpeg -hide_banner -i base.mp4 -vf "scale=360:-2,select='gt(scene,0.12)',showinfo" -f null - 2>&1 | grep -o "pts_time:[0-9.]*" | cut -d: -f2 | tr '\n' ' '; echo
ffmpeg -y -v error -i "$F" -vf "fps=4,scale=180:320,drawtext=fontfile=$FONT:text='%{pts\:hms}':fontsize=15:fontcolor=yellow:x=4:y=4,tile=12x8" -frames:v 1 chk.png
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 base.mp4); H=$(python3 -c "print($D/2)")
for k in 0 1; do ffmpeg -y -v error -ss $(python3 -c "print($k*$H)") -t $H -i base.mp4 -vf "fps=12.5,scale=120:-2,drawtext=fontfile=$FONT:text='%{pts\:hms}':fontsize=9:fontcolor=yellow:x=2:y=2,tile=18x9" -frames:v 1 d$k.png; done
if [ -n "$CUTS" ]; then
SEL=$(python3 -c "import sys;c=[float(x) for x in sys.argv[1].split()];print('+'.join(f'between(n,{round(x*25)-2},{round(x*25)+1})' for x in c))" "$CUTS")
ffmpeg -y -v error -i "$F" -vf "select='$SEL',scale=150:-2,tile=16x8" -fps_mode vfr -frames:v 1 cuts.png
fi
ffmpeg -hide_banner -nostats -i "$F" -af ebur128=peak=true -f null - 2>&1 | tail -14 | grep -E 'I:|Peak:'
echo "now LOOK at chk.png, d0.png, d1.png, cuts.png"
