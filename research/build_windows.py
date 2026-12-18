"""Build a local onedir application from the pinned Studio environment."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ultrasonic import RUNS, LOCAL
from ultrasonic.widgets import studio_icon
from PySide6.QtWidgets import QApplication


def build(output):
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
    receipt = target / "verification.json"
    subprocess.run(
        [str(target / "Doppler Studio.exe"), "--verify", str(receipt)],
        cwd=target,
        check=True,
        timeout=100,
        env={k: v for k, v in env.items() if k != "PYTHONPATH"},
    )
    print(receipt.read_text())
    app.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
