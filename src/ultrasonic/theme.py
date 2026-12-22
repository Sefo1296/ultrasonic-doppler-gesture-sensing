"""Window-scoped palettes shared by Qt widgets, diagrams and signal plots."""

from dataclasses import dataclass
from pathlib import Path

from PySide6 import QtGui as G

PAPER = "#fffcf5"
CANVAS = "#f5efe2"
INK = "#322920"
MUTED = "#675e50"
PINE = "#146347"
CLAY = "#a33d1b"
PLUM = "#784469"
WARNING = "#924509"
GRID = "#aa9c87"
SELECT = "#f4dfc9"


@dataclass(frozen=True)
class Colors:
    name: str
    canvas: str
    paper: str
    ink: str
    muted: str
    left: str
    right: str
    speed: str
    warning: str
    grid: str
    selection: str
    edge: str
    soft: str
    success: str
    dark: bool = False


CREAM = Colors(
    "Cream",
    CANVAS,
    PAPER,
    INK,
    MUTED,
    PINE,
    CLAY,
    PLUM,
    WARNING,
    GRID,
    SELECT,
    "#ded3c1",
    "#eee6d6",
    "#dfead9",
)
SAGE = Colors(
    "Sage",
    "#e6eee6",
    "#f8fcf6",
    "#1b3029",
    "#495e56",
    "#095f44",
    "#984224",
    "#6c4185",
    "#90331f",
    "#8ba39a",
    "#d2e6d7",
    "#bdcfc1",
    "#ddeae1",
    "#cce9d7",
)
GRAPHITE = Colors(
    "Graphite",
    "#17191b",
    "#24272a",
    "#f6f3ea",
    "#c4c5bf",
    "#80dfb5",
    "#ffac79",
    "#dfaff4",
    "#ffbe87",
    "#868b8e",
    "#533d32",
    "#43494c",
    "#33383c",
    "#204b3e",
    True,
)
ROSE = Colors(
    "Rose",
    "#f6e7e5",
    "#fff9f7",
    "#38212c",
    "#694c58",
    "#146158",
    "#952850",
    "#66409a",
    "#90381d",
    "#ad8d96",
    "#f5d6df",
    "#e4c7cd",
    "#f3e1e5",
    "#d9eee5",
)
DUSK = Colors(
    "Dusk",
    "#20182a",
    "#32243e",
    "#fff6e9",
    "#d8c8df",
    "#c1e89e",
    "#ffb98b",
    "#d8b4ff",
    "#ffc2bf",
    "#9983a4",
    "#5e3b4a",
    "#5d4868",
    "#42314f",
    "#344336",
    True,
)
EMBER = Colors(
    "Ember",
    "#1c1815",
    "#2b2520",
    "#fff6e7",
    "#d6c5b5",
    "#8de2d2",
    "#ffb453",
    "#ff9f96",
    "#ffcb8b",
    "#9a8775",
    "#533d23",
    "#4f4235",
    "#3b322a",
    "#1e463e",
    True,
)
THEMES = {c.name: c for c in (CREAM, SAGE, GRAPHITE, ROSE, DUSK, EMBER)}


def colors(widget):
    return getattr(widget.window(), "colors", CREAM)


def palette(base, c=CREAM):
    """Color native popup lists, text selection and focus indicators as well."""
    p = G.QPalette(base)
    roles = G.QPalette.ColorRole
    for role, value in (
        (roles.Window, c.canvas),
        (roles.Base, c.paper),
        (roles.Text, c.ink),
        (roles.WindowText, c.ink),
        (roles.Button, c.paper),
        (roles.ButtonText, c.ink),
        (roles.Highlight, c.right),
        (roles.HighlightedText, c.paper),
        (roles.Accent, c.right),
        (roles.Link, c.left),
        (roles.PlaceholderText, c.muted),
    ):
        p.setColor(role, G.QColor(value))
    return p


def plot_axes(plot, unit, time_label=None, c=CREAM):
    plot.setBackground(c.paper)
    plot.setLabel("left", unit, color=c.muted)
    if time_label:
        plot.setLabel("bottom", time_label, color=c.muted)
    for side in ("left", "bottom"):
        axis = plot.getAxis(side)
        # Pyqtgraph 0.14 recalculates the prefix even when disabling it.
        # An empty range keeps fixed labels (m/s, Hz, s) and ticks in sync.
        axis.setSIPrefixEnableRanges(())
        axis.enableAutoSIPrefix(False)
        axis.setTextPen(c.muted)
        axis.setPen(c.grid)


ICONS = (Path(__file__).resolve().parent / "icons").as_posix()


def stylesheet(c):
    outline = c.grid if c != CREAM else "#b9a889"
    faint = "#a6a7a8" if c.dark else "#796d5d"
    hover = "#ffbe9b" if c.dark else "#873317"
    pressed = "#ed9462" if c.dark else "#662510"
    if c in (ROSE, DUSK, EMBER):
        accent = G.QColor(c.right)
        hover = accent.lighter(110).name() if c.dark else accent.darker(117).name()
        pressed = accent.lighter(124).name() if c.dark else accent.darker(138).name()
        faint = c.muted
    variant = "-dark" if c.dark else ""
    return f"""
QWidget {{background:{c.canvas}; color:{c.ink}; font:14px 'Segoe UI';
         selection-color:{c.paper}; selection-background-color:{c.right};}}
QLabel, QCheckBox {{background:transparent;}}
QToolTip {{color:{c.paper};background:{c.ink};border:1px solid {c.ink};padding:6px;}}
QScrollBar:horizontal {{background:{c.soft};height:10px;margin:0;}}
QScrollBar::handle:horizontal {{background:{c.grid};min-width:28px;border-radius:4px;}}
QScrollBar::handle:horizontal:hover {{background:{c.muted};}}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0;}}
QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal {{background:none;}}
QScrollBar:vertical {{background:{c.soft};width:10px;margin:0;}}
QScrollBar::handle:vertical {{background:{c.grid};min-height:20px;border-radius:4px;}}
QScrollBar::handle:vertical:hover {{background:{c.muted};}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:none;}}
QComboBox::drop-down {{width:22px;border:none;}}
QComboBox::down-arrow {{image:url("{ICONS}/down{variant}.svg");width:13px;height:13px;}}
QDoubleSpinBox {{padding-right:24px;}}
QDoubleSpinBox::up-button,QDoubleSpinBox::down-button {{
    width:20px;border:none;background:transparent;subcontrol-origin:border;}}
QDoubleSpinBox::up-button {{subcontrol-position:top right;}}
QDoubleSpinBox::down-button {{subcontrol-position:bottom right;}}
QDoubleSpinBox::up-arrow {{image:url("{ICONS}/up{variant}.svg");width:11px;height:11px;}}
QDoubleSpinBox::down-arrow {{image:url("{ICONS}/down{variant}.svg");width:11px;height:11px;}}
QComboBox QAbstractItemView {{background:{c.paper};color:{c.ink};border:1px solid {c.grid};
    selection-background-color:{c.selection};selection-color:{c.ink};outline:0;}}
QFrame#card {{background:{c.paper};border:1px solid {c.edge};border-radius:14px;}}
QFrame#section {{background:{c.paper};border:1px solid {c.edge};border-radius:10px;}}
QWidget#sectionBody {{background:transparent;}}
QPushButton#sectionToggle {{text-align:left;background:{c.paper};border:1px solid transparent;
    padding:7px 15px;min-height:26px;font:600 16px 'Segoe UI';border-radius:9px;}}
QPushButton#sectionToggle:hover {{background:{c.soft};}}
QPushButton#sectionToggle:focus {{border-color:{c.left};}}
QPushButton#sectionToggle {{image:url("{ICONS}/down{variant}.svg");image-position:right center;}}
QPushButton#sectionToggle:checked {{image:url("{ICONS}/up{variant}.svg");color:{c.left};}}
QPushButton[resume="true"] {{background:{c.left};border-color:{c.left};color:{c.paper};font-weight:700;}}
QPushButton[resume="true"]:hover {{border-color:{c.ink};}}
QLabel#heading {{font:600 23px 'Segoe UI';}}
QLabel#muted {{color:{c.muted};font:13px 'Segoe UI';}}
QLabel#tag {{font:600 12px 'Segoe UI';color:{c.right};letter-spacing:1px;}}
QLabel#hero {{font:600 38px 'Georgia';color:{c.ink};}}
QLabel#number {{font:600 36px 'Segoe UI';color:{c.left};}}
QLabel#large {{font:600 26px 'Segoe UI';color:{c.ink};}}
QLabel#brand {{font:700 21px 'Segoe UI';}}
QLabel#badge {{padding:6px 12px;background:{c.success};color:{c.left};border-radius:12px;font-weight:600;}}
QLabel#cue {{font:600 20px 'Segoe UI';}}
QPushButton, QComboBox, QDoubleSpinBox, QLineEdit {{
    border:1px solid {outline};background:{c.paper};padding:6px 11px;border-radius:8px;min-height:20px;}}
QPushButton:hover,QComboBox:hover {{border:1px solid {c.right};background:{c.soft};}}
QPushButton:pressed {{background:{c.selection};}}
QPushButton:disabled,QComboBox:disabled,QDoubleSpinBox:disabled,QLineEdit:disabled {{
    color:{faint};background:{c.soft};border-color:{c.edge};}}
QPushButton#primary {{background:{c.right};color:{c.paper};font-weight:700;border-color:{c.right};}}
QPushButton#primary:hover {{background:{hover};}}
QPushButton#primary:pressed {{background:{pressed};}}
QPushButton#primary:disabled {{background:{c.soft};color:{faint};border-color:{c.edge};}}
QPushButton#minor {{min-height:16px;padding:3px 12px;font-weight:600;color:{c.left};}}
QPushButton#minor:disabled {{color:{faint};}}
QPushButton#stop {{border-color:#cb897e;font-weight:600;}}
QPushButton#nav {{background:transparent;border:1px solid transparent;color:{c.ink};
    font-weight:600;padding:7px 13px;border-radius:16px;}}
QPushButton#nav:hover {{background:{c.soft};}}
QPushButton#nav:checked {{background:transparent;color:{c.right};}}
QPushButton#analysis:disabled {{color:{c.right};background:{c.paper};}}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QDoubleSpinBox:focus,
QPushButton#minor:focus,QPushButton#stop:focus,QPushButton#nav:focus,QPushButton#primary:focus {{
    border:1px solid {c.left};}}
QTableWidget {{background:{c.paper};alternate-background-color:{c.canvas};border:none;
    gridline-color:{c.edge};selection-background-color:{c.selection};selection-color:{c.ink};}}
QTableWidget::item:selected {{background:{c.selection};color:{c.ink};border:none;}}
QTableWidget::item:hover:!selected {{background:{c.soft};}}
QHeaderView::section {{background:{c.soft};color:{c.ink};border:none;padding:6px;font-weight:600;}}
QProgressBar {{border:none;background:{c.edge};border-radius:4px;}}
QProgressBar::chunk {{background:{c.left};border-radius:4px;}}
QSlider::groove:horizontal {{height:4px;background:{c.edge};border-radius:2px;}}
QSlider::handle:horizontal {{background:{c.right};width:14px;margin:-5px 0;border-radius:7px;}}
QSlider::handle:horizontal:focus {{background:{c.left};}}
QSlider::sub-page:horizontal {{background:{c.right};}}
QCheckBox {{spacing:9px;}}
QCheckBox::indicator {{width:16px;height:16px;border:1px solid {outline};
    background:{c.paper};border-radius:4px;}}
QCheckBox::indicator:checked {{image:url("{ICONS}/check{variant}.svg");background:{c.left};border-color:{c.left};}}
QCheckBox::indicator:hover,QCheckBox::indicator:focus {{border:2px solid {c.right};width:14px;height:14px;}}
QScrollArea {{border:0;}}
QLabel#leftKey {{color:{c.left};font-size:13px;font-weight:600;}}
QLabel#rightKey {{color:{c.right};font-size:13px;font-weight:600;}}
QFrame#placeholder {{background:{c.soft};border-radius:4px;}}
QPushButton#stop {{background:{"#462728" if c.dark else "#fcece5"};color:{"#ffb8ac" if c.dark else "#902c25"};}}
QPushButton#stop:hover {{background:#922a25;color:#ffffff;}}
"""


STYLE = stylesheet(CREAM)
