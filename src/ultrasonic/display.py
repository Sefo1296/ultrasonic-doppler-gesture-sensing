"""Local display preferences, separate from audio settings and permissions."""

import json
from pathlib import Path

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from .responsive import Row, Tiles
from .theme import CREAM, THEMES, colors
from .widgets import box, button, label


def preferences(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    valid = {
        key: data[key] for key in ("motion", "grid") if isinstance(data.get(key), bool)
    }
    if isinstance(data.get("theme"), str) and data["theme"] in THEMES:
        valid["theme"] = data["theme"]
    for key, choices in (("seconds", (5, 10, 20)), ("rate", (0.25, 0.5, 1, 1.5, 2))):
        value = data.get(key)
        if type(value) in (int, float) and value in choices:
            valid[key] = value
    actions = data.get("actions")
    if (
        isinstance(actions, list)
        and len(actions) == 4
        and all(isinstance(v, str) for v in actions)
    ):
        valid["actions"] = actions
    return valid


def save_preferences(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = C.QSaveFile(str(path))
    if not out.open(C.QIODevice.WriteOnly):
        raise OSError(out.errorString())
    encoded = json.dumps(data, indent=2).encode("utf8")
    if out.write(encoded) != len(encoded) or not out.commit():
        raise OSError(out.errorString())


class ThemeChoice(W.QPushButton):
    """A labeled color sample with a keyboard focus ring and explicit selection."""

    def __init__(self, scheme):
        super().__init__(scheme.name)
        self.scheme = scheme
        self.setCheckable(True)
        self.setAccessibleName(f"{scheme.name} theme")
        self.setObjectName("themeChoice")
        self.setMinimumWidth(114)
        self.setStyleSheet(
            "QPushButton#themeChoice { min-height:140px; max-height:140px; padding:0; }"
        )
        self.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Fixed)
        self.setCursor(C.Qt.PointingHandCursor)

    def paintEvent(self, event):
        c = self.scheme
        w = self.width()
        with G.QPainter(self) as p:
            p.setRenderHint(G.QPainter.Antialiasing)

            def rect(x, y, width, height, color, radius=4):
                p.setPen(C.Qt.NoPen)
                p.setBrush(G.QColor(color))
                p.drawRoundedRect(C.QRectF(x, y, width, height), radius, radius)

            outline = colors(self).right if self.isChecked() else colors(self).edge
            p.setPen(G.QPen(G.QColor(outline), 2 if self.isChecked() else 1))
            p.setBrush(G.QColor(c.canvas))
            p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 12, 12)
            rect(13, 14, w - 26, 78, c.paper, 8)
            for col, points in (
                (c.left, (53, 53, 51, 42, 28, 45, 51, 53, 53)),
                (c.right, (56, 56, 58, 64, 76, 69, 59, 56, 56)),
            ):
                line = G.QPainterPath()
                line.moveTo(23, points[0])
                for i, y in enumerate(points[1:], 1):
                    dx = (w - 46) / 8
                    mid = 23 + dx * (i - 0.5)
                    line.cubicTo(mid, points[i - 1], mid, y, 23 + dx * i, y)
                p.setPen(G.QPen(G.QColor(col), 2.5, C.Qt.SolidLine, C.Qt.RoundCap))
                p.setBrush(C.Qt.NoBrush)
                p.drawPath(line)
            p.setPen(G.QColor(c.ink))
            font = p.font()
            font.setBold(True)
            p.setFont(font)
            p.drawText(16, 120, c.name)
            if self.isChecked():
                p.setPen(G.QColor(c.left))
                p.drawText(
                    C.QRectF(0, 101, w - 20, 30),
                    C.Qt.AlignRight | C.Qt.AlignVCenter,
                    "✓",
                )
            if self.hasFocus():
                p.setBrush(C.Qt.NoBrush)
                p.setPen(G.QPen(G.QColor(c.ink), 1, C.Qt.SolidLine))
                p.drawRoundedRect(self.rect().adjusted(7, 7, -7, -7), 8, 8)


class Section(W.QFrame):
    """Full-width keyboard-accessible disclosure with a summary when closed."""

    def __init__(self, title, body, expanded=False):
        super().__init__()
        self.setObjectName("section")
        self.toggle = W.QPushButton(title)
        self.toggle.setObjectName("sectionToggle")
        self.toggle.setCheckable(True)
        self.toggle.setCursor(C.Qt.PointingHandCursor)
        self.summary = label("", "muted")
        self.summary.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        self.summary.setAlignment(C.Qt.AlignRight | C.Qt.AlignVCenter)
        self.summary.setAttribute(C.Qt.WA_TransparentForMouseEvents)
        header = box(self.summary)
        header.setContentsMargins(235, 0, 48, 0)
        self.toggle.setLayout(header)
        self.body = W.QWidget()
        self.body.setObjectName("sectionBody")
        body.setContentsMargins(16, 2, 16, 14)
        self.body.setLayout(body)
        layout = box(self.toggle, self.body, vertical=True, space=0)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        self.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Maximum)
        self.toggle.toggled.connect(self.set_expanded)
        self.toggle.clicked.connect(self.reveal)
        self.toggle.setChecked(expanded)
        self.set_expanded(expanded)

    def reveal(self, expanded):
        if not expanded:
            return
        area = self.parentWidget()
        while area and not isinstance(area, W.QScrollArea):
            area = area.parentWidget()
        if area:
            C.QTimer.singleShot(0, self, lambda: area.ensureWidgetVisible(self, 0, 6))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.summary.setVisible(not self.toggle.isChecked() and self.width() >= 710)

    def set_expanded(self, expanded):
        self.body.setVisible(expanded)
        self.summary.setVisible(not expanded and self.width() >= 710)
        self.toggle.setAccessibleDescription("Expanded" if expanded else "Collapsed")


def field(title, widget):
    caption = label(title, "muted")
    caption.setBuddy(widget)
    widget.setAccessibleName(title)
    return box(caption, widget, vertical=True, space=4)


class DisplaySettings(W.QWidget):
    changed = C.Signal()

    def __init__(self, path, motion):
        super().__init__()
        self.path = path
        pref = preferences(path)
        self.system_motion = motion.isChecked()
        self.motion = motion
        self.animation = W.QCheckBox("Interface animations")
        self.animation.setChecked(pref.get("motion", self.system_motion))
        motion.setChecked(self.animation.isChecked())
        self.animation.toggled.connect(motion.setChecked)
        motion.toggled.connect(self.animation.setChecked)
        self.grid = W.QCheckBox("Show plot grid")
        self.grid.setChecked(pref.get("grid", True))
        self.choices = W.QButtonGroup(self)
        tiles = Tiles([(960, 6), (560, 3), (0, 2)], space=9)
        for i, theme in enumerate(THEMES.values()):
            tile = ThemeChoice(theme)
            self.choices.addButton(tile, i)
            tile.setChecked(theme.name == pref.get("theme", CREAM.name))
            tiles.addWidget(tile, 0, i)
        self.choices.buttonClicked.connect(self.apply)
        self.grid.clicked.connect(self.apply)
        self.animation.clicked.connect(self.apply)
        motion.clicked.connect(self.apply)
        self.span = W.QComboBox()
        self.rate = W.QComboBox()
        for seconds in (5, 10, 20):
            self.span.addItem(f"{seconds} seconds", seconds)
        for rate in (0.25, 0.5, 1, 1.5, 2):
            self.rate.addItem(f"{rate:g}×", rate)
        self.span.setCurrentIndex(self.span.findData(pref.get("seconds", 10)))
        self.rate.setCurrentIndex(self.rate.findData(pref.get("rate", 1)))
        for widget in (self.span, self.rate):
            widget.setFocusPolicy(C.Qt.StrongFocus)
            widget.installEventFilter(self)
            widget.currentIndexChanged.connect(self.save)
        self.sections = {}
        self.bindings = {}
        self.feedback = label("", "muted")
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        self.expand = button("Expand all", self.toggle_all, "minor")
        layout = box(
            box(label("Settings", "heading"), None, self.expand),
            self.feedback,
            vertical=True,
            space=8,
        )
        layout.setContentsMargins(0, 0, 8, 0)
        self.setLayout(layout)
        appearance = box(
            tiles,
            Row(
                695,
                self.animation,
                self.grid,
                None,
                button("Restore display defaults", self.restore, "minor"),
                space=28,
            ),
            vertical=True,
        )
        self.add_section("Appearance", appearance, True)

    def add_section(self, title, body, expanded=False):
        section = Section(title, body, expanded)
        self.sections[title] = section
        self.layout().addWidget(section)
        section.toggle.toggled.connect(self.update_expand_label)
        return section.summary

    def update_expand_label(self):
        opened = all(s.toggle.isChecked() for s in self.sections.values())
        self.expand.setText("Collapse all" if opened else "Expand all")

    def toggle_all(self):
        expand = not all(s.toggle.isChecked() for s in self.sections.values())
        for section in self.sections.values():
            section.toggle.setChecked(expand)

    def linked(self, source):
        """Give a setting a second view while the original control owns its state."""
        if isinstance(source, W.QComboBox):
            view = W.QComboBox()
            view.setModel(source.model())
            view.setMaxVisibleItems(12)
            view.setCurrentIndex(source.currentIndex())
            source.currentIndexChanged.connect(view.setCurrentIndex)
            view.activated.connect(source.setCurrentIndex)
            view.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        else:
            view = W.QDoubleSpinBox()
            view.setDecimals(source.decimals())
            view.setRange(source.minimum(), source.maximum())
            view.setSingleStep(source.singleStep())
            view.setValue(source.value())
            view.valueChanged.connect(source.setValue)
            source.valueChanged.connect(view.setValue)
        view.setFocusPolicy(C.Qt.StrongFocus)
        view.installEventFilter(self)
        view.setToolTip(source.toolTip())
        return self.mirror_enabled(source, view)

    def mirror_enabled(self, source, view):
        view.setEnabled(source.isEnabled())
        self.bindings[source] = view
        source.installEventFilter(self)
        return view

    def eventFilter(self, source, event):
        # A scrolling gesture in Settings must not change a device, model or mapping.
        if event.type() == C.QEvent.Wheel and source not in self.bindings:
            event.ignore()
            return True
        if event.type() == C.QEvent.EnabledChange and source in self.bindings:
            self.bindings[source].setEnabled(source.isEnabled())
        return super().eventFilter(source, event)

    def configure(self, studio):
        def go(page):
            return lambda: studio.nav.button(page).click()

        audio = Row(
            965,
            field("Microphone input", self.linked(studio.inp)),
            field("Speaker output", self.linked(studio.out)),
            field("Tone amplitude", self.linked(studio.amp)),
        )
        for i, weight in enumerate((4, 4, 1)):
            audio.setStretch(i, weight)
        self.device_feedback = label("", "muted")
        self.device_feedback.setWordWrap(True)
        self.device_feedback.hide()

        def save_audio():
            studio.check_devices()
            self.device_feedback.setText(studio.devstatus.text())
            self.device_feedback.show()

        refresh = self.mirror_enabled(
            studio.refresh_audio, button("Refresh devices", studio.populate)
        )
        check = self.mirror_enabled(
            studio.check_audio, button("Check and save", save_audio)
        )
        for control in (studio.inp, studio.out):
            control.currentIndexChanged.connect(self.device_feedback.hide)
        studio.amp.valueChanged.connect(self.device_feedback.hide)
        sound = self.add_section(
            "Audio and calibration",
            box(
                audio,
                Row(
                    890,
                    label("48 kHz, four inputs, stereo output", "muted"),
                    None,
                    Row(520, refresh, check),
                    button("Open calibration", go(1)),
                ),
                self.device_feedback,
                vertical=True,
            ),
        )
        monitor = self.add_section(
            "Recognition and playback",
            Row(
                815,
                field("Gesture model", self.linked(studio.model)),
                field("Motion detection", self.linked(studio.mics)),
                field("Chart window", self.span),
                field("Replay speed", self.rate),
            ),
        )
        study = self.add_section(
            "Guided study",
            Row(
                815,
                field("Protocol", self.linked(studio.trials)),
                field("Center to left (cm)", self.linked(studio.measures[0])),
                field("Center to right (cm)", self.linked(studio.measures[1])),
                box(None, button("Open study", go(2)), vertical=True),
            ),
        )
        if studio.method.parent() is not None:
            validation = self.add_section(
                "Validation",
                Row(
                    815,
                    field("Recording set", self.linked(studio.dataset)),
                    field("Method", self.linked(studio.method)),
                    box(None, button("View results", go(3)), vertical=True),
                ),
            )
            studio.dataset.currentTextChanged.connect(validation.setText)
            validation.setText(studio.dataset.currentText())

        actions = Row(
            705, *(field(k.title(), self.linked(v)) for k, v in studio.actions.items())
        )
        actions.setSpacing(18)
        slides = self.add_section(
            "Slide controls",
            box(
                actions,
                Row(
                    665,
                    label("Enable commands in Slide demo.", "muted"),
                    None,
                    button("Restore actions", self.restore_actions),
                    button("Open slide demo", go(4)),
                ),
                vertical=True,
            ),
        )
        self.actions = studio.actions
        self.default_actions = [v.currentText() for v in self.actions.values()]
        saved = preferences(self.path).get("actions", [])
        if len(saved) == len(self.actions) and all(
            v.findText(value) >= 0 for v, value in zip(self.actions.values(), saved)
        ):
            for v, value in zip(self.actions.values(), saved):
                v.setCurrentText(value)
        for v in self.actions.values():
            v.currentIndexChanged.connect(self.save)

        def summaries():
            self.sections["Appearance"].summary.setText(self.scheme.name)
            sound.setText(
                f"Input {studio.inp.currentData()}    Output {studio.out.currentData()}"
                if studio.inp.currentIndex() > 0 and studio.out.currentIndex() > 0
                else "Select audio devices"
            )
            monitor.setText(
                f"{studio.model.currentText()}     {self.rate.currentText()} playback"
            )
            study.setText(studio.trials.currentText())
            slides.setText(
                "    /    ".join(v.currentText() for v in self.actions.values())
            )

        self.changed.connect(summaries)
        self.rate.currentIndexChanged.connect(summaries)
        for source in (
            studio.inp,
            studio.out,
            studio.model,
            studio.trials,
            *self.actions.values(),
        ):
            source.currentIndexChanged.connect(summaries)
        summaries()
        self.layout().addStretch()

    @property
    def scheme(self):
        return self.choices.checkedButton().scheme

    def apply(self):
        self.changed.emit()
        self.save()

    def save(self):
        values = {
            "theme": self.scheme.name,
            "grid": self.grid.isChecked(),
            "motion": self.motion.isChecked(),
        }
        if self.span.currentData() != 10:
            values["seconds"] = self.span.currentData()
        if self.rate.currentData() != 1:
            values["rate"] = self.rate.currentData()
        actions = [v.currentText() for v in self.actions.values()]
        if actions != self.default_actions:
            values["actions"] = actions
        try:
            save_preferences(self.path, values)
            self.feedback.hide()
        except OSError as exc:
            self.feedback.setText(f"Could not save preferences. {exc}")
            self.feedback.show()

    def restore_actions(self):
        for combo, default in zip(self.actions.values(), self.default_actions):
            combo.setCurrentText(default)

    def restore(self):
        self.choices.button(0).setChecked(True)
        self.animation.setChecked(self.system_motion)
        self.grid.setChecked(True)
        self.apply()
