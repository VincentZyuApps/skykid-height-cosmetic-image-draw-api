# 本文件负责 GUI 路径选择、配置同步和外部程序打开操作。
from __future__ import annotations

import subprocess
from pathlib import Path

from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton

from config.settings import AppConfig, save_config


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
        path = QFileDialog.getExistingDirectory(self, "选择图片资源目录", self.image_dir_edit.text())
        if path:
            self.image_dir_edit.setText(path)
            self.persist_config()

    def browse_preview_image_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择预览图片目录", self.preview_image_dir_edit.text())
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
            partial_cache_enabled=self.partial_cache_enabled.isChecked(),
            full_cache_enabled=self.full_cache_enabled.isChecked(),
            mesh_cache_enabled=self.mesh_cache_enabled.isChecked(),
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
