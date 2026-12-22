"""Display the measurements saved by collection, without replaying or scoring audio."""

import csv
import json
import math
from pathlib import Path

from PySide6 import QtWidgets as W

from .responsive import ResponsiveDialog, Row, Tiles
from .widgets import box, button, fill, grid, label

EMPTY = "—"


def number(value, places=3, factor=1):
    try:
        n = float(value) * factor
    except (TypeError, ValueError, OverflowError):
        return EMPTY
    return f"{n:.{places}f}" if math.isfinite(n) else EMPTY


def detail(folder, row):
    """Older CSVs have no peak or duration. Read the matching local sidecar only."""
    name = row.get("file", "")
    if not folder or not name or Path(name).name != name or not name.endswith(".wav"):
        return {}
    try:
        path = Path(folder) / (name[:-4] + ".json")
        if path.is_symlink():
            return {}
        saved = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(saved, dict) or saved.get("file") != name:
            return {}
        events = saved.get("details")
        if (
            isinstance(events, list)
            and len(events) == 1
            and isinstance(events[0], dict)
        ):
            return events[0]
    except (OSError, ValueError):
        pass
    return {}


def readings(folder, row):
    values = [EMPTY] * 4
    if int(row.get("warnings") or 0) or int(row.get("lost_samples") or 0):
        return values, "Audio interruption. No reliable motion estimate."
    count = int(row.get("events") or 0)
    if not count:
        return values, "No motion event to measure."
    if count != 1:
        return values, f"{count} events detected. No single motion estimate."
    event = detail(folder, row)
    values = [
        number(row.get("mean_mps")),
        number(event.get("peak")),
        number(event.get("active_s"), 2),
        number(row.get("displacement_m"), 1, 100),
    ]
    if values[0] == EMPTY:
        return values, "No valid radial speed estimate."
    return values, ""


def history(folder):
    path = Path(folder) / "attempts.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class TrialReadings(W.QFrame):
    """Keep the latest completed take visible while the next prompt is displayed."""

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.fields = []
        layout = Tiles([(850, 5), (620, 3), (0, 2)], space=9)
        layout.setContentsMargins(16, 8, 16, 8)
        self.caption = label("", "tag")
        for heading in [
            self.caption,
            "MEAN   /   m/s",
            "PEAK   /   m/s",
            "ACTIVE   /   s",
            "Δ RADIAL   /   cm",
        ]:
            value = label(EMPTY, "cue")
            self.fields.append(value)
            title = heading if isinstance(heading, W.QLabel) else label(heading, "tag")
            value.setAccessibleName(title.text())
            layout.addLayout(
                box(title, value, vertical=True, space=1),
                0, len(self.fields) - 1,
            )
        self.setLayout(layout)
        self.setToolTip(
            "Speeds and displacement are radial projections. Positive displacement means a shortening path."
        )
        self.reset()

    def reset(self, status="Awaiting take"):
        self.caption.setText("DETECTED")
        self.fields[0].setText(status)
        for field in self.fields[1:]:
            field.setText(EMPTY)

    def present(self, folder, row, decision):
        values, reason = readings(folder, row)
        self.caption.setText(f"TRIAL {row['trial']}   /   {decision.upper()}")
        self.fields[0].setAccessibleName(f"Trial {row['trial']} detection")
        for field, value in zip(self.fields, [row["prediction"], *values], strict=True):
            field.setText(value)
        return reason


class AttemptHistory(ResponsiveDialog):
    def __init__(self, folder, rows, parent):
        super().__init__(parent)
        self.setWindowTitle("Attempt history")
        self.resize(min(parent.width(), 1100), min(parent.height(), 570))
        self.table = grid(
            [
                "Trial",
                "Hand",
                "Target",
                "Detected",
                "Decision",
                "Mean m/s",
                "Peak m/s",
                "Active s",
                "Δ radial cm",
            ],
            len(rows),
        )
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(200)
        for i, row in enumerate(reversed(rows)):
            values, reason = readings(folder, row)
            fill(
                self.table,
                i,
                [
                    row["trial"],
                    row.get("hand", EMPTY),
                    row["expected"],
                    row["prediction"],
                    row["decision"].title(),
                    *values,
                ],
            )
            for col in range(5, 9):
                self.table.item(i, col).setToolTip(
                    reason or "Original estimate. A dash means no saved reading."
                )
        layout = box(
            Row(590,
                label("Attempt history", "heading"),
                None,
                label(f"{len(rows)} saved   /   Newest first", "muted"),
            ),
            label(
                "All saved decisions are shown. Only accepted attempts count toward the session score.",
                "muted",
            ),
            self.table,
            box(
                label(
                    "Radial estimates only. Positive Δ means a shorter acoustic path. A dash means unavailable.",
                    "muted",
                ),
                None,
                button("Done", self.accept, "primary"),
            ),
            vertical=True,
        )
        layout.setContentsMargins(14, 12, 14, 12)
        self.install_content(layout)
