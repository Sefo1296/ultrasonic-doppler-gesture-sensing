"""Analytic test fixture only. Never a training source."""

import numpy as np

from . import FS, TONES


def synth(gestures=(), seconds=5, noise=0.0002, amplitude=0.035, seed=42, sweep=False):
    t = np.arange(round(FS * seconds)) / FS
    data = np.random.default_rng(seed).normal(0, noise, (len(t), 4))
    for j, f in enumerate(TONES):
        phase = np.arange(4) * (0.6 + j * 0.9)
        data += amplitude * np.sin(2 * np.pi * f * t[:, None] + phase)
        for start, span, left, right in gestures:
            active = (t >= start) & (t < start + span)
            u = t[active] - start
            ramp = np.clip(np.minimum(u, span - u) / 0.055, 0, 1)
            shift = (left, right)[j]
            travel = u
            if sweep and abs(shift) > 15:
                # Integrate a smooth velocity envelope to obtain continuous phase.
                travel = 0.68 * u - 0.32 * span * np.sin(2 * np.pi * u / span) / (2 * np.pi)
            data[active] += (
                0.48
                * amplitude
                * ramp[:, None]
                * np.sin(2 * np.pi * (f * u + shift * travel)[:, None] + phase + 0.7)
            )
    return data.astype("float32")


def demo():
    return synth(
        [(2.1, 0.85, 35, -32), (4.1, 0.92, -42, 48), (6.2, 1.25, 11, 12), (8.8, 0.68, -85, -78)],
        seconds=11,
        sweep=True,
    )
