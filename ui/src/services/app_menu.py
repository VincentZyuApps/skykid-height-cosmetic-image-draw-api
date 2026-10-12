# 本文件负责 GUI 菜单、帮助窗口和关于窗口。
from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import QCheckBox, QMessageBox

from config.app_settings import (
    ANALYSIS_CACHE_DIR,
    APP_VERSION,
    CACHE_IMAGE_DIR,
    CLIENT_ASSET_INDEX_CACHE,
    CONFIG_FILE,
    LOG_DIR,
    MESH_CACHE_DIR,
    METADATA_RECOVERY_JSON,
    MISSING_MESH_JSON,
    UI_DIR,
)
from dialogs.help_dialog import AboutContext, show_about_window, show_help_window


class MenuMixin:
    def build_menu(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("📁 文件▼")
        self.add_action(file_menu, "💾 保存配置", self.save_current_config)
        self.add_action(file_menu, "⚙️ 打开应用设置", self.show_app_settings_dialog)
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
        analyze_menu.addSeparator()
        self.auto_export_missing_mesh_json_action = self.add_check_action(
            analyze_menu,
            "🧊 分析后导出缺失 mesh JSON",
            self.auto_export_missing_mesh_json,
        )
        self.copy_missing_mesh_json_action = self.add_action(analyze_menu, "📋 复制缺失 mesh JSON", self.copy_missing_mesh_json)

        json_menu = menu_bar.addMenu("🧾 JSON▼")
        self.add_action(json_menu, "🗄️ 备份当前 JSON", self.backup_current_json)
        self.add_action(json_menu, "📥 从预览 JSON 同步草稿", self.sync_preview_draft)
        self.auto_apply_preview_draft_action = self.add_check_action(
            json_menu,
            "📥 分析后自动套用预览草稿",
            self.auto_apply_preview_draft,
        )
        self.add_action(json_menu, "👁️ 导出预览 JSON", self.export_preview)
        self.add_action(json_menu, "✍️ 写入差量到正式 JSON", self.write_delta)
        json_menu.addSeparator()
        self.add_action(json_menu, "🧩 VS Code 打开正式 JSON", lambda: self.open_in_vscode(Path(self.json_edit.text().strip())))
        self.add_action(json_menu, "📝 Notepad 打开正式 JSON", lambda: self.open_in_notepad(Path(self.json_edit.text().strip())))
        self.add_action(json_menu, "🧩 VS Code 打开预览 JSON", lambda: self.open_in_vscode(Path(self.preview_edit.text().strip())))
        self.add_action(json_menu, "📝 Notepad 打开预览 JSON", lambda: self.open_in_notepad(Path(self.preview_edit.text().strip())))
        json_menu.addSeparator()
        self.add_action(json_menu, "📂 文件管理器打开正式 JSON 所在目录", lambda: self.open_path_location(self.json_edit.text()))
        self.add_action(json_menu, "📂 文件管理器打开预览 JSON 所在目录", lambda: self.open_path_location(self.preview_edit.text()))

        image_menu = menu_bar.addMenu("🖼️ Icon▼")
        self.export_selected_image_action = self.add_action(image_menu, "👁️ 导出选中 Icon 预览", self.export_selected_image_preview)
        self.export_delta_image_action = self.add_action(image_menu, "👁️ 导出差量 Icon 预览", self.export_delta_image_preview)
        self.write_delta_images_action = self.add_action(image_menu, "✍️ 写入差量 Icon 到正式目录", self.write_delta_images_to_formal)
        self.fill_formal_images_action = self.add_action(image_menu, "🧩 从客户端资源补足正式 Icon", self.fill_missing_formal_images_from_client)
        image_menu.addSeparator()
        self.add_action(image_menu, "🧩 VS Code 打开预览 Icon 目录", lambda: self.open_in_vscode(Path(self.preview_image_dir_edit.text().strip())))
        self.add_action(image_menu, "📂 文件管理器打开预览 Icon 目录", lambda: self.open_path_location(self.preview_image_dir_edit.text()))
        self.add_action(image_menu, "🧩 VS Code 打开正式 Icon 目录", lambda: self.open_in_vscode(Path(self.image_dir_edit.text().strip())))
        self.add_action(image_menu, "📂 文件管理器打开正式 Icon 目录", lambda: self.open_path_location(self.image_dir_edit.text()))

        cache_menu = menu_bar.addMenu("💾 缓存▼")
        self.partial_cache_action = self.add_check_action(cache_menu, "🧩 部分分析结果使用缓存", self.partial_cache_enabled)
        self.full_cache_action = self.add_check_action(cache_menu, "🔎 全量分析结果使用缓存", self.full_cache_enabled)
        self.mesh_cache_action = self.add_check_action(cache_menu, "🎞️ 3D 渲染图片使用缓存", self.mesh_cache_enabled)
        cache_menu.addSeparator()
        self.add_action(cache_menu, "🧹 清空全部分析缓存并刷新", self.clear_analysis_cache)
        self.add_action(cache_menu, "🧽 清空全部 3D 渲染缓存并刷新", self.clear_mesh_cache)

        theme_menu = menu_bar.addMenu("🎨 界面▼")
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.add_theme_action(theme_menu, "🌙 黑夜", "night", checked=self.theme_mode == "night")
        self.add_theme_action(theme_menu, "☀️ 白天", "day", checked=self.theme_mode == "day")
        self.add_theme_action(theme_menu, "🖥️ 跟随系统", "system", checked=self.theme_mode == "system")
        self.sync_theme_controls()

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
        action.setData(mode)
        action.triggered.connect(lambda _checked=False, target=mode: self.set_theme(target))
        self.theme_actions[mode] = action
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
                app_version=APP_VERSION,
                path_items=[
                    ("🎮 Steam 光遇路径", self.optional_ui_path(self.sky_dir_edit.text())),
                    ("🎛️ Blender 路径", self.optional_ui_path(self.blender_path_edit.text())),
                    ("🧾 正式 JSON", self.optional_ui_path(self.json_edit.text())),
                    ("👁️ 预览 JSON", self.optional_ui_path(self.preview_edit.text())),
                    ("🖼️ 正式 Icon 目录", self.optional_ui_path(self.image_dir_edit.text())),
                    ("🧪 预览 Icon 目录", self.optional_ui_path(self.preview_image_dir_edit.text())),
                    ("⚙️ GUI 配置文件", CONFIG_FILE),
                ],
                cache_items=[
                    ("🧩 分析缓存目录", ANALYSIS_CACHE_DIR),
                    ("🗂️ 客户端资源索引", CLIENT_ASSET_INDEX_CACHE),
                    ("🖼️ 客户端 Icon 缓存目录", CACHE_IMAGE_DIR),
                    ("🧊 3D mesh 缓存目录", MESH_CACHE_DIR),
                    ("📋 缺失 mesh JSON", MISSING_MESH_JSON),
                    ("🔎 Metadata recovery JSON", METADATA_RECOVERY_JSON),
                    ("📜 GUI 日志目录", LOG_DIR),
                ],
                data_items=[
                    ("🧾 当前 JSON 行数", str(len(self.existing_rows))),
                    ("🎮 客户端行数", str(len(self.client_rows))),
                    ("🧩 差量行数", str(len(self.delta_rows))),
                    ("👁️ 预览行数", str(len(self.preview_rows))),
                    ("🖼️ 可用客户端 Icon key", str(len(self.icon_available_keys))),
                    ("📥 正式名称草稿修正", str(len(self.draft_existing_update_keys))),
                ],
                config_items=[
                    ("🌗 主题模式", self.theme_mode),
                    ("📥 自动套用预览草稿", str(self.auto_apply_preview_draft.isChecked())),
                    ("🧊 自动导出缺失 mesh JSON", str(self.auto_export_missing_mesh_json.isChecked())),
                    ("🧩 部分分析缓存", str(self.partial_cache_enabled.isChecked())),
                    ("🔎 全量分析缓存", str(self.full_cache_enabled.isChecked())),
                    ("🎞️ 3D 渲染缓存", str(self.mesh_cache_enabled.isChecked())),
                    ("🪟 3D 子窗口上限", str(self.mesh_preview_max_windows)),
                    ("🧵 Blender 并发上限", str(self.mesh_preview_max_concurrent_renders)),
                    ("📊 当前分析状态", self.current_analysis_mode),
                ],
            ),
        )

    def optional_ui_path(self, value: str) -> Path | None:
        value = value.strip()
        return self.resolve_ui_path(value) if value else None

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
                f"auto_apply_preview_draft = {config.auto_apply_preview_draft}",
                f"auto_export_missing_mesh_json = {config.auto_export_missing_mesh_json}",
                f"partial_cache_enabled = {config.partial_cache_enabled}",
                f"full_cache_enabled = {config.full_cache_enabled}",
                f"mesh_cache_enabled = {config.mesh_cache_enabled}",
                f"mesh_preview_max_windows = {config.mesh_preview_max_windows}",
                f"mesh_preview_max_concurrent_renders = {config.mesh_preview_max_concurrent_renders}",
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
