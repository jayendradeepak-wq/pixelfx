#!/usr/bin/env python3
"""EXAMPLE ONLY - burned-in caption removal + duplicate-frame removal, written for ONE specific clip
(720x1280, 30 fps, captions at known places). Every box, colour range and time below must be re-measured
for any other clip. Always try CROPPING first (zoom in the plan); skip shots with text if you can;
paint out only when every shot has the text, and tell the user it was painted out.

Steps it shows:
 1. Load frames into F.npy (numpy BGR array):  see load_frames() below.
 2. Detect a duplicated frame every 6th frame (25 fps footage padded to 30 fps) from per-phase frame
    differences and drop it -> smoother motion. Only do this when one phase's median is clearly near 0.
 3. Build a mask of static white text (low-percentile of min-channel over many frames) inside a box,
    plus yellow highlighted words found by HSV range, and inpaint them, then soften the patch.
 4. Write clean.mp4 at 25 fps; use it as a clip in plan.json.
Needs: pip install opencv-python-headless numpy
"""
import cv2, numpy as np, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

def load_frames(path, limit=100000):
    c = cv2.VideoCapture(path); F = []
    while len(F) < limit:
        r, f = c.read()
        if not r: break
        F.append(f)
    np.save('F.npy', np.array(F))

if len(sys.argv) > 1: load_frames(sys.argv[1])
F = np.load('F.npy', mmap_mode='r'); n = len(F); H, Wd = F.shape[1:3]
d = np.array([0] + [np.abs(F[i][::4, ::4].astype(int) - F[i - 1][::4, ::4]).mean() for i in range(1, n)])
print('phase medians', [round(float(np.median(d[p::6])), 2) for p in range(6)])
ph = int(np.argmin([np.median(d[p::6]) for p in range(6)]))
keep = [i for i in range(n) if i % 6 != ph]          # remove this line's filter if there are no duplicates
m = np.stack([F[i].min(axis=2) for i in range(2, min(125, n), 3)])
st = np.percentile(m, 10, axis=0)
box = np.zeros((H, Wd), np.uint8); box[570:640, 110:600] = 1          # <-- where the static caption sits (re-measure)
white = cv2.dilate(((st > 105) & (box > 0)).astype(np.uint8), np.ones((5, 5), np.uint8))

def job(i):
    f = F[i].copy(); t = i / 30; M = np.zeros((H, Wd), np.uint8)
    if t < 4.36: M |= white                                           # <-- while the static caption is on screen
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    y = cv2.inRange(hsv, (19, 120, 120), (34, 255, 255))              # <-- yellow highlighted words
    b = np.zeros_like(y)
    if t < 5.9: b[612:668, 250:470] = 255                             # <-- where/when they appear
    if t > 5.6: b[895:950, 250:470] = 255
    y &= b
    y = cv2.morphologyEx(y, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    if (y > 0).sum() > 60:
        M |= (cv2.dilate(y, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0).astype(np.uint8)
    if M.any():
        g = cv2.inpaint(f, M, 4, cv2.INPAINT_NS); b2 = cv2.GaussianBlur(g, (0, 0), 2.2)
        w = cv2.GaussianBlur(M.astype(np.float32), (0, 0), 1.2)[..., None].clip(0, 1) * .6
        f = (g * (1 - w) + b2 * w).astype(np.uint8)
    return f

p = subprocess.Popen(f'ffmpeg -y -v error -f rawvideo -pix_fmt bgr24 -s {Wd}x{H} -r 25 -i - -c:v libx264 -crf 10 -preset fast -pix_fmt yuv420p clean.mp4'.split(), stdin=subprocess.PIPE)
with ThreadPoolExecutor(4) as ex:
    for f in ex.map(job, keep): p.stdin.write(f.tobytes())
p.stdin.close(); p.wait(); print(len(keep), 'frames -> clean.mp4')
