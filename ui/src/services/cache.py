# 本文件负责 GUI 中的缓存清理确认和安全删除。
from __future__ import annotations

import shutil
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from config.settings import ANALYSIS_CACHE_DIR, MESH_CACHE_DIR, UI_DIR


class CacheMixin:
    def clear_analysis_cache(self) -> None:
        self.clear_cache_directory(ANALYSIS_CACHE_DIR, "全部分析缓存")

    def clear_mesh_cache(self) -> None:
        self.clear_cache_directory(MESH_CACHE_DIR, "全部 3D 渲染缓存")

    def clear_cache_directory(self, path: Path, label: str) -> None:
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_running:
            QMessageBox.warning(self, "后台任务运行中", "当前有分析或 3D 渲染任务正在运行，请任务结束后再清理缓存。")
            return
        try:
            target = path.resolve()
            cache_root = (UI_DIR / "cache").resolve()
            if not target.is_relative_to(cache_root):
                raise ValueError(f"拒绝清理 ui/cache 之外的目录：{target}")
            if not self.confirm_clear_cache(label, target):
                return
            file_count, dir_count = self.remove_directory_contents(target)
            self.info(f"🧹 已清空{label}：删除 {file_count} 个文件、{dir_count} 个目录。路径：{target}")
        except Exception as exc:
            self.error(f"清空{label}失败", exc)

    def confirm_clear_cache(self, label: str, target: Path) -> bool:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle(f"🧹 确认清空{label}")
        dialog.setText(f"⚠️ 即将清空 {label}")
        dialog.setInformativeText(f"📁 目标目录：\n{target}\n\n🗑️ 此操作会删除目录内所有缓存文件，继续吗？")
        yes_button = dialog.addButton("✅ 是，清空", QMessageBox.ButtonRole.YesRole)
        no_button = dialog.addButton("❌ 否，取消", QMessageBox.ButtonRole.NoRole)
        dialog.setDefaultButton(no_button)
        dialog.exec()
        return dialog.clickedButton() == yes_button

    def remove_directory_contents(self, target: Path) -> tuple[int, int]:
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            return 0, 0
        file_count = 0
        dir_count = 0
        for child in target.iterdir():
            if child.is_dir():
                file_count += sum(1 for item in child.rglob("*") if item.is_file())
                dir_count += sum(1 for item in child.rglob("*") if item.is_dir()) + 1
                shutil.rmtree(child)
            else:
                child.unlink()
                file_count += 1
        target.mkdir(parents=True, exist_ok=True)
        return file_count, dir_count
