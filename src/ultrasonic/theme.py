"""Cream desktop palette shared by Qt widgets, diagrams and signal plots."""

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


def palette(base):
    """Color native popup lists, text selection and focus indicators as well."""
    p = G.QPalette(base)
    roles = G.QPalette.ColorRole
    for role, value in (
        (roles.Window, CANVAS), (roles.Base, PAPER), (roles.Text, INK),
        (roles.WindowText, INK), (roles.Button, PAPER), (roles.ButtonText, INK),
        (roles.Highlight, CLAY), (roles.HighlightedText, PAPER),
        (roles.Accent, CLAY), (roles.Link, PINE), (roles.PlaceholderText, MUTED),
    ):
        p.setColor(role, G.QColor(value))
    return p


def plot_axes(plot, unit, time_label=None):
    plot.setBackground(PAPER)
    plot.setLabel("left", unit, color=MUTED)
    if time_label:
        plot.setLabel("bottom", time_label, color=MUTED)
    for side in ("left", "bottom"):
        axis = plot.getAxis(side)
        axis.enableAutoSIPrefix(False)
        axis.setTextPen(MUTED)
        axis.setPen(GRID)


ICONS = (Path(__file__).resolve().parent / "icons").as_posix()

STYLE = f"""
QWidget {{background:{CANVAS}; color:{INK}; font:14px 'Segoe UI';
         selection-color:{PAPER}; selection-background-color:{CLAY};}}
QLabel, QCheckBox {{background:transparent;}}
QToolTip {{color:{PAPER};background:{INK};border:1px solid {INK};padding:6px;}}
QScrollBar:vertical {{background:#eee6d6;width:10px;margin:0;}}
QScrollBar::handle:vertical {{background:#ad9d87;min-height:20px;border-radius:4px;}}
QScrollBar::handle:vertical:hover {{background:#79644d;}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:none;}}
QComboBox::drop-down {{width:22px;border:none;}}
QComboBox::down-arrow {{image:url("{ICONS}/down.svg");width:13px;height:13px;}}
QDoubleSpinBox {{padding-right:24px;}}
QDoubleSpinBox::up-button,QDoubleSpinBox::down-button {{
    width:20px;border:none;background:transparent;subcontrol-origin:border;}}
QDoubleSpinBox::up-button {{subcontrol-position:top right;}}
QDoubleSpinBox::down-button {{subcontrol-position:bottom right;}}
QDoubleSpinBox::up-arrow {{image:url("{ICONS}/up.svg");width:11px;height:11px;}}
QDoubleSpinBox::down-arrow {{image:url("{ICONS}/down.svg");width:11px;height:11px;}}
QComboBox QAbstractItemView {{background:{PAPER};color:{INK};border:1px solid {GRID};
    selection-background-color:{SELECT};selection-color:{INK};outline:0;}}
QFrame#card {{background:{PAPER};border:1px solid #ded3c1;border-radius:14px;}}
QLabel#heading {{font:600 23px 'Segoe UI';}}
QLabel#muted {{color:{MUTED};font:13px 'Segoe UI';}}
QLabel#tag {{font:600 12px 'Segoe UI';color:{CLAY};letter-spacing:1px;}}
QLabel#hero {{font:600 38px 'Georgia';color:{INK};}}
QLabel#number {{font:600 36px 'Segoe UI';color:{PINE};}}
QLabel#large {{font:600 26px 'Segoe UI';color:{INK};}}
QLabel#brand {{font:700 21px 'Segoe UI';}}
QLabel#badge {{padding:6px 12px;background:#dfead9;color:#23593d;border-radius:12px;font-weight:600;}}
QLabel#cue {{font:600 20px 'Segoe UI';}}
QPushButton, QComboBox, QDoubleSpinBox, QLineEdit {{
    border:1px solid #c5b598;background:{PAPER};padding:6px 11px;border-radius:8px;min-height:20px;}}
QPushButton:hover,QComboBox:hover {{border:1px solid #b7633f;background:#f9e9d7;}}
QPushButton:pressed {{background:#eed4b7;}}
QPushButton:disabled,QComboBox:disabled,QDoubleSpinBox:disabled,QLineEdit:disabled {{
    color:#827866;background:#efe9dd;border-color:#ded4c4;}}
QPushButton#primary {{background:{CLAY};color:{PAPER};font-weight:700;border-color:{CLAY};}}
QPushButton#primary:hover {{background:#873317;}}
QPushButton#primary:pressed {{background:#662510;}}
QPushButton#primary:disabled {{background:#e6dbca;color:#796c5a;border-color:#ddcfb9;}}
QPushButton#minor {{min-height:16px;padding:3px 12px;font-weight:600;color:{PINE};}}
QPushButton#minor:disabled {{color:#827866;}}
QPushButton#stop {{color:#902c25;background:#fcece5;border-color:#d8a69d;font-weight:600;}}
QPushButton#stop:hover {{color:{PAPER};background:#922a25;border-color:#922a25;}}
QPushButton#nav {{background:transparent;border:1px solid transparent;color:#5b5041;
    font-weight:600;padding:7px 13px;border-radius:16px;}}
QPushButton#nav:hover {{background:#eadfcb;}}
QPushButton#nav:checked {{background:transparent;color:#79351b;}}
QPushButton#analysis:disabled {{color:{CLAY};background:{PAPER};}}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QDoubleSpinBox:focus,
QPushButton#minor:focus,QPushButton#stop:focus,QPushButton#nav:focus,QPushButton#primary:focus {{
    border:1px solid {PINE};}}
QTableWidget {{background:{PAPER};alternate-background-color:#f6f1e8;border:none;
    gridline-color:#ded4c4;selection-background-color:{SELECT};selection-color:{INK};}}
QTableWidget::item:selected {{background:{SELECT};color:{INK};border:none;}}
QTableWidget::item:hover:!selected {{background:#f4eadb;}}
QHeaderView::section {{background:#eee6d6;color:#594d3d;border:none;padding:6px;font-weight:600;}}
QProgressBar {{border:none;background:#e5dac7;border-radius:4px;}}
QProgressBar::chunk {{background:{PINE};border-radius:4px;}}
QSlider::groove:horizontal {{height:4px;background:#d4c9b6;border-radius:2px;}}
QSlider::handle:horizontal {{background:{CLAY};width:14px;margin:-5px 0;border-radius:7px;}}
QSlider::handle:horizontal:focus {{background:{PINE};}}
QSlider::sub-page:horizontal {{background:{CLAY};}}
QCheckBox {{spacing:9px;}}
QCheckBox::indicator {{width:16px;height:16px;border:1px solid #796952;
    background:{PAPER};border-radius:4px;}}
QCheckBox::indicator:checked {{image:url("{ICONS}/check.svg");background:{PINE};border-color:{PINE};}}
QCheckBox::indicator:hover,QCheckBox::indicator:focus {{border:2px solid {CLAY};width:14px;height:14px;}}
QScrollArea {{border:0;}}
"""
