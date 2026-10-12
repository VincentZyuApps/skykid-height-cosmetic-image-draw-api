# 本文件负责多个 3D 预览窗口、全局 Blender 队列和取消清理。
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from time import perf_counter

from PyQt6.QtCore import QObject, QThread, QTimer, Qt
from PyQt6.QtWidgets import QMessageBox

from models.cosmetic_model import OutfitRow
from services.mesh_dialog import MESH_PREVIEW_MODES, MESH_ROLE_LABELS, MeshPreviewDialog
from services.mesh_session import MeshPreviewSession
from services.mesh_worker import MeshWorker


@dataclass
class RenderJob:
    key: str
    generation: int
    mode: str
    role: str
    thread: QThread
    worker: MeshWorker
    started_at: float


class MeshPreviewManager(QObject):
    def __init__(self, owner, max_windows: int = 10, max_concurrent_renders: int = 3) -> None:
        super().__init__(owner)
        self.owner = owner
        self.sessions: dict[str, MeshPreviewSession] = {}
        self.jobs: dict[str, RenderJob] = {}
        self.ready: deque[str] = deque()
        self.max_windows = 10
        self.max_concurrent_renders = 3
        self.shutting_down = False
        self.spinner_index = 0
        self.spinner_frame = "|"
        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.tick)
        self.update_limits(max_windows, max_concurrent_renders)

    def update_limits(self, max_windows: int, max_concurrent_renders: int) -> None:
        self.max_windows = max(1, min(30, int(max_windows)))
        self.max_concurrent_renders = max(1, min(10, int(max_concurrent_renders), self.max_windows))
        self._pump()
        self.update_status()

    def open_preview(self, row: OutfitRow, candidate: dict | None = None) -> None:
        key = self.row_key(row)
        current = self.sessions.get(key)
        if current is not None:
            if not current.closing:
                current.dialog.focus_window()
                self.owner.info(f"🧊 已聚焦现有 3D 窗口：{key}")
            else:
                QMessageBox.information(self.owner, "3D 窗口正在关闭", "当前物品的旧窗口仍在终止 Blender，请稍后再打开。")
            return
        if self.active_window_count >= self.max_windows:
            QMessageBox.information(
                self.owner,
                "达到 3D 窗口上限",
                f"当前最多同时打开 {self.max_windows} 个独立 3D 窗口。\n\n请关闭一个窗口，或在“应用设置”中提高上限。",
            )
            return
        candidates = self.owner.resolve_mesh_candidates(row)
        active = self._normalize_candidate(candidate, candidates) if candidate is not None else self.owner.default_mesh_candidate(row, candidates)
        variants = self.owner.resolve_mesh_variants(row, active)
        if not variants.get("main"):
            QMessageBox.information(self.owner, "没有 mesh", "当前条目没有 mesh 字段，且未能从客户端资源反查到可用模型。")
            return
        render_row = self.owner.row_for_mesh_candidate(row, active)
        role = next((name for name in ("main", "placeable", "carry") if variants.get(name)), "main")
        dialog = MeshPreviewDialog(self.owner, row)
        session = MeshPreviewSession(key, row, dialog, candidates, active, variants, render_row, role)
        self.sessions[key] = session
        self._connect_dialog(session)
        dialog.set_context(row, variants, candidates, active, role)
        dialog.show()
        self.request_render(key, MESH_PREVIEW_MODES)
        self.owner.info(f"🧊 已打开独立 3D 窗口：{key} windows={self.active_window_count}/{self.max_windows}")

    def request_render(self, key: str, modes: tuple[str, ...], force: bool = False) -> None:
        session = self.sessions.get(key)
        if session is None or session.closing:
            return
        if session.busy:
            QMessageBox.information(session.dialog, "3D 渲染运行中", "请等待当前窗口的渲染完成后再切换或重新渲染。")
            return
        generation = session.begin(modes)
        session.dialog.setProperty("mesh_force_render", force)
        self._remove_ready(key)
        self.ready.append(key)
        self.owner.debug(
            f"🧵 3D 任务入队：row={key} generation={generation} modes={','.join(modes)} force={force}"
        )
        self._pump()
        self.update_status()

    def close_session(self, key: str) -> None:
        session = self.sessions.get(key)
        if session is None or session.closing:
            return
        session.closing = True
        session.pending_modes.clear()
        self._remove_ready(key)
        job = self.jobs.get(key)
        if job is not None:
            job.worker.cancel()
            self.owner.info(f"🛑 正在终止窗口 {key} 的 Blender：mode={job.mode}")
        else:
            self._finalize_session(key)
        self.update_status()

    def close_all(self) -> None:
        for key in list(self.sessions):
            self.close_session(key)

    def shutdown(self, wait_ms: int = 5000) -> None:
        self.shutting_down = True
        self.timer.stop()
        self.close_all()
        for job in list(self.jobs.values()):
            job.worker.cancel()
            job.thread.quit()
        for job in list(self.jobs.values()):
            if not job.thread.wait(wait_ms):
                self.owner.warning(f"⚠️ 等待 3D Worker 退出超过 {wait_ms}ms，继续等待安全收尾：row={job.key}")
                job.thread.wait()
        self.sessions.clear()
        self.jobs.clear()
        self.ready.clear()

    def refresh_candidate_status(self, row: OutfitRow, candidate: dict, status: str) -> None:
        session = self.sessions.get(self.row_key(row))
        if session is None or session.closing:
            return
        name = str(candidate.get("internal_name") or "")
        for item in session.candidates:
            if str(item.get("internal_name") or "") == name:
                item["recovery_status"] = status
        session.dialog.set_context(session.row, session.variants, session.candidates, session.active_candidate, session.role)
        session.dialog.set_busy(session.busy)

    def rerender_all_open(self) -> None:
        for key, session in list(self.sessions.items()):
            if not session.closing and not session.busy:
                self.request_render(key, MESH_PREVIEW_MODES, True)

    @property
    def active_window_count(self) -> int:
        return sum(not session.closing for session in self.sessions.values())

    @property
    def queued_mode_count(self) -> int:
        return sum(len(session.pending_modes) for session in self.sessions.values() if not session.closing)

    @property
    def has_active_renders(self) -> bool:
        return bool(self.jobs or self.ready or self.queued_mode_count)

    def tick(self) -> None:
        frames = ("|", "/", "-", "\\")
        frame = frames[self.spinner_index % len(frames)]
        self.spinner_index += 1
        self.spinner_frame = frame
        for session in self.sessions.values():
            if not session.closing:
                session.dialog.tick(frame)
        self.update_status()

    def update_status(self) -> None:
        active = self.active_window_count
        running = len(self.jobs)
        queued = self.queued_mode_count
        if running or queued:
            self.timer.start()
            text = (
                f"🧊 3D 渲染 {self.spinner_frame} | {running}/{self.max_concurrent_renders}｜"
                f"窗口 {active}/{self.max_windows}｜排队 {queued}"
            )
            if not getattr(self.owner, "spinner_prefix", ""):
                self.owner.set_footer_status(text)
        else:
            self.timer.stop()
            if active and not getattr(self.owner, "spinner_prefix", ""):
                self.owner.set_footer_status(f"✅ 3D 空闲｜窗口 {active}/{self.max_windows}")
            elif not active and not getattr(self.owner, "spinner_prefix", ""):
                self.owner.set_footer_status("✅ 空闲")

    def _connect_dialog(self, session: MeshPreviewSession) -> None:
        key = session.key
        session.dialog.role_changed.connect(lambda role, value=key: self._change_role(value, role))
        session.dialog.rerender_requested.connect(lambda mode, value=key: self.request_render(value, (mode,), True))
        session.dialog.candidate_preview_requested.connect(lambda candidate, value=key: self._preview_candidate(value, candidate))
        session.dialog.candidate_apply_requested.connect(lambda candidate, value=key: self._apply_candidate(value, candidate))
        session.dialog.open_requested.connect(lambda value=key: self._open_blender(value))
        session.dialog.close_requested.connect(lambda value=key: self.close_session(value))

    def _change_role(self, key: str, role: str) -> None:
        session = self.sessions.get(key)
        if session is None or session.busy or not session.variants.get(role):
            return
        session.role = role
        session.dialog.set_context(session.row, session.variants, session.candidates, session.active_candidate, role)
        self.request_render(key, MESH_PREVIEW_MODES)

    def _preview_candidate(self, key: str, candidate: dict) -> None:
        session = self.sessions.get(key)
        if session is None or session.busy:
            return
        variants = self.owner.resolve_mesh_variants(session.row, candidate)
        role = session.role if variants.get(session.role) else "main"
        render_row = self.owner.row_for_mesh_candidate(session.row, candidate)
        session.replace_context(session.candidates, candidate, variants, render_row, role)
        self.request_render(key, MESH_PREVIEW_MODES)

    def _apply_candidate(self, key: str, candidate: dict) -> None:
        session = self.sessions.get(key)
        if session is None or session.busy:
            return
        changed = self.owner.apply_client_metadata_candidate(session.row, candidate, "3D 候选复核")
        if changed is None:
            return
        candidates = self.owner.resolve_mesh_candidates(session.row)
        name = str(candidate.get("internal_name") or "")
        active = next((item for item in candidates if str(item.get("internal_name") or "") == name), candidate)
        variants = self.owner.resolve_mesh_variants(session.row, active)
        render_row = self.owner.row_for_mesh_candidate(session.row, active)
        session.replace_context(candidates, active, variants, render_row, session.role)

    def _open_blender(self, key: str) -> None:
        session = self.sessions.get(key)
        if session is None or session.busy:
            return
        mesh = session.variants.get(session.role) or session.variants.get("main")
        if not mesh:
            QMessageBox.information(session.dialog, "没有 mesh", f"{MESH_ROLE_LABELS.get(session.role, session.role)} 缺失。")
            return
        if self.owner.mesh_thread is not None:
            QMessageBox.information(session.dialog, "Blender 打开运行中", "当前已有 Blender 打开任务运行，请稍后再试。")
            return
        row = self.owner.mesh_row_for_role(session.render_row, session.role, session.variants)
        self.owner.start_mesh_open(row, session.role)

    def _pump(self) -> None:
        if self.shutting_down:
            return
        while len(self.jobs) < self.max_concurrent_renders and self.ready:
            key = self.ready.popleft()
            session = self.sessions.get(key)
            if session is None or session.closing or key in self.jobs:
                continue
            mode = session.next_mode()
            if mode is None:
                continue
            self._start_job(session, mode)

    def _start_job(self, session: MeshPreviewSession, mode: str) -> None:
        row = self.owner.mesh_row_for_role(session.render_row, session.role, session.variants)
        force = bool(session.dialog.property("mesh_force_render"))
        thread = QThread(self)
        worker = MeshWorker(
            f"preview_{mode}", row, self.owner.sky_dir_edit.text().strip(),
            self.owner.blender_path_edit.text().strip(), self.owner.mesh_cache_enabled.isChecked(),
            mode, force, session.role,
        )
        worker.moveToThread(thread)
        generation = session.generation
        key = session.key
        thread.started.connect(worker.run)
        worker.progress.connect(lambda message, k=key, g=generation, m=mode: self._on_progress(k, g, m, message))
        worker.debug.connect(lambda message: self.owner.log_message(message, "debug"))
        worker.finished.connect(lambda _action, result_row, result, k=key, g=generation, m=mode: self._on_success(k, g, m, result_row, result))
        worker.failed.connect(lambda _action, message, k=key, g=generation, m=mode: self._on_failure(k, g, m, message))
        worker.canceled.connect(lambda _action, k=key, g=generation, m=mode: self._on_canceled(k, g, m))
        for signal in (worker.finished, worker.failed, worker.canceled):
            signal.connect(thread.quit, Qt.ConnectionType.DirectConnection)
        thread.finished.connect(lambda k=key, g=generation, m=mode: self._on_thread_finished(k, g, m))
        self.jobs[key] = RenderJob(key, generation, mode, session.role, thread, worker, perf_counter())
        session.dialog.set_mode_state(mode, "running", f"{session.role} | 准备中")
        thread.start()

    def _on_progress(self, key: str, generation: int, mode: str, message: str) -> None:
        session = self._current_session(key, generation, mode)
        if session is not None:
            session.dialog.set_mode_state(mode, "running", message)

    def _on_success(self, key: str, generation: int, mode: str, row: OutfitRow, result) -> None:
        session = self._current_session(key, generation, mode)
        if session is None or session.closing:
            return
        session.dialog.show_result(mode, result.preview_path, result.cached, result.mesh_role)
        elapsed = (perf_counter() - self.jobs[key].started_at) * 1000
        self.owner.info(
            f"3D {result.mesh_role} {mode} 预览完成：type={row.type} id={row.id} mesh={row.mesh} path={result.preview_path}"
        )
        self.owner.debug(f"⏱️ 3D 窗口渲染耗时 {elapsed:.1f}ms | row={key} mode={mode} role={result.mesh_role}")

    def _on_failure(self, key: str, generation: int, mode: str, message: str) -> None:
        session = self._current_session(key, generation, mode)
        if session is not None and not session.closing:
            session.dialog.show_failure(mode, message)
        self.owner.warning(f"⚠️ 3D 渲染失败：row={key} mode={mode} message={message}")

    def _on_canceled(self, key: str, generation: int, mode: str) -> None:
        session = self._current_session(key, generation, mode)
        if session is not None and not session.closing:
            session.dialog.set_mode_state(mode, "canceled", "用户关闭窗口或应用退出")

    def _on_thread_finished(self, key: str, generation: int, mode: str) -> None:
        job = self.jobs.get(key)
        if job is None or job.generation != generation or job.mode != mode:
            return
        self.jobs.pop(key, None)
        job.worker.deleteLater()
        job.thread.deleteLater()
        session = self.sessions.get(key)
        if session is not None:
            session.finish_mode()
            if session.closing:
                self._finalize_session(key)
            elif session.pending_modes:
                self.ready.append(key)
        self._pump()
        self.update_status()

    def _current_session(self, key: str, generation: int, mode: str) -> MeshPreviewSession | None:
        session = self.sessions.get(key)
        if session is None or session.generation != generation or session.running_mode != mode:
            return None
        return session

    def _finalize_session(self, key: str) -> None:
        session = self.sessions.pop(key, None)
        if session is not None:
            session.dialog.deleteLater()
            self.owner.info(f"🧹 已关闭并清理 3D 窗口：{key}")

    def _remove_ready(self, key: str) -> None:
        self.ready = deque(item for item in self.ready if item != key)

    @staticmethod
    def _normalize_candidate(candidate: dict, candidates: list[dict]) -> dict:
        name = str(candidate.get("internal_name") or "")
        existing = next((item for item in candidates if str(item.get("internal_name") or "") == name), None)
        if existing is not None:
            return existing
        value = dict(candidate)
        value["rank"] = int(value.get("rank", 0) or len(candidates) + 1)
        candidates.append(value)
        return value

    @staticmethod
    def row_key(row: OutfitRow) -> str:
        return f"{row.type}:{row.id}"
