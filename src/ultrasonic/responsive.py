"""Adaptive Qt layouts. Widths are device-independent, including on mixed-DPI desktops."""

from PySide6 import QtCore as C
from PySide6 import QtWidgets as W


class Row(W.QBoxLayout):
    """Keep related controls together when a wide row becomes a column."""

    def __init__(self, threshold, *children, space=10):
        super().__init__(W.QBoxLayout.LeftToRight)
        self.threshold = threshold
        self.weights = None
        self.setSpacing(space)
        for child in children:
            if isinstance(child, W.QLayout):
                self.addLayout(child)
            elif child is None:
                self.addStretch()
            else:
                self.addWidget(child)

    def hasHeightForWidth(self):
        return False

    def adapt(self, width):
        vertical = width < self.threshold
        if vertical == (self.direction() == W.QBoxLayout.TopToBottom):
            return
        if self.weights is None:
            self.weights = [self.stretch(i) for i in range(self.count())]
        self.setDirection(
            W.QBoxLayout.TopToBottom if vertical else W.QBoxLayout.LeftToRight
        )
        for i, weight in enumerate(self.weights):
            self.setStretch(i, 0 if vertical else weight)


class Tiles(W.QGridLayout):
    """Wrap tiles in reading order without recreating the controls."""

    def __init__(self, breaks, space=10):
        super().__init__()
        self.breaks = breaks
        self.columns = 0
        self.setSpacing(space)

    def adapt(self, width):
        cols = next(n for limit, n in self.breaks if width >= limit)
        if self.columns == cols:
            return
        items = [self.takeAt(0) for _ in range(self.count())]
        for i in range(max(self.columns, cols)):
            self.setColumnStretch(i, int(i < cols))
        for index, item in enumerate(items):
            self.addItem(item, *divmod(index, cols))
        self.columns = cols


class Stage(W.QStackedLayout):
    """An inactive dashboard must not force extra scrolling on the start screen."""

    def minimumSize(self):
        return (
            self.currentWidget().minimumSizeHint()
            if self.currentWidget()
            else C.QSize()
        )

    def sizeHint(self):
        return self.currentWidget().sizeHint() if self.currentWidget() else C.QSize()


def adapt(root, width):
    for layout in root.findChildren(Row) + root.findChildren(Tiles):
        layout.adapt(width)


def scroller(page):
    area = W.QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(page)
    area.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
    return area


class ResponsiveDialog(W.QDialog):
    def install_content(self, layout):
        page = W.QWidget()
        layout.setSizeConstraint(W.QLayout.SetMinimumSize)
        page.setLayout(layout)
        for caption in page.findChildren(W.QLabel):
            caption.setWordWrap(True)
        root = W.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroller(page))
        self.setMinimumSize(320, 240)
        adapt(self, self.width())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        adapt(self, self.width())


class PageLayout(W.QVBoxLayout):
    """Let plots use the available height. Qt's preferred plot height is often 600px."""

    def hasHeightForWidth(self):
        return False


class Caption(W.QLabel):
    """Reserve enough height for wrapped text when a card changes width."""

    def update_height(self):
        if self.wordWrap() and self.width() > 0:
            flags = C.Qt.TextWordWrap | C.Qt.AlignLeft
            required = (
                self.fontMetrics()
                .boundingRect(C.QRect(0, 0, self.width(), 10000), flags, self.text())
                .height()
            )
            if self.minimumHeight() != required:
                self.setMinimumHeight(required)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_height()

    def setText(self, text):
        super().setText(text)
        self.update_height()
