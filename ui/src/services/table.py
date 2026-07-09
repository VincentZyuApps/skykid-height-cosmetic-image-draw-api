# 本文件负责 GUI 表格刷新、筛选、排序、详情预览和行内复制操作。
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QAbstractItemView, QHBoxLayout, QMessageBox, QPushButton, QHeaderView, QTableWidget, QTableWidgetItem, QWidget

from config.settings import CACHE_IMAGE_DIR
from models.columns import COLUMNS, COLUMN_LABELS, READONLY_COLUMNS
from models.cosmetic import DEFAULT_CN_NAME, OutfitRow, count_by_type
from store.json import merge_rows


class TableMixin:
    def make_table(self) -> QTableWidget:
        table = QTableWidget(0, len(COLUMNS) + 1)
        table.setHorizontalHeaderLabels([COLUMN_LABELS.get(column, column) for column in COLUMNS] + ["⚙️ 操作"])
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setAlternatingRowColors(True)
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(len(COLUMNS), QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(len(COLUMNS), 316)
        return table

    def refresh_tables(self) -> None:
        filtered_existing = self.filter_rows(self.existing_rows)
        filtered_delta = self.filter_rows(self.delta_rows)
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        filtered_preview = self.filter_rows(self.preview_rows)
        self.populate_table(self.all_table, filtered_existing)
        self.populate_table(self.delta_table, filtered_delta)
        self.populate_table(self.preview_table, filtered_preview)
        self.tabs.setTabText(0, self.tab_count_text("📚 全部装扮", len(self.existing_rows), len(filtered_existing)))
        self.tabs.setTabText(1, self.tab_count_text("🧩 差量待处理", len(self.delta_rows), len(filtered_delta)))
        self.tabs.setTabText(2, self.tab_count_text("👁️ 预览变更", len(self.preview_rows), len(filtered_preview)))

    def tab_count_text(self, label: str, total: int, visible: int) -> str:
        if total == visible:
            return f"{label} {total}"
        return f"{label} {total} / 显示 {visible}"

    def filter_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        item_type = self.type_filter.currentText()
        keyword = self.search_edit.text().strip().lower()
        pending = self.pending_only.isChecked()
        icon_only = self.icon_only.isChecked()
        result = []
        existing_keys = {row_key(row) for row in self.existing_rows}
        for row in rows:
            if item_type != "全部" and row.type != item_type:
                continue
            if pending and row.name_cn != DEFAULT_CN_NAME:
                continue
            if icon_only and row_key(row) not in existing_keys and row_key(row) not in self.icon_available_keys:
                continue
            haystack = " ".join([row.type, row.id, row.name_cn, row.name_en, row.internal_name, row.icon, row.mesh, row.season]).lower()
            if keyword and keyword not in haystack:
                continue
            result.append(row)
        return self.sort_rows(result)

    def sort_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        mode = self.sort_filter.currentText()
        if mode == "ID 降序":
            return sorted(rows, key=lambda row: row.id, reverse=True)
        if mode == "internal_name 升序":
            return sorted(rows, key=lambda row: row.internal_name)
        if mode == "internal_name 降序":
            return sorted(rows, key=lambda row: row.internal_name, reverse=True)
        return sorted(rows, key=lambda row: row.id)

    def populate_table(self, table: QTableWidget, rows: list[OutfitRow]) -> None:
        table.blockSignals(True)
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            table.setVerticalHeaderItem(r, QTableWidgetItem(str(r + 1)))
            for c, column in enumerate(COLUMNS):
                value = str(getattr(row, column))
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, row)
                if column in READONLY_COLUMNS:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(r, c, item)
            table.setCellWidget(r, len(COLUMNS), self.make_row_action_widget(row))
        table.resizeColumnsToContents()
        table.blockSignals(False)

    def make_row_action_widget(self, row: OutfitRow) -> QWidget:
        panel = QWidget()
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(2, 1, 2, 1)
        layout.setSpacing(4)
        image_button = QPushButton("🖼️ 图片")
        image_button.setFixedWidth(72)
        image_button.setToolTip("复制该行图片路径或未找到原因到剪贴板。")
        image_button.clicked.connect(lambda _checked=False, target=row: self.copy_row_image_info(target))
        layout.addWidget(image_button)
        json_button = QPushButton("🧾 JSON")
        json_button.setFixedWidth(72)
        json_button.setToolTip("复制该行 JSON 信息到剪贴板。")
        json_button.clicked.connect(lambda _checked=False, target=row: self.copy_row_json_info(target))
        layout.addWidget(json_button)
        preview_button = QPushButton("🧊 3D")
        preview_button.setFixedWidth(62)
        preview_button.setToolTip("后台渲染该行 mesh 的 3D 预览图。")
        preview_button.clicked.connect(lambda _checked=False, target=row: self.start_mesh_action("preview", target))
        layout.addWidget(preview_button)
        blender_button = QPushButton("🧡 Blender")
        blender_button.setFixedWidth(86)
        blender_button.setToolTip("导出该行 mesh 并在 Blender 中打开。")
        blender_button.clicked.connect(lambda _checked=False, target=row: self.start_mesh_action("open", target))
        layout.addWidget(blender_button)
        return panel

    def update_status(self) -> None:
        pending = sum(1 for row in self.delta_rows if row.name_cn == DEFAULT_CN_NAME)
        by_type = count_by_type(self.delta_rows)
        elapsed = f"{self.last_analysis_seconds:.2f}s" if self.last_analysis_seconds is not None else "-"
        self.status_label.setText(
            f"📊 状态 {self.analysis_mode_label(self.current_analysis_mode)} | 🧾 当前 JSON {len(self.existing_rows)} 条 | 🎮 客户端 ID {len(self.client_rows)} 条 | "
            f"🧩 差量 {len(self.delta_rows)} 条 | 📝 待定中文名 {pending} 条 | 🏷️ 差量类型 {by_type} | "
            f"⏱️ 最近分析 {self.last_analysis_label} {elapsed}"
        )

    def on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if COLUMNS[item.column()] not in {"name_cn", "name_en"}:
            return
        row = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(row, OutfitRow):
            return
        if COLUMNS[item.column()] == "name_cn":
            row.name_cn = item.text()
        else:
            row.name_en = item.text()
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.update_status()

    def update_detail_from_current_table(self) -> None:
        if self.is_transitioning:
            return
        table = self.tabs.currentWidget()
        if not isinstance(table, QTableWidget) or not table.selectedItems():
            return
        row_index = table.selectedItems()[0].row()
        item = table.item(row_index, 0)
        if item is None:
            return
        row = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(row, OutfitRow):
            return
        image_path, image_reason = self.find_cosmetic_image_with_reason(row)
        if image_path is None:
            self.report_image_failure_once(row, image_reason)
        self.update_image_preview(image_path, image_reason)
        self.detail.setPlainText(self.row_detail_json(row, image_path))

    def row_detail_json(self, row: OutfitRow, image_path: Path | None) -> str:
        data = {
            "type": row.type,
            "id": row.id,
            "name_cn": row.name_cn,
            "name_en": row.name_en,
            "internal_name": row.internal_name,
            "icon": row.icon,
            "mesh": row.mesh,
            "season": row.season,
            "npc_names": split_detail_values(row.npc_names),
            "image_path": str(image_path) if image_path else "",
            "localized_candidates": split_detail_values(row.localized_candidates),
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def find_cosmetic_image(self, row: OutfitRow) -> Path | None:
        return self.find_cosmetic_image_with_reason(row)[0]

    def find_cosmetic_image_with_reason(self, row: OutfitRow) -> tuple[Path | None, str]:
        if self.current_analysis_mode == "initial":
            return None, "当前处于初始状态，不查找装扮图片。"
        base_paths = [self.image_dir_edit.text().strip()]
        if self.current_analysis_mode == "full":
            base_paths.append(str(CACHE_IMAGE_DIR))
        checked: list[str] = []
        for base_text in base_paths:
            folder = Path(base_text) / row.type
            if not folder.exists():
                checked.append(f"目录不存在：{folder}")
                continue
            matches = sorted(folder.glob(f"{row.id}_*.png"), key=lambda item: item.name.lower())
            if matches:
                return matches[0], f"命中图片：{matches[0]}"
            checked.append(f"目录存在但没有匹配 {row.id}_*.png：{folder}")
        mode_note = "部分分析只查正式图片目录。" if self.current_analysis_mode == "partial" else "全量分析已查正式图片目录和 ui/cache/images。"
        return None, mode_note + " " + "；".join(checked)

    def update_image_preview(self, path: Path | None, reason: str = "") -> None:
        self.current_image_path = path
        self.current_image_reason = reason
        if path is None:
            self.image_preview.setPixmap(QPixmap())
            self.image_preview.setText(f"🖼️ 没有可预览图片\n{reason}")
            return
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            self.image_preview.setText("⚠️ 图片加载失败")
            self.log_message(f"图片加载失败：path={path} reason=QPixmap 返回空图，文件可能损坏或格式不受支持。")
            return
        self.image_preview.setPixmap(pixmap.scaled(self.image_preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.image_preview.setToolTip(str(path))

    def copy_current_image(self) -> None:
        if self.current_image_path is None:
            if self.current_image_reason:
                QApplication.clipboard().setText(self.current_image_reason)
                self.info(f"已复制图片未找到原因到剪贴板：{self.current_image_reason}")
                return
            QApplication.clipboard().setText("")
            return
        QApplication.clipboard().setText(str(self.current_image_path))
        self.info(f"已复制图片信息到剪贴板：{self.current_image_path}")

    def copy_current_info(self) -> None:
        text = self.detail.toPlainText().strip()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.info("已复制当前装扮 JSON 信息到剪贴板。")

    def copy_row_image_info(self, row: OutfitRow) -> None:
        image_path, reason = self.find_cosmetic_image_with_reason(row)
        text = str(image_path) if image_path else reason
        QApplication.clipboard().setText(text)
        self.info(f"已复制该行图片信息到剪贴板：type={row.type} id={row.id} {text}")

    def copy_row_json_info(self, row: OutfitRow) -> None:
        image_path, image_reason = self.find_cosmetic_image_with_reason(row)
        if image_path is None:
            self.report_image_failure_once(row, image_reason)
        QApplication.clipboard().setText(self.row_detail_json(row, image_path))
        self.info(f"已复制该行 JSON 信息到剪贴板：type={row.type} id={row.id}")


def split_detail_values(value: str) -> list[str]:
    return [item.strip() for item in value.split("|") if item.strip()]


def row_key(row: OutfitRow) -> str:
    return f"{row.type}:{row.id}"
