#!/usr/bin/env python3
"""Forced alignment: exact start/end time of every word of the KNOWN script in the voiceover.

Usage:
    ffmpeg -y -i vo.mp3 -ac 1 -ar 16000 -f s16le vo.raw
    python3 fa.py vo.raw "<exact script text>" words.json

Needs: pip install pocketsphinx numpy   (optional backup: pip install faster-whisper)
If it prints "MISSING <word>", add that word to `extra` below in ARPAbet phonemes and run again.
Output words.json: {"words": [["This", 0.00, 0.26], ["clothing", 0.26, 0.75], ...]}
"""
import sys, json, re, unicodedata
from pocketsphinx import Decoder
raw, script, out = sys.argv[1], sys.argv[2], sys.argv[3]
orig = script.split()
toks = []
for w in [re.sub(r'^3[dD]\b', 'three-d', x) for x in orig]:
    t = re.sub(r"[^a-z'\-]", "", unicodedata.normalize("NFKD", w.lower()).encode("ascii", "ignore").decode())
    t = {'t-shirt': 'tshirt', 't-shirts': 'tshirts', 'colourful': 'colorful'}.get(t, t)
    toks.append(t)
# words the dictionary doesn't know (ARPAbet)
extra = {'impact-resistant': 'IH M P AE K T R IH Z IH S T AH N T', 'high-pressure': 'HH AY P R EH SH ER', "couples'": 'K AH P AH L Z',
 'real-world': 'R IY L W ER L D', 'personalized': 'P ER S AH N AH L AY Z D', 'realistic-looking': 'R IY AH L IH S T IH K L UH K IH NG',
 'collectibles': 'K AH L EH K T AH B AH L Z', 'chatgpt': 'CH AE T JH IY P IY T IY', 'built-in': 'B IH L T IH N',
 'ai-generated': 'EY AY JH EH N ER EY T IH D', 'ai': 'EY AY', 'café': 'K AH F EY', 'scotland': 'S K AA T L AH N D',
 'colourful': 'K AH L ER F AH L', 'self-inflating': 'S EH L F IH N F L EY T IH NG', 'easy-to-carry': 'IY Z IY T UW K AE R IY',
 'full-size': 'F UH L S AY Z', 'rc': 'AA R S IY', 'racetrack': 'R EY S T R AE K', 'cafes': 'K AE F EY Z', 'jamon': 'HH AH M OW N',
 'tshirt': 'T IY SH ER T', 'tshirts': 'T IY SH ER T S', 'cement-based': 'S IH M EH N T B EY S T', 'countertops': 'K AW N T ER T AA P S',
 'expensive-looking': 'IH K S P EH N S IH V L UH K IH NG', 'stone-style': 'S T OW N S T AY L', 'puff-printing': 'P AH F P R IH N T IH NG',
 'streetwear': 'S T R IY T W EH R', 'three-d': 'TH R IY D IY', 't-shirt': 'T IY SH ER T', 'hoodies': 'HH UH D IY Z',
 'anti-pinch': 'AE N T IY P IH N CH', 'infuser': 'IH N F Y UW Z ER', 'strainers': 'S T R EY N ER Z', 'teacups': 'T IY K AH P S',
 'teacup': 'T IY K AH P', 'immersive': 'IH M ER S IH V', 'hand-cranked': 'HH AE N D K R AE NG K T',
 'briquette-making': 'B R IH K EH T M EY K IH NG', 'one-of-a-kind': 'W AH N AH V AH K AY N D', 'polishes': 'P AA L IH SH IH Z',
 'graffiti-covered': 'G R AH F IY T IY K AH V ER D', 'high-value': 'HH AY V AE L Y UW', 'handwashing': 'HH AE N D W AA SH IH NG',
 'flavours': 'F L EY V ER Z', 'flavoured': 'F L EY V ER D'}
import numpy as np


def try_pocketsphinx():
    dec = Decoder(samprate=16000, bestpath=False)
    missing = False
    for t in set(toks):
        if dec.lookup_word(t) is None:
            if t in extra: dec.add_word(t, extra[t], False)
            else: print('MISSING', t, '(add it to `extra` in ARPAbet for best results)'); missing = True
    if missing: return None
    dec.set_align_text(' '.join(toks))
    dec.start_utt(); dec.process_raw(open(raw, 'rb').read(), full_utt=True); dec.end_utt()
    seg = dec.seg()
    if seg is None: return None
    out = [(re.sub(r'\(\d+\)', '', s.word), s.start_frame / 100, (s.end_frame + 1) / 100) for s in seg
           if s.word not in ('<s>', '</s>', '<sil>', '(NULL)')]
    return out if [w for w, _, _ in out] == toks else None


def try_whisper():
    """Backup 1: faster-whisper word timestamps, matched to the script words."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    import difflib
    pcm = np.frombuffer(open(raw, 'rb').read(), np.int16).astype(np.float32) / 32768
    model = WhisperModel('small.en', compute_type='int8')
    segs, _ = model.transcribe(pcm, word_timestamps=True, language='en')
    hw = [(re.sub(r"[^a-z']", '', w.word.lower()), w.start, w.end) for s in segs for w in s.words]
    a = [re.sub(r"[^a-z']", '', t) for t in toks]; b = [h[0] for h in hw]
    times = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size): times[blk.a + k] = hw[blk.b + k][1:]
    known = [i for i, t in enumerate(times) if t]
    if len(known) < 0.6 * len(toks): return None
    for i in range(len(toks)):              # fill unmatched words by interpolating between neighbours
        if times[i] is None:
            p = max([k for k in known if k < i], default=None); n = min([k for k in known if k > i], default=None)
            st = times[p][1] if p is not None else 0.0
            en = times[n][0] if n is not None else st + 0.4
            gap_words = (n if n is not None else len(toks)) - (p if p is not None else -1) - 1
            idx = i - (p if p is not None else -1) - 1
            d = (en - st) / max(gap_words, 1); times[i] = (st + idx * d, st + (idx + 1) * d)
    return [(toks[i], float(times[i][0]), float(times[i][1])) for i in range(len(toks))]


def fallback_pauses():
    """Backup 2 (APPROXIMATE): find speech vs. pauses, spread words over the speech by length,
    and snap punctuation to the real pauses. Check the result by ear/eye."""
    pcm = np.frombuffer(open(raw, 'rb').read(), np.int16).astype(np.float32)
    hop = 160; n = len(pcm) // hop
    rms = np.sqrt((pcm[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-9)
    db = 20 * np.log10(rms / (rms.max() + 1e-9))
    sp = db > max(np.percentile(db, 20) + 12, -40)
    # close tiny gaps (<0.10 s) inside words
    i = 0
    while i < n:
        if not sp[i]:
            j = i
            while j < n and not sp[j]: j += 1
            if j - i < 10 and i > 0 and j < n: sp[i:j] = True
            i = j
        else: i += 1
    runs = []; i = 0
    while i < n:
        if sp[i]:
            j = i
            while j < n and sp[j]: j += 1
            runs.append([i / 100, j / 100]); i = j
        else: i += 1
    # split the script into phrases at punctuation; pin phrase breaks to the longest pauses in the audio
    phrases = [[]]
    for k, o in enumerate(orig):
        phrases[-1].append(k)
        if re.search(r'[.,!?;:]$', o) and k < len(orig) - 1: phrases.append([])
    gaps = sorted(((runs[i + 1][0] - runs[i][1], i) for i in range(len(runs) - 1)), reverse=True)
    brk = sorted(i for _, i in gaps[:len(phrases) - 1])
    # speech span of each phrase = runs between chosen breaks
    bounds = [0] + [i + 1 for i in brk] + [len(runs)]
    res = []
    for ph, (r0, r1) in zip(phrases, zip(bounds[:-1], bounds[1:])):
        rr = runs[r0:r1] or [[runs[-1][1], runs[-1][1] + 0.3]]
        tot = sum(y - x for x, y in rr)
        wts = [max(len(re.sub(r'[^a-z]', '', toks[k])), 1) + 1 for k in ph]; Wt = sum(wts)
        def at(x):
            for x0, x1 in rr:
                if x <= x1 - x0 + 1e-9: return x0 + x
                x -= x1 - x0
            return rr[-1][1]
        acc = 0
        for k, w in zip(ph, wts):
            s0 = at(acc / Wt * tot); acc += w; e0 = at(acc / Wt * tot)
            res.append((toks[k], round(s0, 2), round(e0, 2)))
    print('WARNING: approximate word times (no aligner worked). Check captions/cuts by eye.')
    return res


segs = try_pocketsphinx()
how = 'pocketsphinx'
if segs is None:
    print('pocketsphinx alignment failed; trying faster-whisper...')
    segs = try_whisper(); how = 'faster-whisper'
if segs is None:
    print('faster-whisper not available or failed; using pause-based approximation.')
    segs = fallback_pauses(); how = 'approximate'
print('method:', how)
print(len(segs), 'aligned of', len(toks))
res = [[o, a, b] for o, (w, a, b) in zip(orig, segs)]
for r in res: print('%-14s %.2f %.2f' % tuple(r))
# pauses: gap between one word's end and the next word's start (candidates for cuts + boom)
print('\nPauses >= 0.16 s (boom/cut candidates = next word start - 0.04):')
for k in range(len(res) - 1):
    gap = res[k + 1][1] - res[k][2]
    if gap >= 0.16: print(f'  after "{res[k][0]}"  gap {gap:.2f}s  -> cut {res[k+1][1]-0.04:.2f}')
json.dump({'words': res}, open(out, 'w'))
