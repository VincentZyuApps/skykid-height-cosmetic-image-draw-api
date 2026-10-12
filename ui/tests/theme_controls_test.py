from __future__ import annotations

import os
import unittest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QPushButton

from services.app_theme import THEME_MODE_ORDER, ThemeMixin


class ThemeHarness(ThemeMixin):
    def __init__(self) -> None:
        self.theme_mode = "night"
        self.theme_mode_button = QPushButton()
        self.theme_actions = {}
        self.persist_count = 0
        for mode in THEME_MODE_ORDER:
            action = QAction(mode)
            action.setCheckable(True)
            self.theme_actions[mode] = action

    def apply_style(self) -> None:
        self.sync_theme_controls()

    def persist_config(self) -> None:
        self.persist_count += 1


class ThemeControlsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_button_cycles_and_updates_menu_actions(self) -> None:
        harness = ThemeHarness()
        harness.sync_theme_controls()
        self.assertEqual(harness.theme_mode_button.text(), "🌙 当前：黑夜")
        self.assertTrue(harness.theme_actions["night"].isChecked())

        harness.cycle_theme_mode()
        self.assertEqual(harness.theme_mode, "day")
        self.assertEqual(harness.theme_mode_button.text(), "☀️ 当前：白天")
        self.assertTrue(harness.theme_actions["day"].isChecked())

        harness.cycle_theme_mode()
        self.assertEqual(harness.theme_mode, "system")
        self.assertTrue(harness.theme_actions["system"].isChecked())

        harness.cycle_theme_mode()
        self.assertEqual(harness.theme_mode, "night")
        self.assertEqual(harness.persist_count, 3)


if __name__ == "__main__":
    unittest.main()
