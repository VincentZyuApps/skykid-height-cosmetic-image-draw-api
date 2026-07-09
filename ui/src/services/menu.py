# 本文件负责 GUI 菜单、帮助窗口和关于窗口。
from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import QCheckBox, QMessageBox

from config.settings import UI_DIR
from dialogs.help import AboutContext, show_about_window, show_help_window


class MenuMixin:
    def build_menu(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("📁 文件▼")
        self.add_action(file_menu, "💾 保存配置", self.save_current_config)
        self.add_action(file_menu, "🧩 VS Code 打开配置文件", lambda: self.open_in_vscode(Path("config/gui.config.toml")))
        self.add_action(file_menu, "📝 Notepad 打开配置文件", lambda: self.open_in_notepad(Path("config/gui.config.toml")))
        file_menu.addSeparator()
        self.add_action(file_menu, "🧩 VS Code 打开 UI 目录", lambda: self.open_in_vscode(Path.cwd()))
        self.add_action(file_menu, "📂 文件管理器打开 UI 目录", lambda: self.open_path_location(str(Path.cwd())))
        file_menu.addSeparator()
        self.add_action(file_menu, "🚪 退出", self.close)

        analyze_menu = menu_bar.addMenu("🔎 分析▼")
        self.initial_action = self.add_action(analyze_menu, "🏠 初始状态", self.enter_initial_state)
        self.partial_action = self.add_action(analyze_menu, "🧩 部分分析", self.partial_analyze)
        self.full_action = self.add_action(analyze_menu, "🔎 全量分析", self.full_analyze)

        json_menu = menu_bar.addMenu("🧾 JSON▼")
        self.add_action(json_menu, "🧩 VS Code 打开正式 JSON", lambda: self.open_in_vscode(Path(self.json_edit.text().strip())))
        self.add_action(json_menu, "📝 Notepad 打开正式 JSON", lambda: self.open_in_notepad(Path(self.json_edit.text().strip())))
        self.add_action(json_menu, "🧩 VS Code 打开预览 JSON", lambda: self.open_in_vscode(Path(self.preview_edit.text().strip())))
        self.add_action(json_menu, "📝 Notepad 打开预览 JSON", lambda: self.open_in_notepad(Path(self.preview_edit.text().strip())))
        json_menu.addSeparator()
        self.add_action(json_menu, "📂 文件管理器打开正式 JSON 所在目录", lambda: self.open_path_location(self.json_edit.text()))
        self.add_action(json_menu, "📂 文件管理器打开预览 JSON 所在目录", lambda: self.open_path_location(self.preview_edit.text()))
        json_menu.addSeparator()
        self.add_action(json_menu, "🗄️ 备份当前 JSON", self.backup_current_json)
        self.add_action(json_menu, "👁️ 导出预览 JSON", self.export_preview)
        self.add_action(json_menu, "✍️ 写入差量到正式 JSON", self.write_delta)

        image_menu = menu_bar.addMenu("🖼️ 图片▼")
        self.add_action(image_menu, "👁️ 导出选中图片预览", lambda: self.todo("导出选中图片预览"))
        self.add_action(image_menu, "👁️ 导出差量图片预览", lambda: self.todo("导出差量图片预览"))
        self.add_action(image_menu, "✍️ 写入差量图片到正式目录", lambda: self.todo("写入差量图片到正式目录"))
        image_menu.addSeparator()
        self.add_action(image_menu, "🧩 VS Code 打开预览图片目录", lambda: self.open_in_vscode(Path(self.preview_image_dir_edit.text().strip())))
        self.add_action(image_menu, "📂 文件管理器打开预览图片目录", lambda: self.open_path_location(self.preview_image_dir_edit.text()))
        self.add_action(image_menu, "🧩 VS Code 打开正式图片目录", lambda: self.open_in_vscode(Path(self.image_dir_edit.text().strip())))
        self.add_action(image_menu, "📂 文件管理器打开正式图片目录", lambda: self.open_path_location(self.image_dir_edit.text()))

        cache_menu = menu_bar.addMenu("💾 缓存▼")
        self.partial_cache_action = self.add_check_action(cache_menu, "🧩 部分分析结果使用缓存", self.partial_cache_enabled)
        self.full_cache_action = self.add_check_action(cache_menu, "🔎 全量分析结果使用缓存", self.full_cache_enabled)
        self.mesh_cache_action = self.add_check_action(cache_menu, "🎞️ 3D 渲染图片使用缓存", self.mesh_cache_enabled)
        cache_menu.addSeparator()
        self.add_action(cache_menu, "🧹 清空全部分析缓存", self.clear_analysis_cache)
        self.add_action(cache_menu, "🧽 清空全部 3D 渲染缓存", self.clear_mesh_cache)

        theme_menu = menu_bar.addMenu("🎨 界面▼")
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.add_theme_action(theme_menu, "🌙 黑夜", "night", checked=self.theme_mode == "night")
        self.add_theme_action(theme_menu, "☀️ 白天", "day", checked=self.theme_mode == "day")
        self.add_theme_action(theme_menu, "🖥️ 跟随系统", "system", checked=self.theme_mode == "system")

        about_menu = menu_bar.addMenu("❓ 关于▼")
        self.add_action(about_menu, "📘 帮助", self.show_help_dialog)
        self.add_action(about_menu, "ℹ️ 关于", self.show_about_dialog)

    def add_action(self, menu, text: str, handler) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(lambda _checked=False: handler())
        menu.addAction(action)
        return action

    def add_check_action(self, menu, text: str, checkbox: QCheckBox) -> QAction:
        action = QAction(text, self)
        action.setCheckable(True)
        action.setChecked(checkbox.isChecked())
        action.toggled.connect(checkbox.setChecked)
        checkbox.toggled.connect(action.setChecked)
        menu.addAction(action)
        return action

    def add_theme_action(self, menu, text: str, mode: str, checked: bool = False) -> QAction:
        action = QAction(text, self)
        action.setCheckable(True)
        action.setChecked(checked)
        action.triggered.connect(lambda _checked=False, target=mode: self.set_theme(target))
        if self.theme_action_group is not None:
            self.theme_action_group.addAction(action)
        menu.addAction(action)
        return action

    def todo(self, name: str) -> None:
        QMessageBox.information(self, "功能待实现", f"{name} 功能待实现。")

    def show_help_dialog(self) -> None:
        show_help_window(self)

    def show_about_dialog(self) -> None:
        show_about_window(
            self,
            AboutContext(
                project_dir=UI_DIR.parent,
                ui_dir=UI_DIR,
                runtime_config=self.runtime_config_text(),
            ),
        )

    def runtime_config_text(self) -> str:
        self.sync_config_from_fields()
        config = self.config
        return "\n".join(
            [
                f"sky_dir = {config.sky_dir}",
                f"blender_path = {config.blender_path}",
                f"cosmetic_json = {config.cosmetic_json}",
                f"preview_json = {config.preview_json}",
                f"cosmetic_image_dir = {config.cosmetic_image_dir}",
                f"preview_image_dir = {config.preview_image_dir}",
                f"theme_mode = {config.theme_mode}",
                f"partial_cache_enabled = {config.partial_cache_enabled}",
                f"full_cache_enabled = {config.full_cache_enabled}",
                f"mesh_cache_enabled = {config.mesh_cache_enabled}",
                f"log_path = {config.log_path}",
                f"log_max_files = {config.log_max_files}",
                f"log_realtime_dump = {config.log_realtime_dump}",
                f"log_level = {config.log_level}",
                f"current_analysis_mode = {self.current_analysis_mode}",
                f"existing_rows = {len(self.existing_rows)}",
                f"client_rows = {len(self.client_rows)}",
                f"delta_rows = {len(self.delta_rows)}",
                f"preview_rows = {len(self.preview_rows)}",
            ]
        )
