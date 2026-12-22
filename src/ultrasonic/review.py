"""Review derived measurements. No audio, inference or action dispatch."""

import numpy as np
import pyqtgraph as pg
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt

from .interactions import transition
from .responsive import ResponsiveDialog, Row
from .theme import colors, plot_axes
from .widgets import box, button, card, carrier_key, fill, fmt, grid, label


class Review(ResponsiveDialog):
    def __init__(self, events, frames, info, parent):
        super().__init__(parent)
        self.colors = c = colors(parent)
        self.setWindowTitle("Event review")
        self.resize(min(parent.width(), 1100), min(parent.height(), 680))
        self.events = list(reversed(events))
        self.times = np.array([f.t for f in frames])
        self.rates = np.array([f.shifts for f in frames], dtype=float).reshape(-1, 2)
        self.heading = label("", "heading")
        self.votes = label("", "muted")
        self.reading = label("", "muted")
        self.caution = label("")
        self.caution.setWordWrap(True)
        self.caution.setStyleSheet(f"color:{c.warning}")
        self.chart = pg.PlotWidget(background=c.paper)
        self.chart.setMinimumSize(225, 135)
        self.chart.hideButtons()
        self.chart.setMenuEnabled(False)
        self.chart.setMouseEnabled(False, False)
        plot_axes(self.chart, "Shift (Hz)", "Stream time (s)", c)
        visible = getattr(parent, "grid_visible", True)
        self.chart.showGrid(x=visible, y=visible, alpha=0.25)
        self.chart.addLine(y=0, pen=pg.mkPen(c.grid))
        self.curves = [
            self.chart.plot(
                pen=pg.mkPen(color, width=2.3, style=style), connect="finite"
            )
            for color, style in ((c.left, Qt.SolidLine), (c.right, Qt.DashLine))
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
                G.QColor(c.warning if e.label == "UNKNOWN" else c.left)
            )
        self.origin = info.get("origin", "Replay")
        self.model = info.get("model") or "DSP"
        self.summary = label("", "muted")
        self.search = W.QLineEdit()
        self.search.setAccessibleName("Search event log")
        self.search.setPlaceholderText("Gesture, decision or #ID")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(0)
        self.search.hide()
        self.search.textChanged.connect(self.filter_rows)
        self.search.returnPressed.connect(self.rows.setFocus)
        self.search_btn = button("Search", self.toggle_search)
        self.search_btn.setToolTip(
            "Search events (Ctrl+F). Esc clears and closes search."
        )
        done = button("Done", self.accept, "primary")
        for control in (self.search_btn, done):
            control.setAutoDefault(False)
        self.expand = transition(self, self.search.setMaximumWidth)
        self.expand.finished.connect(self.finish_search)
        self.find = G.QShortcut(G.QKeySequence.Find, self)
        self.find.activated.connect(self.open_search)
        self.motion = getattr(parent, "motion", None)
        self.search_open = False
        layout = box(
            Row(950,
                label("Event review", "heading"),
                self.summary,
                None,
                self.search,
                box(self.search_btn, done),
            ),
            self.rows,
            card(
                Row(650, self.heading, None, carrier_key()),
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
        self.install_content(layout)
        self.rows.currentCellChanged.connect(self.inspect)
        self.filter_rows("")

    def toggle_search(self):
        self.set_search(not self.search_open)

    def open_search(self):
        self.set_search(True)
        self.search.selectAll()

    def set_search(self, show):
        self.expand.stop()
        self.search_open = show
        self.search_btn.setText("Close search" if show else "Search")
        if show:
            self.search.show()
            self.search.setFocus()
        else:
            self.search.clear()
            self.search_btn.setFocus()
        width = 236 if show else 0
        if self.motion and self.motion.isChecked():
            self.expand.setStartValue(self.search.maximumWidth())
            self.expand.setEndValue(width)
            self.expand.start()
        else:
            self.search.setMaximumWidth(width)
            self.finish_search()

    def finish_search(self):
        self.search.setVisible(self.search_open)

    def keyPressEvent(self, event):
        if self.search_open and event.key() == Qt.Key_Escape:
            self.set_search(False)
        else:
            super().keyPressEvent(event)

    def filter_rows(self, text):
        terms = text.casefold().split()
        matches = []
        current = self.rows.currentRow()
        for i, event in enumerate(self.events):
            fields = f"{event.label} {event.source} {event.model_vote or ''} {event.dsp}".casefold()
            match = all(
                (term[1:].lstrip("0") or "0") == str(event.id)
                if term.startswith("#")
                else term in fields
                for term in terms
            )
            if match:
                matches.append(i)
            self.rows.setRowHidden(i, not match)
        count = f"{len(matches)} of " if terms else ""
        self.summary.setText(
            f"{self.origin}   /   {count}{len(self.events)} events     {self.model}"
        )
        self.chart.setVisible(bool(matches))
        if matches:
            target = current if current in matches else matches[0]
            self.rows.selectRow(target)
            self.rows.scrollToItem(self.rows.item(target, 0))
        else:
            self.rows.clearSelection()
            self.rows.setCurrentCell(-1, -1)
            self.heading.setText("No matching events" if terms else "No events")
            for field in (self.caution, self.votes, self.reading):
                field.clear()
            for curve in self.curves:
                curve.clear()

    def inspect(self, row, *_):
        if row < 0 or self.rows.isRowHidden(row):
            return
        event = self.events[row]
        self.heading.setText(
            f"#{event.id:02}   {event.label}    /    {event.start:.2f}–{event.end:.2f}\u00a0s"
        )
        self.votes.setText(
            f"Model {event.model_vote or '—'}     DSP {event.dsp}     Sustained phase {event.phase_pair or '—'}     Decision delay {1000 * (event.decision - event.end):.0f} ms"
        )
        self.reading.setText(
            f"Radial mean {fmt(event.mean)} m/s     Peak {fmt(event.peak)} m/s     Δ {fmt(event.displacement)} m     {event.carrier / 1000:g} kHz measured for {event.measured_s:.2f} s"
        )
        left, right = event.start - 0.15, event.end + 0.15
        use = (self.times >= left) & (self.times <= right)
        self.caution.setText(
            event.note
            if np.any(use)
            else "Trace unavailable for this event. Summary retained."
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
