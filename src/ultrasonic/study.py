"""Score a frozen study without retraining. References are optional, never prompts."""

import csv
import json
from pathlib import Path

import numpy as np

from . import RUNS
from .data import dump, table
from .train import summary


def errors(pairs):
    if not pairs:
        return None
    residual = np.subtract(*np.array(pairs).T)
    if not np.isfinite(residual).all():
        raise ValueError("Nonfinite reference")
    return dict(
        n=len(pairs),
        mae=float(np.mean(abs(residual))),
        rmse=float(np.sqrt(np.mean(residual**2))),
        bias=float(residual.mean()),
        p95_absolute=float(np.percentile(abs(residual), 95)),
    )


def evaluate(folder):
    folder = Path(folder)
    cfg = json.loads((folder / "config.json").read_text())
    with (folder / "attempts.csv").open(encoding="utf-8-sig", newline="") as f:
        attempts = list(csv.DictReader(f))
    accepted = [r for r in attempts if r["decision"] == "accept"]
    if not accepted or len({r["trial"] for r in accepted}) != len(accepted):
        raise ValueError("Require one accepted take per scored trial")
    refs = {}
    if (folder / "references.csv").is_file():
        with (folder / "references.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row["file"] in refs:
                    raise ValueError("Duplicate reference")
                refs[row["file"]] = row
    for r in accepted:
        if not 1 <= int(r["trial"]) <= len(cfg["plan"]):
            raise ValueError("Trial outside plan")
        if cfg["plan"][int(r["trial"]) - 1]["expected"] != r["expected"]:
            raise ValueError("Prompt and decision disagree")
        if r["events"] == "0" and r["expected"] != "IDLE" and r["prediction"] == "IDLE":
            r["prediction"] = "MISS"
        ref = refs.get(r["file"], {})
        if ref:
            r["reference_mps"] = ref.get("path_mps", "")
            r["reference_radial_m"] = ref.get("radial_displacement_m", "")
            r["reference_radial_mps"] = ref.get("radial_speed_mps", "")

    def metrics(rows):
        result = summary([r["expected"] for r in rows], [r["prediction"] for r in rows])
        good = [
            r
            for r in rows
            if r["events"] == "1"
            and r["expected"] != "IDLE"
            and not int(r["warnings"])
            and not int(r["lost_samples"])
        ]
        for label, estimate, reference in [
            ("projection_vs_path_mps", "mean_mps", "reference_mps"),
            ("radial_mps", "mean_mps", "reference_radial_mps"),
            ("displacement_m", "displacement_m", "reference_radial_m"),
        ]:
            pairs = [
                (float(r[estimate]), float(r[reference]))
                for r in good
                if r.get(estimate) and r.get(reference)
            ]
            result[label] = errors(pairs)
            count = sum(bool(r.get(reference)) for r in rows if r["expected"] != "IDLE")
            result[label + "_reference_count"] = count
            result[label + "_coverage"] = len(pairs) / count if count else None
        return result

    result = dict(
        purpose=cfg.get("purpose", "legacy"),
        planned=len(cfg["plan"]),
        accepted=len(accepted),
        attempts=len(attempts),
        model_hash=cfg["model_hash"],
        skipped=sum(r["decision"] == "skip" for r in attempts),
        overall=metrics(accepted),
    )
    for key in ("expected", "tier", "hand"):
        result[key] = {
            v: metrics([r for r in accepted if r[key] == v])
            for v in sorted({r[key] for r in accepted})
        }
    group = (
        "diagnostics"
        if result["purpose"] == "development"
        else ("smoke" if result["purpose"] == "smoke" else "prospective")
    )
    output = RUNS / group / folder.resolve().name
    dump(output / "metrics.json", result)
    table(output / "predictions.csv", accepted)
    return result
