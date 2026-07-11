# 本文件负责在后台线程执行客户端分析，避免阻塞 GUI。
from __future__ import annotations

from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from store.analysis_cache import load_client_rows_cache, save_client_rows_cache
from store.metadata_recovery import write_metadata_recovery_cache
from models.cosmetic_model import OutfitRow, extract_client_rows, rows_missing_from_existing
from assets.client_icon import ClientIconExtractor
from store.json_store import load_existing_rows, merge_rows
from services.metadata_resolver import enrich_missing_metadata, image_dir_from_json_path


class AnalyzeWorker(QObject):
    finished = pyqtSignal(str, float, list, list, list, list, dict)
    failed = pyqtSignal(str)
    progress = pyqtSignal(str, int, int)

    def __init__(
        self,
        mode: str,
        json_path: str,
        sky_dir: str,
        cache_image_dir: str,
        use_analysis_cache: bool,
        use_image_cache: bool,
    ) -> None:
        super().__init__()
        self.mode = mode
        self.json_path = json_path
        self.sky_dir = sky_dir
        self.cache_image_dir = cache_image_dir
        self.use_analysis_cache = use_analysis_cache
        self.use_image_cache = use_image_cache

    @pyqtSlot()
    def run(self) -> None:
        try:
            started = perf_counter()
            self.progress.emit("读取当前 JSON", 0, 0)
            json_path = Path(self.json_path)
            existing_rows: list[OutfitRow] = load_existing_rows(json_path)
            client_rows = self.load_or_extract_client_rows()
            self.progress.emit("补全缺失模型字段", 0, 0)
            sky_dir = Path(self.sky_dir)
            metadata_report = enrich_missing_metadata(
                existing_rows,
                sky_dir,
                image_dir_from_json_path(json_path),
                full_scan=self.mode == "full",
                progress=lambda stage, current, total: self.progress.emit(stage, current, total),
            )
            if self.mode == "full":
                try:
                    recovery_path = write_metadata_recovery_cache(
                        metadata_report.as_dict(),
                        metadata_report.recovery_items,
                        sky_dir,
                    )
                    metadata_report.recovery_path = str(recovery_path)
                except Exception as exc:
                    metadata_report.failed.append(f"写入 metadata recovery cache 失败：{exc}")
            self.progress.emit("计算差量", 0, 0)
            delta_rows: list[OutfitRow] = rows_missing_from_existing(client_rows, existing_rows)
            image_stats = self.collect_icon_stats(delta_rows)
            image_stats["metadata_report"] = metadata_report.as_dict()
            image_stats["metadata_recovery_items"] = list(metadata_report.recovery_items)
            if self.mode == "full":
                image_stats.update(self.render_delta_images(delta_rows, self.use_image_cache))
            self.progress.emit("合并预览数据", 0, 0)
            preview_rows: list[OutfitRow] = merge_rows(existing_rows, delta_rows)
            self.finished.emit(
                self.mode,
                perf_counter() - started,
                existing_rows,
                client_rows,
                delta_rows,
                preview_rows,
                image_stats,
            )
        except Exception as exc:
            self.failed.emit(str(exc))

    def load_or_extract_client_rows(self) -> list[OutfitRow]:
        sky_path = Path(self.sky_dir)
        if self.use_analysis_cache:
            self.progress.emit("读取客户端分析缓存", 0, 0)
            cached_rows = load_client_rows_cache(self.mode, sky_path)
            if cached_rows is not None:
                self.progress.emit("命中客户端分析缓存", len(cached_rows), len(cached_rows))
                return cached_rows
        self.progress.emit("读取客户端资源", 0, 0)
        rows = extract_client_rows(sky_path)
        if self.use_analysis_cache:
            save_client_rows_cache(self.mode, sky_path, rows)
            self.progress.emit("写入客户端分析缓存", len(rows), len(rows))
        return rows

    def collect_icon_stats(self, rows: list[OutfitRow]) -> dict[str, object]:
        extractor = ClientIconExtractor(Path(self.sky_dir))
        icon_keys = []
        missing = 0
        for row in rows:
            try:
                icon_name = extractor.resolve_icon_name(row)
                if icon_name and icon_name in extractor.regions():
                    icon_keys.append(row_key(row))
                else:
                    missing += 1
            except Exception:
                missing += 1
        return {"icon_keys": icon_keys, "missing_icon_count": missing}

    def render_delta_images(self, rows: list[OutfitRow], use_cache: bool) -> dict[str, object]:
        extractor = ClientIconExtractor(Path(self.sky_dir))
        output_base = Path(self.cache_image_dir)
        rendered = 0
        existing = 0
        skipped: list[dict[str, str]] = []
        failed: list[dict[str, str]] = []
        total = len(rows)
        self.progress.emit("生成差量 Icon 缓存", 0, total)
        for index, row in enumerate(rows, 1):
            try:
                before = output_base / row.type
                matched = list(before.glob(f"{row.id}_*.png")) if before.exists() else []
                if use_cache and matched:
                    existing += 1
                    self.progress.emit("生成差量 Icon 缓存", index, total)
                    continue
                icon_name = extractor.resolve_icon_name(row)
                if not icon_name:
                    skipped.append(
                        {
                            "id": row.id,
                            "type": row.type,
                            "internal_name": row.internal_name,
                            "reason": "OutfitDefs 中没有可用 icon，常见于 NPC_* / CharSkyNPC_* 条目",
                        }
                    )
                    self.progress.emit("生成差量 Icon 缓存", index, total)
                    continue
                if icon_name not in extractor.regions():
                    skipped.append(
                        {
                            "id": row.id,
                            "type": row.type,
                            "internal_name": row.internal_name,
                            "reason": f"UIPackedAtlas.lua 中没有 icon 区域：{icon_name}",
                        }
                    )
                    self.progress.emit("生成差量 Icon 缓存", index, total)
                    continue
                path = extractor.render_row(row, output_base)
                if path is None:
                    failed.append({"id": row.id, "type": row.type, "internal_name": row.internal_name, "reason": "未找到客户端 icon/atlas"})
                elif matched:
                    existing += 1
                else:
                    rendered += 1
            except Exception as exc:
                failed.append({"id": row.id, "type": row.type, "internal_name": row.internal_name, "reason": str(exc)})
            self.progress.emit("生成差量 Icon 缓存", index, total)
        return {"rendered": rendered, "existing": existing, "skipped": skipped, "failed": failed}


def row_key(row: OutfitRow) -> str:
    return f"{row.type}:{row.id}"
