# 本文件负责 GUI 中的缓存清理确认和安全删除。
from __future__ import annotations

import shutil
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from config.app_settings import ANALYSIS_CACHE_DIR, MESH_CACHE_DIR, UI_DIR
from services.client_asset_index import clear_client_asset_index_memory


class CacheMixin:
    def clear_analysis_cache(self) -> None:
        if self.clear_cache_directory(ANALYSIS_CACHE_DIR, "全部分析缓存") is None:
            return
        clear_client_asset_index_memory()
        if self.current_analysis_mode == "partial":
            self.info("🔄 分析缓存已清空，正在重新执行部分分析。")
            self.partial_analyze()
            return
        if self.current_analysis_mode == "full":
            self.info("🔄 分析缓存已清空，正在重新执行全量分析。")
            self.full_analyze()
            return
        self.info("🔄 分析缓存已清空，当前为初始状态，正在重新加载当前 JSON。")
        self.load_existing_json()

    def clear_mesh_cache(self) -> None:
        if self.clear_cache_directory(MESH_CACHE_DIR, "全部 3D 渲染缓存") is None:
            return
        if self.mesh_preview_row is not None and self.mesh_dialog is not None and self.mesh_dialog.isVisible():
            self.info("🔄 3D 渲染缓存已清空，正在重新渲染当前预览。")
            for mode in ("gray", "color"):
                self.start_mesh_preview_mode(self.mesh_preview_row, mode, True, True)
            return
        self.info("🔄 3D 渲染缓存已清空，当前没有打开的 3D 预览。")

    def clear_cache_directory(self, path: Path, label: str) -> tuple[int, int] | None:
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_running:
            QMessageBox.warning(self, "后台任务运行中", "当前有分析或 3D 渲染任务正在运行，请任务结束后再清空缓存并刷新。")
            return None
        try:
            target = path.resolve()
            cache_root = (UI_DIR / "cache").resolve()
            if not target.is_relative_to(cache_root):
                raise ValueError(f"拒绝清理 ui/cache 之外的目录：{target}")
            if not self.confirm_clear_cache(label, target):
                return None
            file_count, dir_count = self.remove_directory_contents(target)
            self.info(f"🧹 已清空{label}：删除 {file_count} 个文件、{dir_count} 个目录。路径：{target}")
            return file_count, dir_count
        except Exception as exc:
            self.error(f"清空{label}失败", exc)
            return None

    def confirm_clear_cache(self, label: str, target: Path) -> bool:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle(f"🧹 确认清空{label}并刷新")
        dialog.setText(f"⚠️ 即将清空 {label} 并刷新当前界面")
        dialog.setInformativeText(f"📁 目标目录：\n{target}\n\n🗑️ 此操作会删除目录内所有缓存文件，然后按当前状态重新加载或重新渲染，继续吗？")
        yes_button = dialog.addButton("✅ 是，清空并刷新", QMessageBox.ButtonRole.YesRole)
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
