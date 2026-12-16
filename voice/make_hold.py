"""Hold music made here from scratch (no licence question): a soft electric-piano loop, 24 kHz mono, loops cleanly.
Run:  .venv-voice/bin/python voice/make_hold.py"""
import wave, numpy as np
from pathlib import Path
SR = 24000; BPM = 84; beat = 60 / BPM; bars = [(0, 4, 7, 11), (9, 0, 4, 7), (5, 9, 0, 4), (7, 11, 2, 5)]   # Cmaj7 Am7 Fmaj7 G7 (semitones from C)
total = int(len(bars) * 4 * beat * SR); out = np.zeros(total + SR * 3)
def note(semi, octave, start, dur, vol):
    f = 261.63 * 2 ** (semi / 12) * 2 ** octave; n = int(dur * SR); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6) + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 9)
    env = (1 - np.exp(-t * 200)) * np.exp(-t * 2.2); i = int(start * SR); out[i:i + n] += vol * tone * env
for b, chord in enumerate(bars):
    t0 = b * 4 * beat
    note(chord[0], -2, t0, 4 * beat, 0.5)                                            # bass
    for k, step in enumerate([0, 1, 2, 3, 2, 1, 2, 3]):                              # arpeggio in eighths
        note(chord[step], 0 if chord[step] >= chord[0] else 1, t0 + k * beat / 2, 1.6, 0.32)
    note(chord[2], 1, t0 + 2 * beat, 2.2, 0.16)                                      # a high note that sings
out[:SR * 3] += out[total:total + SR * 3]; out = out[:total]                         # fold the tail back so the loop has no seam
out = out / np.abs(out).max() * 0.6
with wave.open(str(Path(__file__).with_name('hold.wav')), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
print('hold.wav', round(total / SR, 1), 's')
