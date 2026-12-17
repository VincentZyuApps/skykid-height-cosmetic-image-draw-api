# 本文件负责单个 3D mesh 预览窗口的控件、状态和说明。
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QPixmap
from PyQt6.QtWidgets import QComboBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from models.cosmetic_model import OutfitRow
from services.metadata_review import APPLIED_RECOVERY_STATUSES

MESH_ROLE_LABELS = {"main": "main mesh", "placeable": "placeable mesh", "carry": "carry mesh"}
MESH_ROLE_ORDER = ("main", "placeable", "carry")
MESH_PREVIEW_MODES = ("color", "gray", "wire")
MESH_MODE_LABELS = {"color": "🌈 彩色 Texture", "gray": "⚪ 灰色 Solid", "wire": "🕸️ 线框 Wire"}
MESH_DIALOG_COLLAPSED_SIZE = (1100, 720)
MESH_DIALOG_EXPANDED_SIZE = (1100, 860)


class MeshPreviewDialog(QDialog):
    role_changed = pyqtSignal(str)
    rerender_requested = pyqtSignal(str)
    candidate_preview_requested = pyqtSignal(object)
    candidate_apply_requested = pyqtSignal(object)
    open_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, parent: QWidget, row: OutfitRow) -> None:
        super().__init__(parent)
        self.row = row
        self.variants: dict[str, str] = {}
        self.candidates: list[dict] = []
        self.active_candidate: dict | None = None
        self.role = "main"
        self.busy = False
        self.mode_states: dict[str, tuple[str, str]] = {}
        self.status_labels: dict[str, QLabel] = {}
        self.image_labels: dict[str, QLabel] = {}
        self.rerender_buttons: dict[str, QPushButton] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        self.setWindowTitle(f"🧊 3D Mesh Preview - {self.display_name()}")
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("mesh role"))
        self.role_combo = QComboBox()
        self.role_combo.setMinimumWidth(260)
        self.role_combo.currentIndexChanged.connect(self._emit_role_changed)
        controls.addWidget(self.role_combo)
        self.mesh_label = QLabel()
        self.mesh_label.setMinimumWidth(260)
        self.mesh_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        controls.addWidget(self.mesh_label, 1)
        self.help_button = QPushButton("❔ Mesh 说明")
        self.help_button.setCheckable(True)
        self.help_button.toggled.connect(self._toggle_help)
        controls.addWidget(self.help_button)
        self.open_button = QPushButton("🧡 Open current in Blender")
        self.open_button.clicked.connect(self.open_requested)
        controls.addWidget(self.open_button)
        layout.addLayout(controls)
        tip = QLabel("🎯 main = 代表性 mesh｜🎒 carry = 穿戴/背包态｜🏠 placeable = 摆放态｜🌈 Texture / ⚪ Solid / 🕸️ Wire 分开缓存")
        tip.setWordWrap(True)
        layout.addWidget(tip)
        self.help_group = QGroupBox("❔ Mesh 说明、并发与缓存机制")
        help_layout = QVBoxLayout(self.help_group)
        self.help_label = QLabel()
        self.help_label.setWordWrap(True)
        help_layout.addWidget(self.help_label)
        self.help_group.setVisible(False)
        layout.addWidget(self.help_group)

        previews = QHBoxLayout()
        previews.setSpacing(12)
        for mode in MESH_PREVIEW_MODES:
            panel = QWidget()
            panel.setFixedWidth(340)
            panel_layout = QVBoxLayout(panel)
            title = QLabel(MESH_MODE_LABELS[mode])
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image = QLabel("🎞️ 等待渲染...")
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setFixedSize(320, 320)
            image.setStyleSheet("QLabel { border: 1px solid #777; background: #202020; color: #ddd; }")
            status = QLabel("⏳ 等待调度 |")
            status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status.setFixedWidth(320)
            button = QPushButton(f"🔄 重新渲染{MESH_MODE_LABELS[mode]}")
            button.clicked.connect(lambda _checked=False, value=mode: self.rerender_requested.emit(value))
            panel_layout.addWidget(title)
            panel_layout.addWidget(image, 0, Qt.AlignmentFlag.AlignCenter)
            panel_layout.addWidget(status)
            panel_layout.addWidget(button)
            previews.addWidget(panel)
            self.image_labels[mode] = image
            self.status_labels[mode] = status
            self.rerender_buttons[mode] = button
            self.mode_states[mode] = ("queued", "等待全局调度")
        layout.addLayout(previews)

        candidate_group = QGroupBox("🔎 模型与材质候选")
        candidate_layout = QVBoxLayout(candidate_group)
        candidate_row = QHBoxLayout()
        self.candidate_combo = QComboBox()
        self.candidate_combo.setMinimumWidth(620)
        self.candidate_combo.currentIndexChanged.connect(self._update_candidate_details)
        candidate_row.addWidget(self.candidate_combo, 1)
        self.preview_candidate_button = QPushButton("👁️ 预览当前候选")
        self.preview_candidate_button.clicked.connect(self._preview_candidate)
        candidate_row.addWidget(self.preview_candidate_button)
        self.apply_candidate_button = QPushButton("✅ 应用当前候选到表格")
        self.apply_candidate_button.clicked.connect(self._apply_candidate)
        candidate_row.addWidget(self.apply_candidate_button)
        self.candidate_details = QLabel()
        self.candidate_details.setWordWrap(True)
        candidate_layout.addLayout(candidate_row)
        candidate_layout.addWidget(self.candidate_details)
        layout.addWidget(candidate_group)
        self.setMinimumSize(*MESH_DIALOG_COLLAPSED_SIZE)
        self.resize(*MESH_DIALOG_COLLAPSED_SIZE)

    def set_context(self, row: OutfitRow, variants: dict[str, str], candidates: list[dict],
                    active_candidate: dict | None, role: str) -> None:
        self.row = row
        self.variants = dict(variants)
        self.candidates = list(candidates)
        self.active_candidate = active_candidate
        self.role = role if variants.get(role) else next((item for item in MESH_ROLE_ORDER if variants.get(item)), "main")
        self.setWindowTitle(f"🧊 3D Mesh Preview - {self.display_name()}")
        self._update_role_controls()
        self._update_candidate_controls()
        self._update_help()

    def display_name(self) -> str:
        return self.row.internal_name or self.row.name_en_camel or self.row.name_cn or f"{self.row.type}:{self.row.id}"

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.role_combo.setEnabled(not busy)
        self.candidate_combo.setEnabled(bool(self.candidates) and not busy)
        self.preview_candidate_button.setEnabled(bool(self.selected_candidate()) and not busy)
        self.apply_candidate_button.setEnabled(bool(self.selected_candidate()) and not busy)
        self.open_button.setEnabled(bool(self.variants.get(self.role)) and not busy)
        for button in self.rerender_buttons.values():
            button.setEnabled(not busy)

    def reset_modes(self, modes: tuple[str, ...] = MESH_PREVIEW_MODES) -> None:
        for mode in modes:
            self.image_labels[mode].setPixmap(QPixmap())
            self.image_labels[mode].setText("🎞️ 等待渲染...")
            self.image_labels[mode].setToolTip("")
            self.set_mode_state(mode, "queued", "等待全局调度")

    def set_mode_state(self, mode: str, state: str, detail: str = "") -> None:
        self.mode_states[mode] = (state, detail)
        labels = {"queued": "⏳ 排队中", "running": "🧊 渲染中", "done": "✅ 已渲染",
                  "cached": "💾 命中缓存", "failed": "⚠️ 渲染失败", "canceled": "🛑 已取消"}
        self.status_labels[mode].setText(f"{labels.get(state, state)} | {detail}")
        self.status_labels[mode].setToolTip(detail)

    def tick(self, frame: str) -> None:
        for mode, (state, detail) in self.mode_states.items():
            if state == "running":
                self.status_labels[mode].setText(f"🧊 渲染中 {frame} | {detail}")
            elif state == "queued":
                self.status_labels[mode].setText(f"⏳ 排队中 {frame} | {detail}")

    def show_result(self, mode: str, preview_path, cached: bool, mesh_role: str) -> bool:
        pixmap = QPixmap(str(preview_path))
        if pixmap.isNull():
            self.show_failure(mode, f"预览图加载失败：{preview_path}")
            return False
        scaled = pixmap.scaled(320, 320, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.image_labels[mode].setPixmap(scaled)
        self.image_labels[mode].setToolTip(str(preview_path))
        self.set_mode_state(mode, "cached" if cached else "done", mesh_role)
        self.status_labels[mode].setToolTip(str(preview_path))
        return True

    def show_failure(self, mode: str, message: str) -> None:
        self.image_labels[mode].setPixmap(QPixmap())
        self.image_labels[mode].setText("⚠️ 渲染失败")
        self.image_labels[mode].setToolTip(message)
        self.set_mode_state(mode, "failed", message)

    def selected_candidate(self) -> dict | None:
        index = self.candidate_combo.currentData()
        if isinstance(index, int) and 0 <= index < len(self.candidates):
            return self.candidates[index]
        return self.active_candidate

    def focus_window(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _update_role_controls(self) -> None:
        self.role_combo.blockSignals(True)
        self.role_combo.clear()
        selected = 0
        for role in MESH_ROLE_ORDER:
            mesh = self.variants.get(role, "")
            self.role_combo.addItem(f"{MESH_ROLE_LABELS[role]}: {mesh or 'missing'}", role)
            item = self.role_combo.model().item(self.role_combo.count() - 1)
            if item is not None:
                item.setEnabled(bool(mesh))
            if role == self.role:
                selected = self.role_combo.count() - 1
        self.role_combo.setCurrentIndex(selected)
        self.role_combo.blockSignals(False)
        mesh = self.variants.get(self.role, "")
        self.mesh_label.setText(f"{MESH_ROLE_LABELS.get(self.role, self.role)}: {mesh or 'missing'}")
        self.mesh_label.setToolTip(mesh)

    def _update_candidate_controls(self) -> None:
        active_name = str((self.active_candidate or {}).get("internal_name") or "")
        self.candidate_combo.blockSignals(True)
        self.candidate_combo.clear()
        selected = 0
        for index, candidate in enumerate(self.candidates):
            self.candidate_combo.addItem(self._candidate_title(candidate), index)
            if str(candidate.get("internal_name") or "") == active_name:
                selected = index
        if self.candidate_combo.count():
            self.candidate_combo.setCurrentIndex(selected)
        self.candidate_combo.blockSignals(False)
        self._update_candidate_details()
        self.set_busy(self.busy)

    @staticmethod
    def _candidate_title(candidate: dict) -> str:
        rank = int(candidate.get("rank", 0) or 0)
        name = candidate.get("placeable_name") or candidate.get("internal_name") or "unknown"
        mesh = candidate.get("mesh") or "missing"
        error = float(candidate.get("shape_error", 0.0) or 0.0)
        return f"#{rank or '-'} {name} | {mesh} | error {error:.4f}"

    def _update_candidate_details(self, _index: int = -1) -> None:
        candidate = self.selected_candidate()
        if candidate is None:
            self.candidate_details.setText("⭕ 当前没有客户端 metadata 候选。")
            return
        status = str(candidate.get("recovery_status") or "")
        status_text = "✅ 已关联" if status == "direct" or status in APPLIED_RECOVERY_STATUSES else "⚠️ 待复核候选"
        self.candidate_details.setText("\n".join([
            f"{status_text}｜internal_name：{candidate.get('internal_name', '')}",
            f"🖼️ Icon：{candidate.get('icon', '')}｜season：{candidate.get('season', '')}",
            f"🎯 main：{candidate.get('mesh', '')}｜🎒 carry：{candidate.get('carry_mesh', '')}｜🏠 placeable：{candidate.get('placeable_mesh', '')}",
            f"🎨 shader：{candidate.get('placeable_shader') or candidate.get('outfit_shader') or 'missing'}｜diffuse：{candidate.get('placeable_diffuse') or candidate.get('outfit_diffuse') or 'missing'}",
            f"📐 shape error：{float(candidate.get('shape_error', 0.0) or 0.0):.6f}｜score：{float(candidate.get('score', 0.0) or 0.0):.1f}",
        ]))

    def _update_help(self) -> None:
        self.help_label.setText("\n".join([
            f"🎯 当前选择：{MESH_ROLE_LABELS.get(self.role, self.role)} = {self.variants.get(self.role) or 'missing'}。",
            f"📊 main mesh：表格保存的代表性模型，当前为 {self.variants.get('main') or 'missing'}。",
            f"🎒 carry mesh：穿戴、背包或手持态，当前为 {self.variants.get('carry') or 'missing'}。",
            f"🏠 placeable mesh：摆放到场景里的本体，当前为 {self.variants.get('placeable') or 'missing'}。",
            "🌈 Texture 使用候选材质与贴图，⚪ Solid 检查轮廓，🕸️ Wire 检查多边形边缘。",
            "🧵 每个窗口同一时间只运行一个模式，不同物品窗口由全局调度器并行渲染。",
            "⏳ 达到并发上限后任务自动排队；关闭本窗口会取消排队并终止正在运行的 Blender。",
            "💾 缓存按 mode、type、mesh role、id、internal_name 和 mesh 分开，不会被其他窗口覆盖。",
            "🔎 候选下拉只选择候选；点击预览后才重新渲染，点击应用后才更新表格内存。",
        ]))

    def _emit_role_changed(self, _index: int) -> None:
        role = str(self.role_combo.currentData() or "")
        if role and role != self.role:
            self.role_changed.emit(role)

    def _preview_candidate(self) -> None:
        candidate = self.selected_candidate()
        if candidate is not None:
            self.candidate_preview_requested.emit(candidate)

    def _apply_candidate(self) -> None:
        candidate = self.selected_candidate()
        if candidate is not None:
            self.candidate_apply_requested.emit(candidate)

    def _toggle_help(self, checked: bool) -> None:
        self.help_group.setVisible(checked)
        self.resize(*(MESH_DIALOG_EXPANDED_SIZE if checked else MESH_DIALOG_COLLAPSED_SIZE))

    def closeEvent(self, event: QCloseEvent) -> None:
        self.close_requested.emit()
        super().closeEvent(event)
