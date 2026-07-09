# 本文件负责帮助和关于弹窗的结构化展示。
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget


@dataclass
class AboutContext:
    project_dir: Path
    ui_dir: Path
    runtime_config: str


def show_help_window(parent: QWidget) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("📘 帮助")
    dialog.resize(980, 720)
    layout = QVBoxLayout(dialog)
    tabs = QTabWidget()
    tabs.addTab(
        make_info_tab(
            [
                ("🌌 工具用途", "扫描 Steam 版《光·遇》客户端资源，对比正式 cosmetic_data.json，找出缺失装扮条目，辅助整理中文名、英文名、图片预览和 3D mesh 预览。"),
                ("🧾 基本流程", "先确认 Steam 光遇路径和 JSON 路径，然后选择部分分析或全量分析。整理差量表格中的名称后，可以导出预览 JSON，确认无误再写入正式 JSON。"),
            ]
        ),
        "🌌 用途",
    )
    tabs.addTab(
        make_info_tab(
            [
                ("🏠 初始状态", "只读取当前正式 JSON。不会生成客户端差量，不查找临时缓存图片。适合只查看现有数据。"),
                ("🧩 部分分析", "读取客户端文本条目并计算差量。图片预览只查正式 assets/cosmetic/image，不批量生成 ui/cache/images。适合快速查看缺失条目，开销较小。"),
                ("🔎 全量分析", "读取客户端文本条目并计算差量，同时尝试把可解析的客户端 icon 批量生成到 ui/cache/images。适合需要补图或查看更多预览时使用。"),
                ("🟢 状态颜色", "绿色按钮表示当前状态。黑色按钮表示可切换的其他状态。黄色按钮表示正在分析或切换中。运行中会禁用状态按钮、缓存勾选框和列表点击，避免 UI 卡顿或状态错乱。"),
            ]
        ),
        "🔁 状态机",
    )
    tabs.addTab(
        make_info_tab(
            [
                ("🧩 部分分析结果使用缓存", "勾选后，部分分析会优先读取 ui/cache/analysis 里的客户端分析结果。关闭后会重新读取客户端资源。"),
                ("🔎 全量分析结果使用缓存", "勾选后，全量分析会优先读取 ui/cache/analysis，并且差量图片生成会复用已有 ui/cache/images。关闭后会重新分析并尽量重新生成差量图片。"),
                ("🎞️ 3D 渲染图片使用缓存", "勾选后，3D 预览会优先使用 ui/cache/mesh 里的渲染结果。关闭或点击预览窗口里的重新渲染按钮时，会重新导出/渲染。"),
                ("🧹 清理缓存", "缓存菜单里可以清空全部分析缓存或全部 3D 渲染缓存。清理前会确认，且只允许清理 ui/cache 范围内的目录。"),
            ]
        ),
        "💾 缓存",
    )
    tabs.addTab(
        make_info_tab(
            [
                ("📝 只看待定中文名", "只显示 name_cn 仍为“【待定-待人工整理】”的条目，用来集中处理还没整理中文名的数据。"),
                ("🖼️ 仅显示有 icon 的条目", "只显示能找到或能生成 icon 预览的条目。很多 CharSkyNPC_* 或 NPC_* 条目本来就没有标准衣柜 icon，关闭这个筛选可以看到更多客户端内部条目。"),
                ("↕️ 显示和导出排序", "排序下拉框同时影响表格显示和导出的 JSON。由于正式 JSON 顶层按 body/hair/mask 等 type 分组，导出时会在每个 type 数组内部尊重当前排序。"),
                ("🔍 搜索", "按 id、中文名、英文名、internal_name、icon、mesh、season 做文本过滤。"),
            ]
        ),
        "🔍 筛选",
    )
    tabs.addTab(
        make_info_tab(
            [
                ("🖼️ 图片", "复制该行图片路径；找不到图片时复制未找到原因。"),
                ("🧾 JSON", "复制该行完整 JSON 信息。"),
                ("🧊 3D", "后台渲染灰色和彩色 3D 预览图。"),
                ("🧡 Blender", "导出 OBJ 并在 Blender 中打开模型。"),
                ("📜 日志", "GUI 日志、Python console 和磁盘日志统一走同一套日志系统。日志配置只在 ui/config/gui.config.toml 的 [log] 块中修改。level 可选 silent/error/warn/info/debug。"),
            ]
        ),
        "⚙️ 操作",
    )
    layout.addWidget(tabs, 1)
    layout.addLayout(dialog_button_row(dialog))
    dialog.exec()


def show_about_window(parent: QWidget, context: AboutContext) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("ℹ️ 关于")
    dialog.resize(980, 720)
    layout = QVBoxLayout(dialog)
    tabs = QTabWidget()
    tabs.addTab(
        make_info_tab(
            [
                ("📦 项目目录", str(context.project_dir)),
                ("🖥️ UI 目录", str(context.ui_dir)),
                ("📄 metadata.toml", read_text(context.project_dir / "metadata.toml").strip()),
            ]
        ),
        "📦 项目",
    )
    tabs.addTab(make_plain_text_tab(context.runtime_config), "🧭 运行状态")
    tabs.addTab(make_plain_text_tab(read_text(context.project_dir / "metadata.toml")), "📄 metadata")
    tabs.addTab(make_plain_text_tab(read_text(context.ui_dir / "config" / "gui.config.toml")), "⚙️ gui.config")
    layout.addWidget(tabs, 1)
    layout.addLayout(dialog_button_row(dialog))
    dialog.exec()


def make_info_tab(sections: list[tuple[str, str]]) -> QWidget:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setSpacing(10)
    for title, body in sections:
        box = QGroupBox(title)
        box_layout = QVBoxLayout(box)
        label = QLabel(body)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setStyleSheet("QLabel { line-height: 1.35; }")
        box_layout.addWidget(label)
        layout.addWidget(box)
    layout.addStretch(1)
    scroll.setWidget(panel)
    return scroll


def make_plain_text_tab(text: str) -> QWidget:
    editor = QPlainTextEdit()
    editor.setReadOnly(True)
    editor.setPlainText(text)
    return editor


def dialog_button_row(dialog: QDialog) -> QHBoxLayout:
    close_button = QPushButton("✅ 关闭")
    close_button.clicked.connect(dialog.accept)
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(close_button)
    return row


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception as exc:
        return f"读取失败：{path}\n{exc}"

