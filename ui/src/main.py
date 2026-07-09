#!/usr/bin/env python
# 本文件负责 PyQt 图形界面、菜单、表格、预览和用户操作入口。
from __future__ import annotations

import sys
import signal
from pathlib import Path

from PyQt6.QtCore import QThread, QTimer, Qt
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QDialog,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import load_config
from models.cosmetic import OUTFIT_TYPES, OutfitRow
from services.cache import CacheMixin
from services.log import LogMixin
from services.menu import MenuMixin
from services.preview import PreviewMixin
from services.path import PathMixin
from services.state import StateMixin
from services.table import TableMixin
from services.task import MeshWorker
from services.theme import ThemeMixin


class MainWindow(LogMixin, MenuMixin, PathMixin, CacheMixin, StateMixin, PreviewMixin, TableMixin, ThemeMixin, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("🪽 Sky Cosmetic JSON Tool")
        self.resize(1600, 900)
        self.config = load_config()
        self.existing_rows: list[OutfitRow] = []
        self.client_rows: list[OutfitRow] = []
        self.delta_rows: list[OutfitRow] = []
        self.preview_rows: list[OutfitRow] = []
        self.analyze_thread: QThread | None = None
        self.analyze_worker: AnalyzeWorker | None = None
        self.mesh_thread: QThread | None = None
        self.mesh_worker: MeshWorker | None = None
        self.mesh_preview_threads: dict[str, QThread] = {}
        self.mesh_preview_workers: dict[str, MeshWorker] = {}
        self.mesh_dialog: QDialog | None = None
        self.mesh_dialog_status: QLabel | None = None
        self.mesh_dialog_image: QLabel | None = None
        self.mesh_preview_status_labels: dict[str, QLabel] = {}
        self.mesh_preview_image_labels: dict[str, QLabel] = {}
        self.mesh_preview_buttons: dict[str, QPushButton] = {}
        self.mesh_preview_running: set[str] = set()
        self.mesh_preview_row: OutfitRow | None = None
        self.initial_button: QPushButton | None = None
        self.partial_analyze_button: QPushButton | None = None
        self.full_analyze_button: QPushButton | None = None
        self.initial_action: QAction | None = None
        self.partial_action: QAction | None = None
        self.full_action: QAction | None = None
        self.is_transitioning = False
        self.current_analysis_mode = "initial"
        self.last_analysis_label = "初始"
        self.last_analysis_seconds: float | None = None
        self.exiting = False
        self.spinner_index = 0
        self.spinner_prefix = ""
        self.progress_stage = ""
        self.progress_current = 0
        self.progress_total = 0
        self.reported_image_failures: set[str] = set()
        self.icon_available_keys: set[str] = set()
        self.log_file_path: Path | None = None
        self.setup_log_console()
        self.spinner_timer = QTimer(self)
        self.spinner_timer.setInterval(120)
        self.spinner_timer.timeout.connect(self.tick_spinner)

        self.sky_dir_edit = QLineEdit(self.config.sky_dir)
        self.blender_path_edit = QLineEdit(self.config.blender_path)
        self.json_edit = QLineEdit(self.config.cosmetic_json)
        self.preview_edit = QLineEdit(self.config.preview_json)
        self.image_dir_edit = QLineEdit(self.config.cosmetic_image_dir)
        self.preview_image_dir_edit = QLineEdit(self.config.preview_image_dir)
        self.json_browse_button: QPushButton | None = None
        self.preview_browse_button: QPushButton | None = None
        self.image_browse_button: QPushButton | None = None
        self.preview_image_browse_button: QPushButton | None = None
        self.status_label = QLabel("📊 未分析")
        self.type_filter = QComboBox()
        self.type_filter.addItems(["全部", *OUTFIT_TYPES])
        self.type_filter.setMinimumWidth(110)
        self.sort_filter = QComboBox()
        self.sort_filter.addItems(["ID 升序", "ID 降序", "internal_name 升序", "internal_name 降序"])
        self.sort_filter.setMinimumWidth(180)
        self.pending_only = QCheckBox("📝 只看待定中文名")
        self.icon_only = QCheckBox("🖼️ 仅显示有 icon 的条目")
        self.icon_only.setChecked(True)
        self.partial_cache_enabled = QCheckBox("🧩 部分分析结果使用缓存")
        self.partial_cache_enabled.setChecked(self.config.partial_cache_enabled)
        self.full_cache_enabled = QCheckBox("🔎 全量分析结果使用缓存")
        self.full_cache_enabled.setChecked(self.config.full_cache_enabled)
        self.mesh_cache_enabled = QCheckBox("🎞️ 3D 渲染图片使用缓存")
        self.mesh_cache_enabled.setChecked(self.config.mesh_cache_enabled)
        self.partial_cache_action: QAction | None = None
        self.full_cache_action: QAction | None = None
        self.mesh_cache_action: QAction | None = None
        self.theme_mode = self.config.theme_mode
        self.theme_action_group: QActionGroup | None = None
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔍 搜索 id / 名称 / internal_name")

        self.tabs = QTabWidget()
        self.all_table = self.make_table()
        self.delta_table = self.make_table()
        self.preview_table = self.make_table()
        self.tabs.addTab(self.all_table, "📚 全部装扮 0")
        self.tabs.addTab(self.delta_table, "🧩 差量待处理 0")
        self.tabs.addTab(self.preview_table, "👁️ 预览变更 0")

        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("选中一行后显示详情和 Localizable 候选。")
        self.image_preview = QLabel("🖱️ 未选择装扮")
        self.image_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_preview.setMinimumHeight(180)
        self.image_preview.setStyleSheet("QLabel { border: 1px solid #777; background: #262626; color: #ddd; }")
        self.current_image_path: Path | None = None
        self.current_image_reason = ""
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)

        self.apply_style()
        self.build_ui()
        self.build_menu()
        self.connect_signals()
        self.initialize_file_logging()
        self.load_existing_json()

    def build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        layout.addLayout(self.path_row("🎮 Steam 光遇路径", self.sky_dir_edit, self.browse_sky_dir))
        layout.addLayout(self.path_row("🎛️ Blender 路径", self.blender_path_edit, self.browse_blender_path))
        layout.addLayout(self.path_row("🧾 cosmetic_data.json", self.json_edit, self.browse_json, "json"))
        layout.addLayout(self.path_row("👁️ preview 输出路径", self.preview_edit, self.browse_preview, "preview"))
        layout.addLayout(self.path_row("🖼️ 图片资源路径", self.image_dir_edit, self.browse_image_dir, "image"))
        layout.addLayout(self.path_row("🧪 预览图片路径", self.preview_image_dir_edit, self.browse_preview_image_dir, "preview_image"))

        # 暂时 disabled：这四个路径固定使用配置里的相对路径，先不允许在 GUI 里修改。
        self.json_edit.setDisabled(True)
        self.preview_edit.setDisabled(True)
        self.image_dir_edit.setDisabled(True)
        self.preview_image_dir_edit.setDisabled(True)
        if self.json_browse_button:
            self.json_browse_button.setDisabled(True)
        if self.preview_browse_button:
            self.preview_browse_button.setDisabled(True)
        if self.image_browse_button:
            self.image_browse_button.setDisabled(True)
        if self.preview_image_browse_button:
            self.preview_image_browse_button.setDisabled(True)

        state_row = QHBoxLayout()
        self.initial_button = QPushButton("🏠 初始状态")
        self.initial_button.setToolTip("只读取当前 JSON，不显示客户端差量和临时缓存图片。")
        self.initial_button.clicked.connect(self.enter_initial_state)
        state_row.addWidget(self.initial_button)
        self.partial_analyze_button = QPushButton("🧩 部分分析")
        self.partial_analyze_button.setToolTip("只分析文本条目和正式 assets JSON；图片预览只查正式 assets/cosmetic/image。")
        self.partial_analyze_button.clicked.connect(self.partial_analyze)
        state_row.addWidget(self.partial_analyze_button)
        self.full_analyze_button = QPushButton("🔎 全量分析")
        self.full_analyze_button.setToolTip("分析文本条目，并把可解析的客户端差量图片批量生成到 ui/cache/images。")
        self.full_analyze_button.clicked.connect(self.full_analyze)
        state_row.addWidget(self.full_analyze_button)
        state_row.addSpacing(14)
        state_row.addWidget(QLabel("💾 缓存"))
        state_row.addWidget(self.partial_cache_enabled)
        state_row.addWidget(self.full_cache_enabled)
        state_row.addWidget(self.mesh_cache_enabled)
        state_row.addStretch(1)
        layout.addLayout(state_row)

        layout.addWidget(self.status_label)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("🏷️ type"))
        filter_row.addWidget(self.type_filter)
        filter_row.addWidget(QLabel("↕️ 显示和导出排序"))
        filter_row.addWidget(self.sort_filter)
        filter_row.addWidget(self.pending_only)
        filter_row.addWidget(self.icon_only)
        filter_row.addWidget(QLabel("🔍 搜索"))
        filter_row.addWidget(self.search_edit)
        clear_button = QPushButton("🧹 清空")
        clear_button.clicked.connect(lambda: self.search_edit.setText(""))
        filter_row.addWidget(clear_button)
        layout.addLayout(filter_row)

        bottom_panel = QSplitter(Qt.Orientation.Horizontal)
        image_panel = QWidget()
        image_layout = QVBoxLayout(image_panel)
        image_layout.setContentsMargins(0, 0, 0, 0)
        image_header = QHBoxLayout()
        image_header.addWidget(QLabel("🖼️ 图片预览"))
        image_header.addStretch(1)
        copy_image_button = QPushButton("📋 复制图片信息到剪贴板")
        copy_image_button.clicked.connect(self.copy_current_image)
        image_header.addWidget(copy_image_button)
        image_layout.addLayout(image_header)
        image_layout.addWidget(self.image_preview, 1)
        info_panel = QWidget()
        info_layout = QVBoxLayout(info_panel)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_header = QHBoxLayout()
        info_header.addWidget(QLabel("🧾 JSON 信息"))
        info_header.addStretch(1)
        copy_info_button = QPushButton("📋 复制 JSON 信息到剪贴板")
        copy_info_button.clicked.connect(self.copy_current_info)
        info_header.addWidget(copy_info_button)
        info_layout.addLayout(info_header)
        info_layout.addWidget(self.detail, 1)
        log_panel = QWidget()
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.addWidget(QLabel("📜 日志"))
        log_layout.addWidget(self.log)
        bottom_panel.addWidget(image_panel)
        bottom_panel.addWidget(info_panel)
        bottom_panel.addWidget(log_panel)
        bottom_panel.setStretchFactor(0, 382)
        bottom_panel.setStretchFactor(1, 618)
        bottom_panel.setStretchFactor(2, 1000)
        bottom_panel.setSizes([382, 618, 1000])

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.tabs)
        splitter.addWidget(bottom_panel)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        self.setCentralWidget(root)

def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()

    signal_timer = QTimer()
    signal_timer.setInterval(200)
    signal_timer.timeout.connect(lambda: None)
    signal_timer.start()

    def handle_sigint(_signum, _frame) -> None:
        QTimer.singleShot(0, lambda: window.request_graceful_exit("收到 Ctrl+C 中断信号"))

    signal.signal(signal.SIGINT, handle_sigint)
    try:
        return app.exec()
    finally:
        signal_timer.stop()
        window.log_message("✅ GUI 已退出。", "success")


if __name__ == "__main__":
    raise SystemExit(main())
