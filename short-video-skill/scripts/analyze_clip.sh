#!/usr/bin/env bash
# Look at a source clip before editing.
# usage: analyze_clip.sh c1.mp4 [fps_for_sheet=4] [scene_threshold=0.08]
#   -> prints size/fps/duration, source scene cuts (time(score)), and writes c1_sheet*.png contact sheets
# Use threshold 0.035-0.045 for timelapse / jump-cut clips.
set -e
C=$1; FPS=${2:-4}; TH=${3:-0.08}; N=$(basename "$C" .mp4)
FONT=${FONT:-$(dirname "$0")/../assets/BowlbyOne.ttf}
ffprobe -v error -select_streams v -show_entries stream=width,height,r_frame_rate,duration -of csv=p=0 "$C"
echo "scene cuts:"; ffmpeg -hide_banner -i "$C" -vf "scale=180:-2,select='gt(scene,$TH)',metadata=print:file=-" -an -f null - 2>/dev/null \
 | awk '/pts_time/{split($0,a,"pts_time:");t=a[2]} /scene_score/{split($0,b,"=");printf "%.2f(%.2f) ",t,b[2]}'; echo
ffmpeg -y -v error -i "$C" -vf "fps=$FPS,scale=200:-2,drawtext=fontfile=$FONT:text='$N %{pts\:hms}':fontsize=14:fontcolor=yellow:x=3:y=3,tile=12x5" ${N}_sheet%d.png
ls ${N}_sheet*.png
