TEAL = "#39c5bb"
PINK = "#ff5fa2"

STYLE = """
    QMainWindow, QScrollArea, #messages {
        background: #11191d;
        border: none;
    }
    QWidget {
        color: #e4f0ef;
        font-size: 14px;
    }
    
    /* top bar */
    #header { background: #172227; border-bottom: 2px solid #39c5bb; }
    #title { font-size: 18px; font-weight: 700; color: #39c5bb; }
    
    /* chat bubbles */
    #You, #Miku, #Tool, #Error { padding: 10px 14px; border-radius: 14px; }
    #You { background: #39c5bb; color: #08211f; border-bottom-right-radius: 3px; }
    #Miku { background: #1d2b31; border-bottom-left-radius: 3px; }
    #Tool { background: transparent; color: #86a3a5; border: 1px solid #2c4047; font-size: 12px; padding: 6px 12px; }
    #Error { background: #3a1626; color: #ffb3d1; border: 1px solid #ff5fa2; }
    
    /* input box and button */
    QLineEdit {
        background: #1d2b31;
        border: 1px solid #2c4047;
        border-radius: 18px;
        padding: 8px 16px;
        selection-background-color: #39c5bb;
        selection-color: #08211f;
    }
    QLineEdit:focus { border-color: #39c5bb; }
    QPushButton {
        background: #ff5fa2;
        color: #2b0716;
        font-weight: 700;
        border: none;
        border-radius: 17px;
        padding: 9px 22px;
        min-height: 18px;
    }
    QPushButton:hover { background: #ff7fb5; }
    QPushButton:disabled { background: #2c4047; color: #86a3a5; }
    
    QStatusBar { background: #11191d; color: #86a3a5; padding-left: 12px; }
    
    QScrollBar:vertical { background: transparent; width: 10px; }
    QScrollBar::handle:vertical { background: #2c4047; border-radius: 5px; min-height: 30px; }
    QScrollBar::handle:vertical:hover { background: #39c5bb; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    
    /* sidebar */
    #sidebar { background: #141e22; border-right: 1px solid #22323a; }
    #new_chat { background: transparent; color: #39c5bb; border: 1px solid #39c5bb; }
    #new_chat:hover { background: #39c5bb; color: #08211f; }
    #new_chat:disabled { color: #86a3a5; border-color: #2c4047; }
    QListWidget { background: transparent; border: none; outline: none; }
    QListWidget::item { color: #a9c1c2; padding: 9px 10px; border-radius: 8px; margin-bottom: 2px; }
    QListWidget::item:hover { background: #1a272c; }
    QListWidget::item:selected { background: #1f3a3c; color: #e4f0ef; border-left: 3px solid #39c5bb; }
    #welcome { font-size: 20px; color: #86a3a5; }
"""
