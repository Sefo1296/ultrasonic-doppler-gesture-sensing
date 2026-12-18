"""Shared Qt controls."""

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

STYLE = """
QWidget {background:#0a1220;color:#e8f1fa;font:14px 'Segoe UI';}
QLabel {background:transparent;}
QToolTip {color:#ebf8ff;background:#152b40;border:1px solid #39556e;padding:5px;}
QTableWidget::item:selected {background:#1c4c56;color:#e8feff;border:none;}
QTableWidget::item:hover {background:#19354a;}
QScrollBar:vertical {background:#101e30;width:10px;margin:0;}
QScrollBar::handle:vertical {background:#36536e;min-height:20px;border-radius:4px;}
QScrollBar::handle:vertical:hover {background:#5893a4;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QComboBox QAbstractItemView {background:#15283d;color:#edf6ff;selection-background-color:#225660;selection-color:white;}
QPushButton:focus,QLineEdit:focus,QComboBox:focus {border:1px solid #71dabf;}
QPushButton#minor {min-height:16px;padding:3px 12px;font-weight:600;color:#8ce9d9;}
QPushButton#minor:disabled {color:#778a9e;}
QLabel#cue {font:600 20px 'Segoe UI';}

QFrame#card {background:#101e30;border:1px solid #22344b;border-radius:12px;}
QLabel#heading {font:600 23px 'Segoe UI';}
QLabel#muted {color:#a3b6ce;font:13px 'Segoe UI';}
QLabel#tag {font:600 12px 'Segoe UI';color:#66e0d0;letter-spacing:1px;}
QLabel#number {font:600 36px 'Segoe UI';color:#64edda;}
QLabel#large {font:600 26px 'Segoe UI';color:#f2f7ff;}
QLabel#brand {font:700 21px 'Segoe UI';}
QLabel#badge {padding:6px 12px;background:#14383c;color:#7df4d8;border-radius:6px;font-weight:600;}
QPushButton, QComboBox, QDoubleSpinBox, QLineEdit {
    border:1px solid #304762;background:#182a42;padding:6px 11px;border-radius:6px;min-height:20px;}
QPushButton:hover,QComboBox:hover {border:1px solid #58dcca;background:#203850;}
QPushButton:disabled, QComboBox:disabled {color:#7589a6;background:#121e30;border-color:#1e3048;}
QPushButton#primary {background:#5fe5cd;color:#062623;font-weight:700;border-color:#5fe5cd;}
QPushButton#primary:hover {background:#99f4e4;}
QPushButton#primary:disabled {background:#275855;color:#a8c8c8;border-color:#275855;}
QPushButton#stop {color:#ffafb1;background:#341e2a;border-color:#713946;font-weight:600;}
QPushButton#nav {background:transparent;border:none;color:#a9bad1;font-weight:600;padding:8px 13px;}
QPushButton#nav:checked {background:#1d354a;color:#73ecd9;}
QTableWidget {background:#101e30;alternate-background-color:#142538;border:none;gridline-color:#263951;selection-background-color:#25465d;}
QHeaderView::section {background:#15263a;color:#b0c5dc;border:none;padding:6px;}
QSlider::groove:horizontal {height:4px;background:#253950;}
QSlider::handle:horizontal {background:#65e5d0;width:13px;margin:-5px 0;border-radius:6px;}
QSlider::sub-page:horizontal {background:#65e5d0;}
QCheckBox {background:transparent;spacing:9px;}
QScrollArea {border:0;}
"""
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
            item.setBackground(G.QColor("#165053"))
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
        p.setPen(G.QPen(G.QColor("#344c68"), 2))
        p.setBrush(G.QColor("#192d44"))
        tier = self.trial.get("tier") if self.trial else ""
        edge = tier == "EDGE"
        height = tier == "VERTICAL"
        pad = round(w * 0.24) if edge else 15
        top = h - 52 if height else (round(h / 2) - 24 if edge else 10)
        p.drawRoundedRect(pad, top, w - 2 * pad, 44, 8, 8)
        p.setPen(G.QColor("#dce9fe"))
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
            p.setBrush(G.QColor("#29415b"))
            p.setPen(C.Qt.NoPen)
            p.drawEllipse(pos(k), 5, 5)
        if self.trial:
            a, b = [pos(self.trial[k]) for k in ("origin", "destination")]
            p.setPen(G.QPen(G.QColor("#5ce4cd"), 4))
            p.drawLine(a, b)
            if a != b:
                d = (b - a) / C.QLineF(a, b).length()
                for sign in (-1, 1):
                    p.drawLine(b, b - 16 * d + sign * 9 * C.QPointF(-d.y(), d.x()))
            p.setBrush(G.QColor("#0a1220"))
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
    p.setBrush(G.QColor("#153d48"))
    p.drawRoundedRect(1, 1, 62, 62, 16, 16)
    p.setPen(G.QPen(G.QColor("#65ecdb"), 5, C.Qt.SolidLine, C.Qt.RoundCap))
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
                p.setBrush(G.QColor("#23384b"))
                p.drawEllipse(C.QPointF(i, j), 1, 1)
        p.setPen(G.QPen(G.QColor("#3b5469"), 1.5))
        p.setBrush(G.QColor("#172d40"))
        p.drawRoundedRect(68, 25, 314, 93, 10, 10)
        p.setBrush(G.QColor("#0b1626"))
        p.drawRoundedRect(75, 32, 300, 78, 6, 6)
        for i in range(4):
            p.setBrush(G.QColor("#87a6bd"))
            p.drawEllipse(C.QPointF(204 + i * 14, 40), 1.4, 1.4)
        p.setBrush(G.QColor("#1b3348"))
        p.drawRoundedRect(59, 116, 332, 57, 8, 8)
        p.setPen(C.Qt.NoPen)
        p.setBrush(G.QColor("#456078"))
        for i in range(14):
            for j in range(3):
                p.drawRoundedRect(124 + i * 14, 124 + j * 10, 11, 7, 1.5, 1.5)
        p.drawRoundedRect(188, 156, 74, 11, 3, 3)
        for x, color, txt in [(93, "#68e7d1", "18.5 kHz"), (357, "#ffbf78", "19.0 kHz")]:
            for r in [68, 48, 30, 16, 5]:
                tint = G.QColor(color)
                tint.setAlpha(255 if r == 5 else 18)
                p.setBrush(tint)
                tint.setAlpha(165 if r < 31 else 65)
                p.setPen(G.QPen(tint, 1.2))
                p.drawEllipse(C.QPointF(x, 145), r, r)
            p.setPen(G.QColor(color))
            p.drawText(C.QRectF(x - 42, 63, 84, 24), C.Qt.AlignCenter, txt)
        p.setPen(G.QPen(G.QColor("#c4d9e9"), 2, C.Qt.SolidLine, C.Qt.RoundCap))
        p.drawLine(108, 208, 342, 208)
        for sign, x in [(1, 108), (-1, 342)]:
            for dy in [-6, 6]:
                p.drawLine(x, 208, x + sign * 9, 208 + dy)
        p.setPen(G.QColor("#9db6cc"))
        p.drawText(C.QRectF(85, 214, 280, 26), C.Qt.AlignCenter, "Horizontal swipe area")
        p.end()
