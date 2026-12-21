import random

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QTextDocument
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget
from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QTextDocument
from GUI.Theme import PINK, TEAL


class Bubble(QWidget):
    """
    One chat message. The label's object name (You/Miku/Tool/Error) picks its style in Theme.py
    """
    def __init__(self, name, text):
        super().__init__()
        self.label = QLabel()
        self.label.setObjectName(name)
        self.label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.label.linkActivated.connect(self.open_link)
        self.label.linkHovered.connect(self.label.setToolTip)

        if name == "Miku":
            # turn her markdown into formatted text, without letting raw HTML through
            font = QFont(self.label.font())
            font.setPixelSize(14)
            document = QTextDocument()
            features = QTextDocument.MarkdownFeature
            document.setMarkdown(text, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
            document.setDefaultFont(font)
            self.label.setTextFormat(Qt.TextFormat.RichText)
            self.label.setText(document.toHtml())
        else:
            self.label.setTextFormat(Qt.TextFormat.PlainText)
            self.label.setText(text)

        # short messages hug their text, long ones wrap at about 80% of the window
        is_long = self.label.sizeHint().width() > 420
        self.label.setWordWrap(is_long)
        size = 8 if is_long else 0

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        if name in ("You", "Tool"):
            row.addStretch(2 if name == "You" else 1)
        row.addWidget(self.label, size)
        if name != "You":
            row.addStretch(1 if name == "Tool" else 2)

    def open_link(self, link):
        """
        Opens web links in your browser, anything else is ignored
        """
        url = QUrl(link)
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)

class Equalizer(QWidget):
    """
    Little music bars that dance while Miku is busy
    """
    BARS = 9

    def __init__(self):
        super().__init__()
        self.setFixedSize(70, 26)
        self.levels = [0.15] * self.BARS
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.dance)

    def set_playing(self, playing):
        if playing:
            self.timer.start(110)
        else:
            self.timer.stop()
            self.levels = [0.15] * self.BARS
            self.update()

    def dance(self):
        self.levels = [random.uniform(0.2, 1) for _ in range(self.BARS)]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for i, level in enumerate(self.levels):
            height = self.height() * level
            painter.setBrush(QColor(PINK if i % 3 == 2 else TEAL))
            painter.drawRoundedRect(QRectF(i * 8, self.height() - height, 5, height), 2, 2)
