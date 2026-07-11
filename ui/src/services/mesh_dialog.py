# 本文件负责 3D mesh 预览弹窗、候选控件和帮助说明。
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QComboBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from models.cosmetic_model import OutfitRow


MESH_ROLE_LABELS = {
    "main": "main mesh",
    "placeable": "placeable mesh",
    "carry": "carry mesh",
}
MESH_ROLE_ORDER = ("main", "placeable", "carry")
MESH_PREVIEW_MODES = ("color", "gray", "wire")
MESH_MODE_LABELS = {
    "color": "🌈 彩色 Texture",
    "gray": "⚪ 灰色 Solid",
    "wire": "🕸️ 线框 Wire",
}
MESH_DIALOG_COLLAPSED_SIZE = (1100, 720)
MESH_DIALOG_EXPANDED_SIZE = (1100, 860)


class MeshDialogMixin:
    def selected_mesh_candidate(self) -> dict | None:
        combo = self.mesh_preview_candidate_combo
        if combo is None or combo.currentIndex() < 0:
            return self.mesh_preview_active_candidate
        index = combo.currentData()
        if not isinstance(index, int) or not (0 <= index < len(self.mesh_preview_candidates)):
            return self.mesh_preview_active_candidate
        return self.mesh_preview_candidates[index]

    def on_mesh_candidate_changed(self, _index: int) -> None:
        self.update_mesh_candidate_details(self.selected_mesh_candidate())
        enabled = self.selected_mesh_candidate() is not None and not bool(self.mesh_preview_running)
        if self.mesh_preview_candidate_button is not None:
            self.mesh_preview_candidate_button.setEnabled(enabled)
        if self.mesh_preview_apply_candidate_button is not None:
            self.mesh_preview_apply_candidate_button.setEnabled(enabled)

    def preview_selected_mesh_candidate(self) -> None:
        if self.mesh_preview_row is None:
            return
        if self.mesh_preview_running:
            QMessageBox.information(self, "3D 渲染运行中", "请等待当前三张预览完成后再切换候选。")
            return
        candidate = self.selected_mesh_candidate()
        if candidate is None:
            return
        variants = self.resolve_mesh_variants(self.mesh_preview_row, candidate)
        role = self.mesh_preview_role if variants.get(self.mesh_preview_role) else "main"
        self.start_mesh_preview_pair(self.mesh_preview_row, variants, role, candidate)

    def apply_selected_mesh_candidate(self) -> None:
        row = self.mesh_preview_row
        candidate = self.selected_mesh_candidate()
        if row is None or candidate is None:
            return
        changed: list[str] = []
        for field_name in ("internal_name", "icon", "mesh", "season"):
            value = str(candidate.get(field_name) or "")
            if not value or str(getattr(row, field_name)) == value:
                continue
            setattr(row, field_name, value)
            changed.append(field_name)
        self.mesh_preview_active_candidate = candidate
        self.mesh_preview_render_row = self.row_for_mesh_candidate(row, candidate)
        self.mesh_preview_variants = self.resolve_mesh_variants(row, candidate)
        self.update_mesh_role_controls()
        self.update_mesh_candidate_controls()
        if not changed:
            self.info(f"候选字段无需更新：type={row.type} id={row.id} internal_name={row.internal_name}")
            return
        self.update_row_cells(row)
        self.request_table_refresh("应用 3D 候选", invalidate=True)
        self.info(
            "✅ 已应用 3D 候选到表格内存："
            f"type={row.type} id={row.id} fields={','.join(changed)} "
            f"internal_name={row.internal_name} mesh={row.mesh}"
        )

    def update_mesh_candidate_controls(self) -> None:
        combo = self.mesh_preview_candidate_combo
        if combo is None:
            return
        active_name = str((self.mesh_preview_active_candidate or {}).get("internal_name") or "")
        combo.blockSignals(True)
        try:
            combo.clear()
            selected_index = 0
            for index, candidate in enumerate(self.mesh_preview_candidates):
                combo.addItem(self.mesh_candidate_title(candidate), index)
                if str(candidate.get("internal_name") or "") == active_name:
                    selected_index = index
            if combo.count():
                combo.setCurrentIndex(selected_index)
            combo.setEnabled(combo.count() > 0 and not bool(self.mesh_preview_running))
        finally:
            combo.blockSignals(False)
        candidate = self.selected_mesh_candidate()
        self.update_mesh_candidate_details(candidate)
        enabled = candidate is not None and not bool(self.mesh_preview_running)
        if self.mesh_preview_candidate_button is not None:
            self.mesh_preview_candidate_button.setEnabled(enabled)
        if self.mesh_preview_apply_candidate_button is not None:
            self.mesh_preview_apply_candidate_button.setEnabled(enabled)

    @staticmethod
    def mesh_candidate_title(candidate: dict) -> str:
        rank = int(candidate.get("rank", 0) or 0)
        name = str(candidate.get("placeable_name") or candidate.get("internal_name") or "unknown")
        mesh = str(candidate.get("mesh") or "missing")
        shader = str(candidate.get("placeable_shader") or candidate.get("outfit_shader") or "no shader")
        error = float(candidate.get("shape_error", 0.0) or 0.0)
        prefix = f"#{rank}" if rank else "#"
        return f"{prefix} {name} | {mesh} | {shader} | error {error:.4f}"

    def update_mesh_candidate_details(self, candidate: dict | None) -> None:
        if self.mesh_preview_candidate_details is None:
            return
        if candidate is None:
            self.mesh_preview_candidate_details.setText("⭕ 当前没有客户端 metadata 候选。")
            return
        status = str(candidate.get("recovery_status") or "")
        status_text = (
            "✅ 已关联"
            if status in {"direct", "applied_direct", "applied_strict", "applied_high_confidence"}
            else "⚠️ 待复核候选"
        )
        shader = str(candidate.get("placeable_shader") or candidate.get("outfit_shader") or "")
        diffuse = str(candidate.get("placeable_diffuse") or candidate.get("outfit_diffuse") or "")
        normal = str(candidate.get("placeable_normal") or candidate.get("outfit_normal") or "")
        self.mesh_preview_candidate_details.setText(
            "\n".join(
                [
                    f"{status_text}｜internal_name：{candidate.get('internal_name', '')}",
                    f"🖼️ Icon：{candidate.get('icon', '')}｜season：{candidate.get('season', '')}",
                    f"🎯 代表性 mesh：{candidate.get('mesh', '')}",
                    f"🎒 carry：{candidate.get('carry_mesh', '')}（引用 {candidate.get('carry_mesh_references', 0)} 次）",
                    f"🏠 placeable：{candidate.get('placeable_mesh', '')}（引用 {candidate.get('placeable_mesh_references', 0)} 次）",
                    f"🎨 shader：{shader or 'missing'}｜diffuse：{diffuse or 'missing'}｜normal：{normal or 'missing'}",
                    f"📐 shape error：{float(candidate.get('shape_error', 0.0) or 0.0):.6f}｜score：{float(candidate.get('score', 0.0) or 0.0):.1f}",
                ]
            )
        )

    def show_mesh_preview_dialog(self, row: OutfitRow) -> None:
        dialog = QDialog(self)
        title_row = self.mesh_preview_render_row or row
        dialog.setWindowTitle(f"🧊 3D 渲染预览 - {title_row.internal_name or row.name_en or row.name_cn}")
        layout = QVBoxLayout(dialog)
        role_layout = QHBoxLayout()
        role_label = QLabel("mesh role")
        role_combo = QComboBox()
        role_combo.setMinimumWidth(260)
        role_combo.currentIndexChanged.connect(self.on_mesh_role_changed)
        mesh_label = QLabel("")
        mesh_label.setMinimumWidth(260)
        mesh_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        help_button = QPushButton("❔ Mesh 说明")
        help_button.setCheckable(True)
        help_button.setToolTip("展开或折叠代表性 mesh、三种 role、候选材质和缓存说明。")
        help_button.toggled.connect(self.toggle_mesh_help)
        open_button = QPushButton("🧡 Open current in Blender")
        open_button.clicked.connect(self.open_current_mesh_in_blender)
        role_layout.addWidget(role_label)
        role_layout.addWidget(role_combo)
        role_layout.addWidget(mesh_label, 1)
        role_layout.addWidget(help_button)
        role_layout.addWidget(open_button)
        layout.addLayout(role_layout)
        quick_tip = QLabel(
            "🎯 main = 自动选择的代表性 mesh｜🎒 carry = 穿戴/背包态｜🏠 placeable = 摆放态｜"
            "🌈 Texture / ⚪ Solid / 🕸️ Wire 分开缓存"
        )
        quick_tip.setWordWrap(True)
        quick_tip.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(quick_tip)
        help_group = QGroupBox("❔ Mesh 说明与缓存机制")
        help_group_layout = QVBoxLayout(help_group)
        help_label = QLabel("")
        help_label.setWordWrap(True)
        help_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        help_group_layout.addWidget(help_label)
        help_group.setVisible(False)
        layout.addWidget(help_group)
        self.mesh_preview_role_combo = role_combo
        self.mesh_preview_mesh_label = mesh_label
        self.mesh_preview_open_button = open_button
        self.mesh_preview_help_button = help_button
        self.mesh_preview_help_group = help_group
        self.mesh_preview_help_label = help_label
        preview_layout = QHBoxLayout()
        preview_layout.setSpacing(12)
        self.mesh_preview_status_labels = {}
        self.mesh_preview_image_labels = {}
        self.mesh_preview_buttons = {}
        self.mesh_preview_row = row
        for mode in MESH_PREVIEW_MODES:
            title = MESH_MODE_LABELS[mode]
            panel = QWidget()
            panel.setFixedWidth(340)
            panel_layout = QVBoxLayout(panel)
            title_label = QLabel(title)
            title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status_label = QLabel("🧊 准备渲染 |")
            status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status_label.setFixedWidth(320)
            image_label = QLabel("🎞️ 正在渲染...")
            image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image_label.setFixedSize(320, 320)
            image_label.setStyleSheet("QLabel { border: 1px solid #777; background: #202020; color: #ddd; }")
            rerender_button = QPushButton(f"🔄 重新渲染{title}")
            rerender_button.setToolTip(f"忽略并覆盖 {title} 3D 预览缓存。")
            rerender_button.clicked.connect(lambda _checked=False, target_mode=mode: self.rerender_mesh_preview(target_mode))
            panel_layout.addWidget(title_label)
            panel_layout.addWidget(image_label, 0, Qt.AlignmentFlag.AlignCenter)
            panel_layout.addWidget(status_label)
            panel_layout.addWidget(rerender_button)
            preview_layout.addWidget(panel, 0)
            self.mesh_preview_status_labels[mode] = status_label
            self.mesh_preview_image_labels[mode] = image_label
            self.mesh_preview_buttons[mode] = rerender_button
        layout.addLayout(preview_layout)
        candidate_group = QGroupBox("🔎 模型与材质候选")
        candidate_layout = QVBoxLayout(candidate_group)
        candidate_row = QHBoxLayout()
        candidate_combo = QComboBox()
        candidate_combo.setMinimumWidth(620)
        candidate_combo.setToolTip("选择客户端 metadata 候选；切换下拉框不会自动渲染或修改表格。")
        candidate_combo.currentIndexChanged.connect(self.on_mesh_candidate_changed)
        candidate_preview_button = QPushButton("👁️ 预览当前候选")
        candidate_preview_button.setToolTip("使用当前候选重新解析 mesh role 和材质，然后生成三张预览。")
        candidate_preview_button.clicked.connect(self.preview_selected_mesh_candidate)
        apply_candidate_button = QPushButton("✅ 应用当前候选到表格")
        apply_candidate_button.setToolTip("只更新 GUI 内存中的 internal_name、icon、代表性 mesh 和 season，不直接写正式 JSON。")
        apply_candidate_button.clicked.connect(self.apply_selected_mesh_candidate)
        candidate_row.addWidget(candidate_combo, 1)
        candidate_row.addWidget(candidate_preview_button)
        candidate_row.addWidget(apply_candidate_button)
        candidate_details = QLabel("")
        candidate_details.setWordWrap(True)
        candidate_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        candidate_layout.addLayout(candidate_row)
        candidate_layout.addWidget(candidate_details)
        layout.addWidget(candidate_group)
        self.mesh_preview_candidate_combo = candidate_combo
        self.mesh_preview_candidate_details = candidate_details
        self.mesh_preview_candidate_button = candidate_preview_button
        self.mesh_preview_apply_candidate_button = apply_candidate_button
        self.mesh_dialog_status = None
        self.mesh_dialog_image = None
        self.update_mesh_role_controls()
        self.update_mesh_candidate_controls()
        self.update_mesh_help_text()
        dialog.setMinimumSize(*MESH_DIALOG_COLLAPSED_SIZE)
        dialog.resize(*MESH_DIALOG_COLLAPSED_SIZE)
        dialog.show()
        self.mesh_dialog = dialog

    def update_mesh_role_controls(self) -> None:
        if self.mesh_preview_role_combo is None:
            return
        combo = self.mesh_preview_role_combo
        combo.blockSignals(True)
        try:
            combo.clear()
            selected_index = 0
            for role in MESH_ROLE_ORDER:
                mesh = self.mesh_preview_variants.get(role, "")
                text = f"{MESH_ROLE_LABELS[role]}: {mesh or 'missing'}"
                combo.addItem(text, role)
                index = combo.count() - 1
                item = combo.model().item(index)
                if item is not None and not mesh:
                    item.setEnabled(False)
                if role == self.mesh_preview_role:
                    selected_index = index
            combo.setCurrentIndex(selected_index)
            combo.setEnabled(not bool(self.mesh_preview_running))
        finally:
            combo.blockSignals(False)
        if self.mesh_preview_mesh_label is not None:
            role_label = MESH_ROLE_LABELS.get(self.mesh_preview_role, self.mesh_preview_role)
            mesh = self.mesh_preview_variants.get(self.mesh_preview_role, "")
            self.mesh_preview_mesh_label.setText(f"{role_label}: {mesh or 'missing'}")
            self.mesh_preview_mesh_label.setToolTip(mesh)
        if self.mesh_preview_open_button is not None:
            self.mesh_preview_open_button.setEnabled(bool(self.mesh_preview_variants.get(self.mesh_preview_role)) and not self.mesh_preview_running)
        self.update_mesh_help_text()

    def toggle_mesh_help(self, checked: bool) -> None:
        if self.mesh_preview_help_group is not None:
            self.mesh_preview_help_group.setVisible(checked)
        if self.mesh_dialog is not None:
            self.mesh_dialog.resize(*(MESH_DIALOG_EXPANDED_SIZE if checked else MESH_DIALOG_COLLAPSED_SIZE))
            self.mesh_dialog.adjustSize()

    def update_mesh_help_text(self) -> None:
        if self.mesh_preview_help_label is None:
            return
        current_role = MESH_ROLE_LABELS.get(self.mesh_preview_role, self.mesh_preview_role)
        current_mesh = self.mesh_preview_variants.get(self.mesh_preview_role, "")
        main_mesh = self.mesh_preview_variants.get("main", "")
        placeable_mesh = self.mesh_preview_variants.get("placeable", "")
        carry_mesh = self.mesh_preview_variants.get("carry", "")
        self.mesh_preview_help_label.setText(
            "\n".join(
                [
                    f"🎯 当前选择：{current_role} = {current_mesh or 'missing'}",
                    f"📊 main mesh：表格保存的代表性模型；carry/placeable 同时存在时优先选择引用次数更少的具体模型，当前值为 {main_mesh or 'missing'}。",
                    f"🎒 carry mesh：来自 OutfitDefs.mesh，适合看穿戴态、背包态、手持态，当前值为 {carry_mesh or 'missing'}。",
                    f"🏠 placeable mesh：来自 PlaceableDefs.mesh，适合看家具或道具摆放到场景里的本体，当前值为 {placeable_mesh or 'missing'}。",
                    "🌈 彩色 Texture：读取候选对应的 diffuse 和 shader；同一 mesh 的冰/石材质会分别缓存。",
                    "⚪ 灰色 Solid：忽略贴图，只检查轮廓、尺度、空模型和明显错误。",
                    "🕸️ 线框 Wire：在实体表面覆盖全部多边形边缘，用于检查拓扑和三角面。",
                    "🔎 候选下拉：只选择候选；必须点击“预览当前候选”才会切换渲染，点击“应用”才会修改表格内存。",
                    "💾 分开缓存：ui/cache/mesh/stable/v19/{color|gray|wire}/{type}/{main|placeable|carry}/...。",
                    "🧽 重新渲染：只覆盖当前 mesh role 和当前模式，不会影响其他 role 或模式缓存。",
                    "🧡 Open current in Blender：打开当前下拉框选中的 mesh role。",
                ]
            )
        )

    def reset_mesh_preview_panels(self) -> None:
        for mode, image_label in self.mesh_preview_image_labels.items():
            image_label.setPixmap(QPixmap())
            image_label.setText("🎞️ 正在渲染...")
            status_label = self.mesh_preview_status_labels.get(mode)
            if status_label is not None:
                status_label.setText("🧊 准备渲染 |")
                status_label.setToolTip("")
