"""Phase coherent 48 kHz stereo-carrier channelizer and short-time estimates."""

import numpy as np

from . import FS, TONES

HOP = 1536
DT = HOP / FS
N = 256
F = np.fft.fftfreq(512, 0.001)
BINS = np.flatnonzero((np.abs(F) >= 7.8) & (np.abs(F) <= 220))
OFFSETS = F[BINS]
WIN = np.hanning(192)
MIX = np.exp(-2j * np.pi * np.outer(np.arange(192), TONES) / FS) * WIN[:, None] / WIN.sum()
PHASE = np.ones((32, 2))
PHASE[1::2, 0] = -1


def down(block):
    # Exactly one hop plus 144 previous samples. 4 ms FIR, 1 kHz complex baseband.
    x = np.lib.stride_tricks.sliding_window_view(block, 192, axis=0)[::48]
    return (x.reshape(-1, 192) @ MIX).reshape(32, 4, 2) * PHASE[:, None, :]


def spectrum(iq, n=N):
    w = np.hanning(n)[:, None, None]
    x = iq[-n:]
    dc = (x * w).sum(0) / w.sum()
    z = np.fft.fft((x - dc) * w, 512, axis=0) / w.sum()
    return np.abs(z[BINS].transpose(1, 2, 0)) ** 2, np.abs(dc) ** 2


def centers(iq):
    # Estimate small residual offsets from the phase slope of adjacent 32 ms averages.
    q = iq.reshape(-1, 32, 4, 2).mean(1)
    return np.median(np.angle(q[1:] * q[:-1].conj()), axis=0) / (2 * np.pi * DT)


def interpolate(power):
    k = np.argmax(power, axis=-1)
    p = np.log(power + 1e-24)
    a, b, c = (
        np.take_along_axis(p, np.clip(k + i, 0, len(BINS) - 1)[..., None], axis=-1)[..., 0]
        for i in (-1, 0, 1)
    )
    step = np.where(
        np.isin(k, [0, len(BINS) - 1, len(BINS) // 2 - 1, len(BINS) // 2]),
        0,
        np.clip(0.5 * (a - c) / np.minimum(a - 2 * b + c, -1e-10), -0.5, 0.5),
    )
    return OFFSETS[k] + step * 1000 / 512


def phase_rate(iq, center):
    """Difference 16 ms averages to cancel static leakage before lag-one phase."""
    # Mixing a nonzero stationary offset down prevents drift leaking into the difference.
    x = iq.reshape(16, 16, 4, 2).mean(1)
    x *= np.exp(-2j * np.pi * 0.016 * np.arange(16)[:, None, None] * center)
    delta = np.diff(x, axis=0)
    lag = (delta[1:] * delta[:-1].conj()).mean(0)
    power = abs(delta) ** 2
    coherence = abs(lag) / (0.5 * (power[1:] + power[:-1]).mean(0) + 1e-24)
    return np.angle(lag) / (2 * np.pi * 0.016), coherence, power.mean(0)
