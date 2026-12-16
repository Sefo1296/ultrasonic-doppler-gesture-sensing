"""Offline ablation. Known movement, full post-GO context. Never a live score."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from scipy.signal import stft

from ultrasonic import FS, RUNS, TONES
from ultrasonic.data import records, table
from ultrasonic.dsp import DIRECTIONS

rows = []
for meta, x, _ in records(True):
    if meta["role"] != "main" or meta["label"] == "IDLE":
        continue
    f, t, z = stft(
        x[meta["go"] :], FS, nperseg=12288, noverlap=10240, axis=0, boundary=None, padded=False
    )
    p = (abs(z) ** 2).sum(-1)
    for lo in (8, 12, 15):
        b = np.array(
            [
                p[(f - k > lo) & (f - k <= 220)].sum(0) > p[(f - k < -lo) & (f - k >= -220)].sum(0)
                for k in TONES
            ]
        )
        for mic, signs in enumerate(b.T):
            label = meta["label"]
            rows.append(
                dict(
                    trial=meta["trial"],
                    label=label,
                    mic=mic,
                    low=lo,
                    prediction=DIRECTIONS[tuple(signs)],
                    left_sign_match=bool(signs[0] == (label in ("LEFT", "TOWARD"))),
                    right_sign_match=bool(signs[1] == (label in ("RIGHT", "TOWARD"))),
                )
            )
table(RUNS / "guided/sidebands.csv", rows)
for lo in (8, 12, 15):
    print(
        lo,
        [
            sum(r["prediction"] == r["label"] for r in rows if r["mic"] == m and r["low"] == lo)
            for m in range(4)
        ],
    )
