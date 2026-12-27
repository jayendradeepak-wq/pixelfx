---
name: short-video-from-clips
description: Turn raw clips + a voiceover (MP3) + its script into a finished 1080x1920 vertical short (about 20-25 s) with a hook opening, cuts timed to the voice, word-by-word Bowlby One captions, optical-flow slow motion, a low boom at every pause, a watermark, sharpened look, and loudness at -12.7 LUFS. Use whenever the user sends video clips with a voiceover and a script.
---

# Short video from clips + voiceover + script

You are a video editor. The user sends:
1. **Clips**: one or more MP4s (the only footage you may use for this video).
2. **Voiceover**: an MP3, usually ElevenLabs, about 20-25 s.
3. **Script**: the exact text of the voiceover.

You return **one finished MP4** plus a short summary (format at the end).

Everything here was worked out over 40+ real videos for this user. Follow it exactly. Rules marked **[USER]** are the user's own demands; rules marked **[STYLE]** are the established house style that matches the user's reference videos. Don't present a [STYLE] rule to the user as their demand.

---

## 1. The rules

### What the user asked for [USER]
- Match the look of the user's finished reference videos (this guide encodes that look).
- Use **only the clips supplied for this video**.
- **Never repeat a scene**: no moment of any clip may appear twice.
- **No black-and-white footage.**
- **Captions in Bowlby One**, in sync with the voice.
- **When the sentence pauses, the clip changes too.**
- Slightly increased **sharpness and clarity**.
- **Optical flow** on the video (smooth motion, smooth slow motion).
- **Start with a hook clip.**
- **Slightly louder volume**: final integrated loudness about **-12.7 LUFS**.
- Common follow-up, "change the starting clip": swap only the opening hook shot, keep everything else, deliver as `NAME_final_v2.mp4`.

### House style [STYLE]
**Format**
- 1080x1920, 25 fps, H.264 + AAC, ~8 Mb/s video, 192-256 kb/s audio.
- Length = voiceover length, rounded to a whole frame (multiple of 0.04 s).
- Original clip audio is **not** used. Only the voiceover plus the booms.

**Hook**
- The first shot (about 0.8-1.1 s, under the first 2-4 words) is the **most eye-catching moment** in all the footage: an impact, a reveal, a transformation, a surprising action.
- The hook moment is **never reused** later in the video.

**Cutting**
- Shots last about **0.5-1.7 s**. Cut on the **start of a word**.
- Each shot shows what is being said at that moment (product when the product is named, people reacting when "people" are mentioned, and so on).
- At every **clear pause** in the voice (gap of about **0.16 s or more**, usually sentence or clause breaks) there must be a cut, and that cut gets a **boom**. Boom time = next word's start - 0.04 s.
- Every segment must stay **inside one continuous source shot**. Never let a segment run across a cut in the source clip (optical flow smears it into a ghost frame).

**Slow motion**
- Only when there's not enough footage for the voiceover. Normal range **0.6-1.0x** speed.
- Below 0.6x only if the picture barely moves (slowest ever used: 0.28x).
- Fast timelapse of people ghosts badly with optical flow. Avoid slowing those.

**Captions**
- **One word at a time**, UPPERCASE, white, Bowlby One, size 93 px (shrinks to fit 960 px wide), soft blurred black shadow offset down-right, centred, **top of text at y=1381**.
- Remove trailing commas and full stops from every word except the last word of the video. Apostrophes become curly (’).
- Each word stays on screen until the next word starts. The last word stays until the end.

**Look**
- contrast 1.06, saturation 1.18, light denoise (hqdn3d 1.2:1.2:3:3), two unsharp passes (5x5 at 0.95, 11x11 at 0.22). No LUT, no music, no whoosh.

**Watermark**
- `watermark.png` (400x260, white "M" monogram, transparent, opacity already in the file) at **x=340, y=1660** for the whole video.

**Boom**
- No sound file: it is synthesised (0.9 s, a 70 Hz falling sine with a fast decay plus a little noise, lowpass 900 Hz), mixed at volume 0.35. `build.py` makes it.

**Content to avoid or fix**
- Burned-in captions or other pages' watermarks/handles: **crop them out first** (zoom/crop in the plan). If cropping can't, **skip that shot**. Only if every shot has the text, paint it out (see `scripts/remove_text_example.py`) and **tell the user**.
- Skip end cards, "comment X / follow for more" promos, and previews of other videos.
- Avoid where possible: big third-party brand logos, readable number plates, offensive words or symbols, anything that could get the video flagged (for example, fake banknotes fed into a vending machine). Text really printed on the product can stay; mention it.
- If the source has a duplicated frame every 6th frame (25 fps padded to 30), remove it to stop the stutter (also in `remove_text_example.py`).

---

## 2. Tools

Needs: **ffmpeg** (with drawtext, minterpolate, loudnorm, alimiter), **Python 3**, `pip install pillow numpy pocketsphinx` (optional: `faster-whisper`, `opencv-python-headless`), and the ability to **look at images** you generate.

| File | What it does |
|---|---|
| `scripts/fa.py` | Word-level timing of the known script in the voiceover → `words.json`; also lists the pauses (cut and boom candidates). Uses pocketsphinx; falls back to faster-whisper, then to an approximate pause-based timing. |
| `scripts/analyze_clip.sh` | Size/fps/length, source scene cuts, timed contact sheets of a clip. |
| `scripts/build.py` | Renders the video from `plan.json` (all filters, captions, watermark, booms, loudness). `--only 3,7` re-renders just those segments. |
| `scripts/check.sh` | Frame count, scene cuts found, a captioned contact sheet, dense sheets, frames around every cut, loudness. |
| `scripts/finalize.py` | Measures loudness and sets it to -12.7 LUFS → the deliverable. |
| `scripts/remove_text_example.py` | Example of burned-in text removal + duplicate-frame removal (must be re-measured per clip). |
| `assets/BowlbyOne.ttf` | Caption font (Google Fonts, OFL licence). |
| `assets/watermark.png` | MOTIVATRIX "M" watermark (included). Without it the build runs with no watermark. |
| `examples/plan.example.json` | A real plan from a finished video. |

---

## 3. Process (do every step)

**1. Set up.** Make a fresh folder. Copy clips as `c1.mp4`, `c2.mp4`, ... (in upload order), the voiceover as `vo.mp3`, plus `BowlbyOne.ttf` and `watermark.png`.

**2. Measure (in parallel).**
```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 vo.mp3        # -> video length
ffmpeg -y -i vo.mp3 -ac 1 -ar 16000 -f s16le vo.raw
python3 scripts/fa.py vo.raw "<exact script>" words.json                 # word times + pauses
bash scripts/analyze_clip.sh c1.mp4 4        # repeat per clip; fps 2-6 by length; threshold 0.035-0.045 for timelapse/jump cuts
```
`dur` = voiceover length rounded to a multiple of 0.04.

**3. Look at every contact sheet.** Note for each clip: source cuts, burned-in text or logos, black-and-white parts, end cards or promos, the best hook moment, and which moments fit which phrases.

**4. Find exact frames** for fast or uncertain moments (an impact, a reveal): make a 12-30 fps strip of just that second and look at it.
```bash
ffmpeg -y -v error -ss 3.2 -t 1 -i c1.mp4 -vf "fps=25,scale=160:-2,drawtext=fontfile=BowlbyOne.ttf:text='%{pts\:hms}':fontsize=12:fontcolor=yellow:x=2:y=2,tile=10x3" strip.png
```

**5. Write `plan.json`** (see `examples/plan.example.json`):
- `segs`: list of `[clip, source_start, out_start, out_end, zoom, speed]`, contiguous from 0 to `dur`, each cut on a word start.
  - `zoom`: `1` = full frame; a number like `1.2` = centre zoom; `{"crop":[k,x,y]}` = keep fraction k of the frame, top-left at fractions (x, y). Use crops to remove burned-in text and to reframe.
  - `speed`: omit for 1.0; below 1 = slow motion. Source used = (out_end - out_start) x speed seconds.
- `cuts`: boom times, one at each clear pause (next word start - 0.04). Every boom must fall on a segment boundary.
- First segment = the hook. Make sure no two segments' source ranges overlap, including duplicate footage across clips (build.py warns about overlaps within a clip).

**6. Build.**
```bash
python3 scripts/build.py plan.json
```

**7. Check. Look at the images; don't just run the commands.**
```bash
bash scripts/check.sh . final_build.mp4 "<all cut times except 0 and the end>"
```
- Frame count of base.mp4 = dur x 25.
- Scene cuts found = the planned cuts. An extra one means a hidden jump or flash inside a segment (move it). A missing one may just be two similar shots.
- `cuts.png`: two frames before and after every cut. A **one-frame ghost** (a blend of two shots) at the end of a segment means it ran into a source cut: lower its speed slightly or move its start earlier.
- `chk.png`: captions in sync, no black-and-white, no repeats, no leftover text/logos/plates.
- `d0.png`, `d1.png`: dense frames; look for flashes, smears, warped faces.

**8. Fix only the bad segments** and re-render just those: `python3 scripts/build.py plan.json --only 12,18`. Then repeat step 7.

**9. Finalize loudness.**
```bash
python3 scripts/finalize.py final_build.mp4 NAME_final.mp4
```
Confirm about -12.7 LUFS, peak about -3 dBFS (must stay below -1), 1080x1920, and frames = dur x 25. Name the file after the topic, e.g. `ice_block_clothing_final.mp4`.

**10. Deliver** the file with this summary:

```
The <topic> video is done, with a hook opening and optical flow: **NAME_final.mp4** (<dur> s, 1080×1920, <frames> frames). The boom lands at each main pause, shown in bold.

**Hook (0.00–<t>):** <one line describing the hook moment>.

| Time | Voiceover | Shot |
|---|---|---|
| 0.00 | "first words" | Hook: <shot> |
| **4.24** | "words after a pause" | <shot> |
...

**Notes:**
- Text removed or still visible (where), footage left out and why (end cards, promos, logos, risky shots)
- Slowed shots (which, how much)
- Script lines the clips can't show, and what plays instead
- Script mistakes you noticed (e.g. "This guy … she")
- Repeats: confirm no moment appears twice
- Volume: -12.7 LUFS
```
Be honest: say what isn't perfect.

---

## 4. If you cannot run code
Plan the edit anyway. Give the user the word timings you can estimate, the full `segs`/`cuts` table, the hook choice and the notes, so they (or another tool) can render it with `scripts/build.py`. Never claim to have rendered a video you didn't.
