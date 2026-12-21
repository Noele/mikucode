from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from GUI.Core import GUI

app = QApplication()
for font in Path("GUI/fonts").glob("*.ttf"):
    QFontDatabase.addApplicationFont(str(font))
app.setFont(QFont("Zen Kaku Gothic New"))

palette = app.palette()
palette.setColor(QPalette.ColorRole.Link, QColor("#1795a0"))
app.setPalette(palette)

gui = GUI()
gui.show()
app.exec()