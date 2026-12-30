"""Consistent design tokens for the desktop interface."""
DARK = dict(bg="#101318", sidebar="#151a21", panel="#1b212a", input="#12171e", border="#2c3542",
            text="#e8edf3", muted="#9aa8b9", accent="#64e6b2", accent_text="#102820", hover="#26323f",
            plot="#1b212a", grid="#435264")
LIGHT = dict(bg="#f3f5f7", sidebar="#ffffff", panel="#ffffff", input="#f4f6f8", border="#d8dfe7",
             text="#172331", muted="#5d6d7f", accent="#006c50", accent_text="#ffffff", hover="#e5ebf0",
             plot="#ffffff", grid="#aab8c6")
COLORS = ["#39bf91", "#618aff", "#df9a3e", "#c68bdb", "#ec777d", "#29a7c4", "#a5b94f", "#e18ab5"]

def stylesheet(t):
    return f"""
    QWidget {{ background:{t['bg']}; color:{t['text']}; font-family:'Segoe UI','Helvetica Neue',Arial; font-size:13px; }}
    QFrame#sidebar {{background:{t['sidebar']}; border-right:1px solid {t['border']};}}
    QFrame#panel,QFrame#metric {{background:{t['panel']}; border:1px solid {t['border']}; border-radius:10px;}}
    QFrame#panel QLabel,QFrame#metric QLabel,QFrame#sidebar QLabel {{background:transparent;}}
    QLabel#brand {{font-size:21px;font-weight:700; color:{t['accent']};}}
    QLabel#title {{font-size:27px;font-weight:700;}}
    QLabel#section {{font-size:16px;font-weight:650;}}
    QLabel#metricValue {{font-size:25px;font-weight:700;}}
    QLabel#muted {{color:{t['muted']}; font-size:12px;}}
    QLabel#status {{color:{t['accent']}; font-weight:600;}}
    QPushButton,QToolButton {{background:{t['panel']};border:1px solid {t['border']};border-radius:7px;padding:8px 12px;font-weight:600;}}
    QPushButton:hover,QToolButton:hover {{background:{t['hover']};}}
    QPushButton:pressed {{background:{t['input']};}}
    QPushButton:disabled {{color:{t['muted']};}}
    QPushButton#primary {{background:{t['accent']};color:{t['accent_text']};border:1px solid {t['accent']};}}
    QPushButton#primary:hover {{background:{t['accent']};}}
    QPushButton#primary:disabled {{background:{t['panel']};color:{t['muted']};border:1px solid {t['border']};}}
    QPlainTextEdit#terminal {{font-family:'Cascadia Mono','Consolas','Menlo','DejaVu Sans Mono',monospace;font-size:12px;}}
    QPushButton#nav {{text-align:left;background:transparent;border:1px solid transparent;padding:12px 14px;}}
    QPushButton#nav:hover {{background:{t['hover']};}}
    QPushButton#nav:checked {{background:{t['hover']};color:{t['accent']};border:1px solid {t['border']};}}
    QLineEdit,QComboBox,QSpinBox,QPlainTextEdit,QListWidget,QTableWidget {{
      background:{t['input']}; color:{t['text']};border:1px solid {t['border']};border-radius:7px;padding:6px;
      selection-background-color:{t['hover']};selection-color:{t['text']};
    }}
    QComboBox::drop-down {{width:22px;}}
    QComboBox QAbstractItemView {{background:{t['panel']}; selection-background-color:{t['hover']};}}
    QListWidget::item {{padding:7px 4px;}}
    QHeaderView::section {{background:{t['panel']};color:{t['muted']};padding:7px;border:0;border-bottom:1px solid {t['border']};}}
    QTableWidget {{gridline-color:{t['border']};}}
    QScrollArea {{border:0;background:transparent;}}
    QScrollBar:vertical {{background:{t['bg']};width:9px;}}
    QScrollBar::handle:vertical {{background:{t['border']}; border-radius:4px;min-height:24px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QCheckBox {{spacing:6px;}}
    QProgressBar {{background:{t['input']};border:1px solid {t['border']};border-radius:7px;text-align:center;min-height:18px;}}
    QProgressBar::chunk {{background:{t['accent']};border-radius:6px;}}
    QStatusBar {{background:{t['sidebar']};color:{t['muted']};}}
    """
