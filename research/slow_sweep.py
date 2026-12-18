"""Known shifts on generated stereo carriers. No fitting or device access."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from ultrasonic import RUNS, TONES
from ultrasonic.dsp import analyze, outcome, radial
from ultrasonic.models import load
from ultrasonic.synthetic import synth
from ultrasonic.data import table


def sweep(folder):
    model = load("event_weak68_RF")
    rows = []
    for level in (1, 0.25):
        for hz in (0, 1, 2, 3, 4, 5, 5.5, 6, 7, 8, 10, 15, 30, 65, 125):
            for sign in (1, -1) if hz else (1,):
                shift = sign * hz
                expected = ("TOWARD" if sign > 0 else "AWAY") if hz else "IDLE"
                quiet = synth(seconds=6, seed=712)
                x = synth([(2, 3, shift, shift)], seconds=6, seed=712)
                ev, fr = analyze(quiet + level * (x - quiet), model=model)
                steady = [
                    f.speed
                    for f in fr
                    if 2.4 < f.t < 4.6 and f.state == "ACTIVE" and f.speed is not None
                ]
                speed = float(np.median(steady)) if steady else None
                rows.append(
                    dict(
                        reflection_ratio=level * 0.48,
                        hz=shift,
                        expected=expected,
                        label=outcome(ev, fr),
                        events=len(ev),
                        reference_mps=abs(radial(shift, TONES[0])),
                        median_mps=speed,
                        valid_steady_frames=len(steady),
                        estimated_m=ev[0].displacement if len(ev) == 1 else None,
                        carrier=ev[0].carrier if len(ev) == 1 else None,
                        active_s=ev[0].active_s if len(ev) == 1 else None,
                    )
                )
    table(folder / "sweep.csv", rows)
    for ratio in (0.48, 0.12):
        for low, high in [(0, 0), (1, 3), (4, 8), (10, 125)]:
            sample = [
                r for r in rows if r["reflection_ratio"] == ratio and low <= abs(r["hz"]) <= high
            ]
            errors = [
                abs(r["median_mps"] - r["reference_mps"])
                for r in sample
                if r["median_mps"] is not None
            ]
            print(
                ratio,
                low,
                high,
                sum(r["expected"] == r["label"] for r in sample),
                "/",
                len(sample),
                "speed n",
                len(errors),
                "MAE",
                np.mean(errors) if errors else "n/a",
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=RUNS / "slow")
    sweep(p.parse_args().output)
