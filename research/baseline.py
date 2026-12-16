"""Independent compatibility check with the historical feature contract."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import sklearn
from sklearn.model_selection import LeaveOneGroupOut

from ultrasonic import RUNS
from ultrasonic.data import dump, records, table
from ultrasonic.features import features
from ultrasonic.train import estimators, provenance, summary

samples = list(records())
X = np.array([list(features(a).values()) for _, a, _ in samples])
y = np.array([r["label"] for r, _, _ in samples])
group = [r["session"] for r, _, _ in samples]
out = RUNS / ("compat-" + sklearn.__version__)
rows = [dict(session=r["session"], file=r["file"], actual=r["label"]) for r, _, _ in samples]
metrics = {"environment": provenance()}
for name, model in estimators().items():
    if name == "LR":
        continue
    p = np.empty_like(y)
    folds = {}
    for tr, te in LeaveOneGroupOut().split(X, y, group):
        p[te] = model.fit(X[tr], y[tr]).predict(X[te])
        folds[group[te[0]]] = summary(y[te], p[te])
    for r, label in zip(rows, p, strict=False):
        r[name] = label
    metrics[name] = dict(**summary(y, p), folds=folds)
    print(sklearn.__version__, name, metrics[name]["correct"])
dump(out / "metrics.json", metrics)
table(out / "predictions.csv", rows)
