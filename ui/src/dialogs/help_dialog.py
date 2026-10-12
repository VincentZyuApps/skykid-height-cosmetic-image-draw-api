# 本文件负责帮助和关于弹窗的结构化展示。
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


@dataclass
class AboutContext:
    project_dir: Path
    ui_dir: Path
    runtime_config: str
    app_version: str = ""
    path_items: list[tuple[str, Path | None]] = field(default_factory=list)
    cache_items: list[tuple[str, Path | None]] = field(default_factory=list)
    data_items: list[tuple[str, str]] = field(default_factory=list)
    config_items: list[tuple[str, str]] = field(default_factory=list)


def show_help_window(parent: QWidget) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("📘 帮助中心")
    dialog.resize(1080, 760)
    layout = QVBoxLayout(dialog)
    tabs = QTabWidget()
    tabs.addTab(make_info_tab(workflow_sections()), "🚀 工作流")
    tabs.addTab(make_info_tab(icon_sections()), "🖼️ Icon")
    tabs.addTab(make_info_tab(mesh_sections()), "🧊 Mesh / 3D")
    tabs.addTab(make_info_tab(cache_sections()), "💾 Cache")
    tabs.addTab(make_info_tab(table_sections()), "📊 表格")
    tabs.addTab(make_info_tab(troubleshooting_sections()), "🧯 排错")
    layout.addWidget(tabs, 1)
    layout.addLayout(dialog_button_row(dialog))
    dialog.exec()


def show_about_window(parent: QWidget, context: AboutContext) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("ℹ️ 关于 Sky Cosmetic JSON Tool")
    dialog.resize(1040, 760)
    layout = QVBoxLayout(dialog)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    panel = QWidget()
    panel_layout = QVBoxLayout(panel)
    panel_layout.setSpacing(10)
    panel_layout.addWidget(make_lines_group("🪽 应用信息", about_app_lines(context)))
    panel_layout.addWidget(make_lines_group("📁 路径状态", path_status_lines(context.path_items)))
    panel_layout.addWidget(make_lines_group("💾 缓存状态", path_status_lines(context.cache_items)))
    panel_layout.addWidget(make_lines_group("🧩 当前数据", data_status_lines(context)))
    panel_layout.addWidget(make_lines_group("🧊 Mesh 语义", mesh_about_lines()))
    panel_layout.addWidget(make_lines_group("🛠️ 维护提示", maintenance_lines()))
    panel_layout.addWidget(make_plain_group("🧭 运行配置快照", context.runtime_config, 150))
    panel_layout.addWidget(make_plain_group("📄 pyproject.toml", read_text(context.project_dir / "pyproject.toml"), 120))
    panel_layout.addWidget(make_plain_group("⚙️ gui.config.toml", read_text(context.ui_dir / "config" / "gui.config.toml"), 170))
    panel_layout.addStretch(1)
    scroll.setWidget(panel)
    layout.addWidget(scroll, 1)
    layout.addLayout(dialog_button_row(dialog))
    dialog.exec()


def workflow_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "🌌 工具定位",
            [
                "🪽 扫描 Steam 版《光·遇》客户端资源，对比正式 cosmetic_data.json，辅助整理装扮名称、Icon 和 3D mesh。",
                "🧾 当前 GUI 是整理工作台，不是最终展示服务；正式 JSON 和正式 Icon 仍然是对外输出的核心资产。",
                "🧪 预览 JSON 和 ui/cache 目录用于试错，适合在写入正式文件前反复检查。",
            ],
        ),
        (
            "🏠 初始状态",
            [
                "📖 只读取当前正式 JSON，不分析客户端差量，也不查找 ui/cache/images 的临时 Icon。",
                "👀 适合快速查看正式数据，或者确认刚写入的 JSON 是否能被 GUI 正常读取。",
                "🧊 初始状态下点击 3D 仍会尝试用当前行已有字段渲染，不会主动批量生成差量数据。",
            ],
        ),
        (
            "🧩 部分分析",
            [
                "⚡ 读取客户端文本条目并计算差量，速度比全量分析更轻。",
                "🖼️ Icon 预览只查正式 assets/cosmetic/image，不批量生成 ui/cache/images。",
                "🧊 只按已有 ID、internal_name、Icon 或 mesh 做确定性关联，不扫描全部 mesh 和 Icon。",
            ],
        ),
        (
            "🔎 全量分析",
            [
                "🧭 在部分分析的基础上，额外尝试把可解析的客户端差量 Icon 生成到 ui/cache/images。",
                "🗂️ 只把客户端全部 mesh 的名称、基础名和路径载入 MeshCatalog，不解析 3D 顶点。",
                "🔎 对仍缺关键字段的正式条目执行同类型全量 Icon 轮廓匹配，不再依赖中文关键词触发。",
                "✅ 严格匹配只更新当前 GUI 内存和预览数据，不会在后台直接改写正式 JSON。",
                "💾 勾选全量缓存时，会复用已有分析缓存和已生成的临时 Icon。",
                "📊 分析完成后会刷新表格、统计、缺失 mesh JSON、metadata recovery cache 和左下角状态。",
                "🎨 顶部“界面主题”按钮按黑夜、白天、跟随系统循环切换，并与菜单栏“界面”选项和配置文件双向同步。",
            ],
        ),
        (
            "📥 预览草稿",
            [
                "🧾 勾选“分析后自动套用预览草稿”后，分析完成会读取 preview JSON。",
                "✍️ 只同步 name_cn 和 name_en，不覆盖 internal_name、icon、mesh、season。",
                "🧩 internal_name 非空时，空 name_en 会自动使用去掉下划线的默认值，不会覆盖已有人工英文名。",
            ],
        ),
    ]


def icon_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "🖼️ Icon 来源",
            [
                "📦 assets：正式 Icon，来自 assets/cosmetic/image/{type}/{id}_{name}.png。",
                "🧪 客户端缓存：全量分析生成的临时 Icon，来自 ui/cache/images。",
                "❌ 缺 Icon：正式目录和客户端缓存都找不到可显示图片。",
            ],
        ),
        (
            "🧩 从客户端补足正式 Icon",
            [
                "🔍 菜单项“从客户端资源补足正式 Icon”会先 dry-run 预检，统计缺口和可生成数量。",
                "✍️ 确认后才写入 assets/cosmetic/image，已有同 ID Icon 时默认跳过，不覆盖正式资源。",
                "🧯 如果上游作者已有 Icon，但本客户端分析找不到，通常说明客户端规则还没覆盖那类条目。",
            ],
        ),
        (
            "📋 Icon 操作按钮",
            [
                "🖼️ 表格行内 Icon 按钮会复制该行 Icon 路径，找不到时复制未找到原因。",
                "📋 左下角“复制 Icon 路径”复制当前预览路径或缺失原因。",
                "🖼️ 左下角“复制 Icon 本身”会把当前位图放进系统剪贴板。",
            ],
        ),
    ]


def mesh_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "🎯 main mesh",
            [
                "📊 main mesh 就是表格里当前显示的 mesh 字段，也是表格行 3D 按钮默认打开的 mesh。",
                "🧠 GUI 不硬编码 Prop_Backpack；carry/placeable 同时存在时，会优先采用引用次数更少、更具体的模型作为代表性 mesh。",
                "⚖️ 如果两个模型引用次数相同，则保留 carry mesh；缺少一侧时直接采用存在的那一侧。",
                "🧾 正式 JSON 暂时仍只保存 mesh 字段，不新增 carry_mesh 或 placeable_mesh。",
            ],
        ),
        (
            "🎒 carry mesh",
            [
                "🧥 carry mesh 来自 OutfitDefs.mesh，代表穿戴态、背包态、手持态或角色身上的模型。",
                "🎛️ 一些家具和道具背在身上时会是简化模型，例如 Prop_Backpack 或 Prop_MigrationBellBackpack。",
                "👗 非 prop 装扮通常只有这一类 mesh，比如斗篷、头发、面具、项链等。",
            ],
        ),
        (
            "🏠 placeable mesh",
            [
                "🏡 placeable mesh 来自 PlaceableDefs.mesh，通常代表家具或道具摆放到场景里的本体。",
                "🪑 桌子、椅子、钢琴、铃铛摆具这类 prop 经常需要看 placeable mesh 才像真正物品。",
                "🔎 如果 GUI 有正式 Icon 但客户端字段空，可能要靠正式 Icon 反查 PlaceableDefs 候选。",
            ],
        ),
        (
            "🧬 共享几何与材质",
            [
                "🧊 客户端允许多个物品共用同一份几何模型，再通过不同 OutfitDefs/PlaceableDefs shader 与贴图区分外观。",
                "🪨 例如冰桌和石桌都可引用 P_StoneTableSmall，但冰桌会通过自己的 internal_name 精确关联 MeshIceRefraction 材质。",
                "🔗 因此 mesh 相同不等于物品相同；Texture 预览还必须同时携带正确 internal_name 和候选材质。",
            ],
        ),
        (
            "🧊 3D 预览窗口",
            [
                "🪟 每个物品拥有独立子窗口；同一物品重复点击 3D 会聚焦已有窗口，不会重复创建。",
                "🎛️ 顶部 mesh role 下拉可以在 main mesh、placeable mesh、carry mesh 之间切换。",
                "🌈 Texture 检查候选材质与贴图，⚪ Solid 检查轮廓和尺度，🕸️ Wire 覆盖多边形边缘检查拓扑。",
                "🔎 候选下拉只改变待预览候选；点击“预览当前候选”才生成三张图，点击“应用”才更新表格内存。",
                "🧡 Open current in Blender 会打开当前选中的 mesh role，而不是固定打开表格 mesh。",
            ],
        ),
        (
            "🧵 多窗口并发调度",
            [
                "⚙️ “应用设置”中的 max_windows 控制最多保留多少个独立 3D 子窗口，默认 10。",
                "🧵 max_concurrent_renders 控制全局同时运行的 Blender 预览进程，默认 3。",
                "⚖️ 单个窗口一次只渲染一个模式，不同窗口轮流取得并发名额，避免一个窗口独占 Texture / Solid / Wire 三个进程。",
                "⏳ 达到并发上限后会显示排队状态，左下角状态栏只显示最新的窗口数、运行数和排队数。",
                "🛑 关闭窗口会移除它尚未开始的任务，并终止该窗口正在运行的 Blender。",
                "🧹 取消时会删除未完成的稳定 PNG；未启用缓存时会清理整个临时任务目录。",
                "📉 运行中降低并发上限不会强杀已有任务，只会暂停派发，直到运行数量自然回落。",
            ],
        ),
        (
            "💾 3D 分开缓存",
            [
                "📁 3D 缓存按 mode、type、mesh role、id、internal_name 和 mesh 名拆目录。",
                "🌈 Texture 按 internal_name 区分候选材质；⚪ Solid 与 🕸️ Wire 按几何模型复用。",
                "🎯 main/placeable/carry 互相独立，同一角色下的 color/gray/wire 也互相独立。",
                "🧽 清空 3D 渲染缓存后，当前 3D 弹窗会重新生成所选 role 的预览。",
            ],
        ),
    ]


def cache_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "🧩 分析缓存",
            [
                "📁 分析缓存位于 ui/cache/analysis，保存客户端分析出的 OutfitRow 列表。",
                "🗂️ client_asset_index.v1.json 保存客户端 Icon 的 64×64 签名，避免每次重新解码全部 atlas。",
                "🔁 分析缓存有版本号，字段语义变化后会自动失效并重建。",
                "🧹 如果你怀疑客户端资源变化或缓存异常，可以从缓存菜单清空全部分析缓存并刷新。",
            ],
        ),
        (
            "🖼️ Icon 缓存",
            [
                "📁 临时 Icon 位于 ui/cache/images，主要由全量分析生成。",
                "⚡ 勾选全量分析结果缓存时，已存在的临时 Icon 会直接复用。",
                "📦 正式 Icon 位于 assets/cosmetic/image，不属于临时缓存，写入前会有确认。",
            ],
        ),
        (
            "🧊 Mesh 缓存",
            [
                "📁 3D 缓存位于 ui/cache/mesh/stable/v19，包含 mesh role、三种预览模式和候选材质维度。",
                "🧱 每次渲染会生成 model.obj、render_mesh_preview.py、render_preview.png 和 report.json。",
                "🔄 重新渲染按钮只忽略当前 role + 当前模式的缓存并覆盖生成。",
                "🪟 多个子窗口共享同一稳定缓存，但目录包含物品、role、mode、mesh 和材质身份，不会互相覆盖。",
            ],
        ),
        (
            "📋 missing_mesh JSON",
            [
                "📁 缺失 mesh 列表位于 ui/cache/missing_mesh/missing_mesh.latest.json。",
                "🧊 勾选“分析后导出缺失 mesh JSON”后，分析完成会自动刷新它。",
                "🔍 这个文件适合给探测脚本批量寻找 internal_name、icon、mesh、season。",
            ],
        ),
        (
            "🔎 metadata recovery JSON",
            [
                "📁 自动恢复报告位于 ui/cache/metadata_recovery/metadata_recovery.latest.json。",
                "✅ applied_strict 保存已通过严格轮廓、候选差距和 mesh 存在性检查的结果。",
                "🎯 applied_high_confidence 表示绝对轮廓误差略高，但第一名明显胜出、二值轮廓接近且没有字段冲突，已自动应用到 GUI 内存。",
                "🟡 needs_review 保存前五名候选、误差、carry mesh 和 placeable mesh，不会自动应用。",
                "🟠 needs_review_consensus 表示前两名仍打平，但会安全恢复双方完全一致的 icon、mesh 和非空 season。",
                "🧩 底部“客户端候选”区域可以切换前五名、查看字段与置信指标，并把当前候选送入 3D 子窗口预览。",
                "✅ 点击“应用”会人工确认并填充 name_en、internal_name、icon、mesh、season；非空字段不一致时会先询问是否覆盖。",
                "↩️ “撤销”只恢复当前条目最近一次候选应用；applied_manual / applied_manual_partial 用于区分完整应用和保留冲突字段。",
                "🧾 人工结果先进入 GUI 内存和预览数据，不会绕过现有预览 JSON 与正式 JSON 写入流程。",
                "🔤 英文关键词按 CamelCase 和下划线拆词后精确匹配，例如 cap 不会再误命中 Cape。",
                "❌ no_image 表示没有可用于客户端 Icon 反查的正式 PNG。",
                "📋 底部详情中的 _client_metadata_recovery 只解释候选状态，不属于正式 cosmetic JSON 字段。",
            ],
        ),
    ]


def table_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "📊 表格统计",
            [
                "📌 每个 tab 顶部会显示当前显示总条数、待标中文名数量和 Icon 来源统计。",
                "🧾 表头第二行的“缺 N”统计当前显示行里对应字段为空的数量。",
                "📋 复制统计 JSON 会复制当前 tab、筛选、排序、缺失字段和 Icon 来源信息。",
            ],
        ),
        (
            "↕️ 排序",
            [
                "🔤 排序字段下拉决定按哪个字段排序，表头点击只切换排序字段。",
                "⬆️⬇️ 升降序按钮循环切换方向，方向切换会尽量复用排序缓存。",
                "💾 表格筛选和排序缓存只在内存中保存，分析完成或编辑名称后会清空相关缓存。",
            ],
        ),
        (
            "🔍 筛选",
            [
                "🏷️ 类型筛选可以只看 body、hair、mask、prop、wing 等单一类型。",
                "📝 只看【待标】用于集中处理中文名还没整理的条目。",
                "🖼️ 仅显示有 Icon 的条目会隐藏缺图项，适合快速检查可预览内容。",
            ],
        ),
        (
            "🧾 行内操作",
            [
                "🖼️ Icon 按钮复制当前行 Icon 路径或缺失原因。",
                "🧾 JSON 按钮复制当前行的完整 JSON 片段。",
                "🧊 3D 按钮打开三种 mesh role 的预览窗口。",
                "🧡 Blender 按钮默认打开 main mesh，更多 mesh role 可以在 3D 窗口里打开。",
            ],
        ),
    ]


def troubleshooting_sections() -> list[tuple[str, list[str]]]:
    return [
        (
            "🧊 3D 预览异常",
            [
                "⚠️ 如果渲染出来是背包块，先在 3D 窗口切换到 placeable mesh 看摆放态。",
                "🧱 如果提示找不到 mesh 文件，说明当前 mesh 名在 Steam 客户端 data/assets 中没有匹配文件。",
                "🌈 如果灰色预览正常但彩色失败，通常是 diffuseTex 或 KTX 转 PNG 工具链没有匹配成功。",
            ],
        ),
        (
            "🖼️ Icon 有但字段空",
            [
                "🧩 很多正式 Icon 来自上游作者工具，可能比当前 GUI 的客户端分析规则更强。",
                "🔎 这种条目可以通过 missing_mesh JSON 和探测脚本，从正式 Icon 轮廓反查客户端候选。",
                "🛡️ GUI 自动回填会偏保守，低可信或并列候选会留给人工复核。",
            ],
        ),
        (
            "💾 缓存看起来不更新",
            [
                "🧹 先清空分析缓存，再重新部分分析或全量分析。",
                "🧽 如果是 3D 图不更新，清空 3D 渲染缓存或点对应颜色的重新渲染。",
                "📁 如果路径配置改了但 UI 没刷新，先保存配置并重新执行一次分析。",
            ],
        ),
        (
            "🧯 常见日志",
            [
                "🔤 QFontDatabase 字体目录 warning 通常不影响功能，只影响 Qt 找字体的提示。",
                "👀 WatchFiles 监控到 .venv 通常是 uvicorn reload 范围太大，README 里已建议加 --reload-dir。",
                "🧪 Blender 的 Material.use_nodes DeprecationWarning 是未来版本提示，当前渲染仍可继续。",
            ],
        ),
    ]


def make_info_tab(sections: list[tuple[str, list[str]]]) -> QWidget:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setSpacing(10)
    for title, lines in sections:
        layout.addWidget(make_lines_group(title, lines))
    layout.addStretch(1)
    scroll.setWidget(panel)
    return scroll


def make_lines_group(title: str, lines: list[str]) -> QGroupBox:
    box = QGroupBox(title)
    box_layout = QVBoxLayout(box)
    for line in lines:
        label = QLabel(line)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setStyleSheet("QLabel { line-height: 1.35; }")
        box_layout.addWidget(label)
    return box


def make_plain_group(title: str, text: str, height: int) -> QGroupBox:
    box = QGroupBox(title)
    box_layout = QVBoxLayout(box)
    editor = QPlainTextEdit()
    editor.setReadOnly(True)
    editor.setPlainText(text.strip())
    editor.setMinimumHeight(height)
    box_layout.addWidget(editor)
    return box


def dialog_button_row(dialog: QDialog) -> QHBoxLayout:
    close_button = QPushButton("✅ 关闭")
    close_button.clicked.connect(dialog.accept)
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(close_button)
    return row


def about_app_lines(context: AboutContext) -> list[str]:
    return [
        "🪽 应用名称：Sky Cosmetic JSON Tool",
        f"🏷️ 当前版本：{context.app_version or '未知'}",
        f"📦 项目目录：{context.project_dir}",
        f"🖥️ UI 目录：{context.ui_dir}",
        "🌌 用途：整理 Sky 装扮 JSON、Icon 预览、客户端差量和 3D mesh 预览。",
    ]


def data_status_lines(context: AboutContext) -> list[str]:
    lines = [f"📊 {label}：{value}" for label, value in context.data_items]
    if not lines:
        lines.append("📊 当前没有可展示的数据统计。")
    for label, value in context.config_items:
        lines.append(f"⚙️ {label}：{value}")
    return lines


def mesh_about_lines() -> list[str]:
    return [
        "🎯 表格 mesh：正式 JSON 当前仍只保存一个代表性 mesh，GUI 默认把它视为 main mesh。",
        "🎒 carry mesh：来自 OutfitDefs.mesh，适合看背包态、穿戴态、手持态。",
        "🏠 placeable mesh：来自 PlaceableDefs.mesh，适合看家具或道具摆放到场景里的本体。",
        "🧠 代表性规则：carry/placeable 同时存在时优先选择引用次数更少、更具体的模型。",
        "🌈⚪🕸️ 3D 预览：Texture、Solid、Wire 三图并排，main/placeable/carry 分角色缓存。",
    ]


def maintenance_lines() -> list[str]:
    return [
        "🧹 分析缓存可以随时清空，清空后会重新读取客户端资源。",
        "🧽 3D 渲染缓存可以随时清空，清空后只影响预览图和 OBJ 临时产物。",
        "📦 正式 assets/cosmetic/image 和 assets/cosmetic/json 是正式资产，写入前建议先导出预览 JSON 或预览 Icon。",
        "🧭 当前阶段正式 JSON、预览 JSON、正式 Icon 目录、预览 Icon 目录仍是固定路径，路径窗口里只开放 Steam 和 Blender。",
    ]


def path_status_lines(items: list[tuple[str, Path | None]]) -> list[str]:
    if not items:
        return ["⭕ 当前没有路径信息。"]
    return [f"{path_status_icon(path)} {label}：{path if path else '未设置'}" for label, path in items]


def path_status_icon(path: Path | None) -> str:
    if path is None or not str(path).strip():
        return "⭕ 未设置"
    return "✅ 存在" if path.exists() else "⚠️ 不存在"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception as exc:
        return f"读取失败：{path}\n{exc}"
