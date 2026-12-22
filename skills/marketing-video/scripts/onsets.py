#!/usr/bin/env python3
"""Report where a sound starts near each given frame, to check sounds land on the intended frames.
   python3 onsets.py public/audio/sfx.wav 240 270 390 [--fps 60]
Use it on the sfx stem: the music stem has a continuous pad, so its onsets are not meaningful."""
import sys, wave
import numpy as np
args = sys.argv[1:]
fps = 60
if '--fps' in args:
    i = args.index('--fps'); fps = int(args[i + 1]); del args[i:i + 2]
path, frames = args[0], [float(f) for f in args[1:]]
w = wave.open(path); sr = w.getframerate()
d = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, w.getnchannels()).astype(float).mean(1)
for f in frames:
    t = f / fps
    a, b = int(max(0, t - 0.1) * sr), int((t + 0.25) * sr)
    env = np.convolve(np.abs(d[a:b]), np.ones(48) / 48, 'same')
    on = (np.argmax(env > env.max() * 0.3) + a) / sr
    print(f'frame {f:g}: expected {t:.3f}s, onset {on:.3f}s, diff {(on - t) * 1000:+.1f} ms')
