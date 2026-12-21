"""Local display preferences, separate from audio settings and permissions."""

import json
from pathlib import Path

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from .theme import CREAM, THEMES, colors
from .widgets import box, button, card, label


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
        self.setMinimumWidth(161)
        self.setStyleSheet(
            "QPushButton#themeChoice { min-height:145px; max-height:145px; padding:0; }"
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
            rect(20, 17, 15, 15, c.right)
            rect(43, 21, 65, 7, c.ink)
            rect(w - 66, 18, 46, 12, c.success, 6)
            end = round(w * 0.42)
            rect(20, 41, end - 24, 53, c.paper, 7)
            rect(31, 52, end - 48, 5, c.grid)
            rect(31, 66, (end - 50) * 0.75, 11, c.left)
            rect(end + 5, 41, w - end - 25, 53, c.paper, 7)
            for i, color in enumerate((c.left, c.right, c.speed)):
                x = end + 17 + i * (w - end - 44) / 3
                rect(x, 55 + i * 3, (w - end - 58) / 3, 25 - i * 3, color, 4)
            p.setPen(G.QColor(c.ink))
            font = p.font()
            font.setBold(True)
            p.setFont(font)
            p.drawText(20, 122, c.name)
            if self.isChecked():
                p.setPen(G.QColor(c.left))
                p.drawText(
                    C.QRectF(0, 101, w - 20, 30),
                    C.Qt.AlignRight | C.Qt.AlignVCenter,
                    "✓  Selected" if w >= 190 else "✓",
                )
            if self.hasFocus() or self.underMouse():
                p.setBrush(C.Qt.NoBrush)
                p.setPen(G.QPen(G.QColor(c.ink), 1, C.Qt.DotLine))
                p.drawRoundedRect(self.rect().adjusted(7, 7, -7, -7), 8, 8)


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
        tiles = box(space=10)
        for i, theme in enumerate(THEMES.values()):
            tile = ThemeChoice(theme)
            self.choices.addButton(tile, i)
            tile.setChecked(theme.name == pref.get("theme", CREAM.name))
            tiles.addWidget(tile, 1)
        self.choices.buttonClicked.connect(self.apply)
        self.grid.clicked.connect(self.apply)
        self.animation.clicked.connect(self.apply)
        motion.clicked.connect(self.apply)
        self.feedback = label("Display preferences are saved on this device.", "muted")
        self.feedback.setWordWrap(True)
        layout = box(
            box(
                label("Settings", "heading"),
                None,
                button("Restore display defaults", self.restore),
            ),
            card(label("COLOR THEME", "tag"), tiles),
            card(
                label("DISPLAY", "tag"),
                box(
                    self.animation,
                    None,
                    label(
                        "Tab transitions, switches, search and loading effects", "muted"
                    ),
                ),
                box(
                    self.grid,
                    None,
                    label("Grid lines on Monitor and Event review", "muted"),
                ),
            ),
            self.feedback,
            None,
            vertical=True,
            space=14,
        )
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

    @property
    def scheme(self):
        return self.choices.checkedButton().scheme

    def apply(self):
        self.changed.emit()
        values = {
            "theme": self.scheme.name,
            "grid": self.grid.isChecked(),
            "motion": self.motion.isChecked(),
        }
        try:
            save_preferences(self.path, values)
            self.feedback.setText(
                "Saved on this device. Audio settings and recognition are unchanged."
            )
        except OSError as exc:
            self.feedback.setText(
                f"Applied for this session. Could not save preferences. {exc}"
            )

    def restore(self):
        self.choices.button(0).setChecked(True)
        self.animation.setChecked(self.system_motion)
        self.grid.setChecked(True)
        self.apply()
