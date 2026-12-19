"""Build Studio. Use --signal-only for redistributable builds without local research files."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from PySide6.QtWidgets import QApplication

from ultrasonic import LOCAL, RUNS
from ultrasonic.widgets import studio_icon


def build(output, signal_only=False):
    output = output.resolve()
    target = output / "Doppler Studio"
    if target.exists():
        raise FileExistsError("Choose an empty build destination")
    work = ROOT / ".local" / ("build-" + output.name)
    work.mkdir(exist_ok=True, parents=True)
    app = QApplication([])
    icon = work / "doppler.ico"
    if not studio_icon().pixmap(64, 64).save(str(icon)):
        raise RuntimeError("Could not write the application icon")
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name",
            "Doppler Studio",
            "--icon",
            str(icon),
            "--workpath",
            str(work),
            "--distpath",
            str(output),
            "--specpath",
            str(work),
            "--paths",
            str(ROOT / "src"),
            "--add-data",
            str(ROOT / "src/ultrasonic/*.py") + ":ultrasonic",
            "--add-data",
            str(ROOT / "src/ultrasonic/icons/*.svg") + ":ultrasonic/icons",
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "tkinter",
            "--exclude-module",
            "torch",
            "--exclude-module",
            "matplotlib",
            "--exclude-module",
            "IPython",
            str(ROOT / "research/windows_entry.py"),
        ],
        check=True,
        cwd=ROOT,
        env=env,
    )
    if not signal_only:
        include_local_files(target)
    verify(target, env, signal_only)
    app.quit()


def include_local_files(target):
    for folder, patterns in [
        (LOCAL, ["*.json"]),
        (
            RUNS,
            [
                "fit/metrics.json",
                "fit/predictions.csv",
                "guided/metrics.json",
                "guided/predictions.csv",
            ],
        ),
    ]:
        for pattern in patterns:
            for source in folder.glob(pattern):
                dest = target / source.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)


def verify(target, env, signal_only):
    receipt = target / "verification.json"
    subprocess.run(
        [str(target / "Doppler Studio.exe"), "--verify", str(receipt)],
        cwd=target,
        check=True,
        timeout=100,
        env={k: v for k, v in env.items() if k != "PYTHONPATH"},
    )
    report = json.loads(receipt.read_text())
    if signal_only and (
        report["models"]
        or any(
            (target / d).exists() for d in ("models", "results", "captures", ".local")
        )
    ):
        raise RuntimeError("Signal-only folder contains local data")
    if not signal_only and not report["models"]:
        raise RuntimeError(
            "No fitted models. Build with --signal-only or prepare private artifacts first."
        )
    print(receipt.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--signal-only",
        action="store_true",
        help="Omit local models and research results",
    )
    args = parser.parse_args()
    build(args.output, args.signal_only)
