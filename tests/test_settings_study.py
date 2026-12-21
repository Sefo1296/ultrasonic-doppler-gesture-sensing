"""Native UI tests with generated inputs. Never open audio or change a user profile."""

import json
import time

import pytest
from PySide6 import QtCore as C
from PySide6 import QtWidgets as W

from ultrasonic import app as desktop
from ultrasonic import collect, study
from ultrasonic.display import preferences
from ultrasonic.readings import EMPTY, AttemptHistory, history, readings
from ultrasonic.synthetic import synth
from ultrasonic.theme import THEMES


@pytest.fixture
def window(monkeypatch, tmp_path):
    qt = W.QApplication.instance() or W.QApplication([])
    monkeypatch.setattr(desktop, "DISPLAY", tmp_path / "display.json")
    monkeypatch.setattr(desktop, "PROFILE", tmp_path / "devices.json")
    monkeypatch.setattr(desktop.audio, "devices", list)
    monkeypatch.setattr(collect, "ROOT", tmp_path)
    studio = desktop.Studio()
    studio.setAttribute(C.Qt.WA_DontShowOnScreen)
    studio.resize(1180, 655)
    studio.show()
    qt.processEvents()
    try:
        yield studio
    finally:
        studio.close()
        qt.processEvents()


@pytest.mark.parametrize("n,index", [(5, 0), (8, 2), (50, 1)])
def test_guided_worker_to_history(window, monkeypatch, n, index):
    w = window
    samples = synth([(4.35, 0.92, -42, 48)], seconds=10, sweep=True)

    class SimulatedDuplex:
        drops = warnings = pos = 0

        def __init__(self, *args):
            self.profile = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self):
            start = self.pos
            self.pos += collect.HOP
            return start, samples[start : self.pos], None

    monkeypatch.setattr(collect, "Duplex", SimulatedDuplex)
    monkeypatch.setattr(w, "ready", lambda: True)
    monkeypatch.setattr(w, "settings", lambda: (9, 8, 0.035))
    w.nav.button(2).click()
    w.model.setCurrentIndex(0)
    w.trials.setCurrentIndex(index)
    w.session(False)
    w.hand.setCurrentIndex(1)
    w.take_btn.click()
    deadline = time.monotonic() + 15
    while w.worker and time.monotonic() < deadline:
        W.QApplication.processEvents()
        time.sleep(0.008)
    assert not w.worker and w.pending, w.note.text()
    assert w.pending["prediction"] == "RIGHT" and w.pending["events"] == 1
    assert w.cm.text() == w.sec.text() == ""
    values = [item.text() for item in w.readings.fields]
    if n == 50:
        assert values == ["Decision first", EMPTY, EMPTY, EMPTY, EMPTY]
    else:
        assert values[0] == "RIGHT" and EMPTY not in values
        assert values[1] == f"{w.pending['mean_mps']:.3f}"
        assert values[-1] == f"{100 * w.pending['displacement_m']:.1f}"
    assert not history(w.folder)
    w.answers[0].click()
    W.QApplication.processEvents()
    assert w.readings.fields[0].text() == "RIGHT"
    assert "TRIAL 1" in w.readings.caption.text()
    rows = history(w.folder)
    assert len(rows) == 1 and not rows[0]["reference_mps"]
    assert w.pages.currentWidget().verticalScrollBar().maximum() == 0
    dialog = AttemptHistory(w.folder, rows, w)
    assert dialog.table.item(0, 3).text() == "RIGHT"
    assert dialog.table.item(0, 6).text() == w.readings.fields[2].text()
    dialog.close()
    w.leave_session()
    assert w.readings.fields[1].text() == EMPTY


def test_legacy_csv_and_unusable_takes(tmp_path):
    row = {
        "events": "1",
        "mean_mps": "0",
        "displacement_m": "-0.17917",
        "file": "old.wav",
    }
    assert readings(tmp_path, row)[0] == ["0.000", EMPTY, EMPTY, "-17.9"]
    for updates in (
        {"events": "0"},
        {"events": "2"},
        {"warnings": "1"},
        {"lost_samples": "1"},
    ):
        values, why = readings(tmp_path, {**row, **updates})
        assert values == [EMPTY] * 4 and why
    (tmp_path / "old.json").write_text("invalid")
    assert readings(tmp_path, row)[0][1] == EMPTY


def test_saved_decisions_stay_separate(window):
    w = window
    w.folder = collect.new_session(5, (9, 8, 0.035), None)
    for i, choice in enumerate(("repeat", "skip", "accept")):
        row = {
            "trial": 1 if i < 2 else 2,
            "file": f"take{i}.wav",
            "expected": "AWAY",
            "prediction": "UNKNOWN",
            "events": 0,
            "hand": "LEFT",
        }
        collect.decision(w.folder, row, choice)
    w.next_task()
    assert w.readings.caption.text() == "TRIAL 2   /   ACCEPT"
    assert w.readings.fields[0].text() == "UNKNOWN"
    dialog = AttemptHistory(w.folder, history(w.folder), w)
    assert [dialog.table.item(i, 4).text() for i in range(3)] == [
        "Accept",
        "Skip",
        "Repeat",
    ]
    dialog.close()


def test_change_display_preserves_state_and_persists(window):
    w = window
    w.nav.button(5).click()
    w.slide = 2
    w.arm.setChecked(True)
    w.return_gate.lock("RIGHT")
    w.hand.setCurrentIndex(1)
    w.cm.setText("15")
    for i, theme in enumerate(THEMES.values()):
        button = w.display.choices.button(i)
        button.click()
        W.QApplication.processEvents()
        assert button.height() >= 140 and button.isVisible()
        assert w.pages.currentWidget().horizontalScrollBar().maximum() == 0
        assert preferences(desktop.DISPLAY)["theme"] == theme.name
        assert w.colors == theme and w.pages.currentIndex() == 5
        assert w.lcurve.opts["pen"].color().name() == theme.left
        assert w.rcurve.opts["pen"].color().name() == theme.right
        assert w.vcurve.opts["pen"].color().name() == theme.speed
        assert w.arm.isChecked() and w.return_gate.expected == "LEFT" and w.slide == 2
        assert w.hand.currentIndex() == 1 and w.cm.text() == "15"
        assert not w.consent.isChecked() and not w.worker
        assert w.size().width() <= 1200 and w.size().height() <= 665
        assert w.pages.currentWidget().verticalScrollBar().maximum() == 0
    w.display.grid.click()
    w.display.animation.click()
    assert not w.grid_visible
    assert w.motion.isChecked() == w.display.animation.isChecked()
    assert set(json.loads(desktop.DISPLAY.read_text())) == {"motion", "grid", "theme"}
    other = desktop.Studio()
    try:
        assert not other.grid_visible and other.colors == w.colors
        assert other.motion.isChecked() == w.motion.isChecked()
        assert not other.consent.isChecked() and not other.arm.isChecked()
        assert not desktop.PROFILE.exists()
    finally:
        other.close()
    w.display.restore()
    assert w.colors.name == "Cream" and w.grid_visible


def test_invalid_preferences(tmp_path):
    path = tmp_path / "display.json"
    for text in ("{}", "null", "{", '{"theme":[],"grid":"no","consent":true}'):
        path.write_text(text)
        assert preferences(path) == {}


def test_open_stored_study_without_switching_session(window, monkeypatch, tmp_path):
    w = window
    monkeypatch.setattr(study, "RUNS", tmp_path / "scores")
    other = collect.new_session(5, (9, 8, 0.035), None)
    expected = collect.next_trial(other)[1]["expected"]
    row = {
        "trial": 1,
        "expected": expected,
        "prediction": expected,
        "tier": "NORMAL",
        "hand": "LEFT",
        "file": "test.wav",
        "events": 1,
        "warnings": 0,
        "lost_samples": 0,
    }
    collect.decision(other, row, "accept")
    monkeypatch.setattr(W.QFileDialog, "getExistingDirectory", lambda *args: str(other))
    shown = []
    monkeypatch.setattr(
        W.QDialog,
        "exec",
        lambda d: shown.extend(l.text() for l in d.findChildren(W.QLabel)),
    )
    w.open_saved_score()
    assert any("1 / 1 exact" in text for text in shown)
    assert w.folder is None and w.pending is None
    assert (study.RUNS / "smoke" / other.name / "metrics.json").exists()


def test_theme_change_keeps_fractional_speed_in_metres_per_second(window):
    w = window
    w.velocity.setYRange(0, 0.8, padding=0)
    W.QApplication.processEvents()
    axis = w.velocity.getAxis("left")
    for tile in w.display.choices.buttons():
        tile.click()
        W.QApplication.processEvents()
        assert axis.labelText == "m/s"
        assert axis.autoSIPrefixScale * axis.scale == 1.0
        assert axis.tickStrings([0.8], axis.autoSIPrefixScale * axis.scale, 0.2) == ["0.8"]
