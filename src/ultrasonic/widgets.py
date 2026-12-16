"""Shared Qt controls."""

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

STYLE = """
QWidget {background:#0a1220;color:#e8f1fa;font:14px 'Segoe UI';}
QLabel {background:transparent;}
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
QTableWidget {background:#101e30;border:none;gridline-color:#263951;selection-background-color:#25465d;}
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
        p.drawRoundedRect(15, 10, w - 30, 48, 8, 8)
        p.setPen(G.QColor("#dce9fe"))
        for x, t in zip(
            [0.22, 0.5, 0.78], ["Left speaker", "Laptop", "Right speaker"], strict=False
        ):
            p.drawText(C.QRectF(w * x - 65, 12, 130, 44), C.Qt.AlignCenter, t)
        points = {
            "MIDDLE": (0.5, 0.53),
            "LEFT SPEAKER": (0.22, 0.53),
            "RIGHT SPEAKER": (0.78, 0.53),
            "NEAR LEFT": (0.22, 0.24),
            "NEAR RIGHT": (0.78, 0.24),
            "FAR LEFT": (0.22, 0.83),
            "FAR RIGHT": (0.78, 0.83),
        }

        def pos(k):
            x, y = points[k]
            return C.QPointF(x * w, 60 + y * (h - 70))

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
            p.drawText(a + C.QPointF(16, 5), "Start" if a != b else "Hold")
        p.end()
