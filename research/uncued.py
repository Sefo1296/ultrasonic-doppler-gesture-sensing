"""Check GO-aligned predictions against uncued streaming on the same 27 trials."""

import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from ultrasonic import RUNS, FS
from ultrasonic.data import records, table, dump
from ultrasonic.dsp import Engine, outcome
from ultrasonic.models import load
from ultrasonic.spectral import HOP
from ultrasonic.train import summary


def run(require_quiet):
    folder = RUNS if require_quiet else RUNS / "baseline"
    name = "event_weak68_RF"
    bundle = load(name)
    with (RUNS / "guided/predictions.csv").open(newline="") as f:
        guided = {row["file"]: row[name] for row in csv.DictReader(f) if row["role"] == "main"}
    rows = []
    details = []
    times = []
    for meta, audio, _ in records(True):
        if meta["role"] != "main":
            continue
        engine = Engine(model=bundle, require_quiet=require_quiet)
        frames = []
        events = []
        for offset in range(0, len(audio), HOP):
            tic = time.perf_counter()
            ev, fr = engine.feed(audio[offset : offset + HOP], offset)
            times.append((time.perf_counter() - tic) * 1000)
            events.extend(ev)
            frames.extend(fr)
        events.extend(engine.finish())
        for e in events:
            details.append(dict(trial=meta["trial"], cue_s=meta["go"] / FS, **e.row()))
        prediction = outcome(events, frames)
        if prediction == "IDLE" and meta["label"] != "IDLE":
            prediction = "MISS"
        rows.append(
            dict(
                trial=meta["trial"],
                ready_s=next((f.t + 0.128 for f in frames if f.state == "IDLE"), None),
                expected=meta["label"],
                guided=guided[meta["file"]],
                prediction=prediction,
                events=len(events),
                before_cue=sum(e.start * FS < meta["go"] for e in events),
                model_votes="|".join(e.model_vote for e in events),
                sources="|".join(e.source for e in events),
                gaps=engine.gaps,
            )
        )
    assert len(rows) == 27
    metrics = summary([r["expected"] for r in rows], [r["prediction"] for r in rows])
    metrics.update(
        changes=sum(r["guided"] != r["prediction"] for r in rows),
        early=sum(r["before_cue"] for r in rows),
        processing_ms_p50_p95_p99_max=np.percentile(times, [50, 95, 99, 100]).tolist(),
    )
    table(folder / "uncued.csv", rows)
    table(folder / "uncued_events.csv", details)
    dump(folder / "uncued.json", metrics)
    print(metrics)


if __name__ == "__main__":
    run(False)
    run(True)
