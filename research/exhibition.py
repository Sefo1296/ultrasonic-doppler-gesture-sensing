"""Opt-in booth preflight for this laptop. Run with .venv-studio, from the checkout."""

from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ultrasonic import FS, app, audio, models
from ultrasonic.dsp import Engine
from ultrasonic.spectral import HOP
from ultrasonic.widgets import box, button, card, label

SWIPE = (
    ROOT
    / "captures/speed_direction_validation_v4/20261120_200543_127226/12_RIGHT_LEFT_NORMAL_a01.wav"
)
DURATION = 12


def room_report(frames, events, interrupted):
    """Conservative booth checklist for the default RF pair, not a recognition score."""
    if interrupted or len(frames) < 9 * FS / HOP:
        return "Audio gaps. Close other audio apps and repeat the check."
    clipped = np.array([f.clipped for f in frames])
    if np.any(clipped >= 0.002):
        return "Clipping detected. Move away from loudspeakers or reduce mic gain, then check again."
    invalid = np.array([not f.valid[2:4].all() for f in frames])
    if invalid.any() or any(f.state == "UNKNOWN" for f in frames):
        return "Both tones must reach mics 2 and 3. Check the speakers and move away from nearby electronics."
    if events or any(f.state == "ACTIVE" for f in frames):
        return "Motion detected during the still test. Clear the keyboard area or move the laptop and retry."
    if not all(f.state == "IDLE" for f in frames[-32:]) or sum(
        f.state == "IDLE" for f in frames
    ) < 0.9 * len(frames):
        return "Unstable background. Move away from passersby or speakers and repeat the check."
    return "Stable while still. Start live, wait for IDLE and try all four gestures before enabling slide actions."


def check_room(settings, send, stop, model_name):
    engine = Engine(model=models.load(model_name) if model_name else None)
    frames = []
    events = 0
    last_second = -1
    deadline = time.monotonic() + DURATION + 4
    with audio.Duplex(*settings) as stream:
        while not stop.is_set():
            start, samples, warning = stream.get()
            if time.monotonic() > deadline:
                raise RuntimeError(
                    "Check timed out. Close other audio apps and repeat."
                )
            found, batch = engine.feed(samples, start, warning)
            events += len(found)
            frames.extend(f for f in batch if f.state != "CALIBRATING")
            second = start // FS
            if last_second != second:
                send(
                    f"Keep hands away from the keyboard. Checking for {DURATION - second} more seconds."
                )
                last_second = second
            if start + len(samples) >= DURATION * FS:
                break
        issues = stream.warnings or stream.drops or engine.gaps
    if stop.is_set():
        return
    return room_report(frames, events + len(engine.finish()), issues)


class Exhibition(app.Studio):
    def devices(self):
        layout = super().devices()
        self.room = button("Check room (12 s)", self.start_room, "primary")
        self.has_swipe = SWIPE.is_file() and self.model.findData(app.DEFAULT) >= 0
        self.sample = button(
            "Replay recorded swipe" if self.has_swipe else "Synthetic replay",
            self.show_swipe,
        )
        self.readout = label(
            "Keep hands clear during the check. The app plays both tones and saves no audio.",
            "muted",
        )
        self.readout.setWordWrap(True)
        booth = app.Row(840, label("Exhibition", "heading"), self.readout,
                        app.Row(485, self.sample, self.room), space=10)
        booth.setStretch(1, 1)
        layout.insertWidget(3, card(booth))
        return layout

    def start_room(self):
        if self.mode == "PAUSED":
            self.note.setText("Stop the paused session before checking the room.")
            return
        if not self.ready():
            return
        model_name = self.model.currentData()
        if model_name not in (None, app.DEFAULT) or self.mics.currentData() != (
            0,
            1,
            2,
            3,
        ):
            self.readout.setText(
                "Choose Signal only or Random Forest / 2+3 (event) with All inputs in Monitor."
            )
            return
        settings = self.settings()
        self.arm.setChecked(False)
        self.readout.setText("Keep still until the check finishes.")
        self.note.setText("Press Esc to stop the room check.")
        self.run(
            "ROOM CHECK",
            lambda send, stop: check_room(settings, send, stop, model_name),
        )

    def show_swipe(self):
        if self.busy() or self.mode == "PAUSED":
            self.note.setText("Press Esc to stop the current stream before replay.")
            return
        self.arm.setChecked(False)
        self.clear()
        if not self.has_swipe or not SWIPE.is_file():
            self.model.setCurrentIndex(0)
            self.mics.setCurrentIndex(0)
            self.nav.button(0).click()
            self.example()
            return
        self.model.setCurrentIndex(self.model.findData(app.DEFAULT))
        self.mics.setCurrentIndex(0)
        self.nav.button(0).click()
        self.load_file(SWIPE)
        self.source.setText("Recorded swipe   /   20 November")

    def update_worker(self, value):
        if self.mode == "ROOM CHECK":
            if self.sender() is self.worker and not self.worker.cancel.is_set():
                self.readout.setText(value)
            return
        super().update_worker(value)

    def finished(self, value):
        if (
            self.mode == "ROOM CHECK"
            and self.sender() is self.worker
            and not self.worker.cancel.is_set()
        ):
            self.readout.setText(value)
            self.note.setText("Room check complete. Audio closed.")
            self.mode = ""
        super().finished(value)

    def failure(self, msg):
        if self.mode == "ROOM CHECK":
            self.readout.setText("Room check failed. " + msg)
            self.mode = ""
        super().failure(msg)

    def stop(self):
        if self.mode == "ROOM CHECK":
            self.readout.setText("Room check cancelled. Repeat before the demo.")
        super().stop()


if __name__ == "__main__":
    profile_dir = ROOT / "dist/v1.7/Doppler Studio/.local"
    if not (profile_dir / "devices.json").is_file():
        profile_dir = ROOT / "dist/v1.6/Doppler Studio/.local"
    if not (profile_dir / "devices.json").is_file():
        profile_dir = ROOT / "dist/v1.5.1/Doppler Studio/.local"
    if (profile_dir / "devices.json").is_file():
        app.PROFILE = profile_dir / "devices.json"
    if (profile_dir / "display.json").is_file():
        app.DISPLAY = profile_dir / "display.json"
    qt = app.W.QApplication([])
    window = Exhibition()
    window.nav.button(1).click()
    window.showMaximized()
    qt.exec()
