#!/usr/bin/env python
from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QThread, QTimer, Qt
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig, load_config, save_config
from extractor import DEFAULT_CN_NAME, OUTFIT_TYPES, OutfitRow, count_by_type
from store import backup_json, merge_rows, rows_to_json, write_json
from worker import AnalyzeWorker


COLUMNS = ["type", "id", "name_cn", "name_en", "internal_name", "icon", "mesh", "season"]
READONLY_COLUMNS = {"type", "id", "internal_name", "icon", "mesh", "season"}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Sky Cosmetic JSON Tool")
        self.resize(1280, 820)
        self.config = load_config()
        self.existing_rows: list[OutfitRow] = []
        self.client_rows: list[OutfitRow] = []
        self.delta_rows: list[OutfitRow] = []
        self.preview_rows: list[OutfitRow] = []
        self.analyze_thread: QThread | None = None
        self.analyze_worker: AnalyzeWorker | None = None
        self.analyze_button: QPushButton | None = None
        self.spinner_index = 0
        self.spinner_prefix = ""
        self.spinner_timer = QTimer(self)
        self.spinner_timer.setInterval(120)
        self.spinner_timer.timeout.connect(self.tick_spinner)

        self.sky_dir_edit = QLineEdit(self.config.sky_dir)
        self.json_edit = QLineEdit(self.config.cosmetic_json)
        self.preview_edit = QLineEdit(self.config.preview_json)
        self.json_browse_button: QPushButton | None = None
        self.preview_browse_button: QPushButton | None = None
        self.status_label = QLabel("未分析")
        self.type_filter = QComboBox()
        self.type_filter.addItems(["全部", *OUTFIT_TYPES])
        self.sort_filter = QComboBox()
        self.sort_filter.addItems(["ID 升序", "ID 降序", "internal_name 升序", "internal_name 降序"])
        self.pending_only = QCheckBox("只看待定中文名")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索 id / 名称 / internal_name")

        self.tabs = QTabWidget()
        self.all_table = self.make_table()
        self.delta_table = self.make_table()
        self.preview_table = self.make_table()
        self.tabs.addTab(self.all_table, "全部装扮 0")
        self.tabs.addTab(self.delta_table, "差量待处理 0")
        self.tabs.addTab(self.preview_table, "预览变更 0")

        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("选中一行后显示详情和 Localizable 候选。")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)

        self.build_ui()
        self.connect_signals()

    def build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        layout.addLayout(self.path_row("Steam 光遇路径", self.sky_dir_edit, self.browse_sky_dir))
        layout.addLayout(self.path_row("cosmetic_data.json", self.json_edit, self.browse_json, "json"))
        layout.addLayout(self.path_row("preview 输出路径", self.preview_edit, self.browse_preview, "preview"))

        # 暂时 disabled：这两个路径固定使用配置里的相对路径，先不允许在 GUI 里修改。
        self.json_edit.setDisabled(True)
        self.preview_edit.setDisabled(True)
        if self.json_browse_button:
            self.json_browse_button.setDisabled(True)
        if self.preview_browse_button:
            self.preview_browse_button.setDisabled(True)

        button_row = QHBoxLayout()
        for text, handler in [
            ("保存配置", self.save_current_config),
            ("分析客户端", self.analyze),
            ("备份当前 JSON", self.backup_current_json),
            ("导出预览 JSON", self.export_preview),
            ("写入差量到正式 JSON", self.write_delta),
        ]:
            button = QPushButton(text)
            button.clicked.connect(handler)
            if text == "分析客户端":
                self.analyze_button = button
            button_row.addWidget(button)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        layout.addWidget(self.status_label)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("type"))
        filter_row.addWidget(self.type_filter)
        filter_row.addWidget(QLabel("排序"))
        filter_row.addWidget(self.sort_filter)
        filter_row.addWidget(self.pending_only)
        filter_row.addWidget(QLabel("搜索"))
        filter_row.addWidget(self.search_edit)
        clear_button = QPushButton("清空")
        clear_button.clicked.connect(lambda: self.search_edit.setText(""))
        filter_row.addWidget(clear_button)
        layout.addLayout(filter_row)

        bottom_panel = QSplitter(Qt.Orientation.Horizontal)
        detail_panel = QWidget()
        detail_layout = QVBoxLayout(detail_panel)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.addWidget(QLabel("预览"))
        detail_layout.addWidget(self.detail)
        log_panel = QWidget()
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.addWidget(QLabel("日志"))
        log_layout.addWidget(self.log)
        bottom_panel.addWidget(detail_panel)
        bottom_panel.addWidget(log_panel)
        bottom_panel.setStretchFactor(0, 1000)
        bottom_panel.setStretchFactor(1, 618)
        bottom_panel.setSizes([1000, 618])

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.tabs)
        splitter.addWidget(bottom_panel)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        self.setCentralWidget(root)

    def path_row(self, label: str, edit: QLineEdit, browse_handler, button_key: str = "") -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addWidget(edit, 1)
        button = QPushButton("浏览")
        button.clicked.connect(browse_handler)
        if button_key == "json":
            self.json_browse_button = button
        elif button_key == "preview":
            self.preview_browse_button = button
        row.addWidget(button)
        return row

    def connect_signals(self) -> None:
        self.type_filter.currentTextChanged.connect(self.refresh_tables)
        self.sort_filter.currentTextChanged.connect(self.refresh_tables)
        self.pending_only.stateChanged.connect(self.refresh_tables)
        self.search_edit.textChanged.connect(self.refresh_tables)
        self.sky_dir_edit.textChanged.connect(self.sync_config_from_fields)
        self.json_edit.textChanged.connect(self.sync_config_from_fields)
        self.preview_edit.textChanged.connect(self.sync_config_from_fields)
        self.tabs.currentChanged.connect(self.update_detail_from_current_table)
        for table in (self.all_table, self.delta_table, self.preview_table):
            table.itemSelectionChanged.connect(self.update_detail_from_current_table)
            table.itemChanged.connect(self.on_table_item_changed)

    def make_table(self) -> QTableWidget:
        table = QTableWidget(0, len(COLUMNS))
        table.setHorizontalHeaderLabels(COLUMNS)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def browse_sky_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择 Steam 光遇目录", self.sky_dir_edit.text())
        if path:
            self.sky_dir_edit.setText(path)
            self.persist_config()

    def browse_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 cosmetic_data.json", self.json_edit.text(), "JSON (*.json)")
        if path:
            self.json_edit.setText(path)
            self.persist_config()

    def browse_preview(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "选择 preview 输出路径", self.preview_edit.text(), "JSON (*.json)")
        if path:
            self.preview_edit.setText(path)
            self.persist_config()

    def save_current_config(self) -> None:
        self.sync_config_from_fields()
        self.persist_config()
        self.info("配置已保存到 gui.config.toml")

    def sync_config_from_fields(self) -> None:
        self.config = AppConfig(self.sky_dir_edit.text().strip(), self.json_edit.text().strip(), self.preview_edit.text().strip())

    def persist_config(self) -> None:
        self.sync_config_from_fields()
        save_config(self.config)

    def analyze(self) -> None:
        if self.analyze_thread is not None:
            return
        try:
            self.persist_config()
            self.start_spinner("分析中")
            if self.analyze_button:
                self.analyze_button.setDisabled(True)
            self.analyze_thread = QThread(self)
            self.analyze_worker = AnalyzeWorker(self.json_edit.text().strip(), self.sky_dir_edit.text().strip())
            self.analyze_worker.moveToThread(self.analyze_thread)
            self.analyze_thread.started.connect(self.analyze_worker.run)
            self.analyze_worker.finished.connect(self.on_analyze_finished)
            self.analyze_worker.failed.connect(self.on_analyze_failed)
            self.analyze_worker.finished.connect(self.analyze_thread.quit)
            self.analyze_worker.failed.connect(self.analyze_thread.quit)
            self.analyze_thread.finished.connect(self.cleanup_analyze_thread)
            self.analyze_thread.start()
        except Exception as exc:
            self.stop_spinner()
            if self.analyze_button:
                self.analyze_button.setDisabled(False)
            self.error("分析失败", exc)

    def on_analyze_finished(self, existing_rows: list[OutfitRow], client_rows: list[OutfitRow], delta_rows: list[OutfitRow], preview_rows: list[OutfitRow]) -> None:
        self.existing_rows = existing_rows
        self.client_rows = client_rows
        self.delta_rows = delta_rows
        self.preview_rows = preview_rows
        self.refresh_tables()
        self.update_status()
        self.stop_spinner()
        if self.analyze_button:
            self.analyze_button.setDisabled(False)
        self.info(f"分析完成：当前 {len(self.existing_rows)} 条，客户端 {len(self.client_rows)} 条，差量 {len(self.delta_rows)} 条。")

    def on_analyze_failed(self, message: str) -> None:
        self.stop_spinner()
        if self.analyze_button:
            self.analyze_button.setDisabled(False)
        self.error("分析失败", RuntimeError(message))

    def cleanup_analyze_thread(self) -> None:
        if self.analyze_worker:
            self.analyze_worker.deleteLater()
        if self.analyze_thread:
            self.analyze_thread.deleteLater()
        self.analyze_worker = None
        self.analyze_thread = None

    def refresh_tables(self) -> None:
        self.populate_table(self.all_table, self.filter_rows(self.existing_rows))
        self.populate_table(self.delta_table, self.filter_rows(self.delta_rows))
        self.preview_rows = merge_rows(self.existing_rows, self.delta_rows)
        self.populate_table(self.preview_table, self.filter_rows(self.preview_rows))
        self.tabs.setTabText(0, f"全部装扮 {len(self.existing_rows)}")
        self.tabs.setTabText(1, f"差量待处理 {len(self.delta_rows)}")
        self.tabs.setTabText(2, f"预览变更 {len(self.preview_rows)}")

    def filter_rows(self, rows: list[OutfitRow]) -> list[OutfitRow]:
        item_type = self.type_filter.currentText()
        keyword = self.search_edit.text().strip().lower()
        pending = self.pending_only.isChecked()
        result = []
        for row in rows:
            if item_type != "全部" and row.type != item_type:
                continue
            if pending and row.name_cn != DEFAULT_CN_NAME:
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
        table.resizeColumnsToContents()
        table.blockSignals(False)

    def collect_delta_rows(self) -> list[OutfitRow]:
        return list(self.delta_rows)

    def export_preview(self) -> None:
        try:
            self.persist_config()
            delta = self.collect_delta_rows()
            preview_rows = merge_rows(self.existing_rows, delta)
            preview_path = Path(self.preview_edit.text().strip())
            write_json(preview_path, rows_to_json(preview_rows))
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
            final_rows = merge_rows(self.existing_rows, delta)
            write_json(json_path, rows_to_json(final_rows))
            self.existing_rows = final_rows
            self.delta_rows = []
            self.refresh_tables()
            self.update_status()
            self.info(f"写入完成，备份文件：{backup}")
        except Exception as exc:
            self.error("写入失败", exc)

    def update_status(self) -> None:
        pending = sum(1 for row in self.delta_rows if row.name_cn == DEFAULT_CN_NAME)
        by_type = count_by_type(self.delta_rows)
        self.status_label.setText(
            f"当前 JSON {len(self.existing_rows)} 条 | 客户端 ID {len(self.client_rows)} 条 | "
            f"差量 {len(self.delta_rows)} 条 | 待定中文名 {pending} 条 | 差量类型 {by_type}"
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
        self.detail.setPlainText(
            "\n".join(
                [
                    f"type: {row.type}",
                    f"id: {row.id}",
                    f"name_cn: {row.name_cn}",
                    f"name_en: {row.name_en}",
                    f"internal_name: {row.internal_name}",
                    f"icon: {row.icon}",
                    f"mesh: {row.mesh}",
                    f"season: {row.season}",
                    f"npc_names: {row.npc_names}",
                    "",
                    "Localizable 候选名（仅参考，不自动写入）:",
                    row.localized_candidates or "(无)",
                ]
            )
        )

    def info(self, message: str) -> None:
        self.log.appendPlainText(message)

    def error(self, title: str, exc: Exception) -> None:
        message = f"{title}: {exc}"
        self.log.appendPlainText(message)
        QMessageBox.critical(self, title, str(exc))

    def start_spinner(self, prefix: str) -> None:
        self.spinner_prefix = prefix
        self.spinner_index = 0
        self.spinner_timer.start()
        self.tick_spinner()

    def stop_spinner(self) -> None:
        self.spinner_timer.stop()
        self.spinner_prefix = ""

    def tick_spinner(self) -> None:
        frames = ["|", "/", "-", "\\"]
        frame = frames[self.spinner_index % len(frames)]
        self.spinner_index += 1
        self.status_label.setText(f"{self.spinner_prefix} {frame}  正在读取和分析客户端资源，请稍等...")


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
