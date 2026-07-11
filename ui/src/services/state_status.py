# 本文件负责应用退出、缺失 mesh cache、底部状态栏和 spinner 动画。
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QMessageBox

from models.cosmetic_model import OutfitRow
from services.missing_mesh_cache import read_missing_mesh_cache, write_missing_mesh_cache
from store.json_store import merge_rows


class StateStatusMixin:
    def request_graceful_exit(self, reason: str) -> None:
        if self.exiting:
            self.console.print("[bold yellow]⏳ 正在退出中，请稍等...[/bold yellow]")
            return
        self.exiting = True
        self.log_message(f"🛑 {reason}，正在优雅退出...", "warning")
        self.cancel_table_refresh()
        QApplication.quit()

    def report_image_failure_once(self, row: OutfitRow, reason: str) -> None:
        key = f"{self.current_analysis_mode}:{row.type}:{row.id}:{reason}"
        if key in self.reported_image_failures:
            return
        self.reported_image_failures.add(key)
        self.info(
            "Icon 预览未找到："
            f"type={row.type} id={row.id} internal_name={row.internal_name} reason={reason}"
        )

    def export_missing_mesh_cache(self, label: str) -> tuple[Path, list[dict]]:
        rows = merge_rows(self.existing_rows, self.delta_rows)
        path, payload = write_missing_mesh_cache(rows, self.resolve_ui_path(self.image_dir_edit.text().strip()))
        self.info(f"{label}：输出 {len(payload)} 条 -> {path}")
        return path, payload

    def copy_missing_mesh_json(self) -> None:
        try:
            if self.existing_rows or self.delta_rows:
                path, payload = self.export_missing_mesh_cache("复制前刷新缺失 mesh JSON cache")
            else:
                path = Path("")
                payload = read_missing_mesh_cache()
            if not payload:
                QMessageBox.information(self, "没有缺失 mesh", "当前没有 mesh 为空的条目，也没有可读取的缺失 mesh cache。")
                return
            text = json.dumps(payload, ensure_ascii=False, indent=2)
            QApplication.clipboard().setText(text)
            suffix = f" | cache={path}" if str(path) else ""
            self.info(f"已复制缺失 mesh JSON：{len(payload)} 条{suffix}")
        except Exception as exc:
            self.error("复制缺失 mesh JSON 失败", exc)

    def start_spinner(self, prefix: str) -> None:
        self.spinner_prefix = prefix
        self.spinner_index = 0
        self.progress_stage = "准备中"
        self.progress_current = 0
        self.progress_total = 0
        self.spinner_timer.start()
        self.tick_spinner()

    def stop_spinner(self) -> None:
        self.spinner_timer.stop()
        self.spinner_prefix = ""
        self.set_footer_status("✅ 空闲")

    def tick_spinner(self) -> None:
        frames = ["|", "/", "-", "\\"]
        frame = frames[self.spinner_index % len(frames)]
        self.spinner_index += 1
        if self.progress_total > 0:
            percent = self.progress_current / self.progress_total * 100
            status_text = (
                f"{self.spinner_prefix} {frame} | {self.progress_stage} "
                f"{self.progress_current}/{self.progress_total} | {percent:.1f}% | 已暂停列表预览刷新"
            )
            self.status_label.setText(status_text)
        else:
            stage = self.progress_stage or "正在读取和分析客户端资源"
            status_text = f"{self.spinner_prefix} {frame} | {stage} | 已暂停列表预览刷新"
            self.status_label.setText(status_text)
        self.set_footer_status(status_text)
        if self.mesh_dialog_status is not None and self.spinner_prefix:
            self.mesh_dialog_status.setText(f"{self.spinner_prefix} {frame} | {self.progress_stage or '处理中'}")
        for mode in list(self.mesh_preview_running):
            label = self.mesh_preview_status_labels.get(mode)
            if label is not None:
                label.setText(f"渲染中 {frame} | {self.progress_stage or '处理中'}")

    def set_footer_status(self, text: str) -> None:
        if hasattr(self, "footer_status_label"):
            self.footer_status_label.setText(text)
