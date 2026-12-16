"""Compare every ordered feature with the reviewed, hash-pinned notebook cell prefix."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from scipy.io import wavfile
from ultrasonic import ROOT, RUNS
from ultrasonic.data import records, sha, dump
from ultrasonic.features import extract_legacy68

notebook = json.loads(
    (ROOT / "Ultrasonic_SVM_vs_Random_Forest_Colab.ipynb").read_text(encoding="utf8")
)
(cell,) = [
    "".join(c["source"])
    for c in notebook["cells"]
    if "def extract_features(" in "".join(c["source"])
]
prefix = cell.split("feature_rows = []")[0]
digest = sha(prefix.encode())
if digest != "bf2a86a274d0cd56fe297ec09109527b013bf3700d6380f83bd346576b5dabe2":
    raise ValueError("Notebook changed. Review the feature code before running.")
scope = {"np": np, "wavfile": wavfile}
exec(compile(prefix, "<reviewed feature cell>", "exec"), scope)
errors = []
for m, audio, _ in records():
    expected = scope["extract_features"](ROOT / "captures/ml_dataset" / m["session"] / m["file"])
    actual = extract_legacy68(audio)
    if list(actual) != list(expected):
        raise ValueError("Feature order differs")
    errors.extend(abs(actual[k] - expected[k]) for k in expected)
result = dict(notebook_prefix=digest, values=len(errors), max_error=max(errors))
print(result)
dump(RUNS / "fit/parity.json", result)
if max(errors) > 1e-12:
    raise RuntimeError("Notebook parity failed")
