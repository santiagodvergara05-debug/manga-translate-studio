"""Resizable dialogs with the native Maximize control disabled."""

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

if sys.platform == "win32":
    import win32con
    import win32gui


class NonMaximizableDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.Dialog
            | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint,
        )

    def showEvent(self, event):
        super().showEvent(event)
        if sys.platform != "win32":
            return

        hwnd = int(self.winId())
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        if style & win32con.WS_MAXIMIZEBOX:
            win32gui.SetWindowLong(
                hwnd, win32con.GWL_STYLE, style & ~win32con.WS_MAXIMIZEBOX
            )
            win32gui.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                win32con.SWP_FRAMECHANGED | win32con.SWP_NOMOVE
                | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER
                | win32con.SWP_NOACTIVATE,
            )
