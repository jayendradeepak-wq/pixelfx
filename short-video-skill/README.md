# Short-video skill (clips + voiceover + script → finished vertical video)

A portable copy of the workflow from the "Video analysis: clips, audio, text styling" session:
1080x1920 vertical shorts with a hook opening, cuts on the voice's pauses with a low boom,
word-by-word Bowlby One captions, optical-flow slow motion, a sharpened look, a watermark,
and loudness at -12.7 LUFS.

## What's inside
- `SKILL.md`: the rules, house style and step-by-step process (the "brain").
- `PROMPT.md`: the text to paste into a new chat or another AI, with this folder attached.
- `scripts/`: the real pipeline (build.py, fa.py, analyze_clip.sh, check.sh, finalize.py, remove_text_example.py).
- `assets/BowlbyOne.ttf`: caption font (SIL Open Font License, see OFL.txt).
- `assets/watermark.png`: your MOTIVATRIX "M" watermark (400x260, white, transparent), already included. Replace it to change the watermark.
- `examples/plan.example.json`: a real edit plan from a finished video.

## How to use it
| Where | How |
|---|---|
| **Claude (claude.ai / Claude app)** | Upload the zip as a skill (Settings → Capabilities → Skills), or attach it to a chat with the prompt from PROMPT.md. Code execution must be on. |
| **Claude Code** | Copy the folder to `~/.claude/skills/short-video-from-clips/`. It's picked up automatically. |
| **ChatGPT** | Attach the zip in a chat (or a Custom GPT's knowledge with Code Interpreter on) and paste PROMPT.md. |
| **Other AIs** | Any model that can run Python + ffmpeg on your files and look at images can follow it. Chat-only models can plan the edit but can't render it. |

## Requirements
ffmpeg (with drawtext, minterpolate, loudnorm, alimiter), Python 3, `pip install pillow numpy pocketsphinx`
(optional: `faster-whisper` as a backup aligner, `opencv-python-headless` for text removal).

## Quick test
```bash
python3 scripts/build.py examples/plan.example.json   # needs that video's c2.mp4, vo.mp3, words.json in examples/
```
