# 本文件负责固定 GUI 窗口图标。
from __future__ import annotations

import sys

from PyQt6.QtCore import QFileInfo
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QFileIconProvider, QStyle, QWidget


APP_NAME = "Sky Cosmetic JSON Tool"


def load_app_icon(app: QApplication) -> QIcon:
    icon = QFileIconProvider().icon(QFileInfo(sys.executable))
    if not icon.isNull():
        return icon
    icon = app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
    return icon if not icon.isNull() else QIcon()


def apply_app_identity(app: QApplication) -> QIcon:
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("qingning")
    icon = load_app_icon(app)
    if not icon.isNull():
        app.setWindowIcon(icon)
    return icon


def apply_window_icon(window: QWidget, icon: QIcon) -> None:
    if not icon.isNull():
        window.setWindowIcon(icon)
