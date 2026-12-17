# 本文件负责客户端 metadata 候选的人工复核、应用、撤销和紧凑 UI。
from __future__ import annotations

from copy import deepcopy

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGroupBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from models.table_columns import COLUMNS
from models.cosmetic_model import DEFAULT_CN_NAME, OutfitRow
from services.table_helpers import row_key
from store.json_store import merge_rows


METADATA_CANDIDATE_FIELDS = ("name_en_camel", "internal_name", "icon", "mesh", "season")
APPLIED_RECOVERY_STATUSES = {
    "applied_direct",
    "applied_strict",
    "applied_high_confidence",
    "applied_manual",
    "applied_manual_partial",
}
RECOVERY_STATUS_TEXTS = {
    "applied_direct": "已通过客户端定义直接关联，并应用到当前 GUI 内存。",
    "applied_strict": "已通过严格 Icon 匹配，并应用到当前 GUI 内存。",
    "applied_high_confidence": "第一候选明显胜出，已作为高可信结果应用到当前 GUI 内存。",
    "applied_manual": "已由用户人工确认候选，并应用到当前 GUI 内存。",
    "applied_manual_partial": "已由用户人工确认候选，但保留了不一致的非空字段。",
    "needs_review": "客户端已有候选，但尚未达到自动应用条件。",
    "needs_review_consensus": "共享 icon/mesh/season 已部分恢复，完整候选仍待复核。",
    "no_image": "没有正式 Icon，无法执行客户端 Icon 轮廓匹配。",
    "image_load_failed": "正式 Icon 无法读取，未执行客户端候选匹配。",
    "no_candidate": "客户端索引中没有找到可用候选。",
    "failed": "客户端 metadata 恢复过程失败。",
}


def recovery_status_text(status: str) -> str:
    return RECOVERY_STATUS_TEXTS.get(status, "客户端 metadata 候选状态未知。")


def candidate_field_values(candidate: dict) -> dict[str, str]:
    internal_name = str(candidate.get("internal_name") or "")
    return {
        "name_en_camel": internal_name.replace("_", ""),
        "internal_name": internal_name,
        "icon": str(candidate.get("icon") or ""),
        "mesh": str(candidate.get("mesh") or ""),
        "season": str(candidate.get("season") or ""),
    }


def recovery_candidates(recovery: dict | None) -> list[dict]:
    if not isinstance(recovery, dict):
        return []
    status = str(recovery.get("status") or "")
    raw_candidates = recovery.get("top_candidates", [])
    if not isinstance(raw_candidates, list):
        return []
    candidates: list[dict] = []
    seen: set[str] = set()
    for rank, item in enumerate(raw_candidates, 1):
        if not isinstance(item, dict):
            continue
        internal_name = str(item.get("internal_name") or "")
        if not internal_name or internal_name in seen:
            continue
        candidate = dict(item)
        candidate["rank"] = rank
        candidate["recovery_status"] = status
        candidates.append(candidate)
        seen.add(internal_name)
    return candidates


def metadata_candidate_title(candidate: dict) -> str:
    rank = int(candidate.get("rank", 0) or 0)
    name = str(candidate.get("internal_name") or "unknown")
    score = float(candidate.get("score", 0.0) or 0.0)
    error = float(candidate.get("shape_error", 0.0) or 0.0)
    return f"#{rank or '?'} {name}｜{score:.1f} 分｜误差 {error:.4f}"


class MetadataReviewMixin:
    def build_metadata_review_group(self) -> QGroupBox:
        group = QGroupBox("🧩 客户端候选")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(7, 4, 7, 5)
        layout.setSpacing(3)

        controls = QHBoxLayout()
        controls.setSpacing(4)
        combo = QComboBox()
        combo.setMinimumWidth(220)
        combo.setToolTip("选择客户端 metadata 候选；切换本身不会修改表格字段。")
        combo.currentIndexChanged.connect(self.on_metadata_review_candidate_changed)
        preview_button = QPushButton("👁️ 3D")
        preview_button.setToolTip("在 3D 子窗口中预览当前候选，不修改表格字段。")
        preview_button.clicked.connect(self.preview_selected_metadata_candidate)
        apply_button = QPushButton("✅ 应用")
        apply_button.setToolTip("人工确认后，将候选字段填入 GUI 内存和预览数据，不直接写正式 JSON。")
        apply_button.clicked.connect(self.apply_selected_metadata_candidate)
        undo_button = QPushButton("↩️ 撤销")
        undo_button.setToolTip("撤销最近一次对当前条目执行的候选应用。")
        undo_button.clicked.connect(self.undo_metadata_candidate)
        controls.addWidget(combo, 1)
        controls.addWidget(preview_button)
        controls.addWidget(apply_button)
        controls.addWidget(undo_button)
        layout.addLayout(controls)

        status_label = QLabel("⭕ 请选择表格中的一行。")
        status_label.setMinimumWidth(0)
        status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(status_label)

        fields_table = QTableWidget(1, len(METADATA_CANDIDATE_FIELDS))
        fields_table.setHorizontalHeaderLabels(list(METADATA_CANDIDATE_FIELDS))
        fields_table.verticalHeader().setVisible(False)
        fields_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        fields_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        fields_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        fields_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        fields_table.setFixedHeight(65)
        layout.addWidget(fields_table)

        self.metadata_review_group = group
        self.metadata_review_combo = combo
        self.metadata_review_status_label = status_label
        self.metadata_review_fields_table = fields_table
        self.metadata_review_preview_button = preview_button
        self.metadata_review_apply_button = apply_button
        self.metadata_review_undo_button = undo_button
        self.metadata_review_row: OutfitRow | None = None
        self.metadata_review_candidates: list[dict] = []
        self.metadata_review_undo: dict | None = None
        self.update_metadata_review(None)
        return group

    def update_metadata_review(self, row: OutfitRow | None) -> None:
        combo = getattr(self, "metadata_review_combo", None)
        if combo is None:
            return
        previous_row = getattr(self, "metadata_review_row", None)
        previous_candidate = self.selected_metadata_review_candidate()
        same_row = row is not None and previous_row is not None and row_key(row) == row_key(previous_row)
        preferred_name = str(previous_candidate.get("internal_name") or "") if same_row and previous_candidate else ""

        self.metadata_review_row = row
        recovery = self.metadata_recovery_for_row(row)
        self.metadata_review_candidates = recovery_candidates(recovery)
        if not preferred_name and row is not None:
            preferred_name = str(recovery.get("manual_candidate_internal_name") or "") if recovery else ""
            preferred_name = preferred_name or row.internal_name

        combo.blockSignals(True)
        try:
            combo.clear()
            selected_index = 0
            for index, candidate in enumerate(self.metadata_review_candidates):
                combo.addItem(metadata_candidate_title(candidate), index)
                if str(candidate.get("internal_name") or "") == preferred_name:
                    selected_index = index
            if combo.count():
                combo.setCurrentIndex(selected_index)
                combo.setEnabled(True)
            else:
                combo.addItem("⭕ 当前行没有客户端 metadata 候选", -1)
                combo.setCurrentIndex(0)
                combo.setEnabled(False)
        finally:
            combo.blockSignals(False)
        self.update_metadata_review_candidate_display()

    def metadata_recovery_for_row(self, row: OutfitRow | None) -> dict | None:
        if row is None:
            return None
        recovery = getattr(self, "metadata_recovery_by_key", {}).get(row_key(row))
        return recovery if isinstance(recovery, dict) else None

    def selected_metadata_review_candidate(self) -> dict | None:
        combo = getattr(self, "metadata_review_combo", None)
        candidates = getattr(self, "metadata_review_candidates", [])
        if combo is None:
            return None
        index = combo.currentData()
        return candidates[index] if isinstance(index, int) and 0 <= index < len(candidates) else None

    def on_metadata_review_candidate_changed(self, _index: int) -> None:
        self.update_metadata_review_candidate_display()

    def update_metadata_review_candidate_display(self) -> None:
        candidate = self.selected_metadata_review_candidate()
        row = getattr(self, "metadata_review_row", None)
        recovery = self.metadata_recovery_for_row(row)
        status_label = getattr(self, "metadata_review_status_label", None)
        fields_table = getattr(self, "metadata_review_fields_table", None)
        if status_label is None or fields_table is None:
            return

        values = candidate_field_values(candidate or {})
        for column, field_name in enumerate(METADATA_CANDIDATE_FIELDS):
            item = fields_table.item(0, column)
            if item is None:
                item = QTableWidgetItem()
                fields_table.setItem(0, column, item)
            item.setText(values[field_name])
            item.setToolTip(values[field_name])

        if candidate is None:
            status_label.setText("⭕ 当前行没有可复核的客户端候选。" if row is not None else "⭕ 请选择表格中的一行。")
            status_label.setToolTip(status_label.text())
        else:
            status = str((recovery or {}).get("status") or "needs_review")
            selected_name = str(candidate.get("internal_name") or "")
            applied_name = str((recovery or {}).get("manual_candidate_internal_name") or "")
            applied_name = applied_name or (row.internal_name if row is not None else "")
            applied = status in APPLIED_RECOVERY_STATUSES and selected_name == applied_name
            if status == "needs_review_consensus":
                state_text = "🟠 部分恢复"
            elif applied and status == "applied_manual_partial":
                state_text = "🟠 部分应用"
            else:
                state_text = "✅ 已应用" if applied else "🟡 待复核"
            conflict = bool(candidate.get("conflict"))
            mesh_exists = bool(candidate.get("mesh_exists"))
            score = float(candidate.get("score", 0.0) or 0.0)
            error = float(candidate.get("shape_error", 0.0) or 0.0)
            margin = float(candidate.get("score_margin", 0.0) or 0.0)
            status_label.setText(
                f"{state_text}｜"
                f"{'⚠️ 有占用冲突' if conflict else '✅ 无冲突'}｜"
                f"{'📦 Mesh 存在' if mesh_exists else '⚠️ Mesh 缺失'}｜"
                f"分数 {score:.1f}｜领先 {margin:.3f}｜误差 {error:.4f}"
            )
            reasons = candidate.get("reasons", [])
            reason_text = "；".join(str(reason) for reason in reasons) if isinstance(reasons, list) else ""
            status_label.setToolTip(f"{recovery_status_text(status)}\n{reason_text}".strip())

        enabled = candidate is not None
        getattr(self, "metadata_review_apply_button").setEnabled(enabled)
        getattr(self, "metadata_review_preview_button").setEnabled(enabled and bool(values["mesh"]))
        undo = getattr(self, "metadata_review_undo", None)
        undo_enabled = row is not None and isinstance(undo, dict) and undo.get("key") == row_key(row)
        getattr(self, "metadata_review_undo_button").setEnabled(undo_enabled)

    def preview_selected_metadata_candidate(self) -> None:
        row = getattr(self, "metadata_review_row", None)
        candidate = self.selected_metadata_review_candidate()
        if row is None or candidate is None:
            return
        self.start_mesh_candidate_preview(row, candidate)

    def apply_selected_metadata_candidate(self) -> None:
        row = getattr(self, "metadata_review_row", None)
        candidate = self.selected_metadata_review_candidate()
        if row is None or candidate is None:
            return
        self.apply_client_metadata_candidate(row, candidate, "底部候选复核")

    def apply_client_metadata_candidate(
        self,
        row: OutfitRow,
        candidate: dict,
        origin: str,
        overwrite_conflicts: bool | None = None,
    ) -> list[str] | None:
        values = candidate_field_values(candidate)
        field_conflicts = {
            field_name: (str(getattr(row, field_name)), value)
            for field_name, value in values.items()
            if value and str(getattr(row, field_name)) and str(getattr(row, field_name)) != value
        }
        if bool(candidate.get("conflict")) and not self.confirm_candidate_owner_conflict(row, candidate, overwrite_conflicts):
            return None
        overwrite = overwrite_conflicts
        if field_conflicts and overwrite is None:
            overwrite = self.confirm_candidate_field_conflicts(row, field_conflicts)
            if overwrite is None:
                return None
        overwrite = bool(overwrite)

        key = row_key(row)
        previous_undo = getattr(self, "metadata_review_undo", None)
        recovery_before = deepcopy(self.metadata_recovery_for_row(row))
        self.metadata_review_undo = {
            "key": key,
            "row": row,
            "values": {field_name: str(getattr(row, field_name)) for field_name in METADATA_CANDIDATE_FIELDS},
            "recovery": recovery_before,
            "draft_key_present": (row.type, row.id) in self.draft_existing_update_keys,
        }
        changed: list[str] = []
        for field_name, value in values.items():
            if field_name == "name_en_camel" and not overwrite and row.internal_name:
                value = row.internal_name.replace("_", "")
            current = str(getattr(row, field_name))
            if not value or current == value or (current and not overwrite):
                continue
            setattr(row, field_name, value)
            changed.append(field_name)
        if not changed and isinstance(previous_undo, dict) and previous_undo.get("key") == key:
            self.metadata_review_undo = previous_undo

        fully_applied = all(not value or str(getattr(row, field_name)) == value for field_name, value in values.items())
        manual_status = "applied_manual" if fully_applied else "applied_manual_partial"
        recovery = self.metadata_recovery_for_row(row)
        if recovery is not None:
            recovery["status"] = manual_status
            recovery["suggested_fields"] = dict(values)
            recovery["manual_candidate_internal_name"] = str(candidate.get("internal_name") or "")
            recovery["manual_candidate"] = dict(candidate)
        self.sync_open_mesh_review_status(row, candidate, manual_status)

        if changed and any(row_key(existing) == key for existing in self.existing_rows):
            self.draft_existing_update_keys.add((row.type, row.id))
        self.finish_metadata_candidate_change(row, f"应用 {origin}", changed)
        fields_text = ",".join(changed) if changed else "无字段变化，仅确认候选"
        self.info(
            f"✅ 已人工应用客户端候选：type={row.type} id={row.id} fields={fields_text} "
            f"internal_name={row.internal_name} mesh={row.mesh}"
        )
        return changed

    def sync_open_mesh_review_status(self, row: OutfitRow, candidate: dict, status: str) -> None:
        manager = getattr(self, "mesh_preview_manager", None)
        if manager is not None:
            manager.refresh_candidate_status(row, candidate, status)

    def confirm_candidate_owner_conflict(
        self,
        row: OutfitRow,
        candidate: dict,
        overwrite_conflicts: bool | None,
    ) -> bool:
        if overwrite_conflicts is not None:
            return overwrite_conflicts
        answer = QMessageBox.question(
            self,
            "⚠️ 候选占用冲突",
            "该候选的 internal_name 或 Icon 已被其他正式条目使用。\n\n"
            f"当前：{row.type}:{row.id} {row.name_cn}\n"
            f"候选：{candidate.get('internal_name', '')}\n\n"
            "仍要人工应用这个候选吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Yes

    def confirm_candidate_field_conflicts(
        self,
        row: OutfitRow,
        conflicts: dict[str, tuple[str, str]],
    ) -> bool | None:
        details = "\n".join(f"{field_name}: {old}  ->  {new}" for field_name, (old, new) in conflicts.items())
        answer = QMessageBox.question(
            self,
            "🧩 候选字段不一致",
            f"{row.type}:{row.id} {row.name_cn} 存在非空字段不一致：\n\n{details}\n\n"
            "选择“是”覆盖这些字段，选择“否”只填空字段，选择“取消”停止应用。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return None
        return answer == QMessageBox.StandardButton.Yes

    def undo_metadata_candidate(self) -> None:
        snapshot = getattr(self, "metadata_review_undo", None)
        row = getattr(self, "metadata_review_row", None)
        if not isinstance(snapshot, dict) or row is None or snapshot.get("key") != row_key(row):
            return
        previous_values = snapshot.get("values", {})
        changed: list[str] = []
        for field_name in METADATA_CANDIDATE_FIELDS:
            previous = str(previous_values.get(field_name, ""))
            if str(getattr(row, field_name)) == previous:
                continue
            setattr(row, field_name, previous)
            changed.append(field_name)
        recovery_before = snapshot.get("recovery")
        if isinstance(recovery_before, dict):
            self.metadata_recovery_by_key[row_key(row)] = deepcopy(recovery_before)
        else:
            self.metadata_recovery_by_key.pop(row_key(row), None)
        draft_key = (row.type, row.id)
        if bool(snapshot.get("draft_key_present")):
            self.draft_existing_update_keys.add(draft_key)
        else:
            self.draft_existing_update_keys.discard(draft_key)
        self.metadata_review_undo = None
        self.finish_metadata_candidate_change(row, "撤销候选应用", changed)
        self.info(f"↩️ 已撤销客户端候选应用：type={row.type} id={row.id} fields={','.join(changed)}")

    def finish_metadata_candidate_change(self, row: OutfitRow, reason: str, changed_fields: list[str]) -> None:
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.update_row_cells(row)
        self.update_status()
        self.update_metadata_review(row)
        image_path = self.find_cosmetic_image(row)
        self.detail.setPlainText(self.row_detail_json(row, image_path))
        if self.metadata_change_requires_table_refresh(changed_fields):
            self.request_table_refresh(reason, invalidate=True)
            return
        self.table_sort_cache.clear()
        current_index = self.tabs.currentIndex()
        for index, (table, label, total, rows) in enumerate(self.table_views()):
            visible_rows = self.filtered_rows(rows)
            self.update_metadata_field_stats(table, visible_rows)
            self.tabs.setTabText(index, self.tab_count_text(label, total, len(visible_rows)))
            if index != current_index:
                self.table_dirty_tabs.add(index)
        self.set_footer_status(f"✅ {reason}完成")

    def update_metadata_field_stats(self, table: QTableWidget, rows: list[OutfitRow]) -> None:
        missing = {
            column: sum(1 for row in rows if not str(getattr(row, column)).strip())
            for column in COLUMNS
        }
        table.setHorizontalHeaderLabels(
            [self.header_label(column, missing[column]) for column in COLUMNS] + ["⚙️ 操作\n"]
        )
        widgets = self.stats_summary_widgets(table)
        if widgets is None:
            return
        count_label, _image_label = widgets
        pending = sum(1 for row in rows if row.name_cn == DEFAULT_CN_NAME)
        count_label.setText(f"📊 当前显示总条数：{len(rows)}｜📝 待标中文名：{pending}")

    def metadata_change_requires_table_refresh(self, changed_fields: list[str]) -> bool:
        if not hasattr(self, "tabs") or not hasattr(self, "table_views"):
            return True
        search_edit = getattr(self, "search_edit", None)
        if search_edit is not None and search_edit.text().strip():
            return True
        sort_filter = getattr(self, "sort_field_filter", None)
        sort_field = str(sort_filter.currentData() or "id") if sort_filter is not None else "id"
        return sort_field in changed_fields
