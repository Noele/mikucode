import threading

from PySide6.QtCore import QObject, Signal


class Events(QObject):
    """
    Static events, emit from anywhere and the GUI will react
    """
    status = Signal(str)
    message = Signal(str, str)  # name, text
    tool = Signal(str, str)  # name, text
    approval = Signal(str, str, bool)  # tool name, arguments, whether "Always allow" is offered
    context_used = Signal(int, int)  # tokens used, context size
    file = Signal(str)  # path of a file Miku made, shown in the chat as a player or a plain line
    token = Signal(str)  # the next piece of Miku's reply, while it's still being generated
    prefill = Signal(str)

    def __init__(self):
        """
        Sets up the approval state, which is shared between the worker thread and the GUI
        """
        super().__init__()
        self._answered = threading.Event()
        self._choice = "deny"
        self._pending = ""
        self._pending_allow_always = False
        self.always_allowed = set()  # tools the user clicked "Always allow" on, kept until restart

    def ask_approval(self, name, arguments, allow_always=True) -> bool:
        """
        Asks the user whether a tool may run. Called from the worker thread, it shows a prompt in the chat
        and waits there until the user answers
        :param name: The name of the tool Miku wants to run
        :param arguments: The tool's arguments, as text to show the user
        :param allow_always: Whether "Always allow" is offered. If False, the user is asked every time,
                             even if the tool was always allowed before
        :return: True if the user allowed it (or always allows this tool), False if they denied it
        """
        if allow_always and name in self.always_allowed:
            return True
        self._pending = name
        self._pending_allow_always = allow_always
        self._answered.clear()
        self.approval.emit(name, arguments, allow_always)
        self._answered.wait()
        return self._choice in ("allow", "always")

    def answer_approval(self, choice) -> None:
        """
        Gives the user's answer to the waiting worker thread. Called from the GUI when a button is clicked
        :param choice: "allow", "always" or "deny"
        :return: None
        """
        if choice == "always" and self._pending_allow_always:
            self.always_allowed.add(self._pending)  # a tool that can't be always allowed is only allowed this once
        self._choice = choice
        self._answered.set()


events = Events()
