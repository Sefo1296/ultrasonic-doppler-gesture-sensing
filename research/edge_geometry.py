"""Illustrative bistatic geometry. Uses assumed coordinates, never a device calibration."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from ultrasonic import RUNS, TONES
from ultrasonic.data import table
from ultrasonic.geometry import velocity
from ultrasonic.dsp import DIRECTIONS


def simulate():
    speakers = np.array([[-0.15, 0.0, 0.0], [0.15, 0.0, 0.0]])
    mics = np.array([[0.0, -0.1, 0.15]] * 2)
    tones = np.array(TONES)
    rows = []
    for x in (-0.25, 0.0, 0.25):
        p = np.array([x, 0.12, 0.10])
        for name, v in [
            ("LEFT", [-0.2, 0, 0]),
            ("RIGHT", [0.2, 0, 0]),
            ("TOWARD", [0, -0.2, 0]),
            ("AWAY", [0, 0.2, 0]),
        ]:

            def distance(dt, p=p, v=v):
                q = p + dt * np.asarray(v)
                return np.linalg.norm(q - speakers, axis=1) + np.linalg.norm(q - mics, axis=1)

            shifts = -tones / 343 * (distance(0.0001) - distance(-0.0001)) / 0.0002
            recovered = velocity(speakers, mics, p, tones, shifts, [1, 1])
            rows.append(
                dict(
                    x_m=x,
                    actual=name,
                    left_hz=shifts[0],
                    right_hz=shifts[1],
                    signs_only=DIRECTIONS[tuple(shifts > 0)],
                    vx=recovered["vx"],
                    vy=recovered["vy"],
                    condition=recovered["condition"],
                )
            )
    return rows


if __name__ == "__main__":
    rows = simulate()
    table(RUNS / "geometry.csv", rows)
    for r in rows:
        print(r["x_m"], r["actual"], r["signs_only"], round(r["vx"], 3), round(r["vy"], 3))
