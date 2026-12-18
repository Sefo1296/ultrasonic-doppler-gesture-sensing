"""Analytic slow-motion regression and separate challenge profiles. Never consumes recordings or trains."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from ultrasonic import FS, TONES, RUNS
from ultrasonic.data import table
from ultrasonic.dsp import outcome, analyze
from ultrasonic.models import load


def reflection(rng, pair, ratio, noise=0.001, variation=0.20):
    t = np.arange(6 * FS) / FS
    u = np.clip((t - 2) / 3, 0, 1)
    window = np.clip(np.minimum(u, 1 - u) * 24, 0, 1)
    x = rng.normal(0, noise, (len(t), 4))
    for f, sign in zip(TONES, pair, strict=True):
        phase = 2 * np.pi * (f + rng.uniform(-0.35, 0.35)) * t[:, None]
        shift = sign * 0.05 * 2 * f / 343
        # Integrate sinusoidally varying radial-equivalent velocity.
        travel = 3 * (u + variation * np.sin(2 * np.pi * u) / (2 * np.pi))
        echo = 2 * np.pi * shift * travel[:, None]
        x += 0.028 * np.sin(phase + rng.uniform(-np.pi, np.pi, 4))
        if sign:
            x += (
                0.028
                * ratio
                * window[:, None]
                * np.sin(phase + echo + rng.uniform(-np.pi, np.pi, 4))
            )
    return x


def evaluate(name, seeds, ratios, noise, variation):
    rows = []
    model = load("event_weak68_RF")
    for seed in seeds:
        rng = np.random.default_rng(seed)
        for ratio in ratios:
            for label, pair in zip(
                ("IDLE", "LEFT", "RIGHT", "TOWARD", "AWAY"),
                [(0, 0), (1, -1), (-1, 1), (1, 1), (-1, -1)],
                strict=True,
            ):
                events, frames = analyze(
                    reflection(rng, pair, ratio, noise, variation), model=model
                )
                rows.append(
                    dict(
                        seed=seed,
                        ratio=ratio,
                        expected=label,
                        noise=noise,
                        variation=variation,
                        prediction=outcome(events, frames),
                        event_count=len(events),
                        model_vote=events[0].model_vote if len(events) == 1 else "",
                        decision=events[0].source if len(events) == 1 else "",
                        mean_mps=events[0].mean if len(events) == 1 else None,
                    )
                )
    table(RUNS / f"slow/{name}.csv", rows)
    for ratio in ratios:
        r = [v for v in rows if v["ratio"] == ratio and v["expected"] != "IDLE"]
        print(ratio, sum(v["prediction"] == v["expected"] for v in r), len(r))
    print("Idle events", sum(v["event_count"] for v in rows if v["expected"] == "IDLE"))


if __name__ == "__main__":
    evaluate("challenge", (221, 803, 1607), (0.06, 0.15, 0.32), 0.001, 0.2)
    evaluate("stress", (147, 481, 929), (0.035, 0.08, 0.2), 0.002, 0.3)
