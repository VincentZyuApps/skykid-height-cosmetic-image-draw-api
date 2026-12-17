# 本文件负责分析状态机、后台分析线程和状态动画。
from __future__ import annotations

from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtWidgets import QMessageBox, QPushButton, QAbstractItemView

from cosmetic_core.storage import atomic_write, backup, encode
from config.app_settings import CACHE_IMAGE_DIR
from models.cosmetic_model import OutfitRow
from services.analysis_runner import AnalyzeWorker
from services.state_status import StateStatusMixin
from store.json_store import apply_preview_draft, backup_json, load_existing_rows, merge_rows, rows_to_json, write_json


class StateMixin(StateStatusMixin):
    def connect_signals(self) -> None:
        self.type_filter.currentTextChanged.connect(lambda _text="": self.request_table_refresh("筛选", invalidate=True))
        self.sort_field_filter.currentTextChanged.connect(lambda _text="": self.request_table_refresh("排序", invalidate=False))
        self.sort_order_button.clicked.connect(self.toggle_sort_order)
        self.pending_only.stateChanged.connect(lambda _state=0: self.request_table_refresh("筛选", invalidate=True))
        self.icon_only.stateChanged.connect(lambda _state=0: self.request_table_refresh("筛选", invalidate=True))
        self.search_edit.textChanged.connect(lambda _text="": self.request_table_refresh("筛选", invalidate=True))
        self.sky_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.blender_path_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.json_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.preview_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.image_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.preview_image_dir_edit.textChanged.connect(lambda _text="": self.persist_config())
        self.auto_apply_preview_draft.toggled.connect(lambda _checked=False: self.persist_config())
        self.auto_export_missing_mesh_json.toggled.connect(lambda _checked=False: self.persist_config())
        self.partial_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.full_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.mesh_cache_enabled.toggled.connect(lambda _checked=False: self.persist_config())
        self.tabs.currentChanged.connect(self.on_tab_changed)
        for table in (self.all_table, self.delta_table, self.preview_table):
            table.itemSelectionChanged.connect(self.update_detail_from_current_table)
            table.itemChanged.connect(self.on_table_item_changed)

    def load_existing_json(self) -> None:
        """📦 启动时先读取当前 JSON，客户端差量仍需点击“分析客户端”生成。"""
        started = perf_counter()
        try:
            json_path = Path(self.json_edit.text().strip())
            self.loaded_json = json_path.read_bytes()
            self.existing_rows = load_existing_rows(json_path)
            self.client_rows = []
            self.delta_rows = []
            self.metadata_recovery_by_key = {}
            self.update_metadata_review(None)
            self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
            self.refresh_tables()
            self.update_status()
            self.update_analysis_controls()
            self.debug_timing("加载当前 JSON", started, show_footer=True, rows=len(self.existing_rows))
            self.info(f"已加载当前 JSON：{len(self.existing_rows)} 条。点击“部分分析”或“全量分析”后生成差量。")
        except Exception as exc:
            self.error("加载当前 JSON 失败", exc)

    def enter_initial_state(self) -> None:
        if self.analyze_thread is not None:
            return
        started = perf_counter()
        self.current_analysis_mode = "initial"
        self.last_analysis_label = "初始"
        self.last_analysis_seconds = None
        self.icon_available_keys.clear()
        self.metadata_recovery_by_key = {}
        self.update_metadata_review(None)
        self.client_rows = []
        self.delta_rows = []
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.refresh_tables()
        self.update_status()
        self.update_image_preview(None)
        self.detail.clear()
        self.update_analysis_controls()
        self.debug_timing("切换初始状态", started, show_footer=True, rows=len(self.existing_rows))
        self.info("已切换到初始状态：只显示当前 JSON，不显示差量和临时缓存 Icon。")

    def partial_analyze(self) -> None:
        self.analyze("partial")

    def full_analyze(self) -> None:
        self.analyze("full")

    def analyze(self, mode: str) -> None:
        if self.analyze_thread is not None:
            return
        if self.image_export_thread is not None:
            QMessageBox.information(self, "Icon 导出运行中", "当前正在导出 Icon，请任务结束后再开始分析。")
            return
        try:
            self.analysis_input = Path(self.json_edit.text().strip()).read_bytes()
            self.current_analysis_mode = mode
            self.analysis_started_at = perf_counter()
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
        self.loaded_json = self.analysis_input
        self.existing_rows = existing_rows
        self.client_rows = client_rows
        self.delta_rows = delta_rows
        self.preview_rows = preview_rows
        icon_keys = image_stats.get("icon_keys", []) if isinstance(image_stats, dict) else []
        self.icon_available_keys = {str(key) for key in icon_keys}
        if self.auto_apply_preview_draft.isChecked():
            self.auto_apply_preview_draft_from_file()
        metadata_report = image_stats.get("metadata_report") if isinstance(image_stats, dict) else None
        recovery_items = image_stats.get("metadata_recovery_items", []) if isinstance(image_stats, dict) else []
        self.metadata_recovery_by_key = {
            f"{item.get('row', {}).get('type', '')}:{item.get('row', {}).get('id', '')}": item
            for item in recovery_items
            if isinstance(item, dict) and isinstance(item.get("row"), dict)
        }
        self.update_metadata_review(None)
        if self.auto_export_missing_mesh_json.isChecked():
            self.export_missing_mesh_cache("分析后自动导出缺失 mesh JSON")
        self.refresh_tables()
        self.update_status()
        self.tabs.setCurrentIndex(1 if self.delta_rows else 0)
        self.stop_spinner()
        if self.analysis_started_at:
            self.debug_timing(f"{self.last_analysis_label}总流程", self.analysis_started_at, show_footer=True, delta=len(self.delta_rows))
        self.debug(f"⏱️ {self.last_analysis_label}后台线程耗时 {elapsed_seconds * 1000:.1f}ms")
        self.is_transitioning = False
        self.set_table_click_enabled(True)
        self.update_analysis_controls()
        analysis_cache_note = "使用分析缓存" if (self.partial_cache_enabled.isChecked() if mode == "partial" else self.full_cache_enabled.isChecked()) else "未使用分析缓存"
        image_note = "Icon 预览仅查正式 assets Icon" if mode == "partial" else f"Icon 预览会先查正式 assets，缺失时再查临时缓存 {CACHE_IMAGE_DIR}"
        if mode == "full":
            image_note += "，差量 Icon 缓存" + ("已启用" if self.full_cache_enabled.isChecked() else "已禁用并重新生成")
        delta_image_count = sum(1 for row in self.delta_rows if self.find_cosmetic_image(row) is not None)
        image_stat_note = ""
        self.log_metadata_report("分析时补全客户端字段", metadata_report)
        if mode == "full":
            skipped = image_stats.get("skipped", []) if isinstance(image_stats, dict) else []
            failed = image_stats.get("failed", []) if isinstance(image_stats, dict) else []
            image_stat_note = (
                f"客户端 Icon 生成：新增 {image_stats.get('rendered', 0)} 张，"
                f"已存在 {image_stats.get('existing', 0)} 张，"
                f"跳过 {len(skipped)} 张，失败 {len(failed)} 张。"
            )
            if skipped:
                self.info(f"🟡 Icon 生成跳过：共 {len(skipped)} 条，原因统计：{self.reason_summary(skipped)}")
            if failed:
                self.info(f"🔴 Icon 生成失败明细：共 {len(failed)} 条。")
                for item in failed:
                    self.info(
                        "🔴 Icon 生成失败："
                        f"type={item.get('type', '')} "
                        f"id={item.get('id', '')} "
                        f"internal_name={item.get('internal_name', '')} "
                        f"reason={item.get('reason', '')}"
                    )
        self.info(
            f"{self.last_analysis_label}完成：耗时 {elapsed_seconds:.2f}s，当前 {len(self.existing_rows)} 条，"
            f"客户端 {len(self.client_rows)} 条，差量 {len(self.delta_rows)} 条，"
            f"差量可预览 Icon {delta_image_count} 张。{analysis_cache_note}。{image_note}。"
            f"{image_stat_note}"
        )

    def log_metadata_report(self, title: str, report) -> None:
        if not isinstance(report, dict) and hasattr(report, "as_dict"):
            report = report.as_dict()
        if not isinstance(report, dict):
            return
        resolved = int(report.get("resolved", 0) or 0)
        scanned = int(report.get("scanned", 0) or 0)
        direct_resolved = int(report.get("direct_resolved", 0) or 0)
        strict_resolved = int(report.get("strict_resolved", 0) or 0)
        high_confidence_resolved = int(report.get("high_confidence_resolved", 0) or 0)
        consensus_resolved = int(report.get("consensus_resolved", 0) or 0)
        needs_review = int(report.get("needs_review", 0) or 0)
        mesh_catalog_count = int(report.get("mesh_catalog_count", 0) or 0)
        if scanned:
            self.info(
                f"{title}：扫描缺字段 {scanned} 条，补全 {resolved} 条，"
                f"直接关联 {direct_resolved} 条，严格 Icon 匹配 {strict_resolved} 条，"
                f"高可信候选 {high_confidence_resolved} 条，"
                f"候选共识补全 {consensus_resolved} 条，待复核 {needs_review} 条，"
                f"MeshCatalog {mesh_catalog_count} 条。"
            )
        if resolved:
            for item in list(report.get("applied", []))[:20]:
                self.info(f"🧊 字段补全：{item}")
            remaining = len(list(report.get("applied", []))) - 20
            if remaining > 0:
                self.info(f"🧊 字段补全：还有 {remaining} 条未展开。")
        failed = list(report.get("failed", []))
        if failed:
            for item in failed[:10]:
                self.warning(f"⚠️ 字段补全失败：{item}")
            remaining = len(failed) - 10
            if remaining > 0:
                self.warning(f"⚠️ 字段补全失败：还有 {remaining} 条未展开。")
        recovery_path = str(report.get("recovery_path", "") or "")
        if recovery_path:
            self.info(f"📋 Metadata recovery cache：{recovery_path}")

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

    def sync_preview_draft(self) -> None:
        if self.analyze_thread is not None:
            QMessageBox.information(self, "后台任务运行中", "当前正在分析，请任务结束后再同步预览草稿。")
            return
        started = perf_counter()
        try:
            self.persist_config()
            report = self.apply_preview_draft_from_file(restore_missing_delta=True)
            self.current_analysis_mode = "draft"
            self.last_analysis_label = "预览草稿"
            self.last_analysis_seconds = None
            self.icon_available_keys = {f"{row.type}:{row.id}" for row in self.delta_rows if row.icon}
            self.refresh_tables()
            self.update_status()
            self.update_analysis_controls()
            self.tabs.setCurrentIndex(1 if self.delta_rows else 0)
            self.log_preview_draft_report("从预览 JSON 同步草稿", report)
            self.debug_timing("从预览 JSON 同步草稿", started, show_footer=True, delta=len(self.delta_rows))
        except Exception as exc:
            self.error("同步预览草稿失败", exc)

    def auto_apply_preview_draft_from_file(self) -> None:
        try:
            preview_path = Path(self.preview_edit.text().strip())
            if not preview_path.exists():
                self.warning(f"⚠️ 预览草稿自动套用跳过：找不到预览 JSON：{preview_path}")
                return
            report = self.apply_preview_draft_from_file(restore_missing_delta=False)
            self.log_preview_draft_report("分析后自动套用预览草稿", report)
        except Exception as exc:
            self.warning(f"⚠️ 预览草稿自动套用失败：{exc}")

    def apply_preview_draft_from_file(self, restore_missing_delta: bool):
        preview_path = Path(self.preview_edit.text().strip())
        preview_rows = load_existing_rows(preview_path)
        report = apply_preview_draft(self.existing_rows, self.delta_rows, preview_rows, restore_missing_delta)
        self.draft_existing_update_keys.update(report.existing_update_keys)
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        return report

    def log_preview_draft_report(self, title: str, report) -> None:
        self.info(
            f"{title}：正式名称修正 {report.existing_updates} 条，差量名称修正 {report.delta_updates} 条，"
            f"恢复差量 {report.restored_delta} 条；当前差量已标 {report.marked_delta} 条、待标 {report.pending_delta} 条。"
        )
        if report.skipped_legacy:
            self.warning(f"旧版草稿已隔离，跳过 {report.skipped_legacy} 条，"
                         f"发现 {len(report.legacy_differences)} 处名称差异或新增，原文件未更改。")
            for difference in report.legacy_differences[:10]:
                self.warning(difference)

    def collect_delta_rows(self) -> list[OutfitRow]:
        return self.sort_rows(list(self.delta_rows))

    def ordered_export_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        return self.sort_rows(list(rows))

    def export_sort_description(self) -> str:
        field = self.sort_field_filter.currentText()
        order = self.sort_order_label()
        return f"{field} {order}；JSON 顶层按 type 分组，每个 type 数组内部按该排序写出"

    def toggle_sort_order(self) -> None:
        next_order = "desc" if self.sort_order_button.property("sort_order") == "asc" else "asc"
        self.sort_order_button.setProperty("sort_order", next_order)
        self.update_sort_order_button()
        self.request_table_refresh("排序", invalidate=False)

    def sort_order_label(self) -> str:
        return "降序" if self.sort_order_button.property("sort_order") == "desc" else "升序"

    def request_table_refresh(self, reason: str, invalidate: bool) -> None:
        self.table_refresh_started_at = perf_counter()
        if invalidate:
            self.table_refresh_invalidate = True
        self.table_refresh_reason = reason
        self.table_refresh_spinner_index = 0
        self.status_label.setText(f"⏳ {reason}中 | 正在刷新当前表格...")
        self.set_footer_status(f"⏳ {reason}中 | 正在刷新当前表格...")
        self.update_sort_order_button()
        self.tick_table_refresh_spinner()
        self.table_refresh_timer.start()
        if self.table_refresh_active:
            self.table_refresh_restart_requested = True
            return
        if self.table_refresh_pending:
            return
        self.table_refresh_pending = True
        QTimer.singleShot(0, self.finish_requested_table_refresh)

    def finish_requested_table_refresh(self) -> None:
        if self.table_refresh_active:
            self.table_refresh_restart_requested = True
            return
        invalidate = self.table_refresh_invalidate
        self.table_refresh_pending = False
        self.table_refresh_invalidate = False
        self.start_async_table_refresh(self.table_refresh_reason, invalidate)

    def on_tab_changed(self, _index: int) -> None:
        self.request_table_refresh("切换标签", invalidate=False)

    def tick_table_refresh_spinner(self) -> None:
        frames = ["|", "/", "-", "\\"]
        frame = frames[self.table_refresh_spinner_index % len(frames)]
        self.table_refresh_spinner_index += 1
        self.sort_status_label.setText(f"⏳ {self.table_refresh_reason}中 {frame}")
        self.set_footer_status(f"⏳ {self.table_refresh_reason}中 {frame}")

    def export_preview(self) -> None:
        started = perf_counter()
        try:
            self.persist_config()
            delta = self.collect_delta_rows()
            preview_rows = self.ordered_export_rows(merge_rows(self.existing_rows, delta))
            preview_path = Path(self.preview_edit.text().strip())
            if preview_path.resolve() == Path(self.json_edit.text().strip()).resolve():
                raise ValueError("预览路径不能指向正式库")
            if preview_path.exists():
                archived = backup_json(preview_path)
                self.info(f"原草稿已保留在 {archived}")
            write_json(preview_path, rows_to_json(preview_rows, preserve_order=True))
            self.debug_timing("导出预览 JSON", started, show_footer=True, rows=len(preview_rows))
            self.info(f"预览 JSON 已导出：{preview_path} | 排序：{self.export_sort_description()} | 输出 {len(preview_rows)} 条")
        except Exception as exc:
            self.error("导出预览失败", exc)

    def backup_current_json(self) -> None:
        started = perf_counter()
        try:
            self.persist_config()
            backup = backup_json(Path(self.json_edit.text().strip()))
            self.debug_timing("备份当前 JSON", started, rows=len(self.existing_rows))
            self.info(f"已备份：{backup}")
        except Exception as exc:
            self.error("备份失败", exc)

    def write_delta(self) -> None:
        started = perf_counter()
        existing_update_count = len(self.draft_existing_update_keys)
        if not self.delta_rows and existing_update_count == 0:
            QMessageBox.information(self, "没有变更", "当前没有可写入的差量或正式名称修正。")
            return
        answer = QMessageBox.question(self, "确认写入", "会先备份当前 JSON，然后把正式名称修正和差量写入正式 JSON。继续？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.persist_config()
            json_path = Path(self.json_edit.text().strip())
            if any(row.legacy for row in self.existing_rows):
                raise ValueError("请先运行 0.3.0 迁移脚本，旧库只能预览")
            if json_path.read_bytes() != self.loaded_json:
                raise ValueError("正式库已变更，请重新加载后核对差异")
            delta = self.collect_delta_rows()
            final_rows = merge_rows(self.existing_rows, delta)
            payload = encode(rows_to_json(final_rows, preserve_order=True))
            archive = backup(json_path, self.loaded_json)
            atomic_write(json_path, payload, expected=self.loaded_json)
            self.loaded_json = payload
            self.existing_rows = final_rows
            self.delta_rows = []
            self.draft_existing_update_keys.clear()
            self.refresh_tables()
            self.update_status()
            self.debug_timing("写入正式 JSON", started, show_footer=True, delta=len(delta), rows=len(final_rows))
            self.info(
                f"正式 JSON 写入完成：{json_path} | 正式名称修正 {existing_update_count} 条 | "
                f"差量写入 {len(delta)} 条 | 保留已有条目顺序 | 输出 {len(final_rows)} 条 | 备份文件：{archive}"
            )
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
            self.auto_apply_preview_draft,
            self.auto_export_missing_mesh_json,
            self.path_config_button,
            self.partial_cache_action,
            self.full_cache_action,
            self.mesh_cache_action,
            self.auto_apply_preview_draft_action,
            self.auto_export_missing_mesh_json_action,
            self.copy_missing_mesh_json_action,
            self.export_selected_image_action,
            self.export_delta_image_action,
            self.write_delta_images_action,
            self.fill_formal_images_action,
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
        if mode == "draft":
            return "📥 预览草稿"
        return "🏠 初始"
