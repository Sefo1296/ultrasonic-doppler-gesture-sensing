"""Doppler Studio desktop. All device access and replay analysis run off the Qt thread."""

import csv
import json
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from . import CLASSES, ROOT, RUNS, audio, collect, models, replay
from .data import dump
from .display import DisplaySettings
from .dsp import Engine
from .interactions import (
    ActionSwitch,
    AnalysisButton,
    TabStrip,
    loading_panel,
    motion_setting,
)
from .readings import AttemptHistory, TrialReadings, history
from .review import Review
from .slides import QUIET_FRAMES, ReturnGate
from .spectral import DT
from .theme import palette, plot_axes, stylesheet
from .widgets import (
    ARROWS,
    Schematic,
    SlideDiagram,
    WorkspaceMap,
    box,
    button,
    card,
    carrier_key,
    fill,
    fmt,
    grid,
    label,
    studio_icon,
)

PROFILE = ROOT / ".local/devices.json"
DISPLAY = ROOT / ".local/display.json"
DEFAULT = "event_weak68_RF"
SOURCES = ["Monitor", "Devices", "Guided study", "Validation", "Slide demo", "Settings"]


class Worker(C.QThread):
    update = C.Signal(object)
    done = C.Signal(object)
    error = C.Signal(str)

    def __init__(self, task, parent):
        super().__init__(parent)
        self.task = task
        self.cancel = threading.Event()

    def run(self):
        try:
            result = self.task(self.update.emit, self.cancel)
            if not self.cancel.is_set():
                self.done.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))


class Studio(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Doppler Studio   •   1.5.1   /   Acoustic gesture sensing")
        self.motion = motion_setting()
        self.display = DisplaySettings(DISPLAY, self.motion)
        self.colors = self.display.scheme
        self.grid_visible = self.display.grid.isChecked()
        self.setPalette(palette(self.palette(), self.colors))
        self.setStyleSheet(stylesheet(self.colors))
        self.setWindowIcon(studio_icon())
        self.resize(1220, 825)
        self.worker = None
        self.mode = ""
        self.file = None
        self.folder = self.pending = None
        self.frames, self.events, self.info = [], [], {}
        self.live_frames = deque(maxlen=320)
        self.trace = deque(maxlen=round(1200 / DT))
        self.log = deque(maxlen=1000)
        self.return_gate = ReturnGate()
        self.live_start_pending = False
        self.slide = 0
        self.play = False
        self.timer = C.QTimer(self)
        self.timer.setTimerType(C.Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.status = label("OFFLINE", "badge")
        self.note = label("No device open   •   Live recording off", "muted")
        self.note.setWordWrap(True)
        self.emergency = button("■   Stop   Esc", self.stop, "stop")
        self.nav = W.QButtonGroup(self)
        self.pages = W.QStackedWidget()
        logo = label()
        logo.setPixmap(self.windowIcon().pixmap(34, 34))
        header = box(logo, label("Doppler Studio", "brand"), None)
        for i, text in enumerate(SOURCES):
            b = button(text, lambda index=i: self.pages.setCurrentIndex(index), "nav")
            self.nav.addButton(b, i)
            b.setCheckable(True)
        self.tabs = TabStrip(self.nav, self.motion)
        header.addWidget(self.tabs)
        self.nav.button(0).setChecked(True)
        header.addStretch()
        header.addWidget(self.status)
        header.addWidget(self.emergency)
        for factory in (self.monitor, self.devices, self.guided, self.validation, self.slides, self.settings_page):
            page = W.QWidget()
            layout = factory()
            layout.setContentsMargins(0, 5, 0, 0)
            layout.setSizeConstraint(W.QLayout.SetMinimumSize)
            page.setLayout(layout)
            if factory == self.monitor:
                self.pages.addWidget(page)
                continue
            area = W.QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(page)
            self.pages.addWidget(area)
        root = W.QWidget()
        self.setCentralWidget(root)
        layout = box(header, self.pages, self.note, vertical=True)
        layout.setContentsMargins(22, 6, 22, 8)
        root.setLayout(layout)
        self.escape = G.QShortcut(G.QKeySequence("Escape"), self)
        self.escape.activated.connect(self.stop)
        self.display.changed.connect(self.apply_display)
        self.open_settings = G.QShortcut(G.QKeySequence("Ctrl+,"), self)
        self.open_settings.activated.connect(self.nav.button(5).click)
        self.populate()
        self.refresh_metrics()
        self.clear_reading()

    def settings_page(self):
        return box(self.display, vertical=True)

    def apply_display(self):
        c = self.colors = self.display.scheme
        self.grid_visible = self.display.grid.isChecked()
        self.setPalette(palette(W.QApplication.palette(), c))
        self.setStyleSheet(stylesheet(c))
        for plot, unit in ((self.frequency, "Hz"), (self.velocity, "m/s")):
            plot_axes(plot, unit, c=c)
            plot.showGrid(x=self.grid_visible, y=self.grid_visible, alpha=0.17)
        self.lcurve.setPen(pg.mkPen(c.left, width=2.4))
        self.rcurve.setPen(pg.mkPen(c.right, width=2.2, style=C.Qt.DashLine))
        self.vcurve.setPen(pg.mkPen(c.speed, width=2.4))
        for row in range(self.history.rowCount()):
            item = self.history.item(row, 1)
            item.setForeground(G.QColor(c.warning if item.text() == "UNKNOWN" else c.left))
        self.result.setStyleSheet(f"color:{c.warning}" if "UNKNOWN" in self.result.text() else "")
        self.show_metrics()
        self.show_slide()
        self.tabs.snap()
        self.update()

    def monitor(self):
        self.model = W.QComboBox()
        self.model.setMaxVisibleItems(12)
        self.model.setAccessibleName("Gesture recognition model")
        self.model.addItem("Signal only   /   DSP", None)
        try:
            for n in sorted(
                models.available(), key=lambda k: (k.startswith("whole"), k != DEFAULT, k)
            ):
                mode, schema, kind = n.split("_")
                names = {"RF": "Random Forest", "LR": "Logistic", "SVM": "SVM"}
                channels = {
                    "weak68": "2+3",
                    "legacy68": "0+1",
                    "multi136": "all",
                    "motion80": "motion",
                }
                self.model.addItem(f"{names[kind]}  /  {channels[schema]}  ·  {mode}", n)
                self.model.setItemData(self.model.count() - 1, n, C.Qt.ToolTipRole)
        except Exception as err:
            self.note.setText(str(err))
        if self.model.findData(DEFAULT) >= 0:
            self.model.setCurrentIndex(self.model.findData(DEFAULT))
        self.mics = W.QComboBox()
        self.mics.setAccessibleName("Doppler inputs")
        for text, m in [
            ("All inputs", (0, 1, 2, 3)),
            ("Mics 0 + 1", (0, 1)),
            ("Mics 2 + 3", (2, 3)),
        ] + [(f"Mic {i}", (i,)) for i in range(4)]:
            self.mics.addItem(text, m)
        self.model.setToolTip(
            "Event models run after detection. Whole models require a known 3.5 s trial."
        )
        self.start = button("Start live", self.start_live, "primary")
        self.pause = button("Pause", self.pause_playback)
        self.open = AnalysisButton("Open WAV", self.open_wav, self.motion)
        self.demo = AnalysisButton("Synthetic replay", self.example, self.motion)
        self.save = button("Export", self.save_results)
        self.review_btn = button("Review", self.review, "minor")
        self.review_btn.setToolTip("Inspect decisions and per-event Doppler shifts after stopping")
        self.save.setToolTip("Save events, traces and monitor snapshot locally. No audio.")
        self.pause.setEnabled(False)
        self.review_btn.setEnabled(False)
        self.save.setEnabled(False)
        controls = box(
            self.model, self.mics, None, self.demo, self.open, self.pause, self.save, self.start
        )
        self.mics.setToolTip(
            "DSP gate and speed channels. Learned models use their fixed feature channels."
        )
        self.indicator = label("—", "number")
        self.phase = label("Awaiting signal", "muted")
        self.speed = label("—", "number")
        self.shift = label("No valid shifts", "muted")
        self.result = label("—", "large")
        self.detail = label("No completed gestures", "muted")
        self.detail.setWordWrap(True)
        self.method_tag = label("Waiting", "muted")
        top = box(
            card(label("CURRENT STATE", "tag"), self.indicator, self.phase),
            card(label("RADIAL SPEED   /   m/s", "tag"), self.speed, self.shift),
            card(box(label("LAST EVENT", "tag"), None, self.method_tag), self.result, self.detail),
        )
        for i, s in enumerate([3, 3, 5]):
            top.setStretch(i, s)
        self.frequency = self.plot("Hz")
        self.velocity = self.plot("m/s")
        self.lcurve = self.frequency.plot(pen=pg.mkPen(self.colors.left, width=2.4), connect="finite")
        self.rcurve = self.frequency.plot(pen=pg.mkPen(self.colors.right, width=2.2, style=C.Qt.DashLine), connect="finite")
        self.vcurve = self.velocity.plot(pen=pg.mkPen(self.colors.speed, width=2.4), connect="finite")
        self.frequency.setYRange(-100, 100)
        self.velocity.setYRange(0, 1)
        graphs = box(
            card(
                box(label("Signed Doppler shift"), None, carrier_key()),
                self.frequency,
            ),
            card(
                box(label("Radial-equivalent speed"), None, label("Seconds", "muted")),
                self.velocity,
            ),
        )
        self.timeline = W.QSlider(C.Qt.Horizontal)
        self.timeline.setEnabled(False)
        self.timeline.sliderMoved.connect(self.seek)
        self.timeline.sliderReleased.connect(lambda: self.seek(self.timeline.value()))
        self.timeline.sliderPressed.connect(self.timer.stop)
        self.clock = label("0.00 s", "muted")
        self.source = label("No replay loaded", "muted")
        self.source.setMaximumWidth(345)
        self.history = grid(
            [
                "Event",
                "Gesture",
                "Time (s)",
                "Avg m/s",
                "P95 m/s",
                "Peak m/s",
                "Active s",
                "Δ radial m",
                "Contrast",
            ]
        )
        self.history.setMinimumHeight(88)
        self.history.setAlternatingRowColors(True)
        self.history.verticalHeader().setDefaultSectionSize(26)
        self.history.cellDoubleClicked.connect(self.review)
        self.history.setMaximumHeight(178)
        self.compare = label("Start with Synthetic replay or open a WAV", "muted")
        self.counts = label("EVENT LOG", "tag")
        layout = box(
            top,
            graphs,
            box(self.source, self.timeline, self.clock),
            card(box(self.counts, self.compare, None, self.review_btn), self.history),
            vertical=True,
        )
        layout.setStretch(1, 4)
        layout.setStretch(3, 2)
        self.stage = W.QStackedLayout()
        self.stage.addWidget(self.welcome())
        dashboard = W.QWidget()
        layout.setContentsMargins(0, 0, 0, 0)
        dashboard.setLayout(layout)
        self.stage.addWidget(dashboard)
        self.stage.addWidget(loading_panel())
        self.model.currentIndexChanged.connect(self.change_selection)
        self.mics.currentIndexChanged.connect(self.change_selection)
        return box(controls, self.stage, vertical=True)

    def welcome(self):
        self.recognizer = label("", "tag")
        self.model_hint = label("", "muted")
        self.model_hint.setWordWrap(True)
        self.model_hint.setMaximumWidth(425)
        self.describe_model()
        actions = box(
            button("Play silent demo", self.example, "primary"),
            button("Set up audio", lambda: self.nav.button(1).click()),
            None,
        )
        intro = box(
            None,
            self.recognizer,
            label("Gesture recognition", "hero"),
            self.model_hint,
            actions,
            None,
            vertical=True,
            space=15,
        )
        intro.setContentsMargins(18, 0, 0, 0)
        hero = box(intro, WorkspaceMap())
        hero.setStretch(0, 10)
        hero.setStretch(1, 11)
        panel = card(hero)
        guide = box(
            card(
                label("01   /   CALIBRATE", "tag"),
                label("Stay still for two seconds", "cue"),
                label("Wait for IDLE before moving.", "muted"),
            ),
            card(
                label("02   /   MOVE", "tag"),
                label("Swipe or change depth", "cue"),
                label("Keep swipes between the speakers.", "muted"),
            ),
            card(
                label("03   /   REVIEW", "tag"),
                label("Hold for a decision", "cue"),
                label("Stop to review or export the event log.", "muted"),
            ),
        )
        w = W.QWidget()
        layout = box(panel, guide, vertical=True)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setStretch(0, 3)
        layout.setStretch(1, 1)
        w.setLayout(layout)
        return w

    def describe_model(self):
        name = self.model.currentData()
        if name and name.startswith("whole"):
            self.recognizer.setText("FILE ANALYSIS   /   3.5 SECOND TRIALS")
            self.model_hint.setText(
                "Open a 3.5 s recording or a guided WAV. The four-gesture demo uses an event model."
            )
        else:
            self.recognizer.setText(
                "AUTOMATIC   /   "
                + (
                    self.model.currentText().split("/")[0].strip().upper()
                    if name
                    else "SIGNAL ONLY"
                )
            )
            self.model_hint.setText(
                "Recognize left, right, toward and away using the laptop speakers and microphones. Try a silent replay first."
            )

    def example(self):
        if (self.model.currentData() or "").startswith("whole"):
            self.model.setCurrentIndex(max(0, self.model.findData(DEFAULT)))
        if not self.busy():
            self.load_file(None)

    def plot(self, unit):
        p = pg.PlotWidget(background=self.colors.paper)
        p.setMinimumSize(240, 100)
        p.setMouseEnabled(False, False)
        p.setMenuEnabled(False)
        p.hideButtons()
        p.showGrid(x=self.grid_visible, y=self.grid_visible, alpha=0.17)
        plot_axes(p, unit, c=self.colors)
        return p

    def devices(self):
        self.inp, self.out = W.QComboBox(), W.QComboBox()
        self.amp = W.QDoubleSpinBox()
        self.amp.setDecimals(3)
        self.amp.setRange(0.005, 0.075)
        self.amp.setSingleStep(0.005)
        self.amp.setValue(0.035)
        self.quality = grid(
            ["Mic", "18.5 kHz SNR", "19 kHz SNR", "Centers (Hz)", "Clipped", "Reception"], 4
        )
        self.quality.verticalHeader().setDefaultSectionSize(25)
        self.quality.setFixedHeight(150)
        self.consent = W.QCheckBox("I’m ready for audio output and microphone access")
        self.devstatus = label(
            "Choose endpoints and check settings. Hardware IDs can change.", "muted"
        )
        self.devstatus.setWordWrap(True)
        endpoints = box(label("Input"), self.inp, label("Output"), self.out)
        endpoints.setStretch(1, 1)
        endpoints.setStretch(3, 1)
        return box(
            box(label("Audio & calibration", "heading"), None, self.motion),
            card(
                label("DUPLEX PROFILE   /   48 kHz   •   4 IN   /   2 OUT", "tag"),
                endpoints,
                box(
                    label("Tone amplitude"),
                    self.amp,
                    None,
                    button("Refresh", self.populate),
                    button("Check && save", self.check_devices, "primary"),
                ),
                self.devstatus,
            ),
            card(
                label(
                    "18.5 and 19 kHz may be audible. Keep system volume low. Avoid headphones and Bluetooth."
                ),
                label(
                    "Test each speaker at low level. For live calibration, stay still for two seconds.",
                    "muted",
                ),
                self.consent,
                box(
                    button("Test left", lambda: self.route(0)),
                    button("Test right", lambda: self.route(1)),
                    None,
                    button("Start / recalibrate", self.start_live, "primary"),
                ),
            ),
            card(
                box(
                    label("SIGNAL QUALITY   /   LAST MONITOR FRAME", "tag"),
                    None,
                    label(
                        "SNR compares carrier power to outer-bin noise. For weak signals, check Windows audio enhancements.",
                        "muted",
                    ),
                ),
                self.quality,
            ),
            None,
            vertical=True,
        )

    def populate(self):
        if self.busy():
            return
        try:
            saved = json.loads(PROFILE.read_text()) if PROFILE.exists() else {}
            ds = audio.devices()
            for combo, key, channel, needed in [
                (self.inp, "input", "inputs", 4),
                (self.out, "output", "outputs", 2),
            ]:
                combo.clear()
                combo.addItem("Select " + key + "…", -1)
                combo.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
                combo.setMinimumContentsLength(28)
                for d in ds:
                    if d[channel] >= needed:
                        combo.addItem(f"{d['index']}  {d['name']}  /  {d['host']}", d["index"])
                        if d == saved.get(key):
                            combo.setCurrentIndex(combo.count() - 1)
            self.amp.setValue(saved.get("amplitude", 0.035))
        except Exception as err:
            self.devstatus.setText(str(err))

    def check_devices(self):
        try:
            profile = audio.check(*self.settings())
            dump(PROFILE, profile)
            self.devstatus.setText(
                "Settings supported and saved. Stereo routing and acoustic reception still need a live test."
            )
        except Exception as err:
            self.devstatus.setText(str(err))

    def settings(self):
        return (self.inp.currentData(), self.out.currentData(), self.amp.value())

    def ready(self):
        if self.busy():
            self.note.setText("Stop the current task first.")
            return False
        if not self.consent.isChecked() or -1 in self.settings():
            self.nav.button(1).click()
            self.note.setText("Choose devices and confirm audio access here before starting.")
            return False
        return True

    def route(self, j):
        if not self.ready():
            return
        settings = self.settings()

        def check(send, stop):
            with audio.Duplex(*settings[:2], min(0.015, settings[2]), route=j) as stream:
                for _ in range(19):
                    if stop.is_set():
                        break
                    stream.get()

        self.run("ROUTING", check)

    def guided(self):
        self.readings = TrialReadings()
        self.trials = W.QComboBox()
        self.trials.addItems(
            ["5   /   Smoke test", "50   /   Balanced study", "8   /   Edge + slow motion"]
        )
        self.guidance = label("Select a protocol and set up audio in Devices.", "muted")
        self.guidance.setWordWrap(True)
        self.guidance.setMinimumWidth(390)
        self.plan_text = label("", "muted")
        self.plan_text.setWordWrap(True)
        self.hand = W.QComboBox()
        self.hand.addItems(["Choose hand…", "LEFT", "RIGHT"])
        self.measures = []
        for _ in range(2):
            spin = W.QDoubleSpinBox()
            spin.setRange(1, 100)
            spin.setValue(15)
            self.measures.append(spin)
        self.task = label("Create or resume a local session.", "cue")
        self.task.setWordWrap(True)
        self.cue = label("Ready", "number")
        self.take_btn = button("Begin attempt", self.attempt, "primary")
        self.schematic = Schematic()
        self.stats = label("Guided attempts save local WAV files. Leave these fields blank without independent measurements.", "muted")
        self.stats.setWordWrap(True)
        self.cm, self.sec = W.QLineEdit(), W.QLineEdit()
        self.cm.setPlaceholderText("Measured cm")
        self.sec.setPlaceholderText("Measured seconds")
        self.answers = [
            button(t, lambda k=k: self.decide(k))
            for t, k in [("Accept", "accept"), ("Repeat", "repeat"), ("Skip", "skip")]
        ]
        self.study_score = button("Session results", self.score_session)
        self.study_score.setEnabled(False)
        self.view_label = label("TOP VIEW", "tag")
        self.trials.currentIndexChanged.connect(self.plan_preview)
        self.plan_preview()
        return box(
            box(
                label("Guided study", "heading"), None,
                button("Attempt history", self.attempt_history), self.study_score,
            ),
            card(
                box(
                    self.trials,
                    label("Middle → left / right (cm)"),
                    *self.measures,
                    None,
                    button("Leave", self.leave_session),
                    button("Resume", lambda: self.session(True)),
                    button("New session", lambda: self.session(False), "primary"),
                ),
                self.plan_text,
            ),
            box(
                card(self.view_label, self.schematic),
                card(
                    label("ONE MOVEMENT AT GO   /   HOLD UNTIL STOP", "tag"),
                    self.task,
                    self.cue,
                    self.guidance,
                    box(self.hand, self.take_btn),
                ),
            ),
            self.readings,
            card(
                self.stats,
                box(
                    label("Optional external measurements"), self.cm, self.sec, None, *self.answers
                ),
            ),
            None,
            vertical=True,
            space=7,
        )

    def plan_preview(self):
        check = self.trials.currentIndex() == 2
        for field in self.measures:
            field.setEnabled(not check)
        self.plan_text.setText(
            "Development only   •   Test both edges and 3-second vertical movements. Fixed 15 cm paths. Keep each take separate."
            if check
            else "Mark near / far at 10 / 30 cm from the edge. Keep lateral paths 20 cm from the edge."
        )
        if not self.folder:
            self.stats.setText(
                "Results are hidden until you save a decision. Each attempt records a local WAV."
                if self.trials.currentIndex() == 1 else
                "Results appear at STOP. Each attempt records a local WAV. Leave these fields blank without independent measurements."
            )
        if not self.folder and check:
            self.show_path(collect.diagnostic_plan()[0])
            self.cue.setText("Preview")
        elif not self.folder:
            self.show_path(None)
            self.task.setText("Create or resume a local session.")
            self.cue.setText("Ready")

    def show_path(self, row):
        self.schematic.trial = row
        self.schematic.update()
        self.view_label.setText(
            "SIDE VIEW   /   HEIGHT" if row and row["tier"] == "VERTICAL" else "TOP VIEW"
        )
        self.guidance.setText(
            collect.guidance(row) if row else "Select a protocol and set up audio in Devices."
        )
        self.take_btn.setEnabled(bool(row and self.folder and not self.pending))
        for answer in self.answers:
            answer.setEnabled(bool(self.pending))
        if row:
            self.task.setText(collect.prompt(row))

    def attempt_history(self):
        if self.busy():
            self.note.setText("Wait until the current recording finishes.")
            return
        folder = self.folder
        if not folder:
            path = W.QFileDialog.getExistingDirectory(
                self, "Open a saved study folder", str(ROOT / "captures/studio")
            )
            if not path:
                return
            folder = Path(path)
        try:
            rows = history(folder)
            if not rows:
                self.note.setText("No saved decisions in this folder. Finish a take first.")
                return
            AttemptHistory(folder, rows, self).exec()
        except (OSError, ValueError, KeyError, csv.Error) as exc:
            self.note.setText(f"Cannot read study history. {exc}")

    def open_saved_score(self):
        if self.busy() or self.pending:
            self.note.setText("Finish the attempt before viewing results.")
            return
        path = W.QFileDialog.getExistingDirectory(
            self, "Open a saved study folder", str(ROOT / "captures/studio")
        )
        if path:
            self.score_session(Path(path))

    def score_session(self, folder=None):
        if self.busy() or self.pending:
            self.note.setText("Finish the attempt before viewing results.")
            return
        try:
            from .study import evaluate

            result = evaluate(folder or self.folder)
            summary = result["overall"]
            dlg = W.QDialog(self)
            dlg.setWindowTitle("Doppler Studio   •   Session results")
            matrix = grid(["Actual ↓", *summary["columns"]], len(CLASSES))
            dlg.colors = self.colors
            matrix.setParent(dlg)
            matrix.setMinimumSize(820, 202)
            matrix.verticalHeader().setDefaultSectionSize(28)
            for i, values in enumerate(summary["matrix"]):
                fill(matrix, i, [CLASSES[i], *values], True)
            groups = "     •     ".join(
                f"{tier}   {values['correct']} / {values['n']}"
                for tier, values in result["tier"].items()
            )
            ref = summary["radial_mps"]
            reference = (
                f"Radial speed MAE {ref['mae']:.3f} m/s on {ref['n']} references"
                if ref
                else "No matched independent radial speed measurements"
            )
            layout = box(
                box(
                    label("Session results", "heading"),
                    None,
                    label(result["purpose"].upper(), "tag"),
                ),
                card(
                    label(
                        f"{summary['correct']} / {summary['n']} exact   •   {summary['coverage']:.0%} coverage",
                        "large",
                    ),
                    label(
                        f"{result['accepted']} accepted of {result['planned']} planned   •   {result['attempts']} attempts   •   {result['skipped']} skipped",
                        "muted",
                    ),
                    label(groups, "tag"),
                ),
                matrix,
                label(reference, "muted"),
                box(
                    label(
                        "Original accepted decisions only. Misses, rejections and duplicates count as errors.",
                        "muted",
                    ),
                    None,
                    button("Done", dlg.accept, "primary"),
                ),
                vertical=True,
            )
            dlg.setLayout(layout)
            dlg.exec()
        except Exception as exc:
            self.note.setText(str(exc))

    def leave_session(self):
        if self.pending or self.busy():
            self.note.setText("Finish the current attempt before leaving the study.")
            return
        self.folder = None
        self.readings.reset()
        self.study_score.setEnabled(False)
        self.trials.setEnabled(True)
        self.hand.setCurrentIndex(0)
        self.stats.setText("Saved attempts stay on disk. Choose Resume to continue.")
        self.plan_preview()

    def session(self, resume):
        if self.pending or self.busy():
            self.note.setText("Finish the current take before switching sessions.")
            return
        try:
            if resume:
                path = W.QFileDialog.getExistingDirectory(
                    self, "Session", str(ROOT / "captures/studio")
                )
                if not path:
                    return
                folder = Path(path)
                cfg = json.loads((folder / "config.json").read_text())
                self.trials.setCurrentIndex([5, 50, 8].index(len(cfg["plan"])))
                idx = self.model.findData(cfg["model"])
                if idx < 0:
                    raise ValueError("Missing session model")
                self.model.setCurrentIndex(idx)
                self.note.setText(f"Resume with input, output and amplitude {cfg['settings']}")
            else:
                if -1 in self.settings():
                    self.nav.button(1).click()
                    self.note.setText("Select devices before creating a session.")
                    return
                name = self.model.currentData()
                if name and name.startswith("whole"):
                    raise ValueError("Select an event model or DSP on Monitor")
                folder = collect.new_session(
                    [5, 50, 8][self.trials.currentIndex()],
                    self.settings(),
                    name,
                    *(w.value() for w in self.measures),
                    seed=time.time_ns() % 2**32,
                )
            self.folder = folder
            self.next_task()
        except Exception as err:
            self.note.setText(str(err))

    def next_task(self):
        self.hand.setCurrentIndex(0)
        self.cm.clear()
        self.sec.clear()
        task = collect.next_trial(self.folder)
        rows = history(self.folder)
        self.study_score.setEnabled(any(r.get("decision") == "accept" for r in rows))
        if rows:
            last = rows[-1]
            reason = self.readings.present(self.folder, last, last["decision"])
        else:
            self.readings.reset()
            reason = ""
        self.show_path(task[1] if task else None)
        self.trials.setEnabled(not task)
        for field in self.measures:
            field.setEnabled(not task and self.trials.currentIndex() != 2)
        if not task:
            self.guidance.setText("Session complete. Keep the local folder for scoring and replay.")
        self.task.setText(collect.prompt(task[1]) if task else "Session complete")
        self.cue.setText(f"Trial {task[0]}" if task else "Done")
        self.stats.setText(
            reason or (
                "Results appear after your decision. Record one motion per take."
                if task and self.trials.currentIndex() == 1
                else "Estimates are radial. Leave both reference fields empty unless you measured the motion separately."
            )
        )
        self.note.setText(f"Local study   •   {self.folder.name}   •   Each attempt saves a WAV. The model stays fixed.")

    def attempt(self):
        if (
            self.pending
            or not self.folder
            or not self.schematic.trial
            or not self.hand.currentIndex()
        ):
            self.note.setText(
                "Create a session, select a hand and resolve the previous attempt first."
            )
            return
        if self.ready():
            args = self.folder, self.hand.currentText(), self.settings(), self.model.currentData()
            self.run("RECORDING", lambda send, stop: collect.take(*args, send, stop))

    def decide(self, choice):
        if self.pending:
            try:
                collect.decision(
                    self.folder,
                    self.pending,
                    choice,
                    *[float(w.text()) if w.text() else None for w in (self.cm, self.sec)],
                )
                self.pending = None
                self.next_task()
                self.status.setText("OFFLINE")
                self.note.setText(f"Saved   •   {self.folder.name}   •   Prediction shown above. Each new take records a WAV.")
            except Exception as err:
                self.note.setText(str(err))

    def validation(self):
        self.dataset = W.QComboBox()
        self.dataset.addItems(
            ["November 20   /   Guided development", "November 6   /   Held-out sessions"]
        )
        self.method = W.QComboBox()
        self.matrix = grid(["Actual ↓", *CLASSES, "UNKNOWN", "MULTIPLE", "MISS"], 5)
        self.matrix.verticalHeader().setDefaultSectionSize(26)
        self.matrix.setFixedHeight(184)
        self.score = label("Run studio.cmd train and benchmark", "heading")
        self.errs = label("", "muted")
        self.errs.setWordWrap(True)
        self.source_info = label("", "muted")
        self.source_info.setWordWrap(True)
        self.dataset.currentIndexChanged.connect(self.refresh_metrics)
        self.method.currentIndexChanged.connect(self.show_metrics)
        if not any((RUNS / d / "metrics.json").exists() for d in ("fit", "guided")):
            return box(
                label("Validation", "heading"),
                card(
                    label("LOCAL STUDIES", "tag"),
                    label("Score a saved session", "large"),
                    label("Choose a study folder to compare its original predictions with the prompted gestures."),
                    label("Only accepted attempts count. Studio saves a summary and predictions locally.", "muted"),
                    box(
                        button("Open study folder…", self.open_saved_score, "primary"),
                        button("Go to Guided study", lambda: self.nav.button(2).click()),
                        None,
                    ),
                ),
                card(
                    label("READING THE SCORE", "tag"),
                    label("Exact matches", "cue"),
                    label("A wrong direction, an unresolved gesture or multiple events count as an error."),
                    label("Speed and displacement", "cue"),
                    label("An independent measurement is required to estimate physical error. A target distance is only a prompt."),
                    label("No benchmark files are installed. A synthetic replay checks software behavior only.", "muted"),
                ),
                None,
                vertical=True,
            )
        return box(
            box(label("Validation", "heading"), None, button("Open study folder…", self.open_saved_score)),
            card(
                box(self.dataset, self.method, None, button("Refresh", self.refresh_metrics)),
                self.score,
                self.source_info,
            ),
            card(
                label("CONFUSION MATRIX   /   PREDICTED CLASS ACROSS COLUMNS", "tag"), self.matrix
            ),
            card(label("ERRORS   /   TRIAL OR FILE", "tag"), self.errs),
            label(
                "One participant. Model selection used these data. Live accuracy and physical speed error remain unmeasured.",
                "muted",
            ),
            None,
            vertical=True,
        )

    def refresh_metrics(self):
        folder = RUNS / ("fit" if self.dataset.currentIndex() else "guided")
        self.metrics, self.errors = {}, []
        self.method.clear()
        self.matrix.clearContents()
        self.errs.clear()
        self.source_info.clear()
        try:
            self.metrics = json.loads((folder / "metrics.json").read_text())
            with (folder / "predictions.csv").open(newline="") as f:
                self.errors = [r for r in csv.DictReader(f) if r.get("role", "main") == "main"]
            self.method.addItems(list(self.metrics))
            self.method.setCurrentText(DEFAULT)
            self.show_metrics()
        except FileNotFoundError:
            self.score.setText("No benchmark files in this installation")
            self.source_info.setText(
                "For your own trials, go to Guided study and open Session results after accepting a take."
            )
        except Exception as err:
            self.score.setText("Missing results   /   Run train and benchmark")
            self.source_info.setText(str(err))

    def show_metrics(self):
        key = self.method.currentText()
        if key not in self.metrics:
            return
        m = self.metrics[key]
        self.score.setText(
            f"{m['correct']} / {m['n']} exact     {m['strict']:.1%} strict     {m['coverage']:.1%} coverage"
        )
        self.source_info.setText(
            f"Macro F1  {m['macro_f1']:.3f}     •     Run files in {RUNS.name}/"
            + ("fit" if self.dataset.currentIndex() else "guided")
            + (
                "     •     Classifier only  %.2f ms" % m["inference_ms"]
                if "inference_ms" in m
                else ""
            )
        )
        for i, values in enumerate(m["matrix"]):
            fill(self.matrix, i, [CLASSES[i], *values], True)
        errors = []
        for row in self.errors:
            expected = row.get("actual", row.get("label"))
            if row[key] != expected:
                errors.append(f"{row.get('trial', row['file'])}   {expected} → {row[key]}")
        self.errs.setText("     •     ".join(errors) or "No errors in this small sample")

    def slides(self):
        self.arm = ActionSwitch("Enable demo actions", self.motion)
        self.arm.setToolTip("Control only the slides on this screen. Esc turns actions off.")
        self.actions = {}
        controls = box(space=20)
        for direction, action in zip(CLASSES[:4], ("Previous", "Next", "Start", "Exit")):
            combo = W.QComboBox()
            combo.addItems(["Previous", "Next", "Start", "Exit", "Play", "Pause", "None"])
            combo.setCurrentText(action)
            combo.setAccessibleName(f"{direction.title()} gesture action")
            self.actions[direction] = combo
            caption = label(f"{ARROWS[direction]}   {direction}", "tag")
            caption.setBuddy(combo)
            controls.addLayout(box(caption, combo, vertical=True, space=5), 1)
        self.slide_marks = [W.QFrame() for _ in range(4)]
        for mark in self.slide_marks:
            mark.setFixedSize(32, 5)
        self.slide_no = label("", "tag")
        self.title = label("", "number")
        self.copy = label("", "heading")
        self.copy.setWordWrap(True)
        self.diagram = W.QStackedWidget()
        self.diagram.setStyleSheet("background:transparent;")
        self.diagram.addWidget(WorkspaceMap())
        self.diagram.setMinimumHeight(145)
        self.diagram.widget(0).setMinimumHeight(145)
        for index in range(1, 4):
            self.diagram.addWidget(SlideDiagram(index))
        content = box(box(None, self.title, self.copy, None, vertical=True), self.diagram, space=28)
        content.setStretch(0, 7)
        content.setStretch(1, 5)
        self.feedback = label("Dry run. No keyboard or external actions.", "muted")
        self.slide_prompt = label("PREVIEW", "cue")
        self.hold = W.QProgressBar()
        self.hold.setAccessibleName("Quiet frames since return")
        self.hold.setRange(0, QUIET_FRAMES)
        self.hold.setFixedSize(155, 8)
        self.hold.setTextVisible(False)
        self.hold.hide()
        self.center_btn = button("I’m centered", self.centered)
        self.center_btn.setEnabled(False)
        self.center_btn.setToolTip("Use only after returning to center if the return was missed.")
        self.slide_timer = C.QTimer(self)
        self.slide_timer.timeout.connect(self.advance_slide)
        self.arm.toggled.connect(self.disarm_slides)
        self.show_slide()
        return box(
            box(label("Touchless slides", "heading"), None, self.arm),
            card(controls),
            card(
                box(self.slide_no, None, box(*self.slide_marks, space=5)),
                content,
            ),
            card(box(self.slide_prompt, self.hold, None, self.center_btn), self.feedback),
            label(
                "Start live or replay in Monitor. Swipe once, return to center and hold until READY. Esc stops audio and actions.",
                "muted",
            ),
            vertical=True,
        )

    def advance_slide(self):
        if self.arm.isChecked() and self.play:
            self.slide = (self.slide + 1) % 4
            self.show_slide()

    def centered(self):
        self.return_gate.reset()
        self.hold.hide()
        self.hold.setValue(0)
        self.center_btn.setEnabled(False)
        self.slide_prompt.setText("READY" if self.arm.isChecked() else "PREVIEW")
        self.feedback.setText(
            "One gesture per command. Return along the same path after each action."
            if self.arm.isChecked() else "Dry run. No keyboard or external actions."
        )

    def disarm_slides(self, armed):
        self.centered()
        if not armed:
            self.slide_timer.stop()
            self.play = False
            self.show_slide()

    def show_slide(self):
        slides = [
            (
                "Sound in motion",
                "Each speaker plays a different tone. The pitch of each echo changes as your hand moves.",
            ),
            (
                "Eight signal paths",
                "Four microphones pick up both tones. Correlated channels share voting weight.",
            ),
            (
                "From shift to speed",
                "A shortening path raises the pitch. The speed estimate captures only motion along the acoustic path.",
            ),
            (
                "A gesture becomes a command",
                "One swipe changes the slide. Return to center and hold still before the next command.",
            ),
        ]
        self.slide_no.setText(
            f"0{self.slide + 1}    /    04      •      " + ("AUTOPLAY" if self.play else "MANUAL")
        )
        for index, mark in enumerate(self.slide_marks):
            color = self.colors.left if index == self.slide else self.colors.edge
            mark.setStyleSheet(f"background:{color};border-radius:2px;")
        self.diagram.setCurrentIndex(self.slide)
        self.title.setText(slides[self.slide][0])
        self.copy.setText(slides[self.slide][1])

    def slide_frame(self, frame):
        if self.return_gate.observe(frame.state):
            self.centered()
            self.feedback.setText("Return ignored. Swipe again in either direction.")
        elif self.return_gate.returned:
            self.hold.setValue(self.return_gate.quiet)

    def dispatch(self, e):
        if self.return_gate.consume(e):
            if self.return_gate.returned:
                self.hold.setValue(0)
                self.hold.show()
                self.slide_prompt.setText("HOLD STILL")
                self.feedback.setText("Return ignored. Hold at center until READY.")
            else:
                self.feedback.setText("Still locked. If already at center, select I’m centered.")
            return
        if e.label not in self.actions or e.quality < 0.2 or e.reason:
            self.feedback.setText(f"{e.label}    •    No action, low contrast or incomplete event")
            return
        action = self.actions[e.label].currentText()
        if not self.arm.isChecked() or action == "None":
            self.feedback.setText(f"Preview    /    {e.label} → {action}")
            return
        if action == "Exit":
            self.arm.setChecked(False)
            self.feedback.setText("Presentation ended. Actions off. Esc stops the audio stream.")
            return
        if action == "Start":
            self.slide = 0
        else:
            self.slide = (self.slide + {"Previous": -1, "Next": 1}.get(action, 0)) % 4
        self.play = action == "Play"
        if self.play:
            self.slide_timer.start(4500)
        else:
            self.slide_timer.stop()
        self.show_slide()
        self.return_gate.lock(e.label)
        self.slide_prompt.setText("RETURN TO CENTER")
        self.center_btn.setEnabled(True)
        self.feedback.setText(
            f"{e.label} → {action}    •    Move back ({self.return_gate.expected}), then hold still."
        )

    def busy(self):
        return self.worker is not None and self.worker.isRunning()

    def run(self, mode, task):
        if self.busy():
            self.note.setText("A task is still running.")
            return
        self.timer.stop()
        if mode != "ANALYZING":
            self.clear_reading()
            self.timeline.setEnabled(False)
            if mode != "LIVE":
                self.clear()
                self.source.setText("No replay loaded")
        self.pause.setEnabled(mode == "LIVE")
        self.review_btn.setEnabled(False)
        self.save.setEnabled(False)
        if mode == "ANALYZING":
            active = self.open if self.file else self.demo
            active.set_working(True)
            self.note.setText("Analyzing locally   •   No audio device open")
            self.stage.setCurrentIndex(2)
        else:
            self.stage.setCurrentIndex(int(mode == "LIVE"))
        self.mode = mode
        self.status.setText(mode)
        if mode == "RECORDING":
            self.readings.reset("Recording…")
            self.stats.setText("Stay still until GO. Make one movement, then hold until STOP.")
            self.hand.setEnabled(False)
            self.take_btn.setEnabled(False)
        self.worker = Worker(task, self)
        self.worker.update.connect(self.update_worker)
        self.worker.done.connect(self.finished)
        self.worker.error.connect(self.failure)
        self.worker.finished.connect(self.unlock)
        for w in (
            self.model,
            self.mics,
            self.inp,
            self.out,
            self.amp,
            self.open,
            self.demo,
            self.start,
        ):
            w.setEnabled(False)
        self.worker.start()

    def unlock(self):
        if self.sender() is not self.worker:
            return
        for w in (
            self.model,
            self.mics,
            self.inp,
            self.out,
            self.amp,
            self.open,
            self.demo,
            self.start,
        ):
            w.setEnabled(True)
        self.demo.set_working(False)
        self.open.set_working(False)
        self.review_btn.setEnabled(bool(self.log or self.events))
        self.save.setEnabled(bool(self.trace or self.frames))
        self.pause.setEnabled(bool(self.frames) and self.mode == "ANALYZING")
        if self.mode == "RECORDING":
            self.mode = ""
        if self.folder:
            self.hand.setEnabled(True)
            self.take_btn.setEnabled(bool(self.schematic.trial and not self.pending))
        self.worker.deleteLater()
        self.worker = None

    def update_worker(self, value):
        if self.sender() is not self.worker or self.worker.cancel.is_set():
            return
        if self.mode == "RECORDING":
            self.cue.setText(value)
        elif self.mode == "LIVE":
            f, events, counts = value
            self.ingest(f, events, counts)

    def ingest(self, f, events, counts):
        self.info.update({k: v for k, v in counts.items() if k != "timestamp"})
        self.log.extend(events)
        if f is not None:
            self.trace.append(f)
        if f is None or time.monotonic() - counts["timestamp"] > 0.4:
            self.live_frames.clear()
            self.clear_reading()
            self.arm.setChecked(False)
            self.indicator.setText("GAP")
            self.note.setText("Lost or stale audio. Hold still while the stream recovers.")
            for e in events:
                self.add_event(e)
            return
        self.live_frames.append(f)
        if f.state == "UNKNOWN":
            self.arm.setChecked(False)
        self.slide_frame(f)
        self.draw(f, list(self.live_frames))
        for e in events:
            self.add_event(e)
            self.dispatch(e)
        self.note.setText(
            f"Live   •   {counts['rate']:.0f} Hz   •   Warnings {counts['warnings']}   •   Dropped samples {counts['drops']}   •   Gaps {counts['gaps']}   •   Recording off"
        )

    def finished(self, value):
        if self.sender() is not self.worker or self.worker.cancel.is_set():
            return
        if self.mode == "ANALYZING":
            self.frames_ready(value)
        elif self.mode == "RECORDING":
            self.pending = value
            self.show_path(self.schematic.trial)
            self.cue.setText("STOP")
            if self.trials.currentIndex() == 1:
                self.readings.reset("Decision first")
                reason = "Save a decision to reveal the result."
            else:
                reason = self.readings.present(self.folder, value, "Detected")
            self.stats.setText(
                f"Clipped by mic {value['clipped']}   •   Warnings {value['warnings']}   •   Lost samples {value['lost_samples']}   •   "
                + (reason or "Positive Δ means a shortening path.")
            )
            self.note.setText("Accept a correctly performed trial even when misclassified. Repeat only for an execution error.")
            self.status.setText("REVIEW")
        else:
            self.status.setText("OFFLINE")

    def failure(self, msg):
        self.status.setText("STOPPED")
        self.arm.setChecked(False)
        self.clear_reading()
        self.note.setText(msg)
        if not self.trace:
            self.stage.setCurrentIndex(0)
        if self.mode == "RECORDING":
            self.cue.setText("Stopped")
            self.readings.reset("Stopped")
            self.stats.setText("No new result. Previous saved decisions remain in Attempt history.")
            self.hand.setCurrentIndex(0)

    def start_live(self):
        if self.busy() and self.mode == "LIVE":
            self.stop()
            self.live_start_pending = True
            C.QTimer.singleShot(
                500,
                lambda: self.start_live() if self.live_start_pending and not self.busy() else None,
            )
            return
        if not self.ready():
            return
        try:
            name = self.model.currentData()
            engine = Engine(mics=self.mics.currentData(), model=models.load(name) if name else None)
            settings = self.settings()
            self.clear()
            self.file = None
            self.info = dict(
                origin="Live",
                model=name,
                mics=str(self.mics.currentData()),
                input_id=settings[0],
                output_id=settings[1],
                amplitude=settings[2],
            )
            self.source.setText("Live input")
            self.compare.setText("Stationary calibration   /   1.6 s")
            self.nav.button(0).click()
            self.note.setText("Calibrating   •   Keep still until IDLE")
            self.run(
                "LIVE", lambda send, stop: audio.live(settings, engine, stop, lambda *x: send(x))
            )
        except Exception as err:
            self.note.setText(str(err))

    def clear_reading(self):
        self.speed.setText("—")
        self.indicator.setText("—")
        self.phase.setText("No active stream")
        self.shift.setText("Hz   /   No valid shifts")
        self.quality.clearContents()

    def clear(self):
        self.centered()
        self.clear_reading()
        self.frames, self.events, self.info = [], [], {}
        self.pause.setEnabled(False)
        self.review_btn.setEnabled(False)
        self.save.setEnabled(False)
        self.timer.stop()
        self.live_frames.clear()
        self.trace.clear()
        self.log.clear()
        self.history.setRowCount(0)
        self.counts.setText("EVENT LOG")
        self.method_tag.setText("Waiting")
        self.result.setText("—")
        self.detail.setText("No completed gestures")
        self.timeline.setEnabled(False)
        self.timeline.setValue(0)
        self.clock.setText("0.00 s")
        self.compare.clear()
        self.pause.setText("Pause")
        for c in (self.lcurve, self.rcurve, self.vcurve):
            c.clear()

    def change_selection(self):
        self.describe_model()
        if self.frames and not self.file and (self.model.currentData() or "").startswith("whole"):
            self.clear()
            self.mode = ""
            self.stage.setCurrentIndex(0)
            self.status.setText("OFFLINE")
            self.note.setText("Whole models require a trial WAV. Select Open WAV.")
            return
        if self.frames and self.mode == "ANALYZING" and not self.busy():
            self.load_file(self.file)

    def open_wav(self):
        name, _ = W.QFileDialog.getOpenFileName(
            self, "Open local recording", str(ROOT / "captures"), "WAV (*.wav)"
        )
        if name:
            self.load_file(Path(name))

    def load_file(self, file):
        if self.busy():
            return
        self.clear()
        self.file = file
        self.source.setText(Path(file).name if file else "Synthetic   /   Four gestures")
        name, mics = self.model.currentData(), self.mics.currentData()
        self.run("ANALYZING", lambda send, stop: replay.replay(file, name, mics))

    def frames_ready(self, data):
        self.events, self.frames, self.info = data
        self.stage.setCurrentIndex(1)
        self.status.setText("REPLAY" if self.file else "SYNTHETIC")
        self.timeline.setRange(0, len(self.frames) - 1)
        self.timeline.setEnabled(True)
        self.idx = -1
        self.next_event = 0
        self.note.setText(
            "Local replay   •   No audio device open   •   Contrast is a DSP sign score. Model confidence is uncalibrated."
        )
        self.compare.setText("Event log uses DSP" if self.info["whole"] else "Analyzed locally")
        self.resume_clock()

    def pause_playback(self):
        if self.mode == "LIVE" and self.busy():
            self.stop()
            self.note.setText("Audio closed. Review or export this run before starting again.")
        elif self.frames and self.mode == "ANALYZING" and not self.busy():
            if self.timer.isActive():
                self.timer.stop()
                self.pause.setText("Resume")
            else:
                if self.idx >= len(self.frames) - 1:
                    self.seek(0)
                self.pause.setText("Pause")
                self.resume_clock()

    def resume_clock(self):
        self.origin = time.monotonic() - (self.idx + 1) * DT
        self.timer.start(round(DT * 1000))

    def tick(self):
        if not self.frames:
            return
        # Never stretch a recording to match a slow paint cycle. Keep skipped events.
        due = round((time.monotonic() - self.origin) / DT) - 1
        if self.timer.isActive() and due <= self.idx:
            return
        first = self.idx + 1
        self.idx = min(max(self.idx + 1, due), len(self.frames) - 1)
        self.timeline.setValue(self.idx)
        f = self.frames[self.idx]
        self.draw(f, self.frames[max(0, self.idx - 320) : self.idx + 1])
        ended = self.idx == len(self.frames) - 1
        # Advance the return gate on audio frames, including skipped repaints.
        for index in range(first, self.idx + 1):
            frame = self.frames[index]
            self.slide_frame(frame)
            while self.next_event < len(self.events) and (
                (ended and index == self.idx)
                or self.events[self.next_event].decision <= frame.t + 0.128
            ):
                e = self.events[self.next_event]
                self.add_event(e)
                self.dispatch(e)
                self.next_event += 1
        if ended:
            self.timer.stop()
            self.pause.setText("Replay")
            self.phase.setText("End of recording")
            self.indicator.setText("END")
            self.speed.setText("—")
            self.shift.setText("Replay complete")
            if not self.file:
                self.compare.setText("   →   ".join(e.label for e in self.events) or "No gestures")
                return
            self.compare.setText(
                f"Expected  {self.info['expected']}     /     Original  {self.info['old']}     /     "
                + ("Whole" if self.info["whole"] else "Result")
                + "  "
                + self.info["prediction"]
            )

    def seek(self, index):
        if not self.frames:
            return
        self.timer.stop()
        self.pause.setText("Resume")
        self.centered()
        self.idx = index
        self.timeline.setValue(index)
        self.clock.setText(f"{self.frames[index].t:.2f} s")
        self.history.setRowCount(0)
        self.method_tag.setText("Waiting")
        self.result.setText("—")
        self.detail.setText("No completed gestures")
        self.counts.setText("EVENT LOG")
        self.next_event = 0
        for e in self.events:
            if e.decision <= self.frames[index].t + 0.128:
                self.add_event(e)
                self.next_event += 1
        self.draw(self.frames[index], self.frames[max(0, index - 320) : index + 1])

    def draw(self, f, frames):
        self.clock.setText(f"{f.t:05.2f} s")
        self.indicator.setText(
            {"CANDIDATE": "MOTION", "CALIBRATING": "SETTLING", "PRE-ROLL": "READY"}.get(
                f.state, f.state
            )
        )
        self.phase.setText(
            "Provisional   /   Hold for decision"
            if f.state in ("CANDIDATE", "ACTIVE", "HOLD")
            else (
                "Keep still for calibration"
                if f.state in ("CALIBRATING", "SETTLING")
                else "4 inputs   /   2 carriers"
            )
        )
        self.speed.setText(fmt(f.speed))
        self.shift.setText(
            "    ".join(
                f"{s}  {v:+.1f} Hz" if np.isfinite(v) else s + "  —"
                for s, v in zip(("L", "R"), f.shifts, strict=False)
            )
        )
        x = np.array([a.t for a in frames])
        y = np.array([a.shifts for a in frames])
        v = np.array([a.speed if a.speed is not None else np.nan for a in frames])
        self.lcurve.setData(x, y[:, 0])
        self.rcurve.setData(x, y[:, 1])
        self.vcurve.setData(x, v)
        for chart in (self.frequency, self.velocity):
            chart.setXRange(max(0, f.t - 10), max(10, f.t), padding=0)
        shift_max = max(15, np.ceil(np.nanmax(abs(y), initial=0) * 1.1 / 10) * 10)
        self.frequency.setYRange(-shift_max, shift_max, padding=0)
        self.velocity.setYRange(0, max(0.15, np.ceil(np.nanmax(v, initial=0) * 11) / 10), padding=0)
        if (
            self.pages.currentIndex() == 1
            or not self.quality.item(0, 0)
            or self.frames
            or f.sample % (1536 * 8) == 0
        ):
            for i in range(4):
                fill(
                    self.quality,
                    i,
                    [
                        i,
                        *[f"{v:.1f} dB" for v in f.snr[i]],
                        " / ".join(f"{v:.1f}" for v in f.centers[i]),
                        f"{f.clipped[i]:.3%}",
                        "Valid" if f.valid[i].all() else "Check signal",
                    ],
                )
        if self.mode == "LIVE":
            self.compare.setText(
                "Stationary calibration"
                if f.state in ("CALIBRATING", "SETTLING")
                else (self.log[-1].note if self.log and self.log[-1].note else "No audio recorded")
            )

    def add_event(self, e):
        self.result.setText(ARROWS.get(e.label, "") + "   " + e.label)
        self.result.setStyleSheet(f"color:{self.colors.warning}" if e.label == "UNKNOWN" else "")
        source = self.info.get("model")
        method = source.rsplit("_", 1)[-1] if source and e.source == "Model" else e.source
        self.method_tag.setText(method if e.label != "UNKNOWN" else "Unresolved")
        self.detail.setText(
            f"Mean {fmt(e.mean)}   ·   Peak {fmt(e.peak)} m/s   ·   {e.active_s:.2f} s active\nΔ radial {fmt(e.displacement)} m   ·   {e.carrier / 1000:g} kHz"
        )
        self.history.insertRow(0)
        fill(
            self.history,
            0,
            [
                f"#{e.id:02}",
                e.label,
                f"{e.start:.2f}",
                fmt(e.mean),
                fmt(e.p95),
                fmt(e.peak),
                f"{e.active_s:.2f}",
                fmt(e.displacement),
                f"{e.quality:.0%}",
            ],
        )
        self.history.item(0, 1).setToolTip(
            e.note or f"DSP {e.dsp}, median {fmt(e.median)} m/s, path {fmt(e.path)} m"
        )
        self.history.item(0, 1).setForeground(
            G.QColor(self.colors.warning if e.label == "UNKNOWN" else self.colors.left)
        )
        if e.note and self.mode == "LIVE":
            self.compare.setText(e.note)
        if self.history.rowCount() > 100:
            self.history.removeRow(100)
        self.counts.setText(f"EVENT LOG    /    {e.id:02}")

    def review(self, row=None, column=None):
        if not self.review_btn.isEnabled():
            return
        self.timer.stop()
        if self.frames:
            self.pause.setText("Resume")
        dialog = Review(self.log or self.events, self.trace or self.frames, self.info, self)
        if row is not None:
            event_id = int(self.history.item(row, 0).text().lstrip("#"))
            for i, e in enumerate(dialog.events):
                if e.id == event_id:
                    dialog.rows.selectRow(i)
                    break
        dialog.exec()

    def save_results(self):
        if self.busy() or not (self.frames or self.trace):
            self.note.setText("Stop live input or load a replay to export.")
            return
        try:
            folder = RUNS / "exports" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            if self.trace:
                meta = dict(
                    self.info,
                    trace_from_s=self.trace[0].t,
                    trace_to_s=self.trace[-1].t,
                    events_retained=len(self.log),
                    trace_capacity_s=1200,
                    event_capacity=1000,
                )
                replay.export(folder, self.log, self.trace, meta)
            else:
                replay.export(folder, self.events, self.frames, self.info)
            if not self.grab().save(str(folder / "monitor.png")):
                raise OSError(f"Tables saved in {folder}. Could not save the view.")
            self.note.setText(f"Saved in {folder}")
        except Exception as err:
            self.note.setText(str(err))

    def stop(self):
        self.live_start_pending = False
        self.arm.setChecked(False)
        self.timer.stop()
        if self.worker:
            self.worker.cancel.set()
        if self.stage.currentIndex() == 2:
            self.stage.setCurrentIndex(0)
            self.demo.set_working(False)
            self.open.set_working(False)
        self.clear_reading()
        self.status.setText("STOPPED")
        self.note.setText("Stopped   •   Demo disarmed")
        if self.mode == "RECORDING":
            self.cue.setText("Stopped")
            self.readings.reset("Stopped")
            self.stats.setText("No new result. Previous saved decisions remain in Attempt history.")
            self.hand.setCurrentIndex(0)
        self.mode = ""
        self.timeline.setEnabled(False)
        self.pause.setEnabled(False)
        if self.trace:
            self.source.setText("Live session ended")
            self.note.setText(
                "Stopped   •   Review or export before the next run. Up to 20 minutes of traces and 1,000 events retained. No audio."
            )

    def closeEvent(self, event):
        self.stop()
        if self.worker and not self.worker.wait(1800):
            event.ignore()
            C.QTimer.singleShot(500, self.close)
        else:
            event.accept()


def launch():
    app = W.QApplication.instance() or W.QApplication([])
    win = Studio()
    screen = app.primaryScreen().availableGeometry()
    win.resize(min(1220, screen.width() - 30), min(825, screen.height() - 55))
    win.show()
    app.exec()
