"""Paired replay of 27 development trials for the final report (no training).

Requires the private November recordings and fitted event_weak68_RF. Writes
only aggregate statistics to stdout. Run from the project environment.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ultrasonic import FS, RUNS
from ultrasonic.data import records
from ultrasonic.dsp import Engine, outcome
from ultrasonic.models import load
from ultrasonic.spectral import HOP
from ultrasonic.train import summary


def replay(audio, model, gate):
    engine = Engine(model=model, gate_sample=gate)
    events, frames = [], []
    for offset in range(0, len(audio), HOP):
        ev, fr = engine.feed(audio[offset : offset + HOP], offset)
        events.extend(ev)
        frames.extend(fr)
    events.extend(engine.finish())
    if engine.gaps:
        raise RuntimeError("Discontinuous replay")
    return outcome(events, frames), [event.start * FS for event in events]


def compare():
    models = {"signal": None, "assisted": load("event_weak68_RF")}
    results = {}
    for mode in ("guided", "uncued"):
        predictions = {name: [] for name in models}
        early = Counter()
        labels = []
        for meta, audio, _ in records(True):
            if meta["role"] != "main":
                continue
            for name, model in models.items():
                predicted, starts = replay(audio, model, meta["go"] if mode == "guided" else 0)
                early[name] += sum(start < meta["go"] for start in starts)
                if predicted == "IDLE" and meta["label"] != "IDLE":
                    predicted = "MISS"
                predictions[name].append(predicted)
            labels.append(meta["label"])
        if Counter(labels) != Counter(LEFT=6, RIGHT=6, TOWARD=6, AWAY=6, IDLE=3):
            raise ValueError("Unexpected development cohort")
        results[mode] = {
            name: dict(summary(labels, pred), starts_before_cue=early[name])
            for name, pred in predictions.items()
        }
        pairs = Counter(
            (a == y, b == y)
            for y, a, b in zip(labels, predictions["signal"], predictions["assisted"], strict=True)
        )
        results[mode]["matches"] = dict(
            both=pairs[True, True], signal_only=pairs[True, False],
            assisted_only=pairs[False, True], neither=pairs[False, False],
        )
    return results


def comparison():
    """Copy aggregate counts only from the existing engine 1.1 evaluations."""
    fit = json.loads((RUNS / "fit/metrics.json").read_text())
    guided = json.loads((RUNS / "guided/metrics.json").read_text())
    keys = [f"{mode}_{schema}_{algorithm}"
            for mode in ("whole", "event")
            for schema in ("legacy68", "weak68", "multi136", "motion80")
            for algorithm in ("RF", "SVM", "LR")]
    extra = ["V2", "DSP", "mic0", "mic1", "mic2", "mic3", "strong", "weak", "window128", "window192"]
    if any(fit[k]["n"] != 50 for k in keys) or any(guided[k]["n"] != 27 for k in keys + extra):
        raise ValueError("Unexpected comparison cohort")
    return {
        "sessions_50": {k: fit[k]["correct"] for k in keys},
        "guided_27": {k: guided[k]["correct"] for k in keys + extra},
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison", action="store_true", help="Extract saved counts instead of replaying")
    args = parser.parse_args()
    print(json.dumps(comparison() if args.comparison else compare(), indent=2))
