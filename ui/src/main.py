#!/usr/bin/env python
# 本文件负责 PyQt 图形界面、菜单、表格、预览和用户操作入口。
from __future__ import annotations

import sys
import signal
from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QThread, QTimer, Qt
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QDialog,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from config.app_settings import APP_VERSION, load_config
from models.table_columns import COLUMNS, COLUMN_LABELS
from models.cosmetic_model import OUTFIT_TYPES, OutfitRow
from services.cache_actions import CacheMixin
from services.app_identity import apply_app_identity, apply_window_icon
from services.image_export import ImageExportMixin, ImageExportWorker
from services.app_logging import LogMixin
from services.app_menu import MenuMixin
from services.mesh_preview import PreviewMixin
from services.path_config import PathMixin
from services.app_state import StateMixin
from services.table_view import TableMixin
from services.mesh_worker import MeshWorker
from services.app_theme import ThemeMixin


class MainWindow(
    LogMixin,
    MenuMixin,
    PathMixin,
    CacheMixin,
    StateMixin,
    PreviewMixin,
    TableMixin,
    ImageExportMixin,
    ThemeMixin,
    QMainWindow,
):
    def __init__(self) -> None:
        startup_started = perf_counter()
        super().__init__()
        self.setWindowTitle("🪽 Sky Cosmetic JSON Tool")
        self.resize(1600, 900)
        self.config = load_config()
        self.existing_rows: list[OutfitRow] = []
        self.client_rows: list[OutfitRow] = []
        self.delta_rows: list[OutfitRow] = []
        self.preview_rows: list[OutfitRow] = []
        self.metadata_recovery_by_key: dict[str, dict] = {}
        self.analyze_thread: QThread | None = None
        self.analyze_worker: AnalyzeWorker | None = None
        self.image_export_thread: QThread | None = None
        self.image_export_worker: ImageExportWorker | None = None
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
        self.mesh_preview_pending_modes: list[str] = []
        self.mesh_preview_row: OutfitRow | None = None
        self.mesh_preview_render_row: OutfitRow | None = None
        self.mesh_preview_variants: dict[str, str] = {}
        self.mesh_preview_candidates: list[dict] = []
        self.mesh_preview_active_candidate: dict | None = None
        self.mesh_preview_role = "main"
        self.mesh_preview_role_combo: QComboBox | None = None
        self.mesh_preview_mesh_label: QLabel | None = None
        self.mesh_preview_open_button: QPushButton | None = None
        self.mesh_preview_help_button: QPushButton | None = None
        self.mesh_preview_help_group: QGroupBox | None = None
        self.mesh_preview_help_label: QLabel | None = None
        self.mesh_preview_candidate_combo: QComboBox | None = None
        self.mesh_preview_candidate_details: QLabel | None = None
        self.mesh_preview_candidate_button: QPushButton | None = None
        self.mesh_preview_apply_candidate_button: QPushButton | None = None
        self.initial_button: QPushButton | None = None
        self.partial_analyze_button: QPushButton | None = None
        self.full_analyze_button: QPushButton | None = None
        self.initial_action: QAction | None = None
        self.partial_action: QAction | None = None
        self.full_action: QAction | None = None
        self.auto_apply_preview_draft_action: QAction | None = None
        self.auto_export_missing_mesh_json_action: QAction | None = None
        self.copy_missing_mesh_json_action: QAction | None = None
        self.export_selected_image_action: QAction | None = None
        self.export_delta_image_action: QAction | None = None
        self.write_delta_images_action: QAction | None = None
        self.fill_formal_images_action: QAction | None = None
        self.path_config_button: QPushButton | None = None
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
        self.draft_existing_update_keys: set[tuple[str, str]] = set()
        self.table_sort_cache: dict[tuple, list[OutfitRow]] = {}
        self.table_dirty_tabs: set[int] = {0, 1, 2}
        self.table_refresh_pending = False
        self.table_refresh_invalidate = False
        self.table_refresh_active = False
        self.table_refresh_restart_requested = False
        self.table_refresh_thread: QThread | None = None
        self.table_refresh_worker: object | None = None
        self.table_refresh_generation = 0
        self.table_refresh_chunk_size = 48
        self.table_refresh_chunk_rows: list[OutfitRow] = []
        self.table_refresh_chunk_index = 0
        self.table_refresh_reason = "刷新"
        self.table_refresh_spinner_index = 0
        self.table_refresh_started_at = 0.0
        self.table_refresh_worker_started_at = 0.0
        self.table_refresh_populate_started_at = 0.0
        self.analysis_started_at = 0.0
        self.image_export_started_at = 0.0
        self.mesh_action_started_at: dict[str, float] = {}
        self.log_file_path: Path | None = None
        self.setup_log_console()
        self.spinner_timer = QTimer(self)
        self.spinner_timer.setInterval(120)
        self.spinner_timer.timeout.connect(self.tick_spinner)
        self.table_refresh_timer = QTimer(self)
        self.table_refresh_timer.setInterval(120)
        self.table_refresh_timer.timeout.connect(self.tick_table_refresh_spinner)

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
        self.footer_status_label = QLabel("✅ 空闲")
        self.footer_version_label = QLabel(f"Sky Cosmetic JSON Tool {APP_VERSION}")
        self.type_filter = QComboBox()
        self.type_filter.addItems(["全部", *OUTFIT_TYPES])
        self.type_filter.setMinimumWidth(110)
        self.sort_field_filter = QComboBox()
        for column in COLUMNS:
            self.sort_field_filter.addItem(COLUMN_LABELS.get(column, column), column)
        self.sort_field_filter.setCurrentIndex(COLUMNS.index("id"))
        self.sort_field_filter.setMinimumWidth(150)
        self.sort_order_button = QPushButton()
        self.sort_order_button.setProperty("sort_order", "asc")
        self.sort_order_button.setMinimumWidth(104)
        self.sort_status_label = QLabel("✅ 空闲")
        self.pending_only = QCheckBox("📝 只看【待标】")
        self.icon_only = QCheckBox("🖼️ 仅显示有 icon 的条目")
        self.icon_only.setChecked(True)
        self.auto_apply_preview_draft = QCheckBox("📥 分析后自动套用预览草稿")
        self.auto_apply_preview_draft.setToolTip("部分分析/全量分析完成后，自动用 preview JSON 里的 name_cn/name_en 覆盖同 type+id 的行。")
        self.auto_apply_preview_draft.setChecked(self.config.auto_apply_preview_draft)
        self.auto_export_missing_mesh_json = QCheckBox("🧊 分析后导出缺失 mesh JSON")
        self.auto_export_missing_mesh_json.setToolTip("部分分析/全量分析完成后，自动导出 mesh 为空的条目到 ui/cache/missing_mesh。")
        self.auto_export_missing_mesh_json.setChecked(self.config.auto_export_missing_mesh_json)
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
        self.all_stats_count_label = QLabel("📊 当前显示 -")
        self.delta_stats_count_label = QLabel("📊 当前显示 -")
        self.preview_stats_count_label = QLabel("📊 当前显示 -")
        self.all_stats_image_label = QLabel("🖼️ Icon 来源：-")
        self.delta_stats_image_label = QLabel("🖼️ Icon 来源：-")
        self.preview_stats_image_label = QLabel("🖼️ Icon 来源：-")
        self.all_copy_stats_button = QPushButton("📋 复制统计 JSON")
        self.delta_copy_stats_button = QPushButton("📋 复制统计 JSON")
        self.preview_copy_stats_button = QPushButton("📋 复制统计 JSON")
        for button in (self.all_copy_stats_button, self.delta_copy_stats_button, self.preview_copy_stats_button):
            button.setToolTip("复制当前 tab 的显示数量、字段缺失和 Icon 来源统计。")
            button.clicked.connect(self.copy_current_stats_json)
        self.tabs.addTab(
            self.table_page(self.all_stats_count_label, self.all_stats_image_label, self.all_copy_stats_button, self.all_table),
            "📚 全部装扮 0",
        )
        self.tabs.addTab(
            self.table_page(
                self.delta_stats_count_label,
                self.delta_stats_image_label,
                self.delta_copy_stats_button,
                self.delta_table,
            ),
            "🧩 差量待处理 0",
        )
        self.tabs.addTab(
            self.table_page(
                self.preview_stats_count_label,
                self.preview_stats_image_label,
                self.preview_copy_stats_button,
                self.preview_table,
            ),
            "👁️ 预览变更 0",
        )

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
        self.update_sort_order_button()
        self.build_ui()
        self.build_menu()
        self.connect_signals()
        self.initialize_file_logging()
        self.load_existing_json()
        self.debug_timing("GUI 启动初始化", startup_started, show_footer=True, rows=len(self.existing_rows))

    def build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)

        state_row = QHBoxLayout()
        path_group = QGroupBox("📁 路径")
        path_layout = QHBoxLayout(path_group)
        path_layout.setContentsMargins(8, 4, 8, 4)
        self.path_config_button = QPushButton("⚙️ 路径设置")
        self.path_config_button.setToolTip("打开路径配置窗口。当前只支持修改 Steam 光遇路径和 Blender 路径。")
        self.path_config_button.clicked.connect(self.show_path_config_dialog)
        path_layout.addWidget(self.path_config_button)
        state_row.addWidget(path_group)
        state_row.addSpacing(14)

        status_group = QGroupBox("🔄 状态切换")
        status_layout = QHBoxLayout(status_group)
        status_layout.setContentsMargins(8, 4, 8, 4)
        self.initial_button = QPushButton("🏠 初始状态")
        self.initial_button.setToolTip("只读取当前 JSON，不显示客户端差量和临时缓存 Icon。")
        self.initial_button.clicked.connect(self.enter_initial_state)
        status_layout.addWidget(self.initial_button)
        self.partial_analyze_button = QPushButton("🧩 部分分析")
        self.partial_analyze_button.setToolTip("只分析文本条目和正式 assets JSON；Icon 预览只查正式 assets/cosmetic/image。")
        self.partial_analyze_button.clicked.connect(self.partial_analyze)
        status_layout.addWidget(self.partial_analyze_button)
        self.full_analyze_button = QPushButton("🔎 全量分析")
        self.full_analyze_button.setToolTip("分析文本条目，并把可解析的客户端差量 Icon 批量生成到 ui/cache/images。")
        self.full_analyze_button.clicked.connect(self.full_analyze)
        status_layout.addWidget(self.full_analyze_button)
        state_row.addWidget(status_group)
        state_row.addSpacing(14)

        cache_group = QGroupBox("💾 缓存")
        cache_layout = QHBoxLayout(cache_group)
        cache_layout.setContentsMargins(8, 4, 8, 4)
        cache_layout.addWidget(self.partial_cache_enabled)
        cache_layout.addWidget(self.full_cache_enabled)
        cache_layout.addWidget(self.mesh_cache_enabled)
        state_row.addWidget(cache_group)

        json_group = QGroupBox("🧾 JSON 草稿")
        json_layout = QHBoxLayout(json_group)
        json_layout.setContentsMargins(8, 4, 8, 4)
        json_layout.addWidget(self.auto_apply_preview_draft)
        state_row.addWidget(json_group)
        state_row.addStretch(1)
        layout.addLayout(state_row)

        layout.addWidget(self.status_label)

        tools_row = QHBoxLayout()
        sort_group = QGroupBox("↕️ 排序")
        sort_layout = QHBoxLayout(sort_group)
        sort_layout.setContentsMargins(8, 4, 8, 4)
        sort_layout.addWidget(QLabel("字段"))
        sort_layout.addWidget(self.sort_field_filter)
        sort_layout.addWidget(self.sort_order_button)
        sort_layout.addWidget(QLabel("状态"))
        sort_layout.addWidget(self.sort_status_label)
        tools_row.addWidget(sort_group)

        filter_group = QGroupBox("🔍 筛选")
        filter_layout = QHBoxLayout(filter_group)
        filter_layout.setContentsMargins(8, 4, 8, 4)
        filter_layout.addWidget(QLabel("显示类型"))
        filter_layout.addWidget(self.type_filter)
        filter_layout.addWidget(self.pending_only)
        filter_layout.addWidget(self.icon_only)
        filter_layout.addWidget(QLabel("搜索"))
        filter_layout.addWidget(self.search_edit, 1)
        clear_button = QPushButton("🧹 清空")
        clear_button.clicked.connect(lambda: self.search_edit.setText(""))
        filter_layout.addWidget(clear_button)
        tools_row.addWidget(filter_group, 1)
        layout.addLayout(tools_row)

        bottom_panel = QSplitter(Qt.Orientation.Horizontal)
        image_panel = QWidget()
        image_layout = QVBoxLayout(image_panel)
        image_layout.setContentsMargins(0, 0, 0, 0)
        image_header = QHBoxLayout()
        image_header.addWidget(QLabel("🖼️ Icon 预览"))
        image_header.addStretch(1)
        copy_image_path_button = QPushButton("📋 复制 Icon 路径")
        copy_image_path_button.setToolTip("复制当前预览 Icon 的文件路径；没有 Icon 时复制未找到原因。")
        copy_image_path_button.clicked.connect(self.copy_current_image_path)
        image_header.addWidget(copy_image_path_button)
        copy_image_pixels_button = QPushButton("🖼️ 复制 Icon 本身")
        copy_image_pixels_button.setToolTip("把当前预览 Icon 作为位图复制到系统剪贴板。")
        copy_image_pixels_button.clicked.connect(self.copy_current_image_pixels)
        image_header.addWidget(copy_image_pixels_button)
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
        self.setup_status_bar()

    def table_page(
        self,
        count_label: QLabel,
        image_label: QLabel,
        copy_button: QPushButton,
        table: QTableWidget,
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        stats_group = QGroupBox("📊 统计")
        stats_group_layout = QHBoxLayout(stats_group)
        stats_group_layout.setContentsMargins(8, 4, 8, 4)
        count_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        image_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        stats_group_layout.addWidget(count_label)
        stats_group_layout.addSpacing(12)
        stats_group_layout.addWidget(image_label)
        stats_group_layout.addStretch(1)
        stats_group_layout.addWidget(copy_button)
        layout.addWidget(stats_group)
        layout.addWidget(table, 1)
        return page

    def setup_status_bar(self) -> None:
        self.footer_status_label.setText("✅ 空闲")
        self.footer_status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.footer_version_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.statusBar().addWidget(self.footer_status_label, 1)
        self.statusBar().addPermanentWidget(self.footer_version_label)

    def closeEvent(self, event) -> None:
        self.cancel_table_refresh()
        super().closeEvent(event)

def main() -> int:
    app = QApplication(sys.argv)
    icon = apply_app_identity(app)
    window = MainWindow()
    apply_window_icon(window, icon)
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
