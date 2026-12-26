import threading

from PySide6.QtCore import QObject, Signal


class Events(QObject):
    """
    Static events, emit from anywhere and the GUI will react
    """
    status = Signal(str)
    message = Signal(str, str)  # name, text
    tool = Signal(str, str)  # name, text
    approval = Signal(str, str)  # tool name, arguments

    def __init__(self):
        """
        Sets up the approval state, which is shared between the worker thread and the GUI
        """
        super().__init__()
        self._answered = threading.Event()
        self._choice = "deny"
        self._pending = ""
        self.always_allowed = set()  # tools the user clicked "Always allow" on, kept until restart

    def ask_approval(self, name, arguments) -> bool:
        """
        Asks the user whether a tool may run. Called from the worker thread, it shows a prompt in the chat
        and waits there until the user answers
        :param name: The name of the tool Miku wants to run
        :param arguments: The tool's arguments, as text to show the user
        :return: True if the user allowed it (or always allows this tool), False if they denied it
        """
        if name in self.always_allowed:
            return True
        self._pending = name
        self._answered.clear()
        self.approval.emit(name, arguments)
        self._answered.wait()
        return self._choice in ("allow", "always")

    def answer_approval(self, choice) -> None:
        """
        Gives the user's answer to the waiting worker thread. Called from the GUI when a button is clicked
        :param choice: "allow", "always" or "deny"
        :return: None
        """
        if choice == "always":
            self.always_allowed.add(self._pending)
        self._choice = choice
        self._answered.set()


events = Events()
