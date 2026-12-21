"""Synthetic interference on copies of the accepted development trials. No training or audio I/O."""

from collections import Counter
from pathlib import Path
import sys
import json
import numpy as np
from scipy import signal

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "research"), str(root / "src")]
from final_replay import replay
from ultrasonic import FS
from ultrasonic.models import load
from ultrasonic.data import records


def band(noise, lo, hi):
    filtered = signal.sosfilt(
        signal.butter(8, [lo, hi], fs=FS, btype="bandpass", output="sos"), noise, axis=0
    )
    return filtered / filtered.std(axis=0)


def conditions(x, seed):
    noise = np.random.default_rng(seed).normal(size=x.shape)
    speech_band = band(noise, 150, 7500)
    near = band(noise, 18100, 19400)
    yield "original", x
    yield "150-7500 Hz, 0.05 RMS", x + 0.05 * speech_band
    yield "wideband, 0.05 RMS", x + 0.05 * noise
    yield "18.1-19.4 kHz, 0.05 RMS", x + 0.05 * near
    yield (
        "150-7500 Hz, 0.40 RMS and hard clipping",
        np.clip(x + 0.4 * speech_band, -1, 1),
    )
    late = x.copy()
    late[2 * FS :] += 0.01 * near[2 * FS :]
    yield "18.1-19.4 kHz, 0.01 RMS from 2 s onward", late
    yield "18.1-19.4 kHz, 0.01 RMS throughout", x + 0.01 * near


def run():
    model = load("event_weak68_RF")
    stats = {}
    for i, (m, x, _) in enumerate(records(True)):
        if m["role"] != "main":
            continue
        reference = None
        for name, y in conditions(x, 20261223 + i):
            predicted, starts = replay(y.astype("float32"), model, 0)
            if reference is None:
                reference = predicted
            stat = stats.setdefault(name, Counter())
            stat["trials"] += 1
            stat["correct"] += int(predicted == m["label"])
            stat["changed_from_original"] += int(predicted != reference)
            stat["extra_before_cue"] += int(any(t < m["go"] for t in starts))
            stat["idle_with_event"] += int(m["label"] == "IDLE" and bool(starts))
            stat["multiple"] += int(predicted == "MULTIPLE")
    assert stats["original"]["correct"] == 22 and stats["original"]["trials"] == 27
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    run()
