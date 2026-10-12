# 本文件保存单个 3D 预览窗口的独立渲染状态。
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from time import perf_counter

from models.cosmetic_model import OutfitRow
from services.mesh_dialog import MeshPreviewDialog


@dataclass
class MeshPreviewSession:
    key: str
    row: OutfitRow
    dialog: MeshPreviewDialog
    candidates: list[dict]
    active_candidate: dict | None
    variants: dict[str, str]
    render_row: OutfitRow
    role: str = "main"
    generation: int = 0
    pending_modes: deque[str] = field(default_factory=deque)
    running_mode: str | None = None
    closing: bool = False
    started_at: float = 0.0

    def begin(self, modes: tuple[str, ...]) -> int:
        self.generation += 1
        self.pending_modes = deque(modes)
        self.running_mode = None
        self.started_at = perf_counter()
        self.dialog.reset_modes(modes)
        self.dialog.set_busy(True)
        return self.generation

    def next_mode(self) -> str | None:
        if self.closing or self.running_mode is not None or not self.pending_modes:
            return None
        self.running_mode = self.pending_modes.popleft()
        return self.running_mode

    def finish_mode(self) -> None:
        self.running_mode = None
        if not self.pending_modes and not self.closing:
            self.dialog.set_busy(False)

    @property
    def busy(self) -> bool:
        return self.running_mode is not None or bool(self.pending_modes)

    def replace_context(
        self,
        candidates: list[dict],
        active_candidate: dict | None,
        variants: dict[str, str],
        render_row: OutfitRow,
        role: str,
    ) -> None:
        self.candidates = candidates
        self.active_candidate = active_candidate
        self.variants = variants
        self.render_row = render_row
        self.role = role
        self.dialog.set_context(self.row, variants, candidates, active_candidate, role)
