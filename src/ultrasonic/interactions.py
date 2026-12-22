"""Small visual interactions. Controls keep native keyboard and accessibility behavior."""

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from .responsive import Row
from .theme import colors
from .widgets import box, card, label


def motion_setting():
    motion = W.QCheckBox("Interface animations")
    motion.setToolTip(
        "Change the motion preference in Settings. This choice is saved locally."
    )
    hints = W.QApplication.styleHints()
    enabled = W.QApplication.style().styleHint(W.QStyle.SH_Widget_Animate)
    if hasattr(hints, "accessibility") and hasattr(
        hints.accessibility(), "motionPreference"
    ):
        enabled = (
            hints.accessibility().motionPreference()
            != C.Qt.MotionPreference.ReducedMotion
        )
    motion.setChecked(bool(enabled))
    return motion


def transition(widget, setter, duration=160):
    anim = C.QVariantAnimation(widget)
    anim.setDuration(duration)
    anim.setEasingCurve(C.QEasingCurve.OutCubic)
    anim.valueChanged.connect(setter)
    return anim


class TabStrip(W.QWidget):
    """The ink stays still. Only the background moves between controls."""

    def __init__(self, group, motion):
        super().__init__()
        self.group = group
        self.motion = motion
        layout = box(*group.buttons(), space=4)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        self.pill = C.QRectF()
        self.glide = transition(self, self.place)
        group.buttonToggled.connect(self.select)
        motion.toggled.connect(self.snap)

    def place(self, rect):
        self.pill = rect
        self.update()

    def select(self, tab, checked):
        if not checked:
            return
        self.glide.stop()
        if self.motion.isChecked() and self.isVisible() and self.pill.isValid():
            self.glide.setStartValue(self.pill)
            self.glide.setEndValue(C.QRectF(tab.geometry()))
            self.glide.start()
        else:
            self.snap()

    def snap(self):
        self.glide.stop()
        if tab := self.group.checkedButton():
            self.place(C.QRectF(tab.geometry()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.snap()

    def showEvent(self, event):
        super().showEvent(event)
        self.snap()

    def paintEvent(self, event):
        with G.QPainter(self) as p:
            p.setRenderHint(G.QPainter.Antialiasing)
            p.setPen(G.QPen(G.QColor(colors(self).grid), 1))
            p.setBrush(G.QColor(colors(self).selection))
            p.drawRoundedRect(self.pill.adjusted(0.5, 0.5, -0.5, -0.5), 16, 16)


class ActionSwitch(W.QCheckBox):
    """Latched demo permission with a visibly compressed thumb during a press."""

    def __init__(self, text, motion):
        super().__init__(text)
        self.motion = motion
        self.position = 0.0
        self.setCursor(C.Qt.PointingHandCursor)
        self.setSizePolicy(W.QSizePolicy.Fixed, W.QSizePolicy.Fixed)
        self.slide = transition(self, self.place, 130)
        self.toggled.connect(self.move_thumb)
        motion.toggled.connect(self.snap)

    def sizeHint(self):
        return C.QSize(self.fontMetrics().horizontalAdvance(self.text()) + 64, 32)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def place(self, value):
        self.position = value
        self.update()

    def snap(self):
        self.slide.stop()
        self.place(float(self.isChecked()))

    def move_thumb(self, on):
        self.slide.stop()
        if self.motion.isChecked() and self.isVisible():
            self.slide.setStartValue(self.position)
            self.slide.setEndValue(float(on))
            self.slide.start()
        else:
            self.snap()

    def paintEvent(self, event):
        with G.QPainter(self) as p:
            p.setRenderHint(G.QPainter.Antialiasing)
            y = self.height() / 2
            if self.hasFocus():
                p.setPen(G.QPen(G.QColor(colors(self).left), 1))
                p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 14, 14)
            p.setPen(C.Qt.NoPen)
            p.setBrush(G.QColor(colors(self).left if self.isChecked() else colors(self).muted))
            p.drawRoundedRect(C.QRectF(5, y - 11, 40, 22), 11, 11)
            squash = 4 if self.isDown() and self.motion.isChecked() else 0
            p.setBrush(G.QColor(colors(self).paper))
            p.drawRoundedRect(
                C.QRectF(8 + (18 - squash) * self.position, y - 8, 16 + squash, 16),
                8,
                8,
            )
            p.setPen(G.QColor(colors(self).ink))
            p.drawText(
                self.rect().adjusted(54, 0, -4, 0), C.Qt.AlignVCenter, self.text()
            )


class AnalysisButton(W.QPushButton):
    """Show work in progress without estimating the fraction of a file processed."""

    def __init__(self, text, callback, motion):
        super().__init__(text)
        self.idle_text = text
        self.motion = motion
        self.setCursor(C.Qt.PointingHandCursor)
        self.clicked.connect(lambda: callback())
        self.sweep = transition(self, lambda _: self.update(), 1050)
        self.sweep.setStartValue(0.0)
        self.sweep.setEndValue(1.0)
        self.sweep.setLoopCount(-1)
        self.sweep.setEasingCurve(C.QEasingCurve.InOutSine)
        self.working = False
        motion.toggled.connect(self.update_motion)

    def set_working(self, working):
        if self.working == working:
            return
        self.working = working
        self.setObjectName("analysis" if working else "")
        self.style().unpolish(self)
        self.style().polish(self)
        if working:
            self.setMinimumWidth(self.sizeHint().width())
        self.setText("Loading" if working else self.idle_text)
        self.update_motion()

    def update_motion(self):
        if self.working and self.motion.isChecked():
            self.sweep.start()
        else:
            self.sweep.stop()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.working:
            with G.QPainter(self) as p:
                p.setRenderHint(G.QPainter.Antialiasing)
                p.setPen(C.Qt.NoPen)
                p.setBrush(G.QColor(colors(self).right))
                width = self.width() - 22
                t = self.sweep.currentValue() if self.motion.isChecked() else 0.5
                p.drawRoundedRect(
                    C.QRectF(11 + width * 0.65 * t, self.height() - 4, width * 0.35, 3),
                    1.5,
                    1.5,
                )


def loading_panel():
    """Mirror the dashboard while the worker runs, with no simulated measurements."""

    def placeholder(width):
        line = W.QFrame()
        line.setFixedHeight(9)
        line.setMaximumWidth(width)
        line.setObjectName("placeholder")
        return line

    def metric(name):
        return card(label(name, "tag"), placeholder(82), placeholder(148))

    panel = W.QWidget()
    metrics = Row(760,
        metric("CURRENT STATE"), metric("RADIAL SPEED   /   m/s"), metric("LAST EVENT")
    )
    for i, stretch in enumerate((3, 3, 5)):
        metrics.setStretch(i, stretch)
    layout = box(
        metrics,
        card(
            None,
            label("Preparing replay", "heading"),
            label("Analyzing the signal locally. Audio devices stay off.", "muted"),
            None,
        ),
        card(label("EVENT LOG", "tag"), placeholder(660), placeholder(430)),
        vertical=True,
    )
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setStretch(1, 1)
    panel.setLayout(layout)
    return panel
