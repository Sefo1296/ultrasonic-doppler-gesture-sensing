"""Fixed folds, no search. Deployment fits are distinct from holdout estimates."""

import json
import platform
import subprocess
import time
from importlib.metadata import version

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from . import CLASSES, LOCAL, ROOT, RUNS
from .data import dump, records, sha, table
from .features import SCHEMAS, features
from .models import export, predict_vector


def estimators():
    return {
        "RF": RandomForestClassifier(
            n_estimators=300,
            max_depth=5,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "SVM": make_pipeline(
            StandardScaler(), SVC(kernel="rbf", C=1.0, gamma="scale", class_weight="balanced")
        ),
        "LR": make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced")
        ),
    }


def summary(y, pred):
    labels = list(CLASSES) + ["UNKNOWN", "MULTIPLE", "MISS"]
    correct = sum(a == b for a, b in zip(y, pred, strict=True))
    valid = sum(b in CLASSES for b in pred)
    pr, rec, f1, _ = precision_recall_fscore_support(
        y, pred, labels=list(CLASSES), average="macro", zero_division=0
    )
    return dict(
        n=len(y),
        correct=correct,
        strict=correct / len(y),
        coverage=valid / len(y),
        conditional=correct / valid if valid else None,
        precision=pr,
        recall=rec,
        macro_f1=f1,
        columns=labels,
        matrix=confusion_matrix(y, pred, labels=labels)[:5].tolist(),
    )


def provenance():
    git = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=False
    )
    return dict(
        commit=git.stdout.strip(),
        python=platform.python_version(),
        source={
            f.name: sha(f.read_bytes()) for f in sorted((ROOT / "src/ultrasonic").glob("*.py"))
        },
        packages={
            k: version(k) for k in ["numpy", "scipy", "scikit-learn", "joblib", "sounddevice"]
        },
    )


def train(event=False):
    folder = RUNS / "fit"
    folder.mkdir(parents=True, exist_ok=True)
    samples = list(records())
    metadata = [r for r, _, _ in samples]
    digest = sha(json.dumps(metadata, sort_keys=True).encode())
    table(folder / "training.csv", metadata)
    cfg = dict(
        training_hash=digest,
        split="LOGO-Nov06-v1",
        environment=provenance(),
        artifacts={},
        metrics={},
        parameters={
            k: {
                p: val
                for p, val in v.get_params().items()
                if isinstance(val, (int, str, float, bool, type(None)))
            }
            for k, v in estimators().items()
        },
        warning="One participant, two sessions. All-data fits for inference only.",
    )
    y = np.array([r["label"] for r in metadata])
    groups = np.array([r["session"] for r in metadata])
    splits = list(LeaveOneGroupOut().split(y, y, groups))
    dump(
        folder / "splits.json",
        [
            dict(train=[metadata[i]["pcm"] for i in tr], test=[metadata[i]["pcm"] for i in te])
            for tr, te in splits
        ],
    )
    predictions = [dict(session=r["session"], file=r["file"], actual=r["label"]) for r in metadata]
    for mode in ["whole", "event"] if event else ["whole"]:
        audio = [a for _, a, _ in samples]
        rejects = {}
        if mode == "event":
            from .dsp import analyze, outcome, rejection, decision

            clips = {}

            for i, x in enumerate(audio):
                events, trace = analyze(x, cal_seconds=0.40)
                if len(events) == 1 and events[0].clip is not None and events[0].quality >= 0.05:
                    audio[i] = events[0].clip
                    e = events[0]
                    active = [
                        f
                        for f in trace
                        if e.start <= f.t < e.end and f.state in ("ACTIVE", "CANDIDATE")
                    ]
                    clips[i] = (e, active)
                else:
                    rejects[i] = (
                        "MULTIPLE"
                        if len(events) > 1
                        else ("UNKNOWN" if events else outcome(events, trace))
                    )
                    audio[i] = x[:12000]
            table(
                folder / "gate.csv",
                [dict(index=i, outcome=rejects.get(i, "event")) for i in range(len(y))],
            )
        for schema in SCHEMAS:
            rejected = rejects.copy()
            if mode == "event":
                for i, (e, active) in clips.items():
                    if rejection(active, e.quality, SCHEMAS[schema]):
                        rejected[i] = "UNKNOWN"
            X = np.array([list(features(x, schema=schema).values()) for x in audio])
            valid = np.array([i for i in range(len(y)) if i not in rejected])
            if mode == "event":
                # Motion gate handles IDLE. Retain stationary negatives as rejection examples.
                for i in rejected:
                    if y[i] == "IDLE":
                        X[i] = list(features(samples[i][1][24000:72000], schema=schema).values())
                valid = np.union1d(valid, np.flatnonzero(y == "IDLE"))
            if set(y[valid]) != set(CLASSES):
                raise ValueError("Event training lacks a class")
            for kind, model in estimators().items():
                name = f"{mode}_{schema}_{kind}"
                pred = np.array([rejected.get(i, "") for i in range(len(y))], dtype="<U16")
                folds = {}
                for tr, te in splits:
                    fit = np.intersect1d(tr, valid)
                    test = [i for i in te if i not in rejected]
                    model.fit(X[fit], y[fit])
                    if test:
                        pred[test] = model.predict(X[test])
                        if mode == "event":
                            for i in test:
                                e = clips[i][0]
                                pred[i] = decision(pred[i], e.dsp, e.phase_pair)[0]
                    folds[groups[te[0]]] = summary(y[te], pred[te])
                result = summary(y, pred)
                result["folds"] = folds
                for r, guess in zip(predictions, pred, strict=False):
                    r[name] = guess
                model.fit(X[valid], y[valid])
                b = export(model, kind, schema)
                b.update(mode=mode, training_hash=digest)
                t = time.perf_counter()
                parity = [predict_vector(b, x) for x in X]
                result["inference_ms"] = 1000 * (time.perf_counter() - t) / len(X)
                if not np.array_equal(parity, model.predict(X)):
                    raise ValueError(f"Numeric export failed parity for {name}")
                path = LOCAL / (name + ".json")
                dump(path, b)
                cfg["artifacts"][name] = sha(path.read_bytes())
                cfg["metrics"][name] = result
                print(name, result["correct"], [v["correct"] for v in folds.values()], flush=True)
    table(folder / "predictions.csv", predictions)
    dump(folder / "metrics.json", cfg["metrics"])
    dump(LOCAL / "manifest.json", cfg)


if __name__ == "__main__":
    train()
