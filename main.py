from PySide6.QtWidgets import QApplication

from GUI.Core import GUI

app = QApplication()
gui = GUI()
gui.show()
app.exec()