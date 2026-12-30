import math
import random
import re
from datetime import datetime
from pathlib import Path
from textwrap import dedent

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_all_lexers, get_lexer_by_name
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QGuiApplication, QLinearGradient, QPaintEvent, QPainter, QPainterPath, QPalette, QPen,
    QMouseEvent, QPixmap, QTextDocument
)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QStyle, QVBoxLayout, QWidget
)
from GUI.Theme import PINK, TEAL

# finds ```python ... ``` in her replies
CODE = re.compile(r"^[ \t]*```([^\n`]*)\n(.*?)^[ \t]*```[ \t]*$", re.DOTALL | re.MULTILINE)
# every language name pygments can colour
OPENING = re.compile(r"^[ \t]*```([^\n`]*)\n", re.MULTILINE)  # a code fence that has been opened but not closed yet
LANGUAGES = {name for lexer in get_all_lexers() for name in lexer[1]}


def breakable(text):
    """
    Adds an invisible break point inside very long words, so long URLs can wrap
    """
    return re.sub(r"(\S{30})", "\\1\u200b", text)


def breakable_html(html):
    """
    Same, but only touches the text between tags, so link addresses stay intact
    """
    return re.sub(r">([^<]+)<", lambda m: ">" + re.sub(r"([^\s&;]{30})", "\\1\u200b", m.group(1)) + "<", html)


def markdown_html(text: str, font: QFont) -> str:
    """
    Turns markdown into formatted text, without letting raw HTML through
    :param text: The markdown
    :param font: The font the text is drawn in
    :return: The text as HTML, with long words made breakable
    """
    document = QTextDocument()
    features = QTextDocument.MarkdownFeature
    document.setMarkdown(text, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
    document.setDefaultFont(font)
    return breakable_html(document.toHtml())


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
            font = QFont(self.label.font())
            font.setPixelSize(16)
            self.label.setTextFormat(Qt.TextFormat.RichText)
            self.label.setText(markdown_html(text, font))
        else:
            self.label.setTextFormat(Qt.TextFormat.PlainText)
            self.label.setText(breakable(text))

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

class LiveBubble(QWidget):
    """
    The unfinished end of Miku's reply while it's still being generated, as plain text
    """
    def __init__(self) -> None:
        """
        Builds an empty bubble
        """
        super().__init__()
        self.label = QLabel()
        self.label.setObjectName("live")
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.label, 8)
        row.addStretch(0)

    def set_text(self, text: str) -> None:
        """
        Replaces the text shown
        :param text: The unfinished part of the reply
        :return: None
        """
        self.label.setText(breakable(text))

class CodeBlock(QFrame):
    """
    A dark box of coloured code, with its language and a copy button on top
    """
    def __init__(self, language: str, code: str, highlighted: bool = True) -> None:
        """
        Builds the box
        :param language: The language written on top, also used to colour the code
        :param code: The code to show
        :param highlighted: False while the code is still being written, so it's shown as plain text
        :return: None
        """
        super().__init__()
        self.setObjectName("code")

        self.lexer = get_lexer_by_name(language if language in LANGUAGES else "text", stripnl=False)
        self.colors = HtmlFormatter(style="one-dark", noclasses=True, nowrap=True)
        self.code_label = QLabel()
        self.code_label.setObjectName("code_text")
        self.code_label.setWordWrap(True)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.highlighted = highlighted
        if not highlighted:
            self.code_label.setTextFormat(Qt.TextFormat.PlainText)
        self.set_code(code)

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
        column.addWidget(self.code_label)

    def set_code(self, code: str) -> None:
        """
        Replaces the code shown
        :param code: The code
        :return: None
        """
        self.code = dedent(code).rstrip()
        if self.highlighted:
            self.code_label.setText(f'<div style="white-space: pre-wrap">{highlight(self.code, self.lexer, self.colors).rstrip()}</div>')
        else:
            self.code_label.setText(self.code)

    def copy(self):
        QGuiApplication.clipboard().setText(self.code)
        self.copy_button.setText("Copied")
        QTimer.singleShot(1200, self.copy_button, lambda: self.copy_button.setText("Copy"))

class ApprovalCard(QFrame):
    """
    A card in the chat that asks whether Miku may run a tool, with Allow / Always allow / Deny.
    Once answered, the buttons are swapped for the choice, so the chat shows what was decided
    """
    def __init__(self, name, arguments, allow_always, on_answer):
        """
        Builds the card
        :param name: The name of the tool Miku wants to run
        :param arguments: The tool's arguments, shown as plain text
        :param allow_always: Whether to show the "Always allow" button
        :param on_answer: Function called with "allow", "always" or "deny" when a button is clicked
        """
        super().__init__()
        self.setObjectName("approval")
        self.on_answer = on_answer

        title = QLabel(f"Miku wants to use <b>{name}</b>")
        details = QLabel(arguments)
        details.setObjectName("approval_args")
        details.setTextFormat(Qt.TextFormat.PlainText)
        details.setWordWrap(True)
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 4, 0, 0)
        row.setSpacing(8)
        for label, choice in (("Allow", "allow"), ("Always allow", "always"), ("Deny", "deny")):
            if choice == "always" and not allow_always:
                continue
            button = QPushButton(label)
            button.setObjectName(f"approve_{choice}")
            button.clicked.connect(lambda _=False, c=choice: self.answer(c))
            row.addWidget(button)
        row.addStretch()

        self.result = QLabel()
        self.result.setObjectName("Tool")
        self.result.hide()

        column = QVBoxLayout(self)
        column.setContentsMargins(16, 12, 16, 12)
        column.setSpacing(6)
        column.addWidget(title)
        column.addWidget(details)
        column.addWidget(self.buttons)
        column.addWidget(self.result)

    def answer(self, choice) -> None:
        """
        Swaps the buttons for the user's choice and passes it on
        :param choice: "allow", "always" or "deny"
        :return: None
        """
        self.buttons.hide()
        self.result.setText({"allow": "✓  Allowed", "always": "✓  Always allowed", "deny": "✗  Denied"}[choice])
        self.result.show()
        self.on_answer(choice)


class SeekBar(QSlider):
    """
    A slider that jumps to wherever you click on it, and can still be dragged from there
    """
    def __init__(self) -> None:
        """
        Builds a horizontal seek bar
        """
        super().__init__(Qt.Orientation.Horizontal)
        self.setPageStep(0)  # stops Qt's own click-to-nudge from fighting the jump

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """
        Jumps to the clicked spot, then lets Qt carry on so the handle can be dragged
        :param event: The mouse press
        :return: None
        """
        if event.button() == Qt.MouseButton.LeftButton:
            value = QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(event.position().x()), self.width())
            self.setValue(value)
            self.sliderMoved.emit(value)  # setValue alone doesn't tell the player to seek
        super().mousePressEvent(event)


class AudioPlayer(QFrame):
    """
    A card in the chat that plays an audio file: play/pause, a seek bar and the time
    """
    def __init__(self, path: str) -> None:
        """
        Builds the player
        :param path: Absolute path of the audio file to play
        """
        super().__init__()
        self.setObjectName("player")

        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)
        self.player.setAudioOutput(self.output)
        self.player.setSource(QUrl.fromLocalFile(path))

        self.play_button = QPushButton("▶")
        self.play_button.setObjectName("play")
        self.play_button.setFixedSize(40, 40)
        self.play_button.clicked.connect(self.toggle)

        title = QLabel(Path(path).stem)
        self.seek = SeekBar()
        self.time = QLabel("0:00 / 0:00")
        self.time.setObjectName("Tool")

        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self.on_position)
        self.player.durationChanged.connect(self.seek.setMaximum)
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.errorOccurred.connect(self.on_error)

        column = QVBoxLayout()
        column.setSpacing(4)
        column.addWidget(title)
        column.addWidget(self.seek)
        column.addWidget(self.time)

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(14)
        row.addWidget(self.play_button)
        row.addLayout(column, 1)
        self.on_state(QMediaPlayer.PlaybackState.StoppedState)  # gives ▶ its nudge from the start

    def toggle(self) -> None:
        """
        Plays the song, or pauses it if it's already playing
        :return: None
        """
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def on_position(self, position: int) -> None:
        """
        Moves the seek bar along and updates the time
        :param position: How far into the song it is, in milliseconds
        :return: None
        """
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        self.time.setText(f"{self.format_time(position)} / {self.format_time(self.player.duration())}")

    def on_state(self, state: QMediaPlayer.PlaybackState) -> None:
        """
        Shows ⏸ while playing and ▶ otherwise, nudging ▶ right so it looks centred in the circle
        :param state: The player's new state
        :return: None
        """
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("⏸" if playing else "▶")
        self.play_button.setStyleSheet("font-size: 20px; padding-bottom: 3px;" if playing else "padding-left: 3px; padding-bottom: 3px;")

    def on_error(self, error: QMediaPlayer.Error, message: str) -> None:
        """
        Shows why the file can't be played, in place of the time
        :param error: The error code
        :param message: The error text from Qt
        :return: None
        """
        self.play_button.setEnabled(False)
        self.time.setText(f"✗  Can't play this: {message}")

    @staticmethod
    def format_time(milliseconds: int) -> str:
        """
        :param milliseconds: A time in milliseconds
        :return: The time as m:ss
        """
        seconds = milliseconds // 1000
        return f"{seconds // 60}:{seconds % 60:02d}"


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

class Screensaver(QWidget):
    """
    Covers the window after a minute of nothing happening, and shows what Miku is up to.
    Any key or click closes it
    """
    def __init__(self, window, seconds=60):
        super().__init__(window)
        self.face = QPixmap("GUI/images/face.jpg")
        self.status = ""
        self.tick = 0
        self.fade = 0.0
        self.hide()

        # counts down, and starts again whenever you use the window
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.setInterval(seconds * 1000)
        self.idle.timeout.connect(self.begin)
        self.idle.start()

        # redraws about 30 times a second while it's showing
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.step)
        QApplication.instance().installEventFilter(self)

    def begin(self):
        # nothing to cover if the window is hidden or minimised
        if not self.window().isVisible() or self.window().isMinimized():
            self.idle.start()
            return
        self.setGeometry(self.parentWidget().rect())
        self.fade = 0.0
        self.show()
        self.raise_()
        self.clock.start(33)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.Wheel):
            self.idle.start()
            if not self.isHidden() and event.type() != QEvent.Type.MouseMove:
                self.hide()
                self.clock.stop()
                return True  # the key or click only wakes the window, it doesn't go through
        return False

    def step(self):
        self.tick += 1
        self.fade = min(1.0, self.fade + 0.04)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(self.fade)
        width, height = self.width(), self.height()

        background = QLinearGradient(0, 0, width * 0.4, height)
        background.setColorAt(0, QColor("#0b6a7a"))
        background.setColorAt(1, QColor("#0a2c4a"))
        painter.fillRect(self.rect(), background)

        # drifts slowly, so nothing sits still on the screen
        centre = QPointF(width / 2 + 46 * math.sin(self.tick / 210), height * 0.4 + 20 * math.sin(self.tick / 140))

        # rings that grow out from her and fade
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(3):
            grow = (self.tick / 90 + i / 3) % 1
            painter.setPen(QPen(QColor(255, 255, 255, int(140 * (1 - grow))), 2))
            painter.drawEllipse(centre, 122 + 210 * grow, 122 + 210 * grow)

        # her face, cut into a circle
        circle = QPainterPath()
        circle.addEllipse(centre, 120, 120)
        painter.save()
        painter.setClipPath(circle)
        painter.drawPixmap(QRectF(centre.x() - 120, centre.y() - 120, 240, 240), self.face, QRectF(self.face.rect()))
        painter.restore()
        painter.setPen(QPen(QColor("#ffffff"), 5))
        painter.drawEllipse(centre, 120, 120)

        # the time, and what she's doing (or the date if she's not busy)
        now = datetime.now()
        font = QFont(self.font())
        font.setPixelSize(66)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(QRectF(centre.x() - 300, centre.y() + 146, 600, 80), Qt.AlignmentFlag.AlignHCenter, now.strftime("%H:%M"))
        font.setPixelSize(19)
        font.setBold(False)
        painter.setFont(font)
        painter.drawText(QRectF(centre.x() - 300, centre.y() + 228, 600, 30), Qt.AlignmentFlag.AlignHCenter, self.status or now.strftime("%A %d %B"))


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


class ContextMeter(QWidget):
    """
    Shows how full the context is, as a line of text with a thin bar under it
    """
    BAR_HEIGHT = 5
    GAP = 6
    MARGIN_LEFT = 28
    MARGIN_RIGHT = 48

    def __init__(self, limit: int) -> None:
        """
        Starts empty
        :param limit: The context size from config.toml
        :return: None
        """
        super().__init__()
        self.set_usage(0, limit)

    @staticmethod
    def short(tokens: int) -> str:
        """
        Shortens a context size for the label
        :param tokens: The context size
        :return: The size as text, 16384 becomes "16k"
        """
        if tokens % 1024 == 0:
            return f"{tokens // 1024}k"
        return f"{tokens / 1000:.1f}".removesuffix(".0") + "k"

    def set_usage(self, used: int, limit: int) -> None:
        """
        Updates the bar and the tooltip
        :param used: The tokens the server counted for the chat
        :param limit: The context size from config.toml
        :return: None
        """
        self.used = used
        self.limit = limit
        self.setToolTip(f"{used:,} of {limit:,} tokens used")
        self.update()

    def clear(self) -> None:
        """
        Empties the bar, for a chat with no count yet
        :return: None
        """
        self.set_usage(0, self.limit)

    def sizeHint(self) -> QSize:
        """
        :return: Room for the label and the bar under it
        """
        return QSize(220, self.fontMetrics().height() + self.GAP + self.BAR_HEIGHT)

    def paintEvent(self, event: QPaintEvent) -> None:
        """
        Draws the label, the track and the fill
        :param event: The paint event from Qt
        :return: None
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # the active colour, so the meter doesn't grey out when the sidebar is disabled while Miku works
        ink = self.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText)
        fraction = min(1.0, self.used / self.limit)
        text_height = self.fontMetrics().height()

        painter.setPen(ink)
        painter.drawText(QRectF(self.MARGIN_LEFT, 0, self.width() - self.MARGIN_LEFT, text_height),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         f"Memory {fraction:.0%} of {self.short(self.limit)}")

        track = QColor(ink)
        track.setAlpha(40)
        top = text_height + self.GAP
        bar_width = self.width() - self.MARGIN_LEFT - self.MARGIN_RIGHT
        radius = self.BAR_HEIGHT / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(self.MARGIN_LEFT, top, bar_width, self.BAR_HEIGHT), radius, radius)

        if fraction > 0:
            painter.setBrush(QColor(PINK if fraction >= 0.8 else TEAL))
            width = max(self.BAR_HEIGHT, bar_width * fraction)
            painter.drawRoundedRect(QRectF(self.MARGIN_LEFT, top, width, self.BAR_HEIGHT), radius, radius)
