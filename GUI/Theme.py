TEAL = "#16a5a5"
PINK = "#e0356b"

STYLE = """
    QMainWindow {
        background-color: qlineargradient(x1:0, y1:0, x2:0.35, y2:1, stop:0 #ffffff, stop:0.45 #f4f7f8, stop:1 #d5dbe1);
        background-image: url(GUI/images/sitting.png);
        background-position: right bottom;
        background-repeat: no-repeat;
    }
    QWidget { color: #23282d; font-size: 15px; }
    QScrollArea, #messages { background: transparent; border: none; }

    /* top bar */
    #title { font-size: 22px; font-weight: 700; padding-left: 10px; }

    #window_button { background: transparent; color: #55626b; font-size: 16px; padding: 5px 11px; border-radius: 8px; }
    #window_button:hover { background: #e0356b; color: #ffffff; }
    
    /* sidebar */
    #new_chat { background: #ffffff; color: #23282d; border: 1px solid #b9c5cb; border-radius: 9px; padding: 9px 14px; margin: 0 8px; font-weight: 500; text-align: left; }
    #new_chat:hover { background: #ffffff; border-color: #12939a; color: #0c7a80; }
    #new_chat:disabled { color: #7b8890; }
    #night { background: #ffffff; color: #23282d; border: 1px solid #b9c5cb; border-radius: 9px; padding: 6px 14px; font-size: 14px; font-weight: 500; }
    #night:hover { background: #ffffff; border-color: #12939a; color: #0c7a80; }
    QListWidget { background: transparent; border: none; outline: none; }
    QListWidget::item { color: #55626b; padding: 9px 10px 9px 18px; border-left: 4px solid transparent; }
    QListWidget::item:hover { color: #0c7a80; }
    QListWidget::item:selected { background: transparent; color: #14181b; border-left: 4px solid #e0356b; }

    /* chat */
    #You, #Error { padding: 10px 18px; border-radius: 17px; }
    #You { background: #d9e8ea; border-bottom-right-radius: 4px; }
    #Miku { padding: 2px 0; }
    #live { padding: 2px 0; font-size: 16px; }
    #Tool { color: #5a6971; font-size: 14px; }
    #context_meter { color: #5a6971; font-size: 13px; }
    #Error { background: #fbdfe8; color: #8c1440; }
    #welcome { font-size: 32px; font-weight: 700; padding: 0 0 18px 20px; }

    /* code blocks */
    #code { background: #23282d; border-radius: 12px; }
    #code_top { background: #323a41; border-top-left-radius: 12px; border-top-right-radius: 12px; padding: 5px 8px 5px 14px; }
    #code_top QLabel { color: #dbe4e8; font-size: 13px; }
    #code_text { color: #eef4f5; font-family: "JetBrains Mono", monospace; font-size: 14px; padding: 12px 14px 14px 14px; }

    /* approval cards */
    #approval { background: #ffffff; border: 1px solid #c4ced4; border-left: 4px solid #e0356b; border-radius: 12px; }
    #approval_args { color: #55626b; font-family: "JetBrains Mono", monospace; font-size: 13px; }
    #approve_allow, #approve_always, #approve_deny { padding: 7px 16px; border-radius: 9px; font-size: 14px; }
    #approve_allow { background: #16a5a5; }
    #approve_allow:hover { background: #12939a; }
    #approve_always { background: #ffffff; color: #0c7a80; border: 1px solid #12939a; }
    #approve_always:hover { background: #e6f4f5; }
    #approve_deny { background: #ffffff; color: #55626b; border: 1px solid #b9c5cb; }
    #approve_deny:hover { background: #fbdfe8; color: #8c1440; border-color: #e0356b; }

    /* audio player */
    #player { background: #ffffff; border: 1px solid #c4ced4; border-left: 4px solid #16a5a5; border-radius: 12px; }
    #play { padding: 0; border-radius: 20px; background: #16a5a5; }
    #play:hover { background: #e0356b; }
    #play:disabled { background: #b4bfc5; }
    QSlider::groove:horizontal { height: 4px; background: #c4ced4; border-radius: 2px; }
    QSlider::sub-page:horizontal { background: #16a5a5; border-radius: 2px; }
    QSlider::handle:horizontal { background: #e0356b; width: 12px; margin: -5px 0; border-radius: 6px; }

    /* message box and send button */
    QLineEdit { background: #ffffff; border: 1px solid #c4ced4; border-radius: 14px; padding: 13px 16px; selection-background-color: #16a5a5; }
    QLineEdit:focus { border-color: #12939a; }
    QLineEdit[listening="true"] { border-color: #e0356b; }
    QPushButton { background: #23282d; color: #ffffff; border: none; border-radius: 12px; padding: 13px 22px; font-weight: 700; }
    QPushButton:hover { background: #e0356b; }
    QPushButton:disabled { background: #b4bfc5; color: #3c464d; }
    #stop { background: #8c1440; }
    #stop:hover { background: #e0356b; }
    #copy { background: transparent; color: #dbe4e8; font-size: 13px; font-weight: 400; padding: 3px 8px; border-radius: 6px; }
    #copy:hover { background: #4a555e; }

    QStatusBar { background: transparent; color: #5a6971; padding-left: 12px; }

    QScrollBar:vertical { background: transparent; width: 8px; }
    QScrollBar::handle:vertical { background: #b4bfc5; border-radius: 4px; min-height: 40px; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""
NIGHT = """
    QMainWindow { background-color: qlineargradient(x1:0, y1:0, x2:0.35, y2:1, stop:0 #161a1e, stop:0.45 #1b2025, stop:1 #29323a); }
    QWidget { color: #e6ecef; }

    #new_chat, #night { background: #252c32; color: #e6ecef; border-color: #46525b; }
    #new_chat:hover, #night:hover { background: #252c32; border-color: #4fd0cf; color: #4fd0cf; }
    #new_chat:disabled { color: #7d8a93; }
    QListWidget::item { color: #a3b0b8; }
    QListWidget::item:hover { color: #4fd0cf; }
    QListWidget::item:selected { color: #ffffff; }

    #window_button { color: #a3b0b8; }
    #You { background: #2b4349; }
    #Tool, #context_meter, QStatusBar { color: #a3b0b8; }
    #Error { background: #4a1f31; color: #ffc2d6; }
    #code { background: #101316; }
    #code_top { background: #2a3239; }
    #approval { background: #1f252a; border-color: #46525b; border-left-color: #e0356b; }
    #approval_args { color: #a3b0b8; }
    #approve_always, #approve_deny { background: #252c32; }
    #approve_always { color: #4fd0cf; border-color: #4fd0cf; }
    #approve_always:hover { background: #2b4349; }
    #approve_deny { color: #a3b0b8; border-color: #46525b; }
    #approve_deny:hover { background: #4a1f31; color: #ffc2d6; border-color: #e0356b; }

    #player { background: #1f252a; border-color: #46525b; border-left-color: #16a5a5; }
    QSlider::groove:horizontal { background: #46525b; }

    QLineEdit { background: #252c32; border-color: #46525b; }
    QLineEdit:focus { border-color: #4fd0cf; }
    QLineEdit[listening="true"] { border-color: #e0356b; }
    #send { background: #e0356b; }
    #send:hover { background: #f0588a; }
    #send:disabled { background: #38424a; color: #a3b0b8; }
    #stop { background: #8c1440; }
    #stop:hover { background: #e0356b; }
    QScrollBar::handle:vertical { background: #46525b; }
"""