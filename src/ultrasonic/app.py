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
from .dsp import Engine
from .spectral import DT
from .widgets import ARROWS, STYLE, Schematic, box, button, card, fill, fmt, grid, label

PROFILE = ROOT / ".local/devices.json"
DEFAULT = "event_weak68_RF"
SOURCES = ["Monitor", "Devices", "Guided study", "Validation", "Slide demo"]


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
        self.setWindowTitle("Doppler Studio   •   Acoustic gesture sensing")
        self.setStyleSheet(STYLE)
        self.resize(1220, 825)
        self.worker = None
        self.mode = ""
        self.file = None
        self.folder = self.pending = None
        self.frames, self.events, self.info = [], [], {}
        self.live_frames = deque(maxlen=320)
        self.last_action = -10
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
        header = box(label("∿", "number"), label("Doppler Studio", "brand"), None)
        for i, text in enumerate(SOURCES):
            b = button(text, lambda index=i: self.pages.setCurrentIndex(index), "nav")
            self.nav.addButton(b, i)
            b.setCheckable(True)
            header.addWidget(b)
        self.nav.button(0).setChecked(True)
        header.addStretch()
        header.addWidget(self.status)
        header.addWidget(self.emergency)
        for factory in (self.monitor, self.devices, self.guided, self.validation, self.slides):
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
        self.populate()
        self.refresh_metrics()
        self.clear_reading()

    def monitor(self):
        self.model = W.QComboBox()
        self.model.addItem("Signal only   /   DSP", None)
        try:
            for n in sorted(models.available()):
                self.model.addItem(n.replace("_", "   ·   "), n)
        except Exception as err:
            self.note.setText(str(err))
        if self.model.findData(DEFAULT) >= 0:
            self.model.setCurrentIndex(self.model.findData(DEFAULT))
        self.mics = W.QComboBox()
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
        self.open = button("Open WAV", self.open_wav)
        self.demo = button("Synthetic replay", lambda: self.load_file(None))
        self.save = button("Export", self.save_results)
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
        top = box(
            card(label("CURRENT STATE", "tag"), self.indicator, self.phase),
            card(label("RADIAL SPEED   /   m/s", "tag"), self.speed, self.shift),
            card(label("LAST EVENT   /   CONFIRMED", "tag"), self.result, self.detail),
        )
        for i, s in enumerate([3, 3, 5]):
            top.setStretch(i, s)
        self.frequency = self.plot("Hz")
        self.velocity = self.plot("m/s")
        self.lcurve = self.frequency.plot(pen=pg.mkPen("#68e7d1", width=2.4), connect="finite")
        self.rcurve = self.frequency.plot(pen=pg.mkPen("#ffbf78", width=2.2), connect="finite")
        self.vcurve = self.velocity.plot(pen=pg.mkPen("#89a9ff", width=2.4), connect="finite")
        self.frequency.setYRange(-100, 100)
        self.velocity.setYRange(0, 1)
        amber = label("●  19.0 kHz")
        amber.setStyleSheet("color:#ffbf78")
        graphs = box(
            card(
                box(label("Signed Doppler shift"), None, label("●  18.5 kHz", "tag"), amber),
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
        self.history.setMinimumHeight(92)
        self.history.setMaximumHeight(178)
        self.compare = label("Choose a recording or run a generated signal", "muted")
        self.counts = label("EVENT LOG", "tag")
        layout = box(
            controls,
            top,
            graphs,
            box(self.source, self.timeline, self.clock),
            card(box(self.counts, None, self.compare), self.history),
            vertical=True,
        )
        layout.setStretch(2, 4)
        layout.setStretch(4, 2)
        self.model.currentIndexChanged.connect(self.change_selection)
        self.mics.currentIndexChanged.connect(self.change_selection)
        return layout

    def plot(self, unit):
        p = pg.PlotWidget(background="#101e30")
        p.setMinimumSize(240, 100)
        p.setMouseEnabled(False, False)
        p.setMenuEnabled(False)
        p.hideButtons()
        p.showGrid(x=True, y=True, alpha=0.17)
        p.setLabel("left", unit)
        for side in ("left", "bottom"):
            p.getAxis(side).setTextPen("#9eb2ce")
            p.getAxis(side).setPen("#2a4159")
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
        self.quality.setFixedHeight(155)
        self.consent = W.QCheckBox("I’m ready for audio output and microphone access")
        self.devstatus = label(
            "Choose endpoints and check settings. Hardware IDs can change.", "muted"
        )
        self.devstatus.setWordWrap(True)
        return box(
            label("Audio & calibration", "heading"),
            card(
                label("DUPLEX PROFILE   /   48 kHz   •   4 IN   /   2 OUT", "tag"),
                box(label("Input"), self.inp, label("Output"), self.out),
                box(
                    label("Tone amplitude"),
                    self.amp,
                    None,
                    button("Refresh", self.populate),
                    button("Check & save", self.check_devices, "primary"),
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
                label("SIGNAL QUALITY   /   LAST MONITOR FRAME", "tag"),
                self.quality,
                label(
                    "SNR is carrier power relative to the median outer-bin noise. For weak reception, check Windows audio enhancements.",
                    "muted",
                ),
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
        self.trials = W.QComboBox()
        self.trials.addItems(["5   /   Smoke test", "50   /   Balanced study"])
        self.hand = W.QComboBox()
        self.hand.addItems(["Choose hand…", "LEFT", "RIGHT"])
        self.measures = []
        for _ in range(2):
            spin = W.QDoubleSpinBox()
            spin.setRange(1, 100)
            spin.setValue(15)
            self.measures.append(spin)
        self.task = label("Create or resume a local session.", "heading")
        self.task.setWordWrap(True)
        self.cue = label("Ready", "number")
        self.take_btn = button("Begin attempt", self.attempt, "primary")
        self.schematic = Schematic()
        self.stats = label("WAV recording is enabled only for guided attempts.", "muted")
        self.stats.setWordWrap(True)
        self.cm, self.sec = W.QLineEdit(), W.QLineEdit()
        self.cm.setPlaceholderText("Measured cm")
        self.sec.setPlaceholderText("Measured seconds")
        self.answers = [
            button(t, lambda k=k: self.decide(k))
            for t, k in [("Accept", "accept"), ("Repeat", "repeat"), ("Skip", "skip")]
        ]
        return box(
            label("Guided study", "heading"),
            card(
                box(
                    self.trials,
                    label("Middle → left / right (cm)"),
                    *self.measures,
                    None,
                    button("Resume", lambda: self.session(True)),
                    button("New session", lambda: self.session(False), "primary"),
                ),
                label(
                    "Targets use the distances above. Mark near / far at 10 / 30 cm from the edge. Keep lateral paths 20 cm from the edge.",
                    "muted",
                ),
            ),
            box(
                card(label("TOP VIEW", "tag"), self.schematic),
                card(
                    label("ONE MOVEMENT AT GO   /   HOLD UNTIL STOP", "tag"),
                    self.task,
                    self.cue,
                    label(
                        "Vertical hand, palm facing right. Stay still during countdown.", "muted"
                    ),
                    box(self.hand, self.take_btn),
                ),
            ),
            card(
                self.stats,
                box(
                    label("Optional independent reference"), self.cm, self.sec, None, *self.answers
                ),
            ),
            None,
            vertical=True,
        )

    def session(self, resume):
        if self.pending or self.busy():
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
                    [5, 50][self.trials.currentIndex()],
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
        self.schematic.trial = task[1] if task else None
        self.schematic.update()
        self.task.setText(collect.prompt(task[1]) if task else "Session complete")
        self.cue.setText(f"Trial {task[0]}" if task else "Done")
        self.stats.setText(str(self.folder))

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
                self.note.setText("Saved  •  Predicted " + self.pending["prediction"])
                self.pending = None
                self.next_task()
            except Exception as err:
                self.note.setText(str(err))

    def validation(self):
        self.dataset = W.QComboBox()
        self.dataset.addItems(
            ["November 20   /   Guided development", "November 6   /   Held-out sessions"]
        )
        self.method = W.QComboBox()
        self.matrix = grid(["Actual ↓", *CLASSES, "UNKNOWN", "MULTIPLE", "MISS"], 5)
        self.matrix.setFixedHeight(195)
        self.score = label("Run studio.cmd train and benchmark", "heading")
        self.errs = label("", "muted")
        self.errs.setWordWrap(True)
        self.source_info = label("", "muted")
        self.source_info.setWordWrap(True)
        self.dataset.currentIndexChanged.connect(self.refresh_metrics)
        self.method.currentIndexChanged.connect(self.show_metrics)
        return box(
            label("Validation", "heading"),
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
        self.arm = W.QCheckBox("Enable actions inside this demo")
        self.actions = {}
        controls = box()
        for k, action in enumerate(["Previous", "Next", "Play", "Pause"]):
            combo = W.QComboBox()
            combo.addItems(["Previous", "Next", "Play", "Pause", "None"])
            combo.setCurrentText(action)
            self.actions[CLASSES[k]] = combo
            controls.addWidget(label(CLASSES[k], "muted"))
            controls.addWidget(combo)
        self.slide_no = label("", "tag")
        self.title = label("", "number")
        self.copy = label("", "heading")
        self.copy.setWordWrap(True)
        self.feedback = label("Dry run. No keyboard or external actions.", "muted")
        self.slide_timer = C.QTimer(self)
        self.slide_timer.timeout.connect(self.advance_slide)
        self.arm.toggled.connect(self.disarm_slides)
        self.show_slide()
        return box(
            label("Touchless slides", "heading"),
            card(controls, self.arm),
            card(None, self.slide_no, self.title, self.copy, None),
            card(self.feedback),
            label(
                "Start a stream or replay in Monitor. Contrast gate 0.20   •   Cooldown 0.8 s   •   Esc disarms and stops",
                "muted",
            ),
            vertical=True,
        )

    def advance_slide(self):
        if self.arm.isChecked() and self.play:
            self.slide = (self.slide + 1) % 4
            self.show_slide()

    def disarm_slides(self, armed):
        if not armed:
            self.slide_timer.stop()
            self.play = False
            self.show_slide()
            self.feedback.setText("Dry run. No keyboard or external actions.")

    def show_slide(self):
        slides = [
            (
                "Sound in motion",
                "Two speakers send different tones. A moving hand changes the frequencies of their reflections.",
            ),
            (
                "Eight signal paths",
                "Four microphone channels capture both tones. Correlated microphones share voting weight.",
            ),
            (
                "From shift to speed",
                "Positive shifts indicate a shortening path. Radial-equivalent speed is a projection of hand motion.",
            ),
            (
                "A gesture becomes a command",
                "Only a completed event with enough directional contrast can change these slides.",
            ),
        ]
        self.slide_no.setText(
            f"0{self.slide + 1}    /    04      •      " + ("PLAYING" if self.play else "PAUSED")
        )
        self.title.setText(slides[self.slide][0])
        self.copy.setText(slides[self.slide][1])

    def dispatch(self, e):
        if e.label not in self.actions or e.quality < 0.2 or e.reason:
            self.feedback.setText(f"{e.label}    •    No action, low contrast or incomplete event")
            return
        action = self.actions[e.label].currentText()
        now = time.monotonic()
        if not self.arm.isChecked() or now - self.last_action < 0.8:
            self.feedback.setText(f"Preview    /    {e.label} → {action}")
            return
        self.last_action = now
        self.slide = (self.slide + {"Previous": -1, "Next": 1}.get(action, 0)) % 4
        if action in ("Play", "Pause"):
            self.play = action == "Play"
        if self.play and not self.slide_timer.isActive():
            self.slide_timer.start(4500)
        elif not self.play:
            self.slide_timer.stop()
        self.show_slide()
        self.feedback.setText(f"{e.label} → {action}    •    Local demo only")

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
            self.frames = []
        self.mode = mode
        self.status.setText(mode)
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
        self.worker.deleteLater()
        self.worker = None

    def update_worker(self, value):
        if self.sender() is not self.worker or self.worker.cancel.is_set():
            return
        if self.mode == "RECORDING":
            self.cue.setText(value)
        elif self.mode == "LIVE":
            f, events, counts = value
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
            self.cue.setText("STOP")
            self.stats.setText(
                f"Clipped by mic {value['clipped']}   •   Warnings {value['warnings']}   •   Lost samples {value['lost_samples']}   •   Accept or repeat for execution error"
            )
            self.status.setText("REVIEW")
        else:
            self.status.setText("OFFLINE")

    def failure(self, msg):
        self.status.setText("STOPPED")
        self.arm.setChecked(False)
        self.clear_reading()
        self.note.setText(msg)
        if self.mode == "RECORDING":
            self.cue.setText("Stopped")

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
            self.source.setText("Live input")
            self.compare.setText("Stationary calibration   /   1.6 s")
            self.nav.button(0).click()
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
        self.clear_reading()
        self.frames, self.events, self.info = [], [], {}
        self.timer.stop()
        self.live_frames.clear()
        self.history.setRowCount(0)
        self.counts.setText("EVENT LOG")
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
        if self.frames and not self.busy():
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
            self.note.setText("Live paused with audio closed. Start live to calibrate again.")
        elif self.frames and not self.busy():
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
        self.idx = min(max(self.idx + 1, due), len(self.frames) - 1)
        self.timeline.setValue(self.idx)
        f = self.frames[self.idx]
        self.draw(f, self.frames[max(0, self.idx - 320) : self.idx + 1])
        ended = self.idx == len(self.frames) - 1
        while self.next_event < len(self.events) and (
            ended or self.events[self.next_event].decision <= f.t + 0.128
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
        self.idx = index
        self.timeline.setValue(index)
        self.clock.setText(f"{self.frames[index].t:.2f} s")
        self.history.setRowCount(0)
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
                if f.state == "CALIBRATING"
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
        self.frequency.setYRange(
            -max(100, np.nanmax(abs(y), initial=0) * 1.1),
            max(100, np.nanmax(abs(y), initial=0) * 1.1),
            padding=0,
        )
        self.velocity.setYRange(0, max(1, np.nanmax(v, initial=0) * 1.1), padding=0)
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
                if f.state == "CALIBRATING"
                else "Input stream   /   No recording"
            )

    def add_event(self, e):
        self.result.setText(ARROWS.get(e.label, "") + "   " + e.label)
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
            e.reason or f"DSP {e.dsp}, median {fmt(e.median)} m/s, path {fmt(e.path)} m"
        )
        if self.history.rowCount() > 100:
            self.history.removeRow(100)
        self.counts.setText(f"EVENT LOG    /    {e.id:02}")

    def save_results(self):
        if not self.frames:
            self.note.setText("Load a replay to export.")
            return
        try:
            folder = RUNS / "exports" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            replay.export(folder, self.events, self.frames, self.info)
            self.grab().save(str(folder / "monitor.png"))
            self.note.setText(f"Saved traces, events and current view in {folder}")
        except Exception as err:
            self.note.setText(str(err))

    def stop(self):
        self.live_start_pending = False
        self.arm.setChecked(False)
        self.timer.stop()
        if self.worker:
            self.worker.cancel.set()
        self.clear_reading()
        self.status.setText("STOPPED")
        self.note.setText("Stopped   •   Demo disarmed")
        if self.mode == "RECORDING":
            self.cue.setText("Stopped")
        self.mode = ""
        self.frames = []
        self.timeline.setEnabled(False)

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
