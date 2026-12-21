from PySide6.QtCore import QObject, Signal


class Events(QObject):
    """
    Static events, emit from anywhere and the GUI will react
    """
    status = Signal(str)
    message = Signal(str, str)  # name, text
    tool = Signal(str, str)  # name, text


events = Events()