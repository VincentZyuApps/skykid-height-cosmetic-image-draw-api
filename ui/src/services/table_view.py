# 本文件负责 GUI 表格刷新、筛选、排序、详情预览和行内复制操作。
from __future__ import annotations

from time import perf_counter

from PyQt6.QtCore import QObject, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QStyledItemDelegate, QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from cosmetic_core.schema import SOURCE_TYPES
from models.table_columns import COLUMNS, COLUMN_LABELS, READONLY_COLUMNS
from models.cosmetic_model import DEFAULT_CN_NAME, OutfitRow
from services.table_details import TableDetailsMixin
from services.table_helpers import (
    ACTION_COLUMN_INDEX,
    ACTION_COLUMN_WIDTH,
    filtered_rows_snapshot,
    id_sort_key,
    row_key,
    sort_rows_ascending_snapshot,
    text_sort_key,
)
from services.table_stats import TableStatsMixin
from store.json_store import merge_rows


class SourceTypeDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        editor = QComboBox(parent)
        for kind in SOURCE_TYPES:
            editor.addItem("other · 其他（归属未定）" if kind == "other" else kind, kind)
        return editor

    def setEditorData(self, editor, index):
        editor.setCurrentIndex(editor.findData(index.data(Qt.ItemDataRole.EditRole)))

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentData(), Qt.ItemDataRole.EditRole)


class TableRefreshWorker(QObject):
    finished = pyqtSignal(int, object)
    failed = pyqtSignal(int, str)

    def __init__(
        self,
        generation: int,
        views: list[dict],
        filter_spec: tuple[str, str, bool, bool],
        sort_field: str,
        sort_descending: bool,
        existing_keys: set[str],
        icon_available_keys: set[str],
    ) -> None:
        super().__init__()
        self.generation = generation
        self.views = views
        self.filter_spec = filter_spec
        self.sort_field = sort_field
        self.sort_descending = sort_descending
        self.existing_keys = existing_keys
        self.icon_available_keys = icon_available_keys

    def run(self) -> None:
        try:
            result = []
            for view in self.views:
                cached_rows = view.get("cached_rows")
                cache_hit = cached_rows is not None
                if cache_hit:
                    ascending_rows = list(cached_rows)
                else:
                    rows = list(view["rows"])
                    visible_rows = filtered_rows_snapshot(rows, self.filter_spec, self.existing_keys, self.icon_available_keys)
                    ascending_rows = sort_rows_ascending_snapshot(visible_rows, self.sort_field)
                visible_sorted_rows = list(reversed(ascending_rows)) if self.sort_descending else list(ascending_rows)
                result.append(
                    {
                        **view,
                        "visible_rows": visible_sorted_rows,
                        "ascending_rows": None if cache_hit else ascending_rows,
                    }
                )
            self.finished.emit(self.generation, result)
        except Exception as exc:
            self.failed.emit(self.generation, str(exc))


class TableMixin(TableStatsMixin, TableDetailsMixin):
    def make_table(self) -> QTableWidget:
        table = QTableWidget(0, ACTION_COLUMN_INDEX + 1)
        table.setHorizontalHeaderLabels([self.header_label(column, 0) for column in COLUMNS] + ["⚙️ 操作\n"])
        table.setItemDelegateForColumn(COLUMNS.index("source_type"), SourceTypeDelegate(table))
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setAlternatingRowColors(True)
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(ACTION_COLUMN_INDEX, QHeaderView.ResizeMode.Fixed)
        header.sectionClicked.connect(self.on_table_header_clicked)
        header.setMinimumHeight(42)
        self.apply_action_column_width(table)
        return table

    def header_label(self, column: str, missing: int) -> str:
        return f"{COLUMN_LABELS.get(column, column)}\n缺 {missing}"

    def apply_action_column_width(self, table: QTableWidget) -> None:
        table.horizontalHeader().setSectionResizeMode(ACTION_COLUMN_INDEX, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(ACTION_COLUMN_INDEX, ACTION_COLUMN_WIDTH)

    def size_columns_once(self, table: QTableWidget) -> None:
        if not table.property("columns_sized"):
            table.resizeColumnsToContents()
            table.setProperty("columns_sized", True)
        self.apply_action_column_width(table)

    def refresh_tables(self, invalidate: bool = True, rebuild_all: bool = False) -> None:
        if invalidate:
            self.invalidate_table_cache()
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        current_index = self.tabs.currentIndex()
        for index, (table, label, total, rows) in enumerate(self.table_views()):
            visible_rows = self.cached_visible_rows(index, rows)
            self.update_table_stats(table, visible_rows)
            self.tabs.setTabText(index, self.tab_count_text(label, total, len(visible_rows)))
            if rebuild_all or index == current_index or index in self.table_dirty_tabs:
                if rebuild_all or index == current_index:
                    self.populate_table(table, visible_rows)
                    self.update_table_stats(table, visible_rows)
                    self.table_dirty_tabs.discard(index)
                else:
                    self.table_dirty_tabs.add(index)

    def start_async_table_refresh(self, reason: str, invalidate: bool) -> None:
        if invalidate:
            self.invalidate_table_cache()
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.table_refresh_generation += 1
        generation = self.table_refresh_generation
        self.table_refresh_active = True
        self.table_refresh_worker_started_at = perf_counter()
        current_index = self.tabs.currentIndex()
        filter_signature = self.filter_signature()
        sort_field = str(self.sort_field_filter.currentData() or "id")
        views = [
            {
                "index": index,
                "label": label,
                "total": total,
                "rows": rows,
                "rebuild": index == current_index or index in self.table_dirty_tabs,
                "cache_key": (index, filter_signature, sort_field),
                "cached_rows": self.table_sort_cache.get((index, filter_signature, sort_field)),
            }
            for index, (_table, label, total, rows) in enumerate(self.table_views())
        ]
        self.table_refresh_thread = QThread(self)
        self.table_refresh_worker = TableRefreshWorker(
            generation,
            views,
            filter_signature,
            sort_field,
            self.sort_order_button.property("sort_order") == "desc",
            {row_key(row) for row in self.existing_rows},
            set(self.icon_available_keys),
        )
        self.table_refresh_worker.moveToThread(self.table_refresh_thread)
        self.table_refresh_thread.started.connect(self.table_refresh_worker.run)
        self.table_refresh_worker.finished.connect(self.on_async_table_refresh_finished)
        self.table_refresh_worker.failed.connect(self.on_async_table_refresh_failed)
        self.table_refresh_worker.finished.connect(self.table_refresh_worker.deleteLater)
        self.table_refresh_worker.failed.connect(self.table_refresh_worker.deleteLater)
        self.table_refresh_worker.finished.connect(self.table_refresh_thread.quit)
        self.table_refresh_worker.failed.connect(self.table_refresh_thread.quit)
        thread = self.table_refresh_thread
        worker = self.table_refresh_worker
        self.table_refresh_thread.finished.connect(self.table_refresh_thread.deleteLater)
        self.table_refresh_thread.finished.connect(lambda: self.cleanup_table_refresh_thread(thread, worker))
        self.table_refresh_thread.start()

    def on_async_table_refresh_finished(self, generation: int, result: list[dict]) -> None:
        if generation != self.table_refresh_generation:
            return
        worker_elapsed_ms = (perf_counter() - self.table_refresh_worker_started_at) * 1000 if self.table_refresh_worker_started_at else 0.0
        current_index = self.tabs.currentIndex()
        table_rows: list[OutfitRow] | None = None
        for view in result:
            index = int(view["index"])
            visible_rows = list(view["visible_rows"])
            ascending_rows = view.get("ascending_rows")
            if ascending_rows is not None:
                self.table_sort_cache[view["cache_key"]] = list(ascending_rows)
            table, label, total, _rows = self.table_views()[index]
            self.update_table_stats(table, visible_rows)
            self.tabs.setTabText(index, self.tab_count_text(label, total, len(visible_rows)))
            if index == current_index:
                table_rows = visible_rows
            elif view.get("rebuild"):
                self.table_dirty_tabs.add(index)
        if table_rows is None:
            table_rows = []
        self.debug(
            f"⏱️ 表格{self.table_refresh_reason}后台筛选排序耗时 {worker_elapsed_ms:.1f}ms "
            f"| tab={current_index} | rows={len(table_rows)} | cache={len(self.table_sort_cache)}"
        )
        self.populate_table_async(self.current_table(), table_rows, generation)

    def on_async_table_refresh_failed(self, generation: int, message: str) -> None:
        if generation != self.table_refresh_generation:
            return
        self.finish_async_table_refresh("失败")
        self.error("刷新表格失败", RuntimeError(message))

    def cleanup_table_refresh_thread(self, thread: QThread, worker: QObject) -> None:
        if self.table_refresh_worker is worker:
            self.table_refresh_worker = None
        if self.table_refresh_thread is thread:
            self.table_refresh_thread = None

    def cancel_table_refresh(self) -> None:
        self.table_refresh_generation += 1
        self.table_refresh_active = False
        self.table_refresh_pending = False
        self.table_refresh_restart_requested = False
        self.table_refresh_timer.stop()
        thread = self.table_refresh_thread
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(1500)

    def populate_table_async(self, table: QTableWidget, rows: list[OutfitRow], generation: int) -> None:
        self.table_refresh_populate_started_at = perf_counter()
        self.table_refresh_chunk_rows = rows
        self.table_refresh_chunk_index = 0
        table.blockSignals(True)
        table.setUpdatesEnabled(False)
        table.clearContents()
        table.setRowCount(len(rows))
        self.apply_action_column_width(table)
        QTimer.singleShot(0, lambda: self.populate_table_chunk(table, generation))

    def populate_table_chunk(self, table: QTableWidget, generation: int) -> None:
        if generation != self.table_refresh_generation:
            table.blockSignals(False)
            table.setUpdatesEnabled(True)
            return
        rows = self.table_refresh_chunk_rows
        start = self.table_refresh_chunk_index
        end = min(start + self.table_refresh_chunk_size, len(rows))
        for r in range(start, end):
            row = rows[r]
            table.setVerticalHeaderItem(r, QTableWidgetItem(str(r + 1)))
            for c, column in enumerate(COLUMNS):
                value = str(getattr(row, column))
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, row)
                if column in READONLY_COLUMNS:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(r, c, item)
            table.setCellWidget(r, ACTION_COLUMN_INDEX, self.make_row_action_widget(row))
        self.table_refresh_chunk_index = end
        if end < len(rows):
            QTimer.singleShot(0, lambda: self.populate_table_chunk(table, generation))
            return
        self.size_columns_once(table)
        table.setUpdatesEnabled(True)
        table.blockSignals(False)
        self.table_dirty_tabs.discard(self.tabs.currentIndex())
        if self.table_refresh_populate_started_at:
            self.debug_timing(
                f"表格{self.table_refresh_reason}主线程填表",
                self.table_refresh_populate_started_at,
                rows=len(rows),
            )
        total_started = self.table_refresh_started_at
        total_reason = self.table_refresh_reason
        restart_requested = self.table_refresh_restart_requested
        self.finish_async_table_refresh("完成")
        if total_started and not restart_requested:
            self.debug_timing(
                f"表格{total_reason}总刷新",
                total_started,
                show_footer=True,
                rows=len(rows),
                tab=self.tabs.currentIndex(),
            )

    def finish_async_table_refresh(self, outcome: str) -> None:
        reason = self.table_refresh_reason
        self.table_refresh_active = False
        self.table_refresh_timer.stop()
        self.update_sort_order_button()
        self.sort_status_label.setText("✅ 空闲" if outcome == "完成" else f"⚠️ {outcome}")
        self.update_status()
        self.set_footer_status("✅ 空闲" if outcome == "完成" else f"⚠️ {reason}{outcome}")
        self.update_detail_from_current_table()
        if self.table_refresh_restart_requested:
            self.table_refresh_restart_requested = False
            self.request_table_refresh(reason, invalidate=self.table_refresh_invalidate)

    def tab_count_text(self, label: str, total: int, visible: int) -> str:
        if total == visible:
            return f"{label} {total}"
        return f"{label} {total} / 显示 {visible}"

    def filter_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        return self.sort_rows(self.filtered_rows(rows))

    def filtered_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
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
            haystack = " ".join(getattr(row, key) for key in COLUMNS).lower()
            if keyword and keyword not in haystack:
                continue
            result.append(row)
        return result

    def sort_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        field = self.sort_field_filter.currentData() or "id"
        reverse = self.sort_order_button.property("sort_order") == "desc"
        sorted_rows = self.sort_rows_ascending(rows, str(field))
        return list(reversed(sorted_rows)) if reverse else sorted_rows

    def sort_rows_ascending(self, rows: list[OutfitRow], field: str) -> list[OutfitRow]:
        if field == "id":
            return sorted(rows, key=id_sort_key)
        return sorted(rows, key=lambda row: text_sort_key(row, field))

    def cached_visible_rows(self, tab_index: int, rows: list[OutfitRow]) -> list[OutfitRow]:
        field = str(self.sort_field_filter.currentData() or "id")
        key = (tab_index, self.filter_signature(), field)
        if key not in self.table_sort_cache:
            self.table_sort_cache[key] = self.sort_rows_ascending(self.filtered_rows(rows), field)
        cached = self.table_sort_cache[key]
        if self.sort_order_button.property("sort_order") == "desc":
            return list(reversed(cached))
        return list(cached)

    def filter_signature(self) -> tuple[str, str, bool, bool]:
        return (
            self.type_filter.currentText(),
            self.search_edit.text().strip().casefold(),
            self.pending_only.isChecked(),
            self.icon_only.isChecked(),
        )

    def invalidate_table_cache(self) -> None:
        self.table_sort_cache.clear()
        self.table_dirty_tabs = {0, 1, 2}

    def table_views(self):
        return [
            (self.all_table, "📚 全部装扮", len(self.existing_rows), self.existing_rows),
            (self.delta_table, "🧩 差量待处理", len(self.delta_rows), self.delta_rows),
            (self.preview_table, "👁️ 预览变更", len(self.preview_rows), self.preview_rows),
        ]

    def populate_table(self, table: QTableWidget, rows: list[OutfitRow]) -> None:
        started = perf_counter()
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
            table.setCellWidget(r, ACTION_COLUMN_INDEX, self.make_row_action_widget(row))
        self.size_columns_once(table)
        table.blockSignals(False)
        self.debug_timing("同步填表", started, rows=len(rows), columns=table.columnCount())

    def on_table_header_clicked(self, section: int) -> None:
        if section < 0 or section >= len(COLUMNS):
            return
        index = self.sort_field_filter.findData(COLUMNS[section])
        if index >= 0:
            self.sort_field_filter.setCurrentIndex(index)

    def update_sort_order_button(self) -> None:
        descending = self.sort_order_button.property("sort_order") == "desc"
        icon = "⬇️" if descending else "⬆️"
        label = "降序" if descending else "升序"
        background = "#1c7ed6" if descending else "#2f9e44"
        border = "#74c0fc" if descending else "#8ce99a"
        self.sort_order_button.setText(f"{icon} 当前：{label}")
        self.sort_order_button.setStyleSheet(
            f"""
            QPushButton {{
                background: {background};
                color: #ffffff;
                border: 1px solid {border};
                border-radius: 6px;
                font-weight: 700;
                padding: 4px 9px;
            }}
            QPushButton:disabled {{
                background: {background};
                color: #dbeafe;
                border-color: {border};
            }}
            """
        )
