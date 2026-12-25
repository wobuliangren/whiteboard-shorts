#!/usr/bin/env python3
"""Self-synthesized sound effects (original code, GPL-3.0).

No audio samples: pencil scratch = filtered noise bursts, emphasis ding =
decaying sine partials. Generated at render time, mixed low under the voice.
Sleep mode: scratch only at very low level, no ding (or fully off).
"""
import array
import math
import random
import wave

SR = 48000


def synth_sfx(duration, scene_starts, draw_windows, ding=True, scratch=True,
              scratch_gain=0.05, ding_gain=0.10, seed=7):
    """Return int16 mono samples for the whole episode."""
    n = int(duration * SR)
    out = [0.0] * n
    rng = random.Random(seed)
    if scratch:
        for t0, t1 in draw_windows:
            a, b = int(t0 * SR), min(n, int(t1 * SR))
            lp = 0.0
            for i in range(a, b):
                # short strokes: amplitude modulated ~7 Hz like a moving pencil
                mod = 0.35 + 0.65 * abs(math.sin((i - a) / SR * math.pi * 7))
                white = rng.uniform(-1, 1)
                lp += 0.18 * (white - lp)          # low-pass -> paper scratch
                edge = min(1.0, (i - a) / (0.08 * SR), (b - i) / (0.08 * SR))
                out[i] += lp * scratch_gain * mod * max(0.0, edge)
    if ding:
        for t0 in scene_starts:
            a = int(t0 * SR)
            for i in range(a, min(n, a + int(0.9 * SR))):
                tt = (i - a) / SR
                env = math.exp(-tt * 5.5)
                out[i] += ding_gain * env * (math.sin(2 * math.pi * 1568 * tt)
                                              + 0.4 * math.sin(2 * math.pi * 2093 * tt))
    return [max(-32767, min(32767, int(v * 32767))) for v in out]


def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(array.array("h", samples).tobytes())
