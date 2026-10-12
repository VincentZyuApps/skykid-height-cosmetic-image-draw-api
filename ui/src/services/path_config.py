# 本文件负责 GUI 路径选择、配置同步和外部程序打开操作。
from __future__ import annotations

import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from config.app_settings import AppConfig, save_config


class PathMixin:
    def path_row(self, label: str, edit, browse_handler, button_key: str = "") -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addWidget(edit, 1)
        button = QPushButton("📌 选择")
        button.clicked.connect(browse_handler)
        if button_key == "json":
            self.json_browse_button = button
        elif button_key == "preview":
            self.preview_browse_button = button
        elif button_key == "image":
            self.image_browse_button = button
        elif button_key == "preview_image":
            self.preview_image_browse_button = button
        row.addWidget(button)
        open_button = QPushButton("📂 打开")
        open_button.clicked.connect(lambda: self.open_path_location(edit.text()))
        row.addWidget(open_button)
        return row

    def show_app_settings_dialog(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("⚙️ 应用设置")
        dialog.resize(980, 500)
        layout = QVBoxLayout(dialog)

        sky_edit = QLineEdit(self.sky_dir_edit.text())
        blender_edit = QLineEdit(self.blender_path_edit.text())
        json_edit = QLineEdit(self.json_edit.text())
        preview_edit = QLineEdit(self.preview_edit.text())
        image_edit = QLineEdit(self.image_dir_edit.text())
        preview_image_edit = QLineEdit(self.preview_image_dir_edit.text())

        layout.addLayout(self.path_config_row("🎮 Steam 光遇路径", sky_edit, True, lambda: self.choose_dialog_directory("选择 Steam 光遇目录", sky_edit)))
        layout.addLayout(self.path_config_row("🎛️ Blender 路径", blender_edit, True, lambda: self.choose_dialog_directory("选择 Blender 目录", blender_edit)))
        layout.addLayout(self.path_config_row("🧾 cosmetic_data.json", json_edit, False))
        layout.addLayout(self.path_config_row("👁️ preview 输出路径", preview_edit, False))
        layout.addLayout(self.path_config_row("🖼️ 正式 Icon 目录", image_edit, False))
        layout.addLayout(self.path_config_row("🧪 预览 Icon 目录", preview_image_edit, False))

        mesh_group = QGroupBox("🧊 3D Mesh Preview")
        mesh_layout = QVBoxLayout(mesh_group)
        max_windows = QSpinBox()
        max_windows.setRange(1, 30)
        max_windows.setValue(self.mesh_preview_max_windows)
        max_windows.setSuffix(" 个窗口")
        max_windows.setToolTip("同一物品重复点击会聚焦已有窗口，不占用新名额。")
        mesh_layout.addLayout(self.spin_config_row("🪟 最大独立子窗口数", max_windows))
        max_renders = QSpinBox()
        max_renders.setRange(1, 10)
        max_renders.setValue(self.mesh_preview_max_concurrent_renders)
        max_renders.setSuffix(" 个 Blender")
        max_renders.setToolTip("每个窗口同时只运行一个模式，不同窗口共享全局并发名额。")
        max_windows.valueChanged.connect(lambda value: max_renders.setMaximum(min(10, value)))
        max_renders.setMaximum(min(10, max_windows.value()))
        mesh_layout.addLayout(self.spin_config_row("🧵 最大并行渲染数", max_renders))
        mesh_note = QLabel("⏳ 超出并发上限的 Texture / Solid / Wire 会排队；降低上限不会中断已经运行的任务。")
        mesh_note.setWordWrap(True)
        mesh_layout.addWidget(mesh_note)
        layout.addWidget(mesh_group)

        note = QLabel("🧾 当前阶段暂不支持修改正式 JSON、预览 JSON、正式 Icon 目录、预览 Icon 目录；未来可能支持。")
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if save_button is not None:
            save_button.setText("💾 保存并关闭")
        if cancel_button is not None:
            cancel_button.setText("取消")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self.sky_dir_edit.setText(sky_edit.text().strip())
        self.blender_path_edit.setText(blender_edit.text().strip())
        self.mesh_preview_max_windows = max_windows.value()
        self.mesh_preview_max_concurrent_renders = min(max_renders.value(), max_windows.value())
        self.mesh_preview_manager.update_limits(
            self.mesh_preview_max_windows,
            self.mesh_preview_max_concurrent_renders,
        )
        self.persist_config()
        self.info(
            "应用设置已保存到 gui.config.toml："
            f"3D windows={self.mesh_preview_max_windows} renders={self.mesh_preview_max_concurrent_renders}"
        )

    def show_path_config_dialog(self) -> None:
        self.show_app_settings_dialog()

    @staticmethod
    def spin_config_row(label: str, spin_box: QSpinBox) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addWidget(spin_box)
        row.addStretch(1)
        return row

    def path_config_row(self, label: str, edit: QLineEdit, editable: bool, browse_handler=None) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        edit.setDisabled(not editable)
        row.addWidget(edit, 1)
        choose_button = QPushButton("📌 选择" if editable else "🔒 固定")
        choose_button.setEnabled(editable)
        if browse_handler is not None:
            choose_button.clicked.connect(browse_handler)
        row.addWidget(choose_button)
        open_button = QPushButton("📂 打开")
        open_button.clicked.connect(lambda: self.open_path_location(edit.text()))
        row.addWidget(open_button)
        return row

    def choose_dialog_directory(self, title: str, edit: QLineEdit) -> None:
        path = QFileDialog.getExistingDirectory(self, title, edit.text())
        if path:
            edit.setText(path)

    def browse_sky_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择 Steam 光遇目录", self.sky_dir_edit.text())
        if path:
            self.sky_dir_edit.setText(path)
            self.persist_config()

    def browse_blender_path(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择 Blender 目录", self.blender_path_edit.text())
        if path:
            self.blender_path_edit.setText(path)
            self.persist_config()

    def browse_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 cosmetic_data.json", self.json_edit.text(), "JSON (*.json)")
        if path:
            self.json_edit.setText(path)
            self.persist_config()

    def browse_preview(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "选择 preview 输出路径", self.preview_edit.text(), "JSON (*.json)")
        if path:
            self.preview_edit.setText(path)
            self.persist_config()

    def browse_image_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择正式 Icon 目录", self.image_dir_edit.text())
        if path:
            self.image_dir_edit.setText(path)
            self.persist_config()

    def browse_preview_image_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择预览 Icon 目录", self.preview_image_dir_edit.text())
        if path:
            self.preview_image_dir_edit.setText(path)
            self.persist_config()

    def save_current_config(self) -> None:
        self.sync_config_from_fields()
        self.persist_config()
        self.info("配置已保存到 gui.config.toml")

    def sync_config_from_fields(self) -> None:
        self.config = AppConfig(
            sky_dir=self.sky_dir_edit.text().strip(),
            blender_path=self.blender_path_edit.text().strip(),
            cosmetic_json=self.json_edit.text().strip(),
            preview_json=self.preview_edit.text().strip(),
            cosmetic_image_dir=self.image_dir_edit.text().strip(),
            preview_image_dir=self.preview_image_dir_edit.text().strip(),
            theme_mode=self.theme_mode,
            auto_apply_preview_draft=self.auto_apply_preview_draft.isChecked(),
            auto_export_missing_mesh_json=self.auto_export_missing_mesh_json.isChecked(),
            partial_cache_enabled=self.partial_cache_enabled.isChecked(),
            full_cache_enabled=self.full_cache_enabled.isChecked(),
            mesh_cache_enabled=self.mesh_cache_enabled.isChecked(),
            mesh_preview_max_windows=self.mesh_preview_max_windows,
            mesh_preview_max_concurrent_renders=self.mesh_preview_max_concurrent_renders,
            log_path=self.config.log_path,
            log_max_files=self.config.log_max_files,
            log_realtime_dump=self.config.log_realtime_dump,
            log_level=self.config.log_level,
        )

    def persist_config(self) -> None:
        self.sync_config_from_fields()
        save_config(self.config)

    def open_path_location(self, value: str) -> None:
        path = self.resolve_ui_path(value)
        if not str(value).strip():
            QMessageBox.warning(self, "路径为空", "当前路径为空。")
            return
        target = path if path.is_dir() else path.parent
        if not target.exists():
            QMessageBox.warning(self, "路径不存在", str(target))
            return
        try:
            if path.exists() and path.is_file():
                subprocess.Popen(["explorer", "/select,", str(path)])
            else:
                subprocess.Popen(["explorer", str(target)])
        except Exception as exc:
            self.error("打开路径失败", exc)

    def open_in_vscode(self, path: Path) -> None:
        target = self.resolve_ui_path(str(path))
        if not target.exists() and target.parent.exists():
            target = target.parent
        try:
            subprocess.Popen(["code", str(target)])
        except Exception as exc:
            self.error("打开 VS Code 失败", exc)

    def open_in_notepad(self, path: Path) -> None:
        target = self.resolve_ui_path(str(path))
        if not target.exists() or not target.is_file():
            QMessageBox.warning(self, "文件不存在", str(target))
            return
        try:
            subprocess.Popen(["notepad", str(target)])
        except Exception as exc:
            self.error("打开 Notepad 失败", exc)

    def resolve_ui_path(self, value: str) -> Path:
        path = Path(value.strip())
        return path if path.is_absolute() else Path.cwd() / path
