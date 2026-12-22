"""Native widgets without showing windows or touching audio hardware."""

import time

import pytest
from PySide6 import QtCore as C
from PySide6 import QtWidgets as W
from scipy.io import wavfile

from ultrasonic import FS
from ultrasonic.app import Studio
from ultrasonic.synthetic import synth


@pytest.fixture(scope="module")
def app():
    return W.QApplication.instance() or W.QApplication([])


def wait(app, w):
    limit = time.monotonic() + 15
    while w.worker is not None and time.monotonic() < limit:
        app.processEvents()
        time.sleep(0.008)
    assert w.worker is None


def window(app):
    w = Studio()
    w.setAttribute(C.Qt.WA_DontShowOnScreen)
    w.resize(1180, 655)
    w.show()
    app.processEvents()
    return w


def test_replay_and_demo(app, tmp_path):
    w = window(app)
    try:
        assert not w.arm.isChecked() and not w.consent.isChecked()
        w.demo.click()
        wait(app, w)
        assert w.frames and len(w.events) == 4, w.note.text()
        w.pause.click()
        assert not w.timer.isActive() and w.pause.text() == "Resume"
        w.seek(180)
        assert w.history.rowCount() == 2
        w.nav.button(5).click()
        assert w.pause.isVisible()
        w.display.rate.setCurrentIndex(w.display.rate.findData(0.5))
        assert not w.timer.isActive() and w.idx == 180
        w.pause.click()
        assert w.idx == 180 and w.timer.interval() == 64 and w.timer.isActive()
        assert w.pause.text() == "Pause"
        w.display.rate.setCurrentIndex(w.display.rate.findData(2))
        assert w.timer.interval() == 16 and w.idx == 180
        w.timeline.triggerAction(W.QAbstractSlider.SliderSingleStepAdd)
        assert w.idx == 181 and not w.timer.isActive() and w.pause.text() == "Resume"
        w.pause.click()
        w.origin -= 30
        w.tick()
        assert w.pause.text() == "Replay" and w.history.rowCount() == 4
        w.pause.click()
        assert w.idx == 0 and w.history.rowCount() == 0
        w.nav.button(0).click()
        w.seek(0)
        assert w.history.rowCount() == 0
        w.dispatch(w.events[1])
        assert w.slide == 0
        w.arm.setChecked(True)
        w.dispatch(w.events[1])
        assert w.slide == 1
        w.dispatch(w.events[1])
        assert w.slide == 1
        for i in range(5):
            w.nav.button(i).click()
            app.processEvents()
            assert w.pages.currentIndex() == i
            assert not w.grab().isNull()
        assert w.size().width() <= 1200 and w.size().height() <= 665
        w.emergency.click()
        assert not w.arm.isChecked() and w.speed.text() == "—"
        w.start.click()
        assert w.pages.currentIndex() == 1 and not w.busy()
        w.load_file(tmp_path / "missing.wav")
        wait(app, w)
        assert w.status.text() == "STOPPED" and not w.frames
    finally:
        w.close()


def test_local_file(app, tmp_path):
    w = window(app)
    try:
        file = tmp_path / "example.wav"
        wavfile.write(file, FS, synth([(2, 0.7, 32, -35)], seconds=3.5))
        w.model.setCurrentIndex(0)
        w.load_file(file)
        wait(app, w)
        assert w.info["prediction"] == "LEFT", w.note.text()
        w.seek(len(w.frames) - 2)
        w.tick()
        assert w.indicator.text() == "END" and w.history.rowCount() == 1
        w.pause_playback()
        assert w.timer.isActive()
    finally:
        w.close()


def test_live_review_export_after_stop(app, tmp_path, monkeypatch):
    import csv
    from ultrasonic import audio
    from ultrasonic import app as desktop
    from ultrasonic.dsp import analyze
    from ultrasonic.review import Review

    monkeypatch.setattr(desktop, "RUNS", tmp_path)
    events, frames = analyze(synth([(2, 1, 5.0, 5.2)]))
    assert len(events) == 1
    counts = dict(warnings=0, rate=FS, gaps=0, drops=0)

    def fake_live(settings, engine, stop, notify):
        for f in frames:
            notify(f, [], dict(counts, timestamp=time.monotonic()))
        events[0].clip = None
        notify(frames[-1], events, dict(counts, timestamp=time.monotonic()))
        stop.wait(5)

    monkeypatch.setattr(audio, "live", fake_live)
    w = window(app)
    monkeypatch.setattr(w, "ready", lambda: True)
    try:
        w.start_live()
        limit = time.monotonic() + 4
        while not w.log and time.monotonic() < limit:
            app.processEvents()
        w.stop()
        wait(app, w)
        assert w.review_btn.isEnabled() and w.save.isEnabled()
        assert not w.pause.isEnabled() and not w.arm.isChecked()
        review = Review(w.log, w.trace, w.info, w)
        review.inspect(0)
        assert "TOWARD" in review.heading.text()
        assert len(review.curves[0].getData()[0]) > 15
        assert "Edge" in review.caution.text()
        review.close()
        w.save.click()
        folder = next((tmp_path / "exports").iterdir())
        assert {f.name for f in folder.iterdir()} == {
            "trace.csv",
            "events.csv",
            "trial.csv",
            "monitor.png",
        }
        with (folder / "events.csv").open() as f:
            data = list(csv.DictReader(f))
        assert len(data) == 1 and data[0]["phase_pair"] == "TOWARD" and "clip" not in data[0]
        assert not any(tmp_path.rglob("*.wav"))
    finally:
        w.close()


def test_guided_edge_preview(app):
    from ultrasonic.collect import diagnostic_plan

    w = window(app)
    try:
        w.nav.button(2).click()
        w.trials.setCurrentIndex(2)
        assert "OUTER LEFT" in w.task.text()
        assert not w.take_btn.isEnabled()
        for spec in diagnostic_plan():
            w.show_path(spec)
            app.processEvents()
            assert not w.schematic.grab().isNull()
            if spec["tier"] == "VERTICAL":
                assert "HEIGHT" in w.view_label.text()
                assert "Palm down" in w.guidance.text()
        assert not w.busy() and not w.consent.isChecked()
    finally:
        w.close()


def test_summary_uses_stored_prediction(app, tmp_path, monkeypatch):
    from ultrasonic import collect, study

    monkeypatch.setattr(collect, "ROOT", tmp_path)
    monkeypatch.setattr(study, "RUNS", tmp_path)
    w = window(app)
    try:
        folder = collect.new_session(8, (9, 8, 0.035), None)
        collect.decision(
            folder,
            dict(
                trial=1,
                file="test.wav",
                expected="LEFT",
                prediction="AWAY",
                tier="EDGE",
                hand="LEFT",
                events=1,
                warnings=0,
                lost_samples=0,
            ),
            "accept",
        )
        w.folder = folder
        w.next_task()
        assert w.study_score.isEnabled()
        shown = []

        def inspect(dialog):
            shown.extend(v.text() for v in dialog.findChildren(W.QLabel))

        monkeypatch.setattr(W.QDialog, "exec", inspect)
        w.study_score.click()
        assert any("0 / 1 exact" in text for text in shown), w.note.text()
        w.leave_session()
        assert not w.study_score.isEnabled() and w.folder is None
    finally:
        w.close()
