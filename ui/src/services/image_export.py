# 本文件负责 GUI 装扮 Icon 预览导出和正式目录写入。
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QObject, QThread, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QMessageBox

from assets.client_icon import ClientIconExtractor
from config.app_settings import CACHE_IMAGE_DIR
from models.cosmetic_model import OutfitRow
from services.image_export_core import (
    export_rows_images_core,
    find_existing_destination_image,
    find_row_image_in_bases,
    image_target_path,
    inspect_client_image_fill_candidates,
    merge_image_export_stats,
    remove_stale_preview_images,
    render_row_preview_image,
)


class ImageExportWorker(QObject):
    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)
    progress = pyqtSignal(str, int, int)

    def __init__(
        self,
        rows: list[OutfitRow],
        destination_base: Path,
        source_bases: list[Path],
        sky_dir: Path,
        label: str,
        overwrite: bool,
        clean_same_id: bool,
        render_missing: bool,
        formal_fill: bool = False,
    ) -> None:
        super().__init__()
        self.rows = [replace(row) for row in rows]
        self.destination_base = destination_base
        self.source_bases = list(source_bases)
        self.sky_dir = sky_dir
        self.label = label
        self.overwrite = overwrite
        self.clean_same_id = clean_same_id
        self.render_missing = render_missing
        self.formal_fill = formal_fill

    @pyqtSlot()
    def run(self) -> None:
        try:
            stats = export_rows_images_core(
                self.rows,
                self.destination_base,
                self.source_bases,
                self.sky_dir,
                self.label,
                self.overwrite,
                self.clean_same_id,
                self.render_missing,
                self.formal_fill,
                self.progress.emit,
            )
            self.finished.emit(stats)
        except Exception as exc:
            self.failed.emit(str(exc))


class ImageExportMixin:
    def export_selected_image_preview(self) -> None:
        started = perf_counter()
        row = self.selected_outfit_row()
        if row is None:
            QMessageBox.information(self, "没有选中装扮", "请先在表格里选中一行。")
            return
        stats = self.export_rows_images(
            [row],
            self.preview_image_base(),
            self.preview_image_source_bases(),
            "选中 Icon 预览",
            overwrite=True,
            clean_same_id=True,
            render_missing=True,
        )
        target = self.image_target_path(self.preview_image_base(), row)
        if target.exists():
            self.update_image_preview(target, f"已导出预览 Icon：{target}")
        self.debug_timing("导出选中 Icon 预览", started, show_footer=True, rows=1)
        self.show_image_export_result("导出选中 Icon 预览", stats)

    def export_delta_image_preview(self) -> None:
        if self.image_export_thread is not None:
            QMessageBox.information(self, "Icon 导出运行中", "当前已经有 Icon 导出任务在运行。")
            return
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_manager.has_active_renders:
            QMessageBox.information(self, "后台任务运行中", "当前已有分析或 3D 任务在运行，请任务结束后再导出 Icon。")
            return
        rows = self.collect_delta_rows()
        if not rows:
            QMessageBox.information(self, "没有差量", "当前没有可导出的差量 Icon。")
            return
        self.start_image_export_worker(
            rows,
            self.preview_image_base(),
            self.preview_image_source_bases(),
            "差量 Icon 预览",
            overwrite=True,
            clean_same_id=True,
            render_missing=True,
        )

    def write_delta_images_to_formal(self) -> None:
        started = perf_counter()
        rows = self.collect_delta_rows()
        if not rows:
            QMessageBox.information(self, "没有差量", "当前没有可写入的差量 Icon。")
            return
        answer = QMessageBox.question(
            self,
            "确认写入差量 Icon",
            "会先把差量 Icon 导出到预览 Icon 目录，再写入正式 Icon 目录。\n\n"
            "正式目录中已存在同 ID Icon 时会跳过，不会覆盖。继续？",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        preview_stats = self.export_rows_images(
            rows,
            self.preview_image_base(),
            self.preview_image_source_bases(),
            "写入前预览 Icon 准备",
            overwrite=True,
            clean_same_id=True,
            render_missing=True,
        )
        ready_rows = [row for row in rows if self.find_row_image_in_bases(row, [self.preview_image_base()]) is not None]
        write_stats = self.export_rows_images(
            ready_rows,
            self.formal_image_base(),
            [self.preview_image_base()],
            "差量 Icon 写入正式目录",
            overwrite=False,
            clean_same_id=False,
            render_missing=False,
        )
        self.refresh_tables()
        self.update_detail_from_current_table()
        self.debug_timing("写入差量 Icon 到正式目录", started, show_footer=True, rows=len(rows), ready=len(ready_rows))
        self.show_image_export_result("写入差量 Icon 到正式目录", merge_image_export_stats(preview_stats, write_stats))

    def fill_missing_formal_images_from_client(self) -> None:
        if self.image_export_thread is not None:
            QMessageBox.information(self, "Icon 导出运行中", "当前已经有 Icon 导出任务在运行。")
            return
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_manager.has_active_renders:
            QMessageBox.information(self, "后台任务运行中", "当前已有分析或 3D 任务在运行，请任务结束后再补足 Icon。")
            return
        if not self.existing_rows:
            QMessageBox.information(self, "没有正式 JSON", "当前没有已加载的正式 JSON 条目。")
            return

        formal_base = self.formal_image_base()
        missing_rows = [row for row in self.existing_rows if self.find_existing_destination_image(formal_base, row) is None]
        if not missing_rows:
            QMessageBox.information(self, "正式 Icon 完整", "当前正式 JSON 中的条目都能在正式 Icon 目录找到同 ID Icon。")
            return

        preview = inspect_client_image_fill_candidates(missing_rows, Path(self.sky_dir_edit.text().strip()))
        renderable_rows = list(preview.pop("renderable_rows", []))
        self.log_client_image_fill_preview(preview)
        if not renderable_rows:
            QMessageBox.information(
                self,
                "没有可补 Icon",
                "正式 Icon 确实有缺口，但当前客户端资源里没有可直接生成的 icon。\n\n"
                f"缺正式 Icon：{preview['total_missing']}\n"
                f"无 icon：{len(preview['no_icon'])}\n"
                f"atlas 缺区域：{len(preview['no_region'])}\n"
                f"atlas 文件缺失：{len(preview['no_atlas'])}\n"
                f"错误：{len(preview['errors'])}",
            )
            return

        answer = QMessageBox.question(
            self,
            "确认补足正式 Icon",
            "将从 Steam 客户端 icon atlas 生成 PNG，并写入正式 Icon 目录。\n\n"
            f"正式 Icon 缺失：{preview['total_missing']}\n"
            f"本次可补：{len(renderable_rows)}\n"
            f"无 icon：{len(preview['no_icon'])}\n"
            f"atlas 缺区域：{len(preview['no_region'])}\n"
            f"atlas 文件缺失：{len(preview['no_atlas'])}\n"
            f"错误：{len(preview['errors'])}\n\n"
            f"目标目录：{formal_base}\n\n继续？",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.start_image_export_worker(
            renderable_rows,
            formal_base,
            [],
            "补足正式 Icon",
            overwrite=False,
            clean_same_id=False,
            render_missing=True,
            formal_fill=True,
        )

    def selected_outfit_row(self) -> OutfitRow | None:
        table = self.current_table()
        items = table.selectedItems()
        if not items:
            return None
        item = table.item(items[0].row(), 0)
        if item is None:
            return None
        row = item.data(Qt.ItemDataRole.UserRole)
        return row if isinstance(row, OutfitRow) else None

    def preview_image_base(self) -> Path:
        return self.resolve_ui_path(self.preview_image_dir_edit.text().strip())

    def formal_image_base(self) -> Path:
        return self.resolve_ui_path(self.image_dir_edit.text().strip())

    def preview_image_source_bases(self) -> list[Path]:
        return [self.formal_image_base(), CACHE_IMAGE_DIR]

    def export_rows_images(
        self,
        rows: list[OutfitRow],
        destination_base: Path,
        source_bases: list[Path],
        label: str,
        overwrite: bool,
        clean_same_id: bool,
        render_missing: bool,
    ) -> dict[str, object]:
        return export_rows_images_core(
            rows,
            destination_base,
            source_bases,
            Path(self.sky_dir_edit.text().strip()),
            label,
            overwrite,
            clean_same_id,
            render_missing,
        )

    def start_image_export_worker(
        self,
        rows: list[OutfitRow],
        destination_base: Path,
        source_bases: list[Path],
        label: str,
        overwrite: bool,
        clean_same_id: bool,
        render_missing: bool,
        formal_fill: bool = False,
    ) -> None:
        self.persist_config()
        self.image_export_started_at = perf_counter()
        prefix = f"🧩 {label}中" if formal_fill else f"🖼️ 导出{label}中"
        self.start_spinner(prefix)
        self.set_image_export_controls_enabled(False)
        self.image_export_thread = QThread(self)
        self.image_export_worker = ImageExportWorker(
            rows,
            destination_base,
            source_bases,
            Path(self.sky_dir_edit.text().strip()),
            label,
            overwrite,
            clean_same_id,
            render_missing,
            formal_fill,
        )
        self.image_export_worker.moveToThread(self.image_export_thread)
        self.image_export_thread.started.connect(self.image_export_worker.run)
        self.image_export_worker.progress.connect(self.on_image_export_progress)
        self.image_export_worker.finished.connect(self.on_image_export_finished)
        self.image_export_worker.failed.connect(self.on_image_export_failed)
        self.image_export_worker.finished.connect(self.image_export_thread.quit)
        self.image_export_worker.failed.connect(self.image_export_thread.quit)
        self.image_export_thread.finished.connect(self.cleanup_image_export_thread)
        self.image_export_thread.start()

    def on_image_export_progress(self, stage: str, current: int, total: int) -> None:
        self.progress_stage = stage
        self.progress_current = current
        self.progress_total = total
        self.tick_spinner()

    def on_image_export_finished(self, stats: dict[str, object]) -> None:
        self.stop_spinner()
        self.set_image_export_controls_enabled(True)
        self.refresh_tables(invalidate=False)
        self.update_detail_from_current_table()
        self.update_status()
        if self.image_export_started_at:
            self.debug_timing(
                str(stats.get("label", "Icon 导出")),
                self.image_export_started_at,
                show_footer=True,
                rows=stats.get("total", "-"),
                missing=len(list(stats.get("missing", []))),
                errors=len(list(stats.get("errors", []))),
            )
        if "elapsed_ms" in stats:
            self.debug(f"⏱️ Icon 导出核心耗时 {float(stats['elapsed_ms']):.1f}ms | label={stats.get('label', '')}")
        title = str(stats.get("label", "Icon 导出"))
        if not bool(stats.get("formal_fill")) and not title.startswith("导出"):
            title = f"导出{title}"
        self.show_image_export_result(title, stats)

    def on_image_export_failed(self, message: str) -> None:
        self.stop_spinner()
        self.set_image_export_controls_enabled(True)
        self.error("Icon 导出失败", RuntimeError(message))

    def cleanup_image_export_thread(self) -> None:
        if self.image_export_worker is not None:
            self.image_export_worker.deleteLater()
        if self.image_export_thread is not None:
            self.image_export_thread.deleteLater()
        self.image_export_worker = None
        self.image_export_thread = None

    def set_image_export_controls_enabled(self, enabled: bool) -> None:
        if enabled:
            self.update_analysis_controls()
            return
        for widget in (
            self.initial_button,
            self.partial_analyze_button,
            self.full_analyze_button,
            self.initial_action,
            self.partial_action,
            self.full_action,
            self.export_selected_image_action,
            self.export_delta_image_action,
            self.write_delta_images_action,
            self.fill_formal_images_action,
        ):
            if widget is not None:
                widget.setEnabled(enabled)

    def image_target_path(self, destination_base: Path, row: OutfitRow) -> Path:
        return image_target_path(destination_base, row)

    def find_existing_destination_image(self, destination_base: Path, row: OutfitRow) -> Path | None:
        return find_existing_destination_image(destination_base, row)

    def remove_stale_preview_images(self, destination_base: Path, row: OutfitRow, target: Path) -> int:
        return remove_stale_preview_images(destination_base, row, target)

    def find_row_image_in_bases(self, row: OutfitRow, base_paths: list[Path]) -> Path | None:
        return find_row_image_in_bases(row, base_paths)

    def render_row_preview_image(self, row: OutfitRow, destination_base: Path) -> Path | None:
        sky_dir = Path(self.sky_dir_edit.text().strip())
        extractor = ClientIconExtractor(sky_dir) if sky_dir.exists() else None
        return render_row_preview_image(row, destination_base, extractor)

    def show_image_export_result(self, title: str, stats: dict[str, object]) -> None:
        copied = int(stats.get("copied", 0))
        rendered = int(stats.get("rendered", 0))
        removed_stale = int(stats.get("removed_stale", 0))
        skipped_existing = list(stats.get("skipped_existing", []))
        missing = list(stats.get("missing", []))
        errors = list(stats.get("errors", []))
        summary = (
            f"{title}：生成 {rendered} 张，跳过已存在 {len(skipped_existing)} 张，"
            f"缺 Icon {len(missing)} 条，错误 {len(errors)} 条。"
            if bool(stats.get("formal_fill"))
            else (
                f"{title}：复制 {copied} 张，生成 {rendered} 张，清理旧预览 {removed_stale} 张，"
                f"跳过已存在 {len(skipped_existing)} 张，缺 Icon {len(missing)} 条，错误 {len(errors)} 条。"
            )
        )
        level = "error" if errors else "warning" if missing else "success"
        self.log_message(summary, level)
        self.log_image_export_details("跳过已存在", skipped_existing)
        self.log_image_export_details("缺 Icon", missing)
        self.log_image_export_details("错误", errors)
        QMessageBox.information(
            self,
            title,
            "\n".join(
                [
                    f"复制：{copied}",
                    f"生成：{rendered}",
                    f"清理旧预览：{removed_stale}",
                    f"跳过已存在：{len(skipped_existing)}",
                    f"缺 Icon：{len(missing)}",
                    f"错误：{len(errors)}",
                    "",
                    f"目标目录：{stats.get('destination', '')}",
                ]
            ),
        )

    def log_image_export_details(self, label: str, items: list[str]) -> None:
        if not items:
            return
        preview = items[:20]
        for item in preview:
            self.info(f"{label}：{item}")
        if len(items) > len(preview):
            self.info(f"{label}：还有 {len(items) - len(preview)} 条未展开。")

    def log_client_image_fill_preview(self, preview: dict[str, object]) -> None:
        self.info(
            "🧩 正式 Icon 补足预检："
            f"缺正式 Icon {preview['total_missing']} 条，可从客户端生成 {len(preview['renderable'])} 条，"
            f"无 icon {len(preview['no_icon'])} 条，atlas 缺区域 {len(preview['no_region'])} 条，"
            f"atlas 文件缺失 {len(preview['no_atlas'])} 条，错误 {len(preview['errors'])} 条。"
        )
        self.log_image_export_details("🧩 可补正式 Icon", list(preview["renderable"]))
        self.log_image_export_details("⚠️ 无 icon", list(preview["no_icon"]))
        self.log_image_export_details("⚠️ atlas 缺区域", list(preview["no_region"]))
        self.log_image_export_details("⚠️ atlas 文件缺失", list(preview["no_atlas"]))
        self.log_image_export_details("🔴 预检错误", list(preview["errors"]))
