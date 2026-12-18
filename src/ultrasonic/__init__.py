"""Doppler Studio. No device access or training on import."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FS = 48000
TONES = (18500, 19000)
CLASSES = ("LEFT", "RIGHT", "TOWARD", "AWAY", "IDLE")
RUNS = ROOT / "results/studio/v1.1"
LOCAL = ROOT / "models/local/v1.1"
