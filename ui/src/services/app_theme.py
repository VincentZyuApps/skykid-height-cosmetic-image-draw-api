# 本文件负责 GUI 明暗主题和状态按钮样式。
from __future__ import annotations

from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import QApplication, QPushButton


THEME_MODE_ORDER = ("night", "day", "system")
THEME_MODE_LABELS = {
    "night": ("🌙", "黑夜"),
    "day": ("☀️", "白天"),
    "system": ("🖥️", "跟随系统"),
}


class ThemeMixin:
    def apply_style(self) -> None:
        if self.effective_theme() == "night":
            self.setStyleSheet(
                """
                QMainWindow, QWidget {
                    background: #202124;
                    color: #E6E8EB;
                    font-family: "Segoe UI", "Microsoft YaHei UI";
                    font-size: 12px;
                }
                QLineEdit, QComboBox, QPlainTextEdit, QTableWidget {
                    background: #2B2D31;
                    color: #E6E8EB;
                    border: 1px solid #4B5563;
                    border-radius: 4px;
                    padding: 4px;
                    selection-background-color: #315FAD;
                }
                QPushButton {
                    background: #30343A;
                    color: #E6E8EB;
                    border: 1px solid #56616F;
                    border-radius: 4px;
                    padding: 4px 8px;
                }
                QPushButton:hover {
                    background: #3A4452;
                    border-color: #708095;
                }
                QPushButton:disabled {
                    color: #8D96A3;
                    background: #272A2F;
                }
                QTabWidget::pane {
                    border: 1px solid #4B5563;
                    background: #2B2D31;
                }
                QTabBar::tab {
                    background: #25282D;
                    color: #CFD6E1;
                    border: 1px solid #4B5563;
                    padding: 6px 10px;
                }
                QTabBar::tab:selected {
                    background: #343941;
                    color: #FFFFFF;
                }
                QHeaderView::section {
                    background: #30343A;
                    color: #E6E8EB;
                    border: 1px solid #4B5563;
                    padding: 4px;
                }
                QMenuBar, QMenu {
                    background: #25282D;
                    color: #E6E8EB;
                }
                """
            )
            self.image_preview.setStyleSheet("QLabel { border: 1px solid #596273; background: #1D1F23; color: #DDE3EA; }")
            if hasattr(self, "update_sort_order_button"):
                self.update_sort_order_button()
            self.sync_theme_controls()
            return
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #F3F5F7;
                color: #111827;
                font-family: "Segoe UI", "Microsoft YaHei UI";
                font-size: 12px;
            }
            QLineEdit, QComboBox, QPlainTextEdit, QTableWidget {
                background: #FFFFFF;
                color: #111827;
                border: 1px solid #D9DEE6;
                border-radius: 4px;
                padding: 4px;
                selection-background-color: #2D5FD3;
            }
            QPushButton {
                background: #FFFFFF;
                color: #111827;
                border: 1px solid #C9D1DC;
                border-radius: 4px;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background: #E9EFFA;
                border-color: #AEBBD0;
            }
            QPushButton:disabled {
                color: #98A2B3;
                background: #EEF1F5;
            }
            QTabWidget::pane {
                border: 1px solid #D9DEE6;
                background: #FFFFFF;
            }
            QTabBar::tab {
                background: #EDF1F7;
                border: 1px solid #D9DEE6;
                padding: 6px 10px;
            }
            QTabBar::tab:selected {
                background: #FFFFFF;
                color: #1F55BC;
            }
            QHeaderView::section {
                background: #E8EEF8;
                border: 1px solid #D9DEE6;
                padding: 4px;
            }
            QMenuBar, QMenu {
                background: #FFFFFF;
                color: #111827;
            }
            """
        )
        self.image_preview.setStyleSheet("QLabel { border: 1px solid #AEBBD0; background: #FFFFFF; color: #344054; }")
        if hasattr(self, "update_sort_order_button"):
            self.update_sort_order_button()
        self.sync_theme_controls()

    def effective_theme(self) -> str:
        if self.theme_mode in {"day", "night"}:
            return self.theme_mode
        palette = QApplication.instance().palette() if QApplication.instance() else self.palette()
        lightness = palette.color(QPalette.ColorRole.Window).lightness()
        return "night" if lightness < 128 else "day"

    def set_theme(self, mode: str) -> None:
        self.theme_mode = mode if mode in THEME_MODE_ORDER else "system"
        self.apply_style()
        self.persist_config()

    def cycle_theme_mode(self) -> None:
        current = self.theme_mode if self.theme_mode in THEME_MODE_ORDER else "system"
        index = THEME_MODE_ORDER.index(current)
        self.set_theme(THEME_MODE_ORDER[(index + 1) % len(THEME_MODE_ORDER)])

    def sync_theme_controls(self) -> None:
        mode = self.theme_mode if self.theme_mode in THEME_MODE_ORDER else "system"
        button = getattr(self, "theme_mode_button", None)
        if button is not None:
            icon, label = THEME_MODE_LABELS[mode]
            button.setText(f"{icon} 当前：{label}")
            button.setToolTip("点击循环切换：黑夜 → 白天 → 跟随系统")
            button.setProperty("theme_mode", mode)
            self.apply_theme_button_style(button, mode)
        actions = getattr(self, "theme_actions", {})
        if isinstance(actions, dict):
            for action_mode, action in actions.items():
                action.setChecked(action_mode == mode)

    @staticmethod
    def apply_theme_button_style(button: QPushButton, mode: str) -> None:
        colors = {
            "night": ("#343A40", "#F8F9FA", "#868E96"),
            "day": ("#FFD43B", "#212529", "#FAB005"),
            "system": ("#1971C2", "#FFFFFF", "#74C0FC"),
        }
        background, text, border = colors.get(mode, colors["system"])
        button.setStyleSheet(
            f"""
            QPushButton {{
                background: {background};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                font-weight: 700;
                padding: 5px 10px;
            }}
            QPushButton:hover {{
                border-color: #FFFFFF;
            }}
            """
        )

    def apply_state_button_style(self, button: QPushButton, mode: str, running: bool) -> None:
        active = mode == self.current_analysis_mode
        label = self.analysis_mode_label(mode)
        suffix = "🟢" if active else "⚫"
        if active and running:
            suffix = "🟡"
        button.setText(f"{label} {suffix}")
        if active and running:
            background = "#f59f00"
            border = "#ffd43b"
            text = "#111827"
        elif active:
            background = "#2fb344"
            border = "#8ce99a"
            text = "#ffffff"
        else:
            background = "#1f2933"
            border = "#4b5563"
            text = "#f8fafc"
        button.setStyleSheet(
            f"""
            QPushButton {{
                background: {background};
                color: {text};
                border: 1px solid {border};
                border-radius: 7px;
                font-weight: 700;
                padding: 5px 10px;
            }}
            QPushButton:disabled {{
                background: {background};
                color: {text};
                border-color: {border};
            }}
            """
        )
