# 本文件负责分析状态机、后台分析线程和状态动画。
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication, QMessageBox, QPushButton, QAbstractItemView

from config.settings import CACHE_IMAGE_DIR
from models.cosmetic import OutfitRow
from services.analysis import AnalyzeWorker
from store.json import backup_json, load_existing_rows, merge_rows, rows_to_json, write_json


class StateMixin:
    def connect_signals(self) -> None:
        self.type_filter.currentTextChanged.connect(self.refresh_tables)
        self.sort_filter.currentTextChanged.connect(self.refresh_tables)
        self.pending_only.stateChanged.connect(self.refresh_tables)
        self.icon_only.stateChanged.connect(self.refresh_tables)
        self.search_edit.textChanged.connect(self.refresh_tables)
        self.sky_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.blender_path_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.json_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.preview_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.image_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.preview_image_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.partial_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.full_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.mesh_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.tabs.currentChanged.connect(self.update_detail_from_current_table)
        for table in (self.all_table, self.delta_table, self.preview_table):
            table.itemSelectionChanged.connect(self.update_detail_from_current_table)
            table.itemChanged.connect(self.on_table_item_changed)

    def load_existing_json(self) -> None:
        """📦 启动时先读取当前 JSON，客户端差量仍需点击“分析客户端”生成。"""
        try:
            self.existing_rows = load_existing_rows(Path(self.json_edit.text().strip()))
            self.client_rows = []
            self.delta_rows = []
            self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
            self.refresh_tables()
            self.update_status()
            self.update_analysis_controls()
            self.info(f"已加载当前 JSON：{len(self.existing_rows)} 条。点击“部分分析”或“全量分析”后生成差量。")
        except Exception as exc:
            self.error("加载当前 JSON 失败", exc)

    def enter_initial_state(self) -> None:
        if self.analyze_thread is not None:
            return
        self.current_analysis_mode = "initial"
        self.last_analysis_label = "初始"
        self.last_analysis_seconds = None
        self.icon_available_keys.clear()
        self.client_rows = []
        self.delta_rows = []
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.refresh_tables()
        self.update_status()
        self.update_image_preview(None)
        self.detail.clear()
        self.update_analysis_controls()
        self.info("已切换到初始状态：只显示当前 JSON，不显示差量和临时缓存图片。")

    def partial_analyze(self) -> None:
        self.analyze("partial")

    def full_analyze(self) -> None:
        self.analyze("full")

    def analyze(self, mode: str) -> None:
        if self.analyze_thread is not None:
            return
        try:
            self.current_analysis_mode = mode
            self.is_transitioning = True
            self.reported_image_failures.clear()
            self.set_table_click_enabled(False)
            self.persist_config()
            label = self.analysis_mode_label(mode)
            self.start_spinner(f"{label}中")
            self.update_analysis_controls(running=True)
            self.analyze_thread = QThread(self)
            use_analysis_cache = self.partial_cache_enabled.isChecked() if mode == "partial" else self.full_cache_enabled.isChecked()
            self.analyze_worker = AnalyzeWorker(
                mode,
                self.json_edit.text().strip(),
                self.sky_dir_edit.text().strip(),
                str(CACHE_IMAGE_DIR),
                use_analysis_cache,
                self.full_cache_enabled.isChecked(),
            )
            self.analyze_worker.moveToThread(self.analyze_thread)
            self.analyze_thread.started.connect(self.analyze_worker.run)
            self.analyze_worker.finished.connect(self.on_analyze_finished)
            self.analyze_worker.failed.connect(self.on_analyze_failed)
            self.analyze_worker.progress.connect(self.on_analyze_progress)
            self.analyze_worker.finished.connect(self.analyze_thread.quit)
            self.analyze_worker.failed.connect(self.analyze_thread.quit)
            self.analyze_thread.finished.connect(self.cleanup_analyze_thread)
            self.analyze_thread.start()
        except Exception as exc:
            self.is_transitioning = False
            self.set_table_click_enabled(True)
            self.stop_spinner()
            self.update_analysis_controls()
            self.error("分析失败", exc)

    def on_analyze_progress(self, stage: str, current: int, total: int) -> None:
        self.progress_stage = stage
        self.progress_current = current
        self.progress_total = total
        self.tick_spinner()

    def on_analyze_finished(
        self,
        mode: str,
        elapsed_seconds: float,
        existing_rows: list[OutfitRow],
        client_rows: list[OutfitRow],
        delta_rows: list[OutfitRow],
        preview_rows: list[OutfitRow],
        image_stats: dict,
    ) -> None:
        self.current_analysis_mode = mode
        self.last_analysis_label = self.analysis_mode_label(mode)
        self.last_analysis_seconds = elapsed_seconds
        self.existing_rows = existing_rows
        self.client_rows = client_rows
        self.delta_rows = delta_rows
        self.preview_rows = preview_rows
        icon_keys = image_stats.get("icon_keys", []) if isinstance(image_stats, dict) else []
        self.icon_available_keys = {str(key) for key in icon_keys}
        self.refresh_tables()
        self.update_status()
        self.tabs.setCurrentIndex(1 if self.delta_rows else 0)
        self.stop_spinner()
        self.is_transitioning = False
        self.set_table_click_enabled(True)
        self.update_analysis_controls()
        analysis_cache_note = "使用分析缓存" if (self.partial_cache_enabled.isChecked() if mode == "partial" else self.full_cache_enabled.isChecked()) else "未使用分析缓存"
        image_note = "图片预览仅查正式 assets 图片" if mode == "partial" else f"图片预览会先查正式 assets，缺失时再查临时缓存 {CACHE_IMAGE_DIR}"
        if mode == "full":
            image_note += "，差量图片缓存" + ("已启用" if self.full_cache_enabled.isChecked() else "已禁用并重新生成")
        delta_image_count = sum(1 for row in self.delta_rows if self.find_cosmetic_image(row) is not None)
        image_stat_note = ""
        if mode == "full":
            skipped = image_stats.get("skipped", []) if isinstance(image_stats, dict) else []
            failed = image_stats.get("failed", []) if isinstance(image_stats, dict) else []
            image_stat_note = (
                f"客户端图片生成：新增 {image_stats.get('rendered', 0)} 张，"
                f"已存在 {image_stats.get('existing', 0)} 张，"
                f"跳过 {len(skipped)} 张，失败 {len(failed)} 张。"
            )
            if skipped:
                self.info(f"🟡 图片生成跳过：共 {len(skipped)} 条，原因统计：{self.reason_summary(skipped)}")
            if failed:
                self.info(f"🔴 图片生成失败明细：共 {len(failed)} 条。")
                for item in failed:
                    self.info(
                        "🔴 图片生成失败："
                        f"type={item.get('type', '')} "
                        f"id={item.get('id', '')} "
                        f"internal_name={item.get('internal_name', '')} "
                        f"reason={item.get('reason', '')}"
                    )
        self.info(
            f"{self.last_analysis_label}完成：耗时 {elapsed_seconds:.2f}s，当前 {len(self.existing_rows)} 条，"
            f"客户端 {len(self.client_rows)} 条，差量 {len(self.delta_rows)} 条，"
            f"差量可预览图片 {delta_image_count} 张。{analysis_cache_note}。{image_note}。"
            f"{image_stat_note}"
        )

    def on_analyze_failed(self, message: str) -> None:
        self.stop_spinner()
        self.is_transitioning = False
        self.set_table_click_enabled(True)
        self.update_analysis_controls()
        self.error("分析失败", RuntimeError(message))

    def reason_summary(self, items: list[dict[str, str]]) -> str:
        counts: dict[str, int] = {}
        for item in items:
            reason = str(item.get("reason", "未知原因"))
            counts[reason] = counts.get(reason, 0) + 1
        return "；".join(f"{reason} {count} 条" for reason, count in sorted(counts.items(), key=lambda pair: pair[0]))

    def cleanup_analyze_thread(self) -> None:
        if self.analyze_worker:
            self.analyze_worker.deleteLater()
        if self.analyze_thread:
            self.analyze_thread.deleteLater()
        self.analyze_worker = None
        self.analyze_thread = None

    def collect_delta_rows(self) -> list[OutfitRow]:
        return self.sort_rows(list(self.delta_rows))

    def ordered_export_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        return self.sort_rows(list(rows))

    def export_preview(self) -> None:
        try:
            self.persist_config()
            delta = self.collect_delta_rows()
            preview_rows = self.ordered_export_rows(merge_rows(self.existing_rows, delta))
            preview_path = Path(self.preview_edit.text().strip())
            write_json(preview_path, rows_to_json(preview_rows, preserve_order=True))
            self.info(f"预览 JSON 已导出：{preview_path}")
        except Exception as exc:
            self.error("导出预览失败", exc)

    def backup_current_json(self) -> None:
        try:
            self.persist_config()
            backup = backup_json(Path(self.json_edit.text().strip()))
            self.info(f"已备份：{backup}")
        except Exception as exc:
            self.error("备份失败", exc)

    def write_delta(self) -> None:
        if not self.delta_rows:
            QMessageBox.information(self, "没有差量", "当前没有可写入的差量。")
            return
        answer = QMessageBox.question(self, "确认写入", "会先备份当前 JSON，然后把差量追加写入正式 JSON。继续？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.persist_config()
            json_path = Path(self.json_edit.text().strip())
            backup = backup_json(json_path)
            delta = self.collect_delta_rows()
            final_rows = self.ordered_export_rows(merge_rows(self.existing_rows, delta))
            write_json(json_path, rows_to_json(final_rows, preserve_order=True))
            self.existing_rows = final_rows
            self.delta_rows = []
            self.refresh_tables()
            self.update_status()
            self.info(f"写入完成，备份文件：{backup}")
        except Exception as exc:
            self.error("写入失败", exc)

    def update_analysis_controls(self, running: bool = False) -> None:
        controls = {
            "initial": [self.initial_button, self.initial_action],
            "partial": [self.partial_analyze_button, self.partial_action],
            "full": [self.full_analyze_button, self.full_action],
        }
        for mode, widgets in controls.items():
            enabled = (not running) and mode != self.current_analysis_mode
            for widget in widgets:
                if widget is not None:
                    widget.setEnabled(enabled)
            button = widgets[0]
            if isinstance(button, QPushButton):
                self.apply_state_button_style(button, mode, running)
        for widget in (
            self.partial_cache_enabled,
            self.full_cache_enabled,
            self.mesh_cache_enabled,
            self.partial_cache_action,
            self.full_cache_action,
            self.mesh_cache_action,
        ):
            if widget is not None:
                widget.setEnabled(not running)

    def set_table_click_enabled(self, enabled: bool) -> None:
        mode = QAbstractItemView.SelectionMode.SingleSelection if enabled else QAbstractItemView.SelectionMode.NoSelection
        for table in (self.all_table, self.delta_table, self.preview_table):
            table.setSelectionMode(mode)
            if not enabled:
                table.clearSelection()

    def analysis_mode_label(self, mode: str) -> str:
        if mode == "full":
            return "🔎 全量分析"
        if mode == "partial":
            return "🧩 部分分析"
        return "🏠 初始"

    def request_graceful_exit(self, reason: str) -> None:
        if self.exiting:
            self.console.print("[bold yellow]⏳ 正在退出中，请稍等...[/bold yellow]")
            return
        self.exiting = True
        self.log_message(f"🛑 {reason}，正在优雅退出...", "warning")
        QApplication.quit()

    def report_image_failure_once(self, row: OutfitRow, reason: str) -> None:
        key = f"{self.current_analysis_mode}:{row.type}:{row.id}:{reason}"
        if key in self.reported_image_failures:
            return
        self.reported_image_failures.add(key)
        self.info(
            "图片预览未找到："
            f"type={row.type} id={row.id} internal_name={row.internal_name} reason={reason}"
        )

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

    def tick_spinner(self) -> None:
        frames = ["|", "/", "-", "\\"]
        frame = frames[self.spinner_index % len(frames)]
        self.spinner_index += 1
        if self.progress_total > 0:
            percent = self.progress_current / self.progress_total * 100
            self.status_label.setText(
                f"{self.spinner_prefix} {frame} | {self.progress_stage} "
                f"{self.progress_current}/{self.progress_total} | {percent:.1f}% | 已暂停列表预览刷新"
            )
        else:
            stage = self.progress_stage or "正在读取和分析客户端资源"
            self.status_label.setText(f"{self.spinner_prefix} {frame} | {stage} | 已暂停列表预览刷新")
        if self.mesh_dialog_status is not None and self.spinner_prefix:
            self.mesh_dialog_status.setText(f"{self.spinner_prefix} {frame} | {self.progress_stage or '处理中'}")
        for mode in list(self.mesh_preview_running):
            label = self.mesh_preview_status_labels.get(mode)
            if label is not None:
                label.setText(f"渲染中 {frame} | {self.progress_stage or '处理中'}")
