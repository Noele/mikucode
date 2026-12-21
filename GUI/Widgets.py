import random
import re
from textwrap import dedent

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_all_lexers, get_lexer_by_name
from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QGuiApplication, QPainter, QTextDocument
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from GUI.Theme import PINK, TEAL

# finds ```python ... ``` in her replies
CODE = re.compile(r"^[ \t]*```([^\n`]*)\n(.*?)^[ \t]*```[ \t]*$", re.DOTALL | re.MULTILINE)
# every language name pygments can colour
LANGUAGES = {name for lexer in get_all_lexers() for name in lexer[1]}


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
            font.setPixelSize(16)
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
        if name == "You":
            row.addStretch(2)
        row.addWidget(self.label, size)
        if name != "You":
            row.addStretch(0 if is_long else 2)

    def open_link(self, link):
        """
        Opens web links in your browser, anything else is ignored
        """
        url = QUrl(link)
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)

class CodeBlock(QFrame):
    """
    A dark box of coloured code, with its language and a copy button on top
    """
    def __init__(self, language, code):
        super().__init__()
        self.setObjectName("code")
        self.code = dedent(code).rstrip()

        lexer = get_lexer_by_name(language if language in LANGUAGES else "text", stripnl=False)
        colors = HtmlFormatter(style="one-dark", noclasses=True, nowrap=True)
        text = QLabel(f'<div style="white-space: pre-wrap">{highlight(self.code, lexer, colors).rstrip()}</div>')
        text.setObjectName("code_text")
        text.setWordWrap(True)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("copy")
        self.copy_button.clicked.connect(self.copy)

        top = QFrame()
        top.setObjectName("code_top")
        row = QHBoxLayout(top)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel(language or "code"))
        row.addStretch()
        row.addWidget(self.copy_button)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(top)
        column.addWidget(text)

    def copy(self):
        QGuiApplication.clipboard().setText(self.code)
        self.copy_button.setText("Copied")
        QTimer.singleShot(1200, self.copy_button, lambda: self.copy_button.setText("Copy"))

class TitleBar(QWidget):
    """
    The top of the window. Drag it to move the window, double click it to maximise
    """
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        self.toggle_maximised()

    def toggle_maximised(self):
        if self.window().isMaximized():
            self.window().showNormal()
        else:
            self.window().showMaximized()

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
