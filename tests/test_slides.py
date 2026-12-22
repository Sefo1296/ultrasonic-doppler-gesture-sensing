"""Exercise slide actions without opening audio devices or sending system keys."""

import time
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from ultrasonic import models
from ultrasonic.app import DEFAULT, Studio
from ultrasonic.dsp import analyze
from ultrasonic.synthetic import synth


@pytest.fixture
def panel(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("ultrasonic.app.audio.devices", list)
    w = Studio()
    w.arm.setChecked(True)
    try:
        yield w
    finally:
        w.close()
        app.processEvents()


def event(label, dsp=None, quality=0.9, reason=""):
    return SimpleNamespace(
        label=label, dsp=dsp or label, quality=quality, reason=reason
    )


def hold(w, n=8, state="IDLE"):
    for _ in range(n):
        w.slide_frame(SimpleNamespace(state=state))


@pytest.mark.parametrize(
    "outward,back,expected",
    [
        ("RIGHT", "LEFT", [1, 1, 2]),
        ("LEFT", "RIGHT", [3, 3, 2]),
    ],
)
def test_swipe_late_return_and_repeat(panel, outward, back, expected):
    w = panel
    w.dispatch(event(outward))
    assert w.slide == expected[0]
    hold(w, 150)  # Still at the edge for 4.8 seconds.
    assert w.slide_prompt.text() == "RETURN TO CENTER"
    w.dispatch(event(back))
    assert w.slide == expected[1]
    assert w.slide_prompt.text() == "HOLD STILL"
    hold(w)
    assert w.slide_prompt.text() == "READY"
    w.dispatch(event(outward))
    assert w.slide == expected[2]


def test_return_fragments_restart_quiet_period(panel):
    w = panel
    w.dispatch(event("RIGHT"))
    w.dispatch(event("RIGHT"))
    hold(w)
    assert w.slide == 1 and not w.return_gate.returned
    w.dispatch(event("UNKNOWN", "LEFT"))
    hold(w, 7)
    hold(w, 1, "ACTIVE")
    hold(w, 7)
    assert w.slide_prompt.text() == "HOLD STILL"
    w.dispatch(event("LEFT"))
    assert w.slide == 1
    hold(w)
    w.dispatch(event("LEFT"))  # An intentional reversal after settling.
    assert w.slide == 0


def test_manual_start_return_then_exit(panel):
    w = panel
    w.slide = 2
    w.dispatch(event("TOWARD"))
    assert w.slide == 0 and not w.slide_timer.isActive()
    w.dispatch(event("AWAY"))
    assert w.arm.isChecked()
    hold(w)
    w.dispatch(event("AWAY"))
    assert not w.arm.isChecked()
    assert w.slide_prompt.text() == "PREVIEW"


def test_manual_recovery_preview_and_limits(panel):
    w = panel
    w.dispatch(event("RIGHT", quality=0.1))
    w.dispatch(event("RIGHT", reason="truncated"))
    assert w.slide == 0 and not w.center_btn.isEnabled()
    w.dispatch(event("RIGHT"))
    w.center_btn.click()
    assert w.slide_prompt.text() == "READY"
    w.dispatch(event("RIGHT"))
    assert w.slide == 2
    w.stop()
    w.dispatch(event("LEFT"))
    assert w.slide == 2 and not w.return_gate.expected
    w.arm.setChecked(True)
    w.actions["LEFT"].setCurrentText("None")
    w.dispatch(event("LEFT"))
    assert w.slide == 2 and not w.return_gate.expected


def test_synthetic_round_trip_skipped_paints(panel):
    # Three real detections. No label injection into the detector.
    w = panel
    signal = synth(
        [(2.1, 0.92, -42, 48), (4.1, 0.85, 35, -32), (6.2, 0.92, -42, 48)],
        seconds=8,
        sweep=True,
    )
    events, frames = analyze(signal, cal_seconds=1.6)
    assert [e.label for e in events] == ["RIGHT", "LEFT", "RIGHT"]
    w.frames_ready((events, frames, {"whole": False}))
    w.timer.stop()
    w.origin -= 10
    w.tick()
    assert w.slide == 2 and w.history.rowCount() == 3
    w.seek(0)
    assert w.slide == 2 and not w.return_gate.expected


@pytest.mark.skipif(
    DEFAULT not in models.available(), reason="Needs the private event forest"
)
def test_live_path_with_forest_and_synthetic_audio(panel):
    w = panel
    w.mode = "LIVE"
    signal = synth(
        [(2.1, 0.92, -42, 48), (4.1, 0.85, 35, -32), (6.2, 0.92, -42, 48)],
        seconds=8,
        sweep=True,
    )
    events, frames = analyze(signal, model=models.load(DEFAULT))
    assert [e.model_vote for e in events] == ["RIGHT", "LEFT", "RIGHT"]
    counts = {"rate": 48000, "warnings": 0, "drops": 0, "gaps": 0}
    slides = []
    for f in frames:
        due = [e for e in events if abs(e.decision - (f.t + 0.128)) < 0.001]
        w.ingest(f, due, dict(counts, timestamp=time.monotonic()))
        if due:
            slides.append(w.slide)
    assert slides == [1, 1, 2]
    assert [e.label for e in w.log] == ["RIGHT", "LEFT", "RIGHT"]
    w.ingest(None, [], dict(counts, timestamp=time.monotonic()))
    assert not w.arm.isChecked() and not w.return_gate.expected


def test_slide_autoplay_can_resume_from_button_or_gesture(panel):
    w = panel
    w.autoplay.click()
    assert w.slide_timer.isActive() and w.autoplay.text() == "Pause slides"
    w.advance_slide()
    w.autoplay.click()
    w.advance_slide()
    assert w.slide == 1 and w.autoplay.text() == "Resume slides"
    w.autoplay.click()
    w.advance_slide()
    assert w.slide == 2
    w.actions["RIGHT"].setCurrentText("Pause")
    w.dispatch(event("RIGHT"))
    assert not w.slide_timer.isActive() and w.autoplay.text() == "Resume slides"
    w.autoplay.click()
    assert w.slide_timer.isActive()
    w.stop()
    assert not w.autoplay.isEnabled() and not w.slide_timer.isActive()
