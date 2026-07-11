# 本文件负责表格缺失字段、Icon 来源和可复制统计 JSON。
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QTableWidget

from config.app_settings import CACHE_IMAGE_DIR
from models.table_columns import COLUMNS
from models.cosmetic_model import DEFAULT_CN_NAME, OutfitRow
from services.table_helpers import row_key


class TableStatsMixin:
    def update_table_stats(self, table: QTableWidget, rows: list[OutfitRow]) -> None:
        stats = self.display_stats(rows)
        missing = stats["missing_fields"]
        labels = [self.header_label(column, missing[column]) for column in COLUMNS] + ["⚙️ 操作\n"]
        table.setHorizontalHeaderLabels(labels)
        self.update_stats_summary(table, stats)

    def display_stats(self, rows: list[OutfitRow]) -> dict[str, object]:
        missing = {column: 0 for column in COLUMNS}
        pending_cn = 0
        for row in rows:
            for column in COLUMNS:
                if not str(getattr(row, column)).strip():
                    missing[column] += 1
            if row.name_cn == DEFAULT_CN_NAME:
                pending_cn += 1
        return {
            "visible_count": len(rows),
            "pending_name_cn": pending_cn,
            "missing_fields": missing,
            "image_sources": self.image_source_stats(rows),
        }

    def update_stats_summary(self, table: QTableWidget, stats: dict[str, object]) -> None:
        widgets = self.stats_summary_widgets(table)
        if widgets is None:
            return
        count_label, image_label = widgets
        image_sources = stats["image_sources"]
        count_label.setText(
            f"📊 当前显示总条数：{stats['visible_count']}｜📝 待标中文名：{stats['pending_name_cn']}"
        )
        image_label.setText(
            f"🖼️ Icon 来源：assets {image_sources['assets']}｜客户端缓存 {image_sources['cache']}｜缺 Icon {image_sources['missing']}"
        )

    def stats_summary_widgets(self, table: QTableWidget) -> tuple[object, object] | None:
        if table is self.all_table:
            return self.all_stats_count_label, self.all_stats_image_label
        if table is self.delta_table:
            return self.delta_stats_count_label, self.delta_stats_image_label
        if table is self.preview_table:
            return self.preview_stats_count_label, self.preview_stats_image_label
        return None

    def current_stats_json(self) -> dict[str, object]:
        index = self.tabs.currentIndex()
        table, label, total, rows = self.table_views()[index]
        visible_rows = self.cached_visible_rows(index, rows)
        stats = self.display_stats(visible_rows)
        sort_field = str(self.sort_field_filter.currentData() or "id")
        return {
            "tab_index": index,
            "tab": label,
            "analysis_mode": self.current_analysis_mode,
            "total_rows_in_tab": total,
            "visible_count": stats["visible_count"],
            "pending_name_cn": stats["pending_name_cn"],
            "missing_fields": stats["missing_fields"],
            "image_sources": stats["image_sources"],
            "filters": {
                "type": self.type_filter.currentText(),
                "keyword": self.search_edit.text().strip(),
                "pending_only": self.pending_only.isChecked(),
                "icon_only": self.icon_only.isChecked(),
            },
            "sort": {
                "field": sort_field,
                "field_label": self.sort_field_filter.currentText(),
                "order": self.sort_order_label(),
            },
            "table_rows": table.rowCount(),
        }

    def copy_current_stats_json(self) -> None:
        data = self.current_stats_json()
        text = json.dumps(data, ensure_ascii=False, indent=2)
        QApplication.clipboard().setText(text)
        self.info(f"已复制当前统计 JSON：tab={data['tab']} visible={data['visible_count']}")

    def image_source_stats(self, rows: list[OutfitRow]) -> dict[str, int]:
        formal_keys = self.image_keys_for_base(self.resolve_ui_path(self.image_dir_edit.text().strip()))
        cache_keys = self.image_keys_for_base(CACHE_IMAGE_DIR)
        stats = {"assets": 0, "cache": 0, "missing": 0}
        for row in rows:
            key = row_key(row)
            if key in formal_keys:
                stats["assets"] += 1
            elif key in cache_keys:
                stats["cache"] += 1
            else:
                stats["missing"] += 1
        return stats

    def image_keys_for_base(self, base_path: Path) -> set[str]:
        keys: set[str] = set()
        if not base_path.exists():
            return keys
        for type_dir in base_path.iterdir():
            if not type_dir.is_dir():
                continue
            for path in type_dir.iterdir():
                if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    continue
                image_id = path.stem.split("_", 1)[0]
                if image_id:
                    keys.add(f"{type_dir.name}:{image_id}")
        return keys
