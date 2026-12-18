"""Repeatable development replay. No label or instructed timing enters inference."""

import runpy
import time
from collections import Counter

import numpy as np

from . import FS, LOCAL, ROOT, RUNS
from .data import dump, records, sha, table
from .dsp import analyze, direction, outcome, rejection, decision
from .features import features
from .models import available, load, predict_vector
from .train import provenance, summary

OUT = RUNS / "guided"
V4 = ROOT / "experiments/guided_speed_direction_test_v4.py"


def original(x, cal, go):
    if (
        not V4.is_file()
        or sha(V4.read_bytes())
        != "e47274f02313ef46cc5b0b9413d4e445b13ad942630fc1e7e6e02a32cb0e92ac"
    ):
        return None
    old = runpy.run_path(str(V4))
    est = old["SpeedEstimator"]()
    w = old["WINDOW"]
    for i in range(0, len(cal) - w + 1, old["HOP"]):
        est.process(cal[i : i + w, 1].astype("float32"))
        if est.ready:
            break
    _, events, _ = old["analyze"](x.astype("float32"), est, 1, go)
    return "IDLE" if not events else (events[0]["direction"] if len(events) == 1 else "MULTIPLE")


def compare_models(models, x, go, ev, fr):
    values = {}
    ret = {}
    for name, b in models.items():
        if b["mode"] == "event":
            if len(ev) != 1 or ev[0].reason or ev[0].clip is None:
                ret[name] = outcome(ev, fr)
                continue
            active = [
                f
                for f in fr
                if ev[0].start <= f.t < ev[0].end and f.state in ("ACTIVE", "CANDIDATE")
            ]
            if rejection(active, ev[0].quality, b["channels_zero_based"]):
                ret[name] = "UNKNOWN"
                continue
            data = ev[0].clip
        else:
            data = x[go - FS // 2 : go + 3 * FS]
            if len(data) != 168000:
                raise ValueError("Missing fixed-window context")
        key = (b["mode"], b["schema"])
        if key not in values:
            values[key] = np.array(list(features(data, schema=b["schema"]).values()))
        label = predict_vector(b, values[key])
        ret[name] = (
            decision(label, ev[0].dsp, ev[0].phase_pair)[0] if b["mode"] == "event" else label
        )
    return ret


def benchmark():
    models = {n: load(n) for n in available()}
    train_pcm = {m["pcm"] for m, _, _ in records()}
    rows, events, manifest = [], [], []
    for m, x, cal in records(True):
        if m["pcm"] in train_pcm:
            raise ValueError("Cross-corpus duplicate")
        manifest.append(m)
        go = m["go"]
        tic = time.perf_counter()
        ev, fr = analyze(x, gate_sample=go)
        dt = time.perf_counter() - tic
        row = dict(
            role=m["role"],
            session=m["session"],
            file=m["file"],
            trial=m["trial"],
            hand=m["hand"],
            path=m["origin"] + " to " + m["destination"],
            tier=m["speed_instruction"],
            label=m["label"],
            go=go,
            amplitude=m["amplitude"],
            corr23=float(np.corrcoef(x.T)[2, 3]),
            clips=str((abs(x) >= 0.999).sum(0).tolist()),
            warnings=int(m["audio_warnings"]),
            events=len(ev),
            dsp_ms=dt * 1000,
            window_s=(len(x) - go) / FS,
        )
        guesses = {"recorded": m["prediction"], "DSP": outcome(ev, fr)}
        v2 = original(x, cal, go)
        if v2 is not None:
            guesses["V2"] = v2
        for e in ev:
            events.append(dict(file=m["file"], role=m["role"], **e.row()))
        guesses.update(compare_models(models, x, go, ev, fr))
        if m["role"] == "main":
            for n in [128, 192]:
                guesses[f"window{n}"] = outcome(*analyze(x, gate_sample=go, window=n))
            # Same event boundaries, no extra votes for a mirrored mic.
            for k, indices in {
                "mic0": [0],
                "mic1": [1],
                "mic2": [2],
                "mic3": [3],
                "strong": [0, 1],
                "weak": [2, 3],
            }.items():
                if len(ev) == 1 and not ev[0].reason:
                    power = np.sum(
                        [
                            f.evidence[indices]
                            for f in fr
                            if ev[0].start <= f.t < ev[0].end and f.state in ("ACTIVE", "CANDIDATE")
                        ],
                        axis=0,
                    )
                    guesses[k] = direction(power)[0]
                else:
                    guesses[k] = guesses["DSP"]
            # Oracle motion analysis only. Cannot identify four directions with one sign.
            for j in (0, 1):
                b = np.sum([f.evidence[:, j, :] for f in fr if f.sample >= go], axis=(0, 1))
                row[f"sign{j}"] = "+" if b[0] > b[1] else "-"
            keys = list(guesses)
        rows.append(dict(**row, **guesses))
        print(m["role"], m["trial"], m["label"], guesses["DSP"], len(ev), flush=True)
    main = [r for r in rows if r["role"] == "main"]
    table(OUT / "manifest.csv", manifest)
    table(OUT / "predictions.csv", rows)
    table(OUT / "events.csv", events)
    groups = []
    scores = {}
    for key in keys:

        def score(group, key=key):
            return summary(
                [r["label"] for r in group],
                [
                    "MISS"
                    if r[key] == "IDLE" and r["label"] != "IDLE" and not key.startswith("whole_")
                    else r[key]
                    for r in group
                ],
            )

        scores[key] = score(main)
        print(key, scores[key]["correct"], Counter(r[key] for r in main if r[key] != r["label"]))
        for group in ("path", "tier", "hand", "session", "label"):
            for value in sorted(set(r[group] for r in main)):
                stats = score([r for r in main if r[group] == value])
                groups.append(
                    dict(
                        model=key,
                        group=group,
                        value=value,
                        **{k: v for k, v in stats.items() if k not in ("matrix", "columns")},
                    )
                )
    table(OUT / "groups.csv", groups)
    dump(OUT / "metrics.json", scores)
    dump(
        OUT / "run.json",
        dict(
            environment=provenance(),
            models=sha((LOCAL / "manifest.json").read_bytes()) if models else None,
            primary=27,
            pilot=3,
            retakes=13,
            protocol="Nov20 GO-aligned development replay",
        ),
    )
    if "V2" in keys:
        print("Recorded vs V2 differences", sum(r["recorded"] != r["V2"] for r in rows))


if __name__ == "__main__":
    benchmark()
