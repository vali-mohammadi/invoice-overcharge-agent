"""Measure, from the stereo recording, how long the caller waits for each answer.
Left channel = caller, right = agent. A gap = end of a caller utterance to the start of the agent's next speech.
Run:  .venv-voice/bin/python voice/gaps.py <call folder>"""
import sys, wave, json, numpy as np
from pathlib import Path
d = Path(sys.argv[1]); w = wave.open(str(d / 'call-stereo.wav')); sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(float)
hop = sr // 50
def islands(x, thr, min_gap=0.7):
    e = np.sqrt((x[:len(x) // hop * hop].reshape(-1, hop) ** 2).mean(1)); on = e > thr; out = []; start = None; last = None
    for i, v in enumerate(on):
        if v:
            if start is None: start = i
            last = i
        elif start is not None and (i - last) * hop / sr > min_gap: out.append((start * hop / sr, (last + 1) * hop / sr)); start = None
    if start is not None: out.append((start * hop / sr, (last + 1) * hop / sr))
    return [(s, e) for s, e in out if e - s > 0.3]
hold = [json.loads(l) for l in (d / 'call.jsonl').read_text().splitlines() if '"hold_music"' in l]
h0, h1 = (hold[0]['t'], hold[-1]['t']) if len(hold) >= 2 else (1e9, 1e9)
caller = islands(a[:, 0], 250); agent = [(s, e) for s, e in islands(a[:, 1], 900) ]      # 900: above the hold music level
print('caller utterances:', [(round(s, 1), round(e, 1)) for s, e in caller]); print('agent speech     :', [(round(s, 1), round(e, 1)) for s, e in agent])
for s, e in caller:
    nxt = next((x for x in agent if x[0] > e - 0.2), None)
    if nxt: print(f'caller stops {e:6.1f}s -> agent starts {nxt[0]:6.1f}s   wait {nxt[0] - e:5.1f}s' + ('   (includes the hold)' if e < h1 and nxt[0] > h0 + 5 else ''))
print(f'hold music {h0:.1f}s to {h1:.1f}s; agent speaks again at', next((round(x[0], 1) for x in agent if x[0] > h1), None))
