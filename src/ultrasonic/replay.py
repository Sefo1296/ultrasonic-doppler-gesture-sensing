"""Non-destructive file replay with optional explicit GO metadata."""

import csv
from pathlib import Path

from . import FS
from .data import read_wav, table
from .dsp import analyze, outcome
from .models import load, predict
from .synthetic import demo


def metadata(file):
    p = Path(file)
    for name in ("trial_summary.csv", "attempts.csv", "labels.csv"):
        path = p.parent / name
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    if r["file"] == p.name:
                        return r
    return {}


def replay(file=None, name=None, mics=(0, 1, 2, 3)):
    x = read_wav(file) if file else demo()
    row = metadata(file) if file else {}
    go = int(row.get("go_sample", 0))
    if not 0 <= go < len(x):
        raise ValueError("Invalid recorded cue")
    bundle = load(name) if name else None
    whole = bundle and bundle["mode"] == "whole"
    if len(x) < FS * 0.5:
        raise ValueError("Need at least half a second of audio")
    events, frames = analyze(
        x,
        cal_seconds=0.4 if len(x) <= 3.5 * FS else 1.6,
        model=None if whole else bundle,
        gate_sample=go,
        mics=mics,
    )
    label = outcome(events, frames)
    if not file:
        label = " / ".join(e.label for e in events) or label
    if whole:
        clip = x[go - FS // 2 : go + 3 * FS] if go >= FS // 2 else x
        if len(clip) != 168000:
            raise ValueError("Whole models need 3.5 s or a guided WAV with a GO cue")
        label = predict(bundle, clip)
    for e in events:
        e.clip = None
    return (
        events,
        frames,
        dict(
            origin="WAV" if file else "Synthetic",
            model=name,
            mics=str(mics),
            expected=row.get("expected", row.get("label", "—")),
            old=row.get("prediction", "—"),
            prediction=label,
            seconds=len(x) / FS,
            go=go,
            whole=bool(whole),
        ),
    )


def export(folder, events, frames, info):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    table(folder / "events.csv", [e.row() for e in events])
    table(folder / "trial.csv", [info])
    rows = []
    for f in frames:
        row = dict(
            sample=f.sample,
            state=f.state,
            speed_mps=f.speed,
            shift_left=f.shifts[0],
            shift_right=f.shifts[1],
            strength_db=f.strength,
            phase_pair=f.phase_pair,
        )
        for i in range(4):
            row[f"clip{i}"] = f.clipped[i]
            for j in range(2):
                row[f"snr{i}_{j}"] = f.snr[i, j]
                row[f"valid{i}_{j}"] = int(f.valid[i, j])
                row[f"balance{i}_{j}"] = f.balance[i, j]
        rows.append(row)
    table(folder / "trace.csv", rows)
