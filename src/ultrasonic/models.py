"""Portable numeric inference. Never deserialize Python objects from disk."""

import json

import numpy as np

from . import CLASSES, FS, LOCAL, TONES
from .data import sha
from .features import SCHEMAS, features


def contract(schema):
    order = list(features(np.zeros((10240, 4)), schema=schema))
    return dict(
        version=1,
        schema=schema,
        sample_rate_hz=FS,
        carrier_frequencies_hz=list(TONES),
        channels_zero_based=list(SCHEMAS[schema]),
        fft_size=8192,
        hop_size=2048,
        sideband_low_hz=12,
        sideband_high_hz=150,
        feature_columns=order,
        classes=sorted(CLASSES),
    )


def export(model, kind, schema):
    bundle = contract(schema)
    bundle["kind"] = kind
    if kind == "RF":
        forest = []
        for est in model.estimators_:
            t = est.tree_
            v = t.value[:, 0, :]
            forest.append(
                [
                    t.children_left.tolist(),
                    t.children_right.tolist(),
                    t.feature.tolist(),
                    t.threshold.tolist(),
                    (v / v.sum(1, keepdims=True)).tolist(),
                ]
            )
        bundle["forest"] = forest
    else:
        scale, head = model.steps[0][1], model.steps[1][1]
        bundle.update(
            mean=scale.mean_.tolist(),
            scale=scale.scale_.tolist(),
            intercept=head.intercept_.tolist(),
        )
        if kind == "SVM":
            bundle.update(
                sv=head.support_vectors_.tolist(),
                dual=head.dual_coef_.tolist(),
                gamma=head._gamma,
                counts=head.n_support_.tolist(),
            )
        else:
            bundle["coef"] = head.coef_.tolist()
    return bundle


def predict_vector(b, x):
    if b["kind"] == "RF":
        scores = np.zeros(5)
        x = x.astype(np.float32)
        for left, right, col, threshold, values in b["forest"]:
            i = 0
            for _ in range(7):
                if left[i] == -1:
                    scores += values[i]
                    break
                i = left[i] if x[col[i]] <= threshold[i] else right[i]
            else:
                raise ValueError("Invalid tree")
    else:
        x = (x - b["mean"]) / b["scale"]
        if b["kind"] == "SVM":
            kernel = np.exp(-b["gamma"] * ((x - b["sv"]) ** 2).sum(axis=1))
            dual = np.asarray(b["dual"])
            starts = np.cumsum([0] + b["counts"])
            scores = np.zeros(5)
            k = 0
            for i in range(5):
                for j in range(i + 1, 5):
                    a, s = slice(starts[i], starts[i + 1]), slice(starts[j], starts[j + 1])
                    margin = dual[j - 1, a] @ kernel[a] + dual[i, s] @ kernel[s] + b["intercept"][k]
                    scores[i if margin > 0 else j] += 1
                    k += 1
        else:
            scores = np.asarray(b["coef"]) @ x + b["intercept"]
    return b["classes"][np.argmax(scores)]


def predict(b, audio):
    feat = features(audio, schema=b["schema"])
    return predict_vector(b, np.fromiter(feat.values(), dtype=float))


def load(name):
    if name not in [
        f"{mode}_{schema}_{kind}"
        for mode in ("whole", "event")
        for schema in SCHEMAS
        for kind in ("RF", "SVM", "LR")
    ]:
        raise ValueError("Unknown model")
    path = LOCAL / (name + ".json")
    meta = json.loads((LOCAL / "manifest.json").read_text())
    data = path.read_bytes()
    if sha(data) != meta["artifacts"][name]:
        raise ValueError("Model digest mismatch")
    b = json.loads(data)
    mode, schema, kind = name.split("_")
    if (
        any(b.get(k) != v for k, v in contract(schema).items())
        or b["kind"] != kind
        or b["mode"] != mode
        or b["training_hash"] != meta["training_hash"]
    ):
        raise ValueError("Model contract mismatch")
    return b


def available():
    if not (LOCAL / "manifest.json").exists():
        return []
    return [
        k
        for k in json.loads((LOCAL / "manifest.json").read_text())["artifacts"]
        if (LOCAL / (k + ".json")).exists()
    ]
