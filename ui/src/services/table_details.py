# 本文件负责表格行操作、详情 JSON、Icon 预览和剪贴板操作。
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QWidget

from config.app_settings import CACHE_IMAGE_DIR
from models.table_columns import COLUMNS
from models.cosmetic_model import DEFAULT_CN_NAME, OutfitRow, count_by_type
from services.metadata_review import APPLIED_RECOVERY_STATUSES, MetadataReviewMixin, recovery_status_text
from services.table_helpers import ACTION_WIDGET_WIDTH, row_key, split_detail_values
from store.json_store import merge_rows


class TableDetailsMixin(MetadataReviewMixin):
    def make_row_action_widget(self, row: OutfitRow) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(ACTION_WIDGET_WIDTH)
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(2, 1, 2, 1)
        layout.setSpacing(4)
        image_button = QPushButton("🖼️ Icon")
        image_button.setFixedWidth(72)
        image_button.setToolTip("复制该行 Icon 路径或未找到原因到剪贴板。")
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
        draft_existing = len(self.draft_existing_update_keys)
        draft_note = f" | 📥 正式名称草稿修正 {draft_existing} 条" if draft_existing else ""
        elapsed = f"{self.last_analysis_seconds:.2f}s" if self.last_analysis_seconds is not None else "-"
        self.status_label.setText(
            f"📊 状态 {self.analysis_mode_label(self.current_analysis_mode)} | 🧾 当前 JSON {len(self.existing_rows)} 条 | 🎮 客户端 ID {len(self.client_rows)} 条 | "
            f"🧩 差量 {len(self.delta_rows)} 条 | 📝 待标中文名 {pending} 条 | 🏷️ 差量类型 {by_type} | "
            f"⏱️ 最近分析 {self.last_analysis_label} {elapsed}{draft_note}"
        )

    def on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if not 0 <= item.column() < len(COLUMNS):
            return
        column = COLUMNS[item.column()]
        if column not in {"source_type", "name_cn_source", "name_cn_self"}:
            return
        row = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(row, OutfitRow):
            return
        parts = {key: getattr(row, key) for key in ("source_type", "name_cn_source", "name_cn_self")}
        parts[column] = item.text().strip()
        try:
            row.set_parts(parts["source_type"], parts["name_cn_source"], parts["name_cn_self"])
        except ValueError as error:
            table = item.tableWidget()
            table.blockSignals(True)
            item.setText(getattr(row, column))
            table.blockSignals(False)
            self.warning(str(error))
            return
        if getattr(self, "metadata_review_undo", None) and self.metadata_review_undo.get("key") == row_key(row):
            self.metadata_review_undo = None
            self.update_metadata_review_candidate_display()
        if row_key(row) in {row_key(existing) for existing in self.existing_rows}:
            self.draft_existing_update_keys.add((row.type, row.id))
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.request_table_refresh("编辑", invalidate=True)
        self.update_status()

    def update_detail_from_current_table(self) -> None:
        if self.is_transitioning:
            return
        table = self.current_table()
        if not table.selectedItems():
            self.update_metadata_review(None)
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
        self.update_metadata_review(row)
        self.detail.setPlainText(self.row_detail_json(row, image_path))

    def current_table(self) -> QTableWidget:
        tables = [self.all_table, self.delta_table, self.preview_table]
        index = self.tabs.currentIndex()
        return tables[index] if 0 <= index < len(tables) else self.all_table

    def row_detail_json(self, row: OutfitRow, image_path: Path | None) -> str:
        data = {
            "type": row.type,
            "id": row.id,
            "name_cn": row.name_cn,
            "name_cn_source": row.name_cn_source,
            "name_cn_self": row.name_cn_self,
            "source_type": row.source_type,
            "name_en_camel": row.name_en_camel,
            "internal_name": row.internal_name,
            "icon": row.icon,
            "mesh": row.mesh,
            "season": row.season,
            "npc_names": split_detail_values(row.npc_names),
            "image_path": str(image_path) if image_path else "",
            "localized_candidates": split_detail_values(row.localized_candidates),
        }
        recovery = self.client_metadata_recovery_detail(row)
        if recovery is not None:
            data["_client_metadata_recovery"] = recovery
        return json.dumps(data, ensure_ascii=False, indent=2)

    def client_metadata_recovery_detail(self, row: OutfitRow) -> dict[str, object] | None:
        recovery_items = getattr(self, "metadata_recovery_by_key", {})
        recovery = recovery_items.get(row_key(row)) if isinstance(recovery_items, dict) else None
        if not isinstance(recovery, dict):
            return None
        status = str(recovery.get("status") or "")
        status_text = recovery_status_text(status)
        candidates = recovery.get("top_candidates", [])
        top = candidates[0] if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict) else None
        applied_fields = recovery.get("applied_fields", [])
        applied_fields = [str(field) for field in applied_fields] if isinstance(applied_fields, list) else []
        detail: dict[str, object] = {
            "note": "仅用于 GUI 解释客户端候选，不属于正式 cosmetic JSON 字段。",
            "status": status,
            "status_text": status_text,
            "applied_to_current_row": status in APPLIED_RECOVERY_STATUSES,
            "partially_applied_to_current_row": status == "needs_review_consensus" and bool(applied_fields),
            "applied_fields": applied_fields,
            "suggested_fields": dict(recovery.get("suggested_fields", {}))
            if isinstance(recovery.get("suggested_fields"), dict)
            else {},
        }
        if top is not None:
            detail["top_candidate"] = {
                "internal_name": str(top.get("internal_name") or ""),
                "icon": str(top.get("icon") or ""),
                "mesh": str(top.get("mesh") or ""),
                "season": str(top.get("season") or ""),
                "shape_error": top.get("shape_error"),
                "binary_error": top.get("binary_error"),
                "shape_margin": top.get("shape_margin"),
                "score": top.get("score"),
                "score_margin": top.get("score_margin"),
                "mesh_exists": bool(top.get("mesh_exists")),
                "conflict": bool(top.get("conflict")),
            }
        manual_candidate = recovery.get("manual_candidate")
        if isinstance(manual_candidate, dict):
            detail["applied_candidate"] = {
                "internal_name": str(manual_candidate.get("internal_name") or ""),
                "icon": str(manual_candidate.get("icon") or ""),
                "mesh": str(manual_candidate.get("mesh") or ""),
                "season": str(manual_candidate.get("season") or ""),
                "rank": manual_candidate.get("rank"),
            }
        return detail

    def find_cosmetic_image(self, row: OutfitRow) -> Path | None:
        return self.find_cosmetic_image_with_reason(row)[0]

    def find_cosmetic_image_with_reason(self, row: OutfitRow) -> tuple[Path | None, str]:
        if self.current_analysis_mode == "initial":
            return None, "当前处于初始状态，不查找装扮 Icon。"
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
                return matches[0], f"命中 Icon：{matches[0]}"
            checked.append(f"目录存在但没有匹配 {row.id}_*.png：{folder}")
        mode_note = "部分分析只查正式 Icon 目录。" if self.current_analysis_mode == "partial" else "全量分析已查正式 Icon 目录和 ui/cache/images。"
        return None, mode_note + " " + "；".join(checked)

    def update_image_preview(self, path: Path | None, reason: str = "") -> None:
        self.current_image_path = path
        self.current_image_reason = reason
        if path is None:
            self.image_preview.setPixmap(QPixmap())
            self.image_preview.setText(f"🖼️ 没有可预览 Icon\n{self.compact_image_reason(reason)}")
            self.image_preview.setToolTip(reason)
            return
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            self.image_preview.setText("⚠️ Icon 加载失败")
            self.log_message(f"Icon 加载失败：path={path} reason=QPixmap 返回空图，文件可能损坏或格式不受支持。")
            return
        self.image_preview.setPixmap(
            pixmap.scaled(
                self.image_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.image_preview.setToolTip(str(path))

    @staticmethod
    def compact_image_reason(reason: str) -> str:
        if len(reason) <= 180:
            return reason
        mode, separator, details = reason.partition("。")
        summary = [mode.strip() + "。"] if separator and mode.strip() else []
        patterns: list[str] = []
        missing_directories = 0
        for detail in details.split("；"):
            detail = detail.strip()
            if "没有匹配 " in detail:
                pattern = detail.split("没有匹配 ", 1)[1].split("：", 1)[0].strip()
                if pattern and pattern not in patterns:
                    patterns.append(pattern)
            if "目录不存在：" in detail:
                missing_directories += 1
        if patterns:
            summary.append(f"未找到匹配文件：{'、'.join(patterns)}")
        if missing_directories:
            summary.append(f"{missing_directories} 个检查目录不存在。")
        if summary:
            return "\n".join(summary)
        return reason[:177] + "..."

    def copy_current_image_path(self) -> None:
        if self.current_image_path is None:
            if self.current_image_reason:
                QApplication.clipboard().setText(self.current_image_reason)
                self.info(f"已复制 Icon 未找到原因到剪贴板：{self.current_image_reason}")
                return
            QApplication.clipboard().setText("")
            return
        QApplication.clipboard().setText(str(self.current_image_path))
        self.info(f"已复制 Icon 路径到剪贴板：{self.current_image_path}")

    def copy_current_image_pixels(self) -> None:
        if self.current_image_path is None:
            QMessageBox.information(self, "没有 Icon", self.current_image_reason or "当前没有可复制的预览 Icon。")
            return
        pixmap = QPixmap(str(self.current_image_path))
        if pixmap.isNull():
            QMessageBox.warning(self, "Icon 加载失败", f"无法读取当前 Icon：{self.current_image_path}")
            return
        QApplication.clipboard().setPixmap(pixmap)
        self.info(f"已复制 Icon 本身到剪贴板：{self.current_image_path}")

    def copy_current_image(self) -> None:
        self.copy_current_image_path()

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
        self.info(f"已复制该行 Icon 信息到剪贴板：type={row.type} id={row.id} {text}")

    def copy_row_json_info(self, row: OutfitRow) -> None:
        image_path, image_reason = self.find_cosmetic_image_with_reason(row)
        if image_path is None:
            self.report_image_failure_once(row, image_reason)
        QApplication.clipboard().setText(self.row_detail_json(row, image_path))
        self.info(f"已复制该行 JSON 信息到剪贴板：type={row.type} id={row.id}")
