"""Review derived measurements. No audio, inference or action dispatch."""

import numpy as np
import pyqtgraph as pg
from PySide6 import QtWidgets as W
from PySide6 import QtGui as G
from .widgets import box, button, card, fill, fmt, grid, label


class Review(W.QDialog):
    def __init__(self, events, frames, info, parent):
        super().__init__(parent)
        self.setWindowTitle("Doppler Studio   •   Event review")
        self.resize(min(parent.width(), 1100), min(parent.height(), 680))
        self.events = list(reversed(events))
        self.times = np.array([f.t for f in frames])
        self.rates = np.array([f.shifts for f in frames])
        self.heading = label("", "heading")
        self.votes = label("", "muted")
        self.reading = label("", "muted")
        self.caution = label("")
        self.caution.setWordWrap(True)
        self.caution.setStyleSheet("color:#ffca8f")
        self.chart = pg.PlotWidget(background="#101e30")
        self.chart.setMinimumSize(340, 135)
        self.chart.hideButtons()
        self.chart.setMenuEnabled(False)
        self.chart.setMouseEnabled(False, False)
        self.chart.showGrid(x=True, y=True, alpha=0.25)
        self.chart.setLabel("left", "Shift (Hz)")
        self.chart.setLabel("bottom", "Stream time (s)")
        self.chart.addLine(y=0, pen=pg.mkPen("#607895"))
        self.curves = [
            self.chart.plot(pen=pg.mkPen(color, width=2.3), connect="finite")
            for color in ("#68e7d1", "#ffbf78")
        ]
        self.rows = grid(
            [
                "Event",
                "Start (s)",
                "Result",
                "Decision",
                "Model vote",
                "DSP",
                "Active (s)",
                "Contrast",
            ],
            len(events),
        )
        self.rows.setSelectionMode(W.QAbstractItemView.SingleSelection)
        self.rows.verticalHeader().setDefaultSectionSize(25)
        self.rows.setMinimumHeight(150)
        self.rows.setAlternatingRowColors(True)
        for i, e in enumerate(self.events):
            fill(
                self.rows,
                i,
                [
                    f"#{e.id:02}",
                    f"{e.start:.2f}",
                    e.label,
                    e.source,
                    e.model_vote or "—",
                    e.dsp,
                    f"{e.active_s:.2f}",
                    f"{e.quality:.0%}",
                ],
            )
            self.rows.item(i, 2).setForeground(
                G.QColor("#ffca8f" if e.label == "UNKNOWN" else "#7debd8")
            )
        amber = label("●  19.0 kHz")
        amber.setStyleSheet("color:#ffbf78")
        origin = info.get("origin", "Replay")
        layout = box(
            box(
                label("Event review", "heading"),
                label(
                    f"{origin}   /   {len(events)} events   •   {info.get('model') or 'DSP'}",
                    "muted",
                ),
                None,
                button("Done", self.accept, "primary"),
            ),
            self.rows,
            card(
                box(self.heading, None, label("●  18.5 kHz", "tag"), amber),
                self.chart,
                self.votes,
                self.reading,
                self.caution,
            ),
            label(
                "Contrast measures sideband balance. Radial displacement is signed. Positive means a shorter acoustic path.",
                "muted",
            ),
            vertical=True,
        )
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setStretch(1, 2)
        layout.setStretch(2, 3)
        self.setLayout(layout)
        self.rows.currentCellChanged.connect(self.inspect)
        self.rows.selectRow(0)

    def inspect(self, row, *_):
        if row < 0:
            return
        event = self.events[row]
        self.heading.setText(
            f"#{event.id:02}   {event.label}    /    {event.start:.2f} – {event.end:.2f} s"
        )
        self.votes.setText(
            f"Model {event.model_vote or '—'}   •   DSP {event.dsp}   •   Sustained phase {event.phase_pair or '—'}   •   Decision delay {1000 * (event.decision - event.end):.0f} ms"
        )
        self.reading.setText(
            f"Radial mean {fmt(event.mean)} m/s   •   Peak {fmt(event.peak)} m/s   •   Δ {fmt(event.displacement)} m   •   {event.carrier / 1000:g} kHz measured for {event.measured_s:.2f} s"
        )
        left, right = event.start - 0.15, event.end + 0.15
        use = (self.times >= left) & (self.times <= right)
        self.caution.setText(
            event.note if np.any(use) else "Trace unavailable for this event. Summary retained."
        )
        t = self.times[use]
        y = self.rates[use].copy()
        if len(t) > 1:
            y[1:][np.diff(t) > 0.05] = np.nan
        for j, curve in enumerate(self.curves):
            curve.setData(t, y[:, j])
        limit = max(10, np.nanmax(abs(y), initial=0) * 1.15)
        self.chart.setXRange(left, right, padding=0)
        self.chart.setYRange(-limit, limit, padding=0)
