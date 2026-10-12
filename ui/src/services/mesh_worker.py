# 本文件负责在后台线程执行 3D mesh 导出、Blender 预览渲染和 Blender 打开操作。
from __future__ import annotations

from pathlib import Path
from threading import Event
from time import perf_counter

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from models.cosmetic_model import OutfitRow
from services.mesh_export import open_mesh_in_blender, render_mesh_preview
from services.process_runner import ExternalCommandCancelled


class MeshWorker(QObject):
    finished = pyqtSignal(str, object, object)
    failed = pyqtSignal(str, str)
    canceled = pyqtSignal(str)
    progress = pyqtSignal(str)
    debug = pyqtSignal(str)

    def __init__(
        self,
        action: str,
        row: OutfitRow,
        sky_dir: str,
        blender_path: str,
        use_cache: bool,
        mode: str = "gray",
        force: bool = False,
        mesh_role: str = "main",
    ) -> None:
        super().__init__()
        self.action = action
        self.row = row
        self.sky_dir = sky_dir
        self.blender_path = blender_path
        self.use_cache = use_cache
        self.mode = mode
        self.force = force
        self.mesh_role = mesh_role
        self.cancel_event = Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @pyqtSlot()
    def run(self) -> None:
        started = perf_counter()
        try:
            if self.action.startswith("preview"):
                self.progress.emit(f"准备 {self.mesh_role} {self.mode} 3D 预览缓存")
                result = render_mesh_preview(
                    self.row,
                    Path(self.sky_dir),
                    self.use_cache,
                    self.mode,
                    self.force,
                    self.blender_path,
                    self.mesh_role,
                    self.cancel_event,
                )
                self.emit_process_output(result)
                self.debug.emit(f"⏱️ 3D {self.mesh_role} {self.action} 后台耗时 {(perf_counter() - started) * 1000:.1f}ms")
                self.finished.emit(self.action, self.row, result)
                return
            if self.action == "open":
                self.progress.emit(f"准备 Blender 打开 {self.mesh_role} mesh")
                result = open_mesh_in_blender(self.row, Path(self.sky_dir), self.use_cache, self.blender_path, self.mesh_role)
                self.emit_process_output(result)
                self.debug.emit(f"⏱️ 3D {self.mesh_role} {self.action} 后台耗时 {(perf_counter() - started) * 1000:.1f}ms")
                self.finished.emit(self.action, self.row, result)
                return
            raise ValueError(f"未知 3D 操作：{self.action}")
        except ExternalCommandCancelled:
            self.canceled.emit(self.action)
        except Exception as exc:
            self.failed.emit(self.action, str(exc))

    def emit_process_output(self, result) -> None:
        for line in getattr(result, "process_output", []):
            self.debug.emit(line)
