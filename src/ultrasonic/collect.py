"""Local guided studies. Append-only attempts, explicit decisions and hand on every take."""

import csv
import json
import random
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from . import FS, LOCAL, ROOT
from .audio import Duplex
from .data import dump, sha
from .dsp import HOP, analyze, outcome

PATHS = {
    "LEFT": [("MIDDLE", "LEFT SPEAKER"), ("RIGHT SPEAKER", "MIDDLE")],
    "RIGHT": [("LEFT SPEAKER", "MIDDLE"), ("MIDDLE", "RIGHT SPEAKER")],
    "TOWARD": [("FAR LEFT", "NEAR LEFT"), ("FAR RIGHT", "NEAR RIGHT")],
    "AWAY": [("NEAR LEFT", "FAR LEFT"), ("NEAR RIGHT", "FAR RIGHT")],
    "IDLE": [("MIDDLE", "MIDDLE")],
}
TIERS = [("SLOW", 1.5), ("NORMAL", 0.75), ("FAST", 0.3)]


def diagnostic_plan():
    """Eight individual development trials. Coordinates never enter inference."""
    trials = []
    for side, reverse in [("LEFT", "RIGHT"), ("RIGHT", "LEFT")]:
        near, outer = f"{side} SPEAKER", f"OUTER {side}"
        low, high = f"LOW {side}", f"HIGH {side}"
        for expected, start, end, seconds, tier in [
            (side, near, outer, 1.5, "EDGE"),
            (reverse, outer, near, 1.5, "EDGE"),
            ("TOWARD", high, low, 3.0, "VERTICAL"),
            ("AWAY", low, high, 3.0, "VERTICAL"),
        ]:
            trials.append(
                dict(
                    expected=expected,
                    origin=start,
                    destination=end,
                    tier=tier,
                    target_s=seconds,
                    target_cm=15.0,
                    target_mps=0.15 / seconds,
                )
            )
    return trials


def guidance(row):
    if row["tier"] == "EDGE":
        return "Vertical palm toward center. Stay 10 cm above the laptop plane. Outer mark is 15 cm past the speaker."
    if row["tier"] == "VERTICAL":
        return "Palm down above the indicated speaker. Low is 10 cm above it, high is 25 cm."
    return "Vertical hand, palm facing right. Stay still during countdown."


def plan(n=5, seed=42, left=15.0, right=15.0):
    if n == 8:
        return diagnostic_plan()
    if n not in (5, 50) or not (0 < left <= 100 and 0 < right <= 100):
        raise ValueError("Choose 5, 8 or 50 trials and valid distances")
    rng = random.Random(seed)
    rows = []
    for i in range(n // 5):
        block = []
        for k, (label, paths) in enumerate(PATHS.items()):
            start, end = paths[i % len(paths)]
            tier, seconds = TIERS[(i + k + 1) % 3] if n == 50 else TIERS[1]
            distance = (left if "LEFT" in start + end else right) if k < 2 else 20.0
            if label == "IDLE":
                tier, seconds, distance = "STILL", 0.0, 0.0
            block.append(
                dict(
                    expected=label,
                    origin=start,
                    destination=end,
                    tier=tier,
                    target_s=seconds,
                    target_cm=distance,
                    target_mps=distance / 100 / seconds if seconds else 0.0,
                )
            )
        rng.shuffle(block)
        rows.extend(block)
    return rows


def prompt(row):
    return (
        f"{row['expected']}   •   {row['origin']}  →  {row['destination']}\n"
        f"{row['tier']}    {row['target_cm']:g} cm   /   {row['target_s']:.2f} s   /   {row['target_mps']:.3f} m/s target"
    )


def new_session(n, settings, model, left=15.0, right=15.0, seed=42):
    rows = plan(n, seed, left, right)
    folder = ROOT / "captures/studio" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True, exist_ok=False)
    cfg = dict(
        plan=rows,
        purpose="development" if n == 8 else ("smoke" if n == 5 else "prospective"),
        seed=seed,
        settings=list(settings),
        model=model,
        carrier_hz=[18500, 19000],
        rate_hz=FS,
        orientation="palm toward center for edge, down for vertical"
        if n == 8
        else "vertical, palm right",
        model_hash=sha((LOCAL / (model + ".json")).read_bytes()) if model else None,
        source_hashes={p.name: sha(p.read_bytes()) for p in Path(__file__).parent.glob("*.py")},
    )
    dump(folder / "config.json", cfg)
    return folder


def next_trial(folder):
    cfg = json.loads((folder / "config.json").read_text())
    rows = folder / "attempts.csv"
    used = set()
    if rows.exists():
        with rows.open(newline="") as f:
            used = {
                int(r["trial"]) for r in csv.DictReader(f) if r["decision"] in ("accept", "skip")
            }
    return next(((i, r) for i, r in enumerate(cfg["plan"], 1) if i not in used), None)


def decision(folder, row, choice, cm=None, seconds=None):
    if choice not in ("accept", "skip", "repeat"):
        raise ValueError("Choose accept, repeat or skip")
    if (cm is None) != (seconds is None) or (
        cm is not None and not (0 < cm < 1000 and 0 < seconds < 60)
    ):
        raise ValueError("Supply both independent measurements or leave both blank")
    path = folder / "attempts.csv"
    header = not path.exists()
    record = dict(
        **row,
        decision=choice,
        measured_cm=cm,
        measured_s=seconds,
        reference_mps=cm / 100 / seconds if cm else None,
    )
    with path.open("a", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, record.keys())
        if header:
            w.writeheader()
        w.writerow(record)


def take(folder, hand, settings, model, notify, stop):
    if hand not in ("LEFT", "RIGHT"):
        raise ValueError("Select the hand for this attempt")
    cfg = json.loads((folder / "config.json").read_text())
    if cfg["settings"] != list(settings) or model != cfg["model"]:
        raise ValueError("Use the saved model and device settings or create a new session")
    if any(
        sha((Path(__file__).parent / name).read_bytes()) != digest
        for name, digest in cfg["source_hashes"].items()
        if name in ("dsp.py", "audio.py", "features.py", "spectral.py", "models.py", "collect.py")
    ):
        raise ValueError("Analysis code changed. Begin a new session.")
    if model and not model.startswith("event_"):
        raise ValueError("Choose an event model before recording")
    if model:
        from .models import load

        if sha((LOCAL / (model + ".json")).read_bytes()) != cfg["model_hash"]:
            raise ValueError("Model changed. Begin a new session.")
        bundle = load(model)
    else:
        bundle = None
    trial, spec = next_trial(folder)
    duration = 8.5 if spec["tier"] in ("EDGE", "VERTICAL") else 6.5
    stem = f"t{trial:02d}_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    chunks = []
    cues = [(0, "3"), (1, "2"), (2, "1"), (3, "GO  •  Hold until STOP")]
    go = None
    notify("Settle • Stay still")
    with Duplex(*settings) as stream:
        while len(chunks) * HOP < duration * FS:
            if stop.is_set():
                raise RuntimeError("Stopped")
            i, x, _ = stream.get()
            if i < 0.75 * FS:
                continue
            if cues and len(chunks) * HOP >= cues[0][0] * FS:
                when, text = cues.pop(0)
                if when == 3:
                    go = len(chunks) * HOP
                notify(text)
            chunks.append(x)
    notify("STOP")
    audio = np.concatenate(chunks)[: round(FS * duration)]
    name = stem + ".wav"
    with (folder / name).open("xb") as f:
        wavfile.write(f, FS, audio)
    ev, fr = analyze(audio, model=bundle, gate_sample=go)
    label = outcome(ev, fr) if not stream.drops and not stream.warnings else "UNKNOWN"
    row = dict(
        trial=trial,
        **spec,
        hand=hand,
        file=name,
        go_sample=go,
        prediction=label,
        events=len(ev),
        clipped=json.dumps((abs(audio) >= 0.999).sum(0).tolist()),
        warnings=stream.warnings,
        lost_samples=stream.drops,
        mean_mps=ev[0].mean if len(ev) == 1 and not stream.drops and not stream.warnings else None,
        displacement_m=ev[0].displacement
        if len(ev) == 1 and not stream.drops and not stream.warnings
        else None,
    )
    dump(
        folder / (stem + ".json"), dict(**row, device=stream.profile, details=[e.row() for e in ev])
    )
    return row


def cli(args):
    import threading

    settings = args.input, args.output, args.amplitude
    model = args.model
    if model:
        from .models import load

        if load(model)["mode"] != "event":
            raise ValueError("Choose an event model")
    if args.resume:
        folder = Path(args.resume)
    else:
        distances = (
            [15.0, 15.0]
            if args.trials == 8
            else [
                float(input(f"Middle to {side} speaker in cm [assume 15] ") or 15)
                for side in ("left", "right")
            ]
        )
        folder = new_session(args.trials, settings, model, *distances, seed=args.seed)
    print(folder)
    print("Local WAV recording. Near-ultrasound may be audible. Keep volume low. Avoid headphones.")
    if len(json.loads((folder / "config.json").read_text())["plan"]) != 8:
        print("Near / far = 10 / 30 cm from the edge. Lateral motion at 20 cm depth.")
    while task := next_trial(folder):
        print("Trial", task[0], prompt(task[1]))
        print(guidance(task[1]))
        hand = ""
        while hand not in ("L", "R", "Q"):
            hand = input("Hand for THIS attempt [L/R], Q to pause ").strip().upper()
        if hand == "Q":
            break
        input("One movement at GO, hold until STOP. Enter when ready ")
        row = take(
            folder,
            {"L": "LEFT", "R": "RIGHT"}[hand],
            settings,
            model,
            lambda t: print(t, flush=True),
            threading.Event(),
        )
        print(
            "Clip counts",
            row["clipped"],
            "warnings",
            row["warnings"],
            "lost samples",
            row["lost_samples"],
        )
        choice = None
        while choice not in ("", "y", "yes", "r", "s"):
            choice = (
                input("Accept [Enter/Y], repeat for execution error [R], skip [S] ").lower().strip()
            )
        decision(folder, row, {"r": "repeat", "s": "skip"}.get(choice, "accept"))
        print("Prediction", row["prediction"])
