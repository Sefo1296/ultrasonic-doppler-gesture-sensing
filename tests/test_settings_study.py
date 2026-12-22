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


def test_settings_sections_sync_and_persist(window):
    w = window
    w.nav.button(5).click()
    d = w.display
    assert d.sections["Appearance"].body.isVisible()
    slides = d.sections["Slide controls"]
    slides.toggle.click()
    for _ in range(4):
        W.QApplication.processEvents()
    area = w.pages.currentWidget()
    assert slides.body.isVisible()
    assert slides.mapTo(area.viewport(), slides.rect().bottomLeft()).y() < area.viewport().height()
    d.expand.click()
    W.QApplication.processEvents()
    assert all(s.body.isVisible() for s in d.sections.values())
    assert area.horizontalScrollBar().maximum() == 0
    assert d.expand.text() == "Collapse all"
    d.bindings[w.amp].setValue(0.04)
    assert w.amp.value() == 0.04
    w.mics.setCurrentIndex(2)
    assert d.bindings[w.mics].currentIndex() == 2
    w.trials.setCurrentIndex(2)
    assert not d.bindings[w.measures[0]].isEnabled()
    w.trials.setCurrentIndex(0)
    assert d.bindings[w.measures[0]].isEnabled()
    action = d.bindings[w.actions["LEFT"]]
    action.setCurrentText("Play")
    action.activated.emit(action.currentIndex())
    assert w.actions["LEFT"].currentText() == "Play"
    d.choices.button(5).click()
    d.span.setCurrentIndex(d.span.findData(20))
    d.rate.setCurrentIndex(d.rate.findData(0.5))
    d.expand.click()
    assert not any(s.body.isVisible() for s in d.sections.values())
    assert "Play" in slides.summary.text()
    other = desktop.Studio()
    try:
        assert other.colors.name == "Ember"
        assert other.display.span.currentData() == 20
        assert other.display.rate.currentData() == 0.5
        assert other.actions["LEFT"].currentText() == "Play"
        assert not other.consent.isChecked() and not other.arm.isChecked()
        other.display.restore_actions()
        assert "actions" not in preferences(desktop.DISPLAY)
    finally:
        other.close()


def test_live_pause_restarts_duplex_without_losing_history(window, monkeypatch):
    from ultrasonic import FS
    from ultrasonic.spectral import HOP

    w = window
    samples = synth([(2.1, 0.92, -42, 48)], seconds=5, sweep=True)
    opened, closed = [], []

    class Duplex:
        warnings = 1
        drops = overflow = underflow = pos = 0
        profile = {"effective_rate": FS}

        def __init__(self, *args):
            opened.append(args)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            closed.append(True)

        def get(self):
            time.sleep(0.004)
            offset = self.pos
            self.pos += HOP
            data = samples[offset:self.pos] if self.pos <= len(samples) else samples[-HOP:]
            return offset, data, False

    def until(done):
        deadline = time.monotonic() + 8
        while not done() and time.monotonic() < deadline:
            W.QApplication.processEvents()
            time.sleep(0.005)
        assert done(), w.note.text()

    monkeypatch.setattr(desktop.audio, "Duplex", Duplex)
    w.model.setCurrentIndex(0)
    for device, number in [(w.inp, 9), (w.out, 8)]:
        device.addItem("Test", number)
        device.setCurrentIndex(1)
    w.consent.setChecked(True)
    w.start.click()
    for n in range(1, 4):
        until(lambda: len(w.log) == n)
        assert w.history.rowCount() == n and w.pause.text() == "Pause"
        w.arm.setChecked(True)
        w.nav.button(5).click()
        w.pause.click()
        until(lambda: w.worker is None)
        assert w.status.text() == "PAUSED" and w.pause.text() == "Resume"
        assert not w.arm.isChecked() and w.pause.isEnabled()
        assert w.save.isEnabled() and w.review_btn.isEnabled()
        assert not w.model.isEnabled() and not w.display.bindings[w.inp].isEnabled()
        assert len(opened) == len(closed) == n
        assert w.info["warnings"] == n and w.info["gaps"] == 0
        w.route(0)
        assert w.worker is None and w.mode == "PAUSED"
        if n == 1:
            def unavailable(*args):
                raise RuntimeError("Input occupied")

            monkeypatch.setattr(desktop.audio, "Duplex", unavailable)
            w.pause.click()
            until(lambda: w.worker is None)
            assert "Input occupied" in w.note.text()
            assert w.pause.text() == "Resume" and w.pause.isEnabled()
            assert w.mode == "PAUSED" and len(w.log) == 1
            monkeypatch.setattr(desktop.audio, "Duplex", Duplex)
        if n < 3:
            w.pause.click()
    assert w.info["resumes"] == 2
    assert [e.id for e in w.log] == [1, 2, 3]
    assert [e.label for e in w.log] == ["RIGHT"] * 3
    assert all(a.end < b.start for a, b in zip(w.log, list(w.log)[1:]))
    assert all(a.sample < b.sample for a, b in zip(w.trace, list(w.trace)[1:]))
    w.stop()
    assert w.model.isEnabled() and w.display.bindings[w.inp].isEnabled()
    assert not w.pause.isEnabled()
