"""Read-only data boundary. No archive extraction, no fallback labels."""

import csv
import hashlib
import json
from collections import Counter
from io import BytesIO, StringIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np
from scipy.io import wavfile

from . import CLASSES, FS, ROOT

APPROVED = ("20261106_015202_P01", "20261106_021610_P01")
PILOT, MAIN3, MAIN4 = "20261120_192025_528812", "20261120_192328_548745", "20261120_200543_127226"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def table(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf8") as out:
        if rows:
            writer = csv.DictWriter(out, list(dict.fromkeys(k for r in rows for k in r)))
            writer.writeheader()
            writer.writerows(rows)


def normalize(x, sr=FS, channels=4, minimum=1):
    if sr != FS or x.ndim != 2 or x.shape[1] < channels or len(x) < minimum:
        raise ValueError(f"Expected 48 kHz, ≥{channels} channels, ≥{minimum} samples")
    if x.dtype.kind not in "if" or not np.isfinite(x).all():
        raise ValueError("Need finite signed PCM or floating point samples")
    if x.dtype.kind == "i":
        return x.astype(np.float64) / float(-int(np.iinfo(x.dtype).min))
    return x.astype(np.float64, copy=False)


def read_wav(file):
    if isinstance(file, (str, Path)) and Path(file).stat().st_size > 128 * 1024**2:
        raise ValueError("Replay files must be ≤128 MiB")
    sr, x = wavfile.read(file)
    if x.ndim != 2 or x.shape[1] != 4:
        raise ValueError("Select a four-channel WAV")
    return normalize(x, sr, minimum=12288)


def archive(file):
    files = {}
    seen = set()
    with ZipFile(file) as z:
        if len(z.infolist()) > 512 or sum(i.file_size for i in z.infolist()) > 350_000_000:
            raise ValueError("Oversize archive")
        for i in z.infolist():
            name = i.filename.replace(chr(92), "/")
            p = PurePosixPath(name)
            if (
                not p.parts
                or p.is_absolute()
                or ".." in p.parts
                or ":" in name
                or str(p).casefold() in seen
                or i.file_size > 16_000_000
            ):
                raise ValueError(f"Unsafe, duplicate or oversized entry {name}")
            seen.add(str(p).casefold())
            if not name.endswith("/"):
                files[p] = z.read(i)
    return files


def records(guided=False):
    zname = "speed_direction_validation.zip" if guided else "gesture_dataset_50_samples.zip"
    files = archive(ROOT / zname)
    stem = "trial_summary.csv" if guided else "labels.csv"
    csvs = sorted(p for p in files if p.name == stem)
    sessions = (PILOT, MAIN3, MAIN4) if guided else APPROVED
    if sorted(p.parent.name for p in csvs) != sorted(sessions):
        raise ValueError("Unexpected active sessions")
    remaining = {p for p in files if p.suffix.lower() == ".wav"}
    seen, rows = set(), []
    for p in csvs:
        session = p.parent.name
        folder = ROOT / "captures" / (p.parent.parent.name if guided else "ml_dataset") / session

        def checked(key, folder=folder):
            blob = files[key]
            disk = folder / key.name
            if disk.exists() and disk.read_bytes() != blob:
                raise ValueError(f"Archive and checkout disagree on {key}")
            return blob

        if guided:
            cal = p.with_name("calibration.wav")
            remaining.remove(cal)
            cal_data = checked(cal)
            cfg = json.loads(checked(p.with_name("config.json")))
        for row in csv.DictReader(StringIO(checked(p).decode("utf-8-sig"))):
            key = p.with_name(row["file"])
            if key not in remaining or row.get("session", session) != session:
                raise ValueError(f"Missing, repeated or mismatched WAV {key}")
            remaining.remove(key)
            blob = checked(key)
            audio = read_wav(BytesIO(blob))
            digest = sha(audio.tobytes())
            if digest in seen:
                raise ValueError("Duplicate normalized PCM")
            seen.add(digest)
            label = row["expected" if guided else "label"]
            if label not in CLASSES or len(audio) != (312000 if guided else 168000):
                raise ValueError(f"Unexpected label or duration {key}")
            meta = dict(
                session=session,
                file=key.name,
                label=label,
                hand=row["hand"],
                sha256=sha(blob),
                pcm=digest,
                samples=len(audio),
            )
            if guided:
                role = (
                    "pilot"
                    if session == PILOT
                    else ("main" if row["accepted_execution"] == "1" else "retake")
                )
                meta.update(
                    row,
                    role=role,
                    go=int(row["go_sample"]),
                    amplitude=cfg["amplitude"],
                    calibration_sha256=sha(cal_data),
                )
                if not 0 < meta["go"] < len(audio):
                    raise ValueError("Invalid GO")
            rows.append((meta, blob, cal_data if guided else None))
    if remaining:
        raise ValueError(f"Unmatched WAVs {remaining}")
    if guided:
        if len(rows) != 43 or sorted(
            int(r["trial"]) for r, _, _ in rows if r["role"] == "main"
        ) != list(range(1, 28)):
            raise ValueError("Unexpected guided protocol")
    elif Counter((r["session"], r["label"]) for r, _, _ in rows) != Counter(
        {(s, y): 5 for s in APPROVED for y in CLASSES}
    ):
        raise ValueError("Unbalanced or unexpected training set")
    for meta, blob, cal in rows:
        yield meta, read_wav(BytesIO(blob)), read_wav(BytesIO(cal)) if cal else None
