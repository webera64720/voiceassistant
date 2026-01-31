from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets


def apply_dark_theme(app: QtWidgets.QApplication) -> None:
    app.setStyle("Fusion")
    palette = QtGui.QPalette()
    # Base colors
    base = QtGui.QColor(30, 32, 34)
    alt = QtGui.QColor(40, 44, 52)
    text = QtGui.QColor(220, 224, 232)
    mid = QtGui.QColor(60, 64, 72)
    acc = QtGui.QColor(88, 130, 247)
    disabled = QtGui.QColor(130, 130, 130)

    palette.setColor(QtGui.QPalette.Window, base)
    palette.setColor(QtGui.QPalette.WindowText, text)
    palette.setColor(QtGui.QPalette.Base, QtGui.QColor(24, 26, 28))
    palette.setColor(QtGui.QPalette.AlternateBase, alt)
    palette.setColor(QtGui.QPalette.ToolTipBase, alt)
    palette.setColor(QtGui.QPalette.ToolTipText, text)
    palette.setColor(QtGui.QPalette.Text, text)
    palette.setColor(QtGui.QPalette.Button, alt)
    palette.setColor(QtGui.QPalette.ButtonText, text)
    palette.setColor(QtGui.QPalette.BrightText, QtCore.Qt.red)
    palette.setColor(QtGui.QPalette.Link, acc)
    palette.setColor(QtGui.QPalette.Highlight, acc)
    palette.setColor(QtGui.QPalette.HighlightedText, QtCore.Qt.black)
    # Disabled
    palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Text, disabled)
    palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.ButtonText, disabled)
    app.setPalette(palette)

    # Nerdy monospace + subtle styling
    family = _first_font(["JetBrains Mono", "SF Mono", "Menlo", "Monaco", "Consolas", "Courier New"]) or app.font().family()
    base_font = QtGui.QFont(family)
    base_font.setPointSize(11)
    app.setFont(base_font)

    style = """
    QWidget { background-color: #1e2022; color: #dce0e8; }
    QPlainTextEdit, QTextEdit { background-color: #181a1b; border: 1px solid #3c4048; border-radius: 6px; }
    QLineEdit { background-color: #181a1b; border: 1px solid #3c4048; border-radius: 6px; padding: 6px; }
    QPushButton { background-color: #2a2f3a; border: 1px solid #3c4048; border-radius: 6px; padding: 6px 10px; }
    QPushButton:hover { background-color: #323847; }
    QPushButton:pressed { background-color: #242936; }
    QTabBar::tab { background: #2a2f3a; padding: 8px 14px; border: 1px solid #3c4048; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; }
    QTabBar::tab:selected { background: #181a1b; }
    QTabWidget::pane { border: 1px solid #3c4048; border-radius: 6px; top: -1px; }
    QToolTip { color: #dce0e8; background-color: #2a2f3a; border: 1px solid #3c4048; }
    QLabel#title { font-size: 16px; font-weight: 600; }
    """
    app.setStyleSheet(style)


def _first_font(candidates: list[str]) -> str | None:
    db = QtGui.QFontDatabase()
    for name in candidates:
        if name in db.families():
            return name
    return None

