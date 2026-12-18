"""Shared Qt controls."""

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from .theme import CLAY, INK, MUTED, PAPER, PINE

ARROWS = {"LEFT": "←", "RIGHT": "→", "TOWARD": "↑", "AWAY": "↓", "IDLE": "○", "UNKNOWN": "?"}


def label(text="", role=""):
    w = W.QLabel(text)
    w.setTextFormat(C.Qt.PlainText)
    w.setObjectName(role)
    return w


def button(text, fn, role=""):
    b = W.QPushButton(text)
    b.setObjectName(role)
    b.setCursor(C.Qt.PointingHandCursor)
    b.clicked.connect(lambda: fn())
    return b


def box(*widgets, vertical=False, space=10):
    layout = W.QVBoxLayout() if vertical else W.QHBoxLayout()
    layout.setSpacing(space)
    for item in widgets:
        if item is None:
            layout.addStretch()
        elif isinstance(item, W.QLayout):
            layout.addLayout(item)
        else:
            layout.addWidget(item)
    return layout


def card(*items):
    w = W.QFrame()
    w.setObjectName("card")
    layout = box(*items, vertical=True, space=7)
    layout.setContentsMargins(18, 14, 18, 14)
    w.setLayout(layout)
    return w


def carrier_key():
    left, right = label("━━  18.5 kHz"), label("┅┅  19.0 kHz")
    for widget, color in [(left, PINE), (right, CLAY)]:
        widget.setStyleSheet(f"color:{color};font-weight:600;font-size:13px;")
    return box(left, right, space=16)


def grid(headers, n=0):
    w = W.QTableWidget(n, len(headers))
    w.setHorizontalHeaderLabels(headers)
    w.horizontalHeader().setSectionResizeMode(W.QHeaderView.Stretch)
    w.verticalHeader().hide()
    w.setShowGrid(False)
    w.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
    w.setSelectionBehavior(W.QAbstractItemView.SelectRows)
    return w


def fill(w, i, values, color=False):
    for j, v in enumerate(values):
        item = W.QTableWidgetItem(str(v))
        item.setTextAlignment(C.Qt.AlignCenter)
        if color and j == i + 1:
            item.setBackground(G.QColor("#d7e9d8"))
        w.setItem(i, j, item)


def fmt(x):
    return "—" if x is None else f"{x:.3f}"


class Schematic(W.QWidget):
    trial = None

    def __init__(self):
        super().__init__()
        self.setMinimumSize(380, 210)

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(G.QPen(G.QColor("#99876c"), 2))
        p.setBrush(G.QColor("#eee3cd"))
        tier = self.trial.get("tier") if self.trial else ""
        edge = tier == "EDGE"
        height = tier == "VERTICAL"
        pad = round(w * 0.24) if edge else 15
        top = h - 52 if height else (round(h / 2) - 24 if edge else 10)
        p.drawRoundedRect(pad, top, w - 2 * pad, 44, 8, 8)
        p.setPen(G.QColor(INK))
        for x, t in zip(
            ([0.31, 0.5, 0.69] if edge else [0.22, 0.5, 0.78]),
            (["L", "Laptop", "R"] if edge else ["Left speaker", "Laptop", "Right speaker"]),
            strict=False,
        ):
            p.drawText(C.QRectF(w * x - 65, top, 130, 44), C.Qt.AlignCenter, t)
        points = {
            "MIDDLE": (0.5, 0.53),
            "LEFT SPEAKER": (0.22, 0.53),
            "RIGHT SPEAKER": (0.78, 0.53),
            "NEAR LEFT": (0.22, 0.24),
            "NEAR RIGHT": (0.78, 0.24),
            "FAR LEFT": (0.22, 0.83),
            "FAR RIGHT": (0.78, 0.83),
        }

        if edge:
            points = {
                "OUTER LEFT": (0.055, 0.18),
                "LEFT SPEAKER": (0.31, 0.18),
                "RIGHT SPEAKER": (0.69, 0.18),
                "OUTER RIGHT": (0.945, 0.18),
            }
        elif height:
            points = {}
            for side, x in [("LEFT", 0.22), ("RIGHT", 0.78)]:
                points["LOW " + side] = (x, 0.53)
                points["HIGH " + side] = (x, 0.13)
            for y, txt in [(0.53, "10 cm"), (0.13, "25 cm")]:
                p.drawText(C.QRectF(w / 2 - 40, h * y - 11, 80, 22), C.Qt.AlignCenter, txt)

        def pos(k):
            x, y = points[k]
            return C.QPointF(x * w, y * h if edge or height else 60 + y * (h - 70))

        for k in points:
            p.setBrush(G.QColor("#9a8970"))
            p.setPen(C.Qt.NoPen)
            p.drawEllipse(pos(k), 5, 5)
        if self.trial:
            a, b = [pos(self.trial[k]) for k in ("origin", "destination")]
            p.setPen(G.QPen(G.QColor(CLAY), 4))
            p.drawLine(a, b)
            if a != b:
                d = (b - a) / C.QLineF(a, b).length()
                for sign in (-1, 1):
                    p.drawLine(b, b - 16 * d + sign * 9 * C.QPointF(-d.y(), d.x()))
            p.setBrush(G.QColor(PAPER))
            p.drawEllipse(a, 9, 9)
            if edge:
                p.drawText(C.QRectF(a.x() - 26, a.y() - 36, 52, 22), C.Qt.AlignCenter, "Start")
                p.drawText(C.QRectF(w / 2 - 70, h - 42, 140, 24), C.Qt.AlignCenter, "15 cm travel")
            else:
                p.drawText(
                    a + C.QPointF(-50 if a.x() > w * 0.65 else 16, 5), "Start" if a != b else "Hold"
                )
        p.end()


def studio_icon():
    image = G.QPixmap(64, 64)
    image.fill(C.Qt.transparent)
    p = G.QPainter(image)
    p.setRenderHint(G.QPainter.Antialiasing)
    p.setPen(C.Qt.NoPen)
    p.setBrush(G.QColor(CLAY))
    p.drawRoundedRect(1, 1, 62, 62, 16, 16)
    p.setPen(G.QPen(G.QColor(PAPER), 5, C.Qt.SolidLine, C.Qt.RoundCap))
    for i, h in enumerate([5, 13, 21, 9, 14, 5]):
        p.drawLine(12 + 8 * i, 32 - h, 12 + 8 * i, 32 + h)
    p.end()
    return G.QIcon(image)


class WorkspaceMap(W.QWidget):
    """An orientation guide, with no simulated measurements."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(310, 210)
        self.setAccessibleName("Keep horizontal swipes between the two speakers")

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        scale = min(self.width() / 455, self.height() / 242)
        p.scale(scale, scale)
        p.translate(-225, -120)
        p.setPen(C.Qt.NoPen)
        for i in range(7, 451, 14):
            for j in range(8, 238, 14):
                p.setBrush(G.QColor("#e4d9c3"))
                p.drawEllipse(C.QPointF(i, j), 1, 1)
        p.setPen(G.QPen(G.QColor("#9d8f77"), 1.5))
        p.setBrush(G.QColor("#e4d9c4"))
        p.drawRoundedRect(68, 25, 314, 93, 10, 10)
        p.setBrush(G.QColor("#f9f4e9"))
        p.drawRoundedRect(75, 32, 300, 78, 6, 6)
        for i in range(4):
            p.setBrush(G.QColor("#776952"))
            p.drawEllipse(C.QPointF(204 + i * 14, 40), 1.4, 1.4)
        p.setBrush(G.QColor("#eaddc5"))
        p.drawRoundedRect(59, 116, 332, 57, 8, 8)
        p.setPen(C.Qt.NoPen)
        p.setBrush(G.QColor("#aa997e"))
        for i in range(14):
            for j in range(3):
                p.drawRoundedRect(124 + i * 14, 124 + j * 10, 11, 7, 1.5, 1.5)
        p.drawRoundedRect(188, 156, 74, 11, 3, 3)
        for x, color, txt in [(93, PINE, "18.5 kHz"), (357, CLAY, "19.0 kHz")]:
            for r in [68, 48, 30, 16, 5]:
                tint = G.QColor(color)
                tint.setAlpha(255 if r == 5 else 18)
                p.setBrush(tint)
                tint.setAlpha(165 if r < 31 else 65)
                p.setPen(G.QPen(tint, 1.2))
                p.drawEllipse(C.QPointF(x, 145), r, r)
            p.setPen(G.QColor(color))
            p.drawText(C.QRectF((123 if x < 225 else 327) - 42, 51, 84, 24), C.Qt.AlignCenter, txt)
        p.setPen(G.QPen(G.QColor(INK), 2, C.Qt.SolidLine, C.Qt.RoundCap))
        p.drawLine(108, 208, 342, 208)
        for sign, x in [(1, 108), (-1, 342)]:
            for dy in [-6, 6]:
                p.drawLine(x, 208, x + sign * 9, 208 + dy)
        p.setPen(G.QColor(MUTED))
        p.drawText(C.QRectF(85, 214, 280, 26), C.Qt.AlignCenter, "Horizontal swipe area")
        p.end()
