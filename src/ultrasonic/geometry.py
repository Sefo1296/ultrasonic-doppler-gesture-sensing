"""Experimental local velocity from measured 3D geometry, in metres."""

import numpy as np


def velocity(speakers, mics, hand, frequencies, shifts, weights, max_condition=15, max_rms=5):
    p = np.asarray(hand, float)

    def unit(origins):
        d = p - np.asarray(origins, float)
        length = np.linalg.norm(d, axis=1)
        if np.any(length < 0.01):
            raise ValueError("Reference too close to transducer")
        return d / length[:, None]

    freq = np.asarray(frequencies, float)
    w = np.asarray(weights, float)
    b = np.asarray(shifts, float)
    if (
        p.shape != (3,)
        or np.any(w <= 0)
        or np.any(freq <= 0)
        or not np.isfinite([freq, w, b]).all()
    ):
        raise ValueError("Invalid geometry, shifts or weights")
    A = -freq[:, None] / 343 * (unit(speakers) + unit(mics))[:, :2]
    v, _, rank, s = np.linalg.lstsq(A * np.sqrt(w[:, None]), b * np.sqrt(w), rcond=None)
    rms = np.sqrt(np.average((A @ v - b) ** 2, weights=w))
    if rank < 2 or s[0] / s[-1] > max_condition or rms > max_rms:
        raise ValueError("Unobservable or inconsistent reference geometry")
    return dict(
        vx=float(v[0]),
        vy=float(v[1]),
        rank=int(rank),
        singular=s.tolist(),
        condition=float(s[0] / s[-1]),
        residual_hz=float(rms),
    )
