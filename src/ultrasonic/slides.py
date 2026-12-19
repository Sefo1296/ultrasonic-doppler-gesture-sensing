"""Slide commands only. The detector and the event log always see both strokes."""

from dataclasses import dataclass

REVERSE = {"RIGHT": "LEFT", "LEFT": "RIGHT", "TOWARD": "AWAY", "AWAY": "TOWARD"}
QUIET_FRAMES = 8  # 256 ms of audio, independent of display timing


@dataclass
class ReturnGate:
    """Infer a return stroke, never an absolute hand position."""

    expected: str = ""
    returned: bool = False
    quiet: int = 0

    def reset(self):
        self.expected = ""
        self.returned = False
        self.quiet = 0

    def lock(self, direction):
        self.reset()
        self.expected = REVERSE[direction]

    def consume(self, event):
        if not self.expected:
            return False
        # A slow return can be labelled UNKNOWN when the forest votes IDLE.
        # Directional evidence may release the lock but never triggers an action.
        if not event.reason and self.expected in (event.label, event.dsp):
            self.returned = True
        self.quiet = 0
        return True

    def observe(self, state):
        if not self.returned:
            return False
        self.quiet = self.quiet + 1 if state in ("IDLE", "QUIET") else 0
        if self.quiet < QUIET_FRAMES:
            return False
        self.reset()
        return True
