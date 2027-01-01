import json
import re
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QPushButton, QScrollArea,
    QToolButton, QVBoxLayout, QWidget
)

from DataManager import data_manager
from LLM import llm
from VoiceRecognition import voice_recognition

from GUI.Events import events
from GUI.Theme import STYLE, NIGHT
from GUI.Widgets import (
    CODE, OPENING, ApprovalCard, AudioPlayer, Bubble, CodeBlock, ContextMeter, Equalizer, LiveBubble, Screensaver, TitleBar
)

HISTORY_SHOWN = 20  # how many of a saved chat's messages are drawn when it opens, and how many more each "Show earlier" adds


class LLMWorker(QThread):
    """
    Sends one message to the LLM in the background, so the window doesn't freeze
    """
    reply_ready = Signal(str)
    failed = Signal(str)

    def __init__(self, text):
        super().__init__()
        self.text = text

    def run(self) -> None:
        history_before = list(llm.message_history)
        try:
            reply = llm.send_and_receive_llm_message("user", self.text)
            self.reply_ready.emit(reply.message)
        except Exception as e:
            # forget the failed turn, so it doesn't break the next message too
            llm.message_history[:] = history_before
            self.failed.emit(str(e))


class GUI(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("MikuCode")
        self.resize(1600, 900)
        self.setMinimumSize(1180, 700)
        self.worker = None
        self.live: LiveBubble | None = None
        self.live_code: CodeBlock | None = None  # the code block being written right now
        self.live_text = ""  # everything received for the reply being generated
        self.committed = 0  # how many characters of live_text are already real widgets
        self.history_limit = HISTORY_SHOWN  # how many messages show_history draws
        self.follow_bottom = True  # False while you've scrolled up to read
        self.redraw_timer = QTimer(self)  # redraws the live reply, so a fast reply isn't redrawn for every token
        self.redraw_timer.setSingleShot(True)
        self.redraw_timer.setInterval(60)
        self.redraw_timer.timeout.connect(self.show_live)

        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.statusBar()

        # top bar
        title = QLabel("MikuCode")
        title.setObjectName("title")
        self.equalizer = Equalizer()
        header = TitleBar()
        header.setObjectName("header")
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(18, 10, 18, 10)
        header_row.addWidget(title)
        header_row.addStretch()
        header_row.addWidget(self.equalizer)

        # night mode, remembered for next time
        self.settings = QSettings("MikuCode", "MikuCode")
        self.night_button = QPushButton()
        self.night_button.setObjectName("night")
        self.night_button.setCheckable(True)
        self.night_button.toggled.connect(self.set_night)
        header_row.addWidget(self.night_button)

        # minimise, maximise and close
        for symbol, action in (("–", self.showMinimized), ("□", header.toggle_maximised), ("✕", self.close)):
            button = QPushButton(symbol)
            button.setObjectName("window_button")
            button.clicked.connect(action)
            header_row.addWidget(button)

        # the chat, a scrolling column of bubbles
        messages = QWidget()
        messages.setObjectName("messages")
        self.messages = QVBoxLayout(messages)
        self.messages.setContentsMargins(18, 18, 18, 18)
        self.messages.setSpacing(12)
        self.messages.addStretch()
        self.chat = QScrollArea()
        self.chat.setWidgetResizable(True)
        self.chat.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat.setWidget(messages)

        # scroll to the bottom whenever the chat gets longer
        scroll_bar = self.chat.verticalScrollBar()
        scroll_bar.actionTriggered.connect(self.on_scrolled)
        scroll_bar.rangeChanged.connect(self.on_chat_grew)

        # input box and button, side by side
        self.input = QLineEdit()
        self.input.setPlaceholderText("Message Miku")
        self.mic_on = False
        self.mic_button = QToolButton(self.input)
        self.mic_button.setIcon(QIcon("GUI/images/mic.png"))
        self.mic_button.setIconSize(QSize(24, 24))
        self.mic_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mic_button.setStyleSheet("QToolButton { border: none; background: transparent; }")
        input_layout = QHBoxLayout(self.input)
        input_layout.setContentsMargins(0, 0, 12, 0)
        input_layout.addStretch()
        input_layout.addWidget(self.mic_button)
        self.input.setTextMargins(0, 0, 36, 0)  # keeps typed text from running under the mic
        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("send")
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(18, 6, 18, 6)
        bottom_row.setSpacing(10)
        bottom_row.addWidget(self.input)
        bottom_row.addWidget(self.send_button)

        # sidebar, the new chat button and your saved chats
        self.new_chat_button = QPushButton("+ New chat")
        self.new_chat_button.setObjectName("new_chat")
        self.new_chat_button.setShortcut("Ctrl+N")
        self.chat_list = QListWidget()
        self.chat_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.chat_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(220)
        sidebar_column = QVBoxLayout(self.sidebar)
        sidebar_column.setContentsMargins(0, 14, 0, 12)
        sidebar_column.setSpacing(12)
        sidebar_column.addWidget(self.new_chat_button)
        sidebar_column.addWidget(self.chat_list)
        self.context_meter = ContextMeter(data_manager.CONTEXT_SIZE)
        self.context_meter.setObjectName("context_meter")
        sidebar_column.addWidget(self.context_meter)

        # shown when a chat is empty
        self.welcome = QLabel("What are we working on?")
        self.welcome.setObjectName("welcome")
        self.welcome.setAlignment(Qt.AlignmentFlag.AlignBottom)

        # the chat and input box, stacked together
        chat_column = QVBoxLayout()
        chat_column.setContentsMargins(0, 0, 450, 0)
        chat_column.addWidget(self.welcome, 1)
        chat_column.addWidget(self.chat, 1)
        chat_column.addLayout(bottom_row)

        # sidebar on the left, chat on the right
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self.sidebar)
        body.addLayout(chat_column)

        # top bar above everything
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addLayout(body)
        self.setCentralWidget(container)

        # register events
        events.status.connect(self.on_status)
        events.message.connect(self.add_message)
        events.tool.connect(self.on_tool)
        events.approval.connect(self.on_approval)
        events.context_used.connect(self.on_context_used)
        events.file.connect(self.add_file)
        events.token.connect(self.on_token)
        events.prefill.connect(self.on_prefill)

        # what happens when you click or press enter
        self.send_button.clicked.connect(self.on_send_button)
        self.mic_button.clicked.connect(self.toggle_mic)
        self.input.returnPressed.connect(self.send_message)
        self.new_chat_button.clicked.connect(self.new_chat)
        self.chat_list.itemClicked.connect(self.open_chat)

        night = self.settings.value("night", False, type=bool)
        self.night_button.setChecked(night)
        self.set_night(night)

        self.show_history()
        self.show_chat_list()
        self.input.setFocus()

        self.screensaver = Screensaver(self, seconds=300)

    def new_chat(self):
        llm.message_history = data_manager.new_chat()
        self.show_history()
        self.show_chat_list()
        self.input.setFocus()

    def open_chat(self, item):
        self.history_limit = HISTORY_SHOWN
        llm.message_history = data_manager.open_chat(item.data(Qt.ItemDataRole.UserRole))
        self.show_history()
        self.input.setFocus()

    def show_chat_list(self):
        self.chat_list.clear()
        for chat_id, chat in reversed(data_manager.chats.items()):
            item = QListWidgetItem(chat["title"])
            item.setData(Qt.ItemDataRole.UserRole, chat_id)
            item.setToolTip(chat["title"])
            self.chat_list.addItem(item)
            if chat_id == data_manager.current:
                self.chat_list.setCurrentItem(item)

    def show_history(self) -> None:
        # remove the old bubbles, item 0 is the stretch that pushes them to the bottom
        while self.messages.count() > 1:
            self.messages.takeAt(1).widget().deleteLater()
        self.live, self.live_code, self.live_text, self.committed = None, None, "", 0  # the loop above just deleted them
        self.follow_bottom = True
        self.context_meter.clear()
        self.welcome.show()
        self.chat.hide()

        messages = [m for m in llm.message_history if not m.hidden and m.role in ("user", "assistant", "file")]
        earlier = max(0, len(messages) - self.history_limit)
        if earlier:
            self.messages.addWidget(self.earlier_button(earlier))
        for message in messages[earlier:]:
            if message.role == "user":
                self.add_message("You", message.content)
            elif message.role == "assistant" and message.content:
                self.add_message("Miku", message.content)
            elif message.role == "assistant":
                if message.content:
                    self.add_message("Miku", message.content)
                for call in message.tool_calls or []:
                    arguments = json.loads(call["function"]["arguments"])
                    details = ", ".join(str(value) for value in arguments.values()) if isinstance(
                    arguments, dict) else ""
                    details = " ".join(details.split())
                    if len(details) > 60:
                        details = details[:60].rstrip() + "…"
                    self.add_message("Tool", f"✓  {call['function']['name']} {details}")
            elif message.role == "file":
                self.add_file(message.content)

    def earlier_button(self, count: int) -> QPushButton:
        """
        Builds the button that draws the older messages left out when a long chat opens
        :param count: How many messages are left out
        :return: The button
        """
        button = QPushButton(f"Show earlier messages ({count} more)")
        button.setObjectName("new_chat")
        button.clicked.connect(self.show_earlier)
        return button

    def show_earlier(self) -> None:
        """
        Draws another batch of older messages and scrolls up to them
        :return: None
        """
        self.history_limit += HISTORY_SHOWN
        self.show_history()
        self.follow_bottom = False
        self.chat.verticalScrollBar().setValue(0)

    def add_file(self, path: str) -> None:
        """
        Shows a file Miku made: a player for audio, a plain line for anything else
        :param path: Absolute path of the file
        :return: None
        """
        self.welcome.hide()
        self.chat.show()
        file = Path(path)
        if not file.is_file():
            self.add_message("Tool", f"✗  {file.name} has been moved or deleted")
        elif file.suffix.lower() in (".wav", ".mp3", ".flac", ".ogg"):
            self.messages.addWidget(AudioPlayer(path))
        else:
            self.add_message("Tool", f"📎  {path}")

    def add_message(self, name, text):
        start = self.committed  # the part of the reply that is already shown as widgets
        self.clear_live()
        self.welcome.hide()
        self.chat.show()
        if name != "Miku":
            self.messages.addWidget(Bubble(name, text))
            return

        for widget in self.reply_widgets(text[start:]):
            self.messages.addWidget(widget)

    def reply_widgets(self, text: str) -> list[QWidget]:
        """
        Turns Miku's text into bubbles for the writing and code blocks for the code
        :param text: The text of the reply, or part of it
        :return: The widgets, in order
        """
        widgets = []
        # split gives: text, language, code, text, language, code, text
        parts = CODE.split(text)
        for i in range(0, len(parts), 3):
            if parts[i].strip():
                widgets.append(Bubble("Miku", parts[i]))
            if i + 1 < len(parts):
                widgets.append(CodeBlock(parts[i + 1].strip().lower(), parts[i + 2]))
        return widgets

    def on_send_button(self):
        """
        The send button is also the stop button while Miku is working
        :return: None
        """
        if self.worker and self.worker.isRunning():
            self.stop_message()
        else:
            self.send_message()

    def stop_message(self):
        """
        Asks Miku to wrap up. She finishes what she's doing, then replies without any more tools
        :return: None
        """
        llm.stop_requested = True
        events.answer_approval("deny")  # if she's waiting on an approval card, let her go
        self.send_button.setEnabled(False)
        self.send_button.setText("Stopping...")

    def send_message(self):
        text = self.input.text().strip()
        if not text:
            return

        self.follow_bottom = True
        self.add_message("You", text)
        self.input.clear()
        self.set_busy(True)

        self.worker = LLMWorker(text)
        self.worker.reply_ready.connect(self.on_reply)
        self.worker.failed.connect(self.on_error)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_tool(self, toolname, message):
        self.add_message("Tool", f"✓  {message}")

    def on_approval(self, name, arguments, allow_always) -> None:
        """
        Shows a card asking whether Miku may run a tool. Her worker thread waits until it's answered
        :param name: The name of the tool Miku wants to run
        :param arguments: The tool's arguments, as text
        :param allow_always: Whether the card offers "Always allow"
        :return: None
        """
        self.clear_live()
        self.welcome.hide()
        self.chat.show()
        self.messages.addWidget(ApprovalCard(name, arguments, allow_always, events.answer_approval))

    def on_scrolled(self, action: int) -> None:
        """
        Remembers whether the chat is scrolled to the bottom, so new text only pulls you down if you were already there
        :param action: Which scroll action the user made, unused
        :return: None
        """
        scroll_bar = self.chat.verticalScrollBar()
        self.follow_bottom = scroll_bar.sliderPosition() >= scroll_bar.maximum() - 4

    def on_chat_grew(self, low: int, high: int) -> None:
        """
        Keeps the chat scrolled to the bottom while the user is following it
        :param low: The scroll bar's new minimum
        :param high: The scroll bar's new maximum
        :return: None
        """
        if self.follow_bottom:
            self.chat.verticalScrollBar().setValue(high)

    def on_status(self, text):
        self.statusBar().showMessage(text)
        self.screensaver.status = text

    def on_context_used(self, used: int, size: int) -> None:
        """
        Shows how much of the context the chat is using
        :param used: The tokens the server counted for the chat
        :param size: The context size from config.toml
        :return: None
        """
        self.context_meter.set_usage(used, size)

    def on_reply(self, text):
        self.add_message("Miku", text)

    def on_token(self, text: str) -> None:
        """
        Stores the next piece of Miku's reply and schedules a redraw
        :param text: The new piece of text
        :return: None
        """
        self.live_text += text
        if not self.redraw_timer.isActive():
            self.redraw_timer.start()

    def on_prefill(self, text: str) -> None:
        """
        Adds text to the end of the message box without sending it
        :param text: The text to add
        :return: None
        """
        self.input.setText(self.input.text() + text)
        self.input.setFocus()

    def toggle_mic(self) -> None:
        """
        Starts or stops listening to the microphone, and shows which one it is now
        :return: None
        """
        self.mic_on = voice_recognition.set_listening(not self.mic_on)
        self.mic_button.setIcon(QIcon("GUI/images/mic_on.png" if self.mic_on else "GUI/images/mic.png"))
        self.input.setPlaceholderText("Listening..." if self.mic_on else "Message Miku")
        self.input.setProperty("listening", self.mic_on)
        self.input.style().unpolish(self.input)  # so the new property's style applies
        self.input.style().polish(self.input)

    def show_live(self) -> None:
        """
        Shows what has arrived of Miku's reply. Code blocks appear as soon as they're opened and fill in as
        she writes them. The writing before a code block becomes real widgets when the block starts,
        and the unfinished rest is shown as plain text
        :return: None
        """
        if self.live is None:
            self.welcome.hide()
            self.chat.show()
            self.live = LiveBubble()
            self.messages.addWidget(self.live)
        tail = self.live_text[self.committed:]
        finished = [match.end() for match in CODE.finditer(tail)]
        if finished:
            self.drop_live_code()
            self.commit(tail[:finished[-1]])
            tail = tail[finished[-1]:]

        opening = OPENING.search(tail)
        if not opening:
            shown = tail.lstrip("\n")
            line = shown.rsplit("\n", 1)[-1]
            if line.lstrip().startswith("`"):  # hold back a fence until its line is finished
                shown = shown[:len(shown) - len(line)]
            self.live.set_text(shown)
            return

        self.commit(tail[:opening.start()])
        code = re.sub(r"\n?[ \t]*`{1,2}$", "", tail[opening.end():])  # leave out a closing fence that's half typed
        if self.live_code is None:
            self.live_code = CodeBlock(opening.group(1).strip().lower(), code, highlighted=False)
            self.messages.insertWidget(self.messages.indexOf(self.live), self.live_code)
        else:
            self.live_code.set_code(code)
        self.live.set_text("")

    def commit(self, text: str) -> None:
        """
        Turns a finished part of the reply into real widgets, above the live bubble
        :param text: The finished text, starting where the last commit ended
        :return: None
        """
        position = self.messages.indexOf(self.live)
        for widget in self.reply_widgets(text):
            self.messages.insertWidget(position, widget)
            position += 1
        self.committed += len(text)

    def drop_live_code(self) -> None:
        """
        Removes the code block that was being written, if there is one. The finished block replaces it
        :return: None
        """
        if self.live_code is not None:
            self.live_code.hide()
            self.messages.removeWidget(self.live_code)
            self.live_code.deleteLater()
            self.live_code = None

    def clear_live(self) -> None:
        """
        Removes the live bubble, if there is one
        :return: None
        """
        self.redraw_timer.stop()
        if self.live is not None:
            self.drop_live_code()
            self.live.hide()
            self.messages.removeWidget(self.live)
            self.live.deleteLater()
            self.live = None
        self.live_text = ""
        self.committed = 0

    def on_error(self, error):
        self.add_message("Error", error)

    def on_finished(self):
        self.clear_live()
        events.status.emit("")
        self.set_busy(False)
        self.show_chat_list()
        self.input.setFocus()

    def set_busy(self, busy):
        self.input.setEnabled(not busy)
        self.send_button.setEnabled(True)
        self.send_button.setText("Stop" if busy else "Send")
        self.send_button.setObjectName("stop" if busy else "send")
        self.send_button.style().unpolish(self.send_button)  # so the new name's style applies
        self.send_button.style().polish(self.send_button)
        self.sidebar.setEnabled(not busy)
        self.equalizer.set_playing(busy)

    def closeEvent(self, event):
        # stop the server first, so a reply in progress ends instead of hanging
        if self.worker and self.worker.isRunning():
            events.answer_approval("deny")  # if she's waiting on an approval card, let her go
            llm.cleanup()
            self.worker.wait()
        event.accept()

    def set_night(self, night):
        self.setStyleSheet(STYLE + NIGHT if night else STYLE)
        self.night_button.setText("🌙" if night else "☀️")
        self.settings.setValue("night", night)