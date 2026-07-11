# 本文件负责 GUI 中 3D mesh 预览、重新渲染和 Blender 打开操作。
from __future__ import annotations

from dataclasses import replace
from time import perf_counter

from PyQt6.QtCore import QThread, QTimer, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QMessageBox

from models.table_columns import COLUMNS
from models.cosmetic_model import OutfitRow
from services.mesh_dialog import MESH_PREVIEW_MODES, MESH_ROLE_LABELS, MESH_ROLE_ORDER, MeshDialogMixin
from services.metadata_resolver import ClientMetadataResolver, image_dir_from_json_path
from services.mesh_worker import MeshWorker


class PreviewMixin(MeshDialogMixin):
    def start_mesh_action(self, action: str, row: OutfitRow) -> None:
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_threads:
            QMessageBox.information(self, "任务运行中", "当前已有后台任务在运行，请稍后再试。")
            return
        if not self.sky_dir_edit.text().strip():
            QMessageBox.warning(self, "缺少路径", "请先填写 Steam 光遇路径。")
            return
        self.resolve_row_metadata_for_mesh(row)
        self.mesh_preview_row = row
        self.mesh_preview_candidates = self.resolve_mesh_candidates(row)
        self.mesh_preview_active_candidate = self.default_mesh_candidate(row, self.mesh_preview_candidates)
        variants = self.resolve_mesh_variants(row, self.mesh_preview_active_candidate)
        if not variants.get("main"):
            QMessageBox.information(self, "没有 mesh", "当前条目没有 mesh 字段，且未能从客户端图标/PlaceableDefs 反查到可用模型。")
            return
        if action == "preview":
            self.start_mesh_preview_pair(row, variants, "main", self.mesh_preview_active_candidate)
            return
        render_row = self.row_for_mesh_candidate(row, self.mesh_preview_active_candidate)
        export_row = self.mesh_row_for_role(render_row, "main", variants)
        self.start_mesh_open(export_row, "main")

    def start_mesh_open(self, row: OutfitRow, mesh_role: str) -> None:
        self.mesh_action_started_at["open"] = perf_counter()
        self.mesh_thread = QThread(self)
        self.mesh_worker = MeshWorker(
            "open",
            row,
            self.sky_dir_edit.text().strip(),
            self.blender_path_edit.text().strip(),
            self.mesh_cache_enabled.isChecked(),
            mesh_role=mesh_role,
        )
        self.mesh_worker.moveToThread(self.mesh_thread)
        self.mesh_thread.started.connect(self.mesh_worker.run)
        self.mesh_worker.progress.connect(self.on_mesh_progress)
        self.mesh_worker.debug.connect(self.on_mesh_debug)
        self.mesh_worker.finished.connect(self.on_mesh_finished)
        self.mesh_worker.failed.connect(self.on_mesh_failed)
        self.mesh_worker.finished.connect(self.mesh_thread.quit)
        self.mesh_worker.failed.connect(self.mesh_thread.quit)
        self.mesh_thread.finished.connect(self.cleanup_mesh_thread)
        self.start_spinner("Blender打开中")
        self.mesh_thread.start()

    def start_mesh_preview_pair(
        self,
        row: OutfitRow,
        variants: dict[str, str] | None = None,
        mesh_role: str | None = None,
        candidate: dict | None = None,
    ) -> None:
        self.mesh_preview_row = row
        if candidate is not None:
            self.mesh_preview_active_candidate = candidate
        self.mesh_preview_render_row = self.row_for_mesh_candidate(row, self.mesh_preview_active_candidate)
        if variants is not None:
            self.mesh_preview_variants = variants
        if mesh_role is not None:
            self.mesh_preview_role = mesh_role
        if not self.mesh_preview_variants.get(self.mesh_preview_role):
            self.mesh_preview_role = next((role for role in MESH_ROLE_ORDER if self.mesh_preview_variants.get(role)), "main")
        self.mesh_action_started_at["preview_pair"] = perf_counter()
        if self.mesh_dialog is None or not self.mesh_dialog.isVisible():
            self.show_mesh_preview_dialog(row)
        else:
            title_row = self.mesh_preview_render_row or row
            self.mesh_dialog.setWindowTitle(f"🧊 3D 渲染预览 - {title_row.internal_name or row.name_en or row.name_cn}")
        self.update_mesh_candidate_controls()
        self.update_mesh_role_controls()
        self.reset_mesh_preview_panels()
        self.mesh_preview_running = set(MESH_PREVIEW_MODES)
        self.mesh_preview_pending_modes = list(MESH_PREVIEW_MODES)
        self.update_mesh_candidate_controls()
        if self.mesh_preview_role_combo is not None:
            self.mesh_preview_role_combo.setEnabled(False)
        if self.mesh_preview_open_button is not None:
            self.mesh_preview_open_button.setEnabled(False)
        self.start_spinner("3D预览渲染中")
        self.start_next_mesh_preview_mode()

    def start_next_mesh_preview_mode(self) -> None:
        if not self.mesh_preview_pending_modes or self.mesh_preview_row is None:
            return
        mode = self.mesh_preview_pending_modes.pop(0)
        self.start_mesh_preview_mode(
            self.mesh_preview_row,
            mode,
            self.mesh_cache_enabled.isChecked(),
            False,
        )

    def start_mesh_preview_mode(self, row: OutfitRow, mode: str, use_cache: bool, force: bool) -> None:
        if mode in self.mesh_preview_threads:
            return
        render_row = self.mesh_preview_render_row or row
        export_row = self.mesh_row_for_role(render_row, self.mesh_preview_role, self.mesh_preview_variants)
        self.mesh_preview_running.add(mode)
        self.update_mesh_role_controls()
        self.update_mesh_candidate_controls()
        self.mesh_action_started_at[f"preview_{mode}"] = perf_counter()
        self.start_spinner("3D预览渲染中")
        thread = QThread(self)
        worker = MeshWorker(
            f"preview_{mode}",
            export_row,
            self.sky_dir_edit.text().strip(),
            self.blender_path_edit.text().strip(),
            use_cache,
            mode,
            force,
            self.mesh_preview_role,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self.on_mesh_progress)
        worker.debug.connect(self.on_mesh_debug)
        worker.finished.connect(self.on_mesh_finished)
        worker.failed.connect(self.on_mesh_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(lambda mode=mode: self.cleanup_mesh_preview_thread(mode))
        self.mesh_preview_threads[mode] = thread
        self.mesh_preview_workers[mode] = worker
        status = self.mesh_preview_status_labels.get(mode)
        if status is not None:
            status.setText("🔄 准备重新渲染 |" if force else "🧊 准备渲染 |")
        button = self.mesh_preview_buttons.get(mode)
        if button is not None:
            button.setEnabled(False)
        thread.start()

    def rerender_mesh_preview(self, mode: str) -> None:
        if self.mesh_preview_row is None:
            return
        self.start_mesh_preview_mode(self.mesh_preview_row, mode, True, True)

    def on_mesh_role_changed(self, _index: int) -> None:
        if self.mesh_preview_role_combo is None or self.mesh_preview_row is None:
            return
        role = str(self.mesh_preview_role_combo.currentData() or "")
        if not role or role == self.mesh_preview_role:
            return
        if self.mesh_preview_running:
            self.update_mesh_role_controls()
            return
        self.mesh_preview_role = role
        self.start_mesh_preview_pair(self.mesh_preview_row, self.mesh_preview_variants, role)

    def open_current_mesh_in_blender(self) -> None:
        if self.mesh_preview_row is None:
            return
        if self.mesh_preview_running:
            QMessageBox.information(self, "3D 渲染运行中", "当前 3D 预览还在渲染，请完成后再打开 Blender。")
            return
        if self.mesh_thread is not None:
            QMessageBox.information(self, "Blender 打开运行中", "当前已有 Blender 打开任务在运行，请稍后再试。")
            return
        render_row = self.mesh_preview_render_row or self.mesh_preview_row
        export_row = self.mesh_row_for_role(render_row, self.mesh_preview_role, self.mesh_preview_variants)
        if not export_row.mesh:
            QMessageBox.information(self, "没有 mesh", f"{MESH_ROLE_LABELS.get(self.mesh_preview_role, self.mesh_preview_role)} 缺失。")
            return
        self.start_mesh_open(export_row, self.mesh_preview_role)

    def resolve_mesh_variants(self, row: OutfitRow, candidate: dict | None = None) -> dict[str, str]:
        if candidate is not None:
            return {
                "main": str(candidate.get("mesh") or row.mesh),
                "placeable": str(candidate.get("placeable_mesh") or ""),
                "carry": str(candidate.get("carry_mesh") or ""),
            }
        variants = {"main": row.mesh, "placeable": "", "carry": ""}
        try:
            resolver = ClientMetadataResolver(
                self.resolve_ui_path(self.sky_dir_edit.text()),
                image_dir_from_json_path(self.resolve_ui_path(self.json_edit.text())),
                self.existing_rows,
            )
            variants.update(resolver.mesh_variants_for_row(row))
        except Exception as exc:
            self.warning(f"⚠️ 解析 mesh 类型失败：type={row.type} id={row.id} {exc}")
        if not variants.get("main"):
            variants["main"] = row.mesh
        return variants

    def resolve_mesh_candidates(self, row: OutfitRow) -> list[dict]:
        recovery = self.metadata_recovery_by_key.get(f"{row.type}:{row.id}", {})
        status = str(recovery.get("status") or "") if isinstance(recovery, dict) else ""
        raw_candidates = recovery.get("top_candidates", []) if isinstance(recovery, dict) else []
        candidates: list[dict] = []
        seen: set[str] = set()
        for rank, item in enumerate(raw_candidates, 1):
            if not isinstance(item, dict):
                continue
            internal_name = str(item.get("internal_name") or "")
            if not internal_name or internal_name in seen:
                continue
            candidate = dict(item)
            candidate["rank"] = rank
            candidate["recovery_status"] = status
            candidates.append(candidate)
            seen.add(internal_name)
        if candidates:
            return candidates
        try:
            resolver = ClientMetadataResolver(
                self.resolve_ui_path(self.sky_dir_edit.text()),
                image_dir_from_json_path(self.resolve_ui_path(self.json_edit.text())),
                self.existing_rows,
            )
            direct = resolver.resolve_direct_candidate(row)
            if direct is not None:
                candidate = direct.as_dict()
                candidate["rank"] = 1
                candidate["recovery_status"] = "direct"
                return [candidate]
        except Exception as exc:
            self.warning(f"⚠️ 解析 3D 候选失败：type={row.type} id={row.id} {exc}")
        return []

    @staticmethod
    def default_mesh_candidate(row: OutfitRow, candidates: list[dict]) -> dict | None:
        if not candidates:
            return None
        if row.internal_name:
            exact = next(
                (candidate for candidate in candidates if str(candidate.get("internal_name") or "") == row.internal_name),
                None,
            )
            if exact is not None:
                return exact
        return candidates[0]

    @staticmethod
    def row_for_mesh_candidate(row: OutfitRow, candidate: dict | None) -> OutfitRow:
        if candidate is None:
            return row
        return replace(
            row,
            internal_name=str(candidate.get("internal_name") or row.internal_name),
            icon=str(candidate.get("icon") or row.icon),
            mesh=str(candidate.get("mesh") or row.mesh),
            season=str(candidate.get("season") or row.season),
        )

    def mesh_row_for_role(self, row: OutfitRow, mesh_role: str, variants: dict[str, str]) -> OutfitRow:
        mesh = variants.get(mesh_role) or variants.get("main") or row.mesh
        return replace(row, mesh=mesh)

    def on_mesh_progress(self, message: str) -> None:
        self.progress_stage = message
        self.tick_spinner()

    def on_mesh_debug(self, message: str) -> None:
        self.log_message(message, "debug")

    def on_mesh_finished(self, action: str, row: OutfitRow, result) -> None:
        if action.startswith("preview"):
            mode = result.mode
            mesh_role = getattr(result, "mesh_role", self.mesh_preview_role)
            self.mesh_preview_running.discard(mode)
            pixmap = QPixmap(str(result.preview_path))
            if pixmap.isNull():
                image_label = self.mesh_preview_image_labels.get(mode)
                if image_label:
                    image_label.setText("⚠️ 预览图加载失败")
                    image_label.setToolTip(str(result.preview_path))
                button = self.mesh_preview_buttons.get(mode)
                if button:
                    button.setEnabled(True)
                self.info(f"3D {mesh_role} {mode} 预览图加载失败：{result.preview_path}")
                self.finish_mesh_preview_if_done()
                return
            image_label = self.mesh_preview_image_labels.get(mode)
            if image_label:
                scaled = pixmap.scaled(320, 320, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                image_label.setPixmap(scaled)
            status_label = self.mesh_preview_status_labels.get(mode)
            if status_label:
                cache_text = "💾 命中缓存" if result.cached else "✅ 已渲染"
                status_label.setText(f"{cache_text} | {mesh_role}")
                status_label.setToolTip(str(result.preview_path))
            button = self.mesh_preview_buttons.get(mode)
            if button:
                button.setEnabled(True)
            self.info(f"3D {mesh_role} {mode} 预览完成：type={row.type} id={row.id} mesh={row.mesh} path={result.preview_path}")
            self.finish_mesh_preview_if_done()
        else:
            self.stop_spinner()
            started = self.mesh_action_started_at.pop(action, 0.0)
            if started:
                self.debug_timing("3D 打开 Blender", started, show_footer=True, row=f"{row.type}:{row.id}", mesh_role=getattr(result, "mesh_role", "main"))
            self.info(f"已在 Blender 中打开模型：type={row.type} id={row.id} mesh_role={getattr(result, 'mesh_role', 'main')} mesh={row.mesh} obj={result.obj_path}")
        self.update_status()

    def on_mesh_failed(self, action: str, message: str) -> None:
        if action.startswith("preview"):
            mode = action.removeprefix("preview_")
            self.mesh_preview_running.discard(mode)
            status_label = self.mesh_preview_status_labels.get(mode)
            image_label = self.mesh_preview_image_labels.get(mode)
            if status_label:
                status_label.setText("⚠️ 渲染失败")
                status_label.setToolTip(message)
            if image_label:
                image_label.setText("⚠️ 渲染失败")
                image_label.setToolTip(message)
            button = self.mesh_preview_buttons.get(mode)
            if button:
                button.setEnabled(True)
            self.finish_mesh_preview_if_done()
        else:
            self.stop_spinner()
            if self.mesh_dialog_status:
                self.mesh_dialog_status.setText(f"3D 操作失败：{message}")
        self.error("3D 操作失败", RuntimeError(message))

    def finish_mesh_preview_if_done(self) -> None:
        if not self.mesh_preview_running:
            self.stop_spinner()
            self.update_mesh_role_controls()
            self.update_mesh_candidate_controls()
            started = self.mesh_action_started_at.pop("preview_pair", 0.0)
            if started and self.mesh_preview_row is not None:
                self.debug_timing(
                    "3D 预览渲染",
                    started,
                    show_footer=True,
                    row=f"{self.mesh_preview_row.type}:{self.mesh_preview_row.id}",
                    mesh_role=self.mesh_preview_role,
                    mesh=self.mesh_preview_variants.get(self.mesh_preview_role, ""),
                )

    def resolve_row_metadata_for_mesh(self, row: OutfitRow) -> None:
        started = perf_counter()
        try:
            resolver = ClientMetadataResolver(
                self.resolve_ui_path(self.sky_dir_edit.text()),
                image_dir_from_json_path(self.resolve_ui_path(self.json_edit.text())),
                self.existing_rows,
            )
            changed = resolver.apply_direct_outfit_metadata(row)
            candidate = None
            if not changed and row.internal_name and row.icon and row.mesh:
                return
            if not changed:
                candidate = resolver.resolve_row(row)
                if candidate is None:
                    return
                changed = resolver.apply_to_row(row, candidate)
            if not changed:
                return
            self.update_row_cells(row)
            source = "OutfitDefs/PlaceableDefs" if candidate is None else candidate.source
            internal_name = row.internal_name if candidate is None else candidate.internal_name
            score_text = "" if candidate is None else f" score={candidate.score:.1f}"
            self.info(
                "点击 3D 时补全客户端字段："
                f"type={row.type} id={row.id} fields={','.join(changed)} "
                f"source={source} internal_name={internal_name} mesh={row.mesh}{score_text}"
            )
            self.debug_timing("点击 3D 补全客户端字段", started, row=f"{row.type}:{row.id}", fields=",".join(changed))
        except Exception as exc:
            self.warning(f"⚠️ 点击 3D 时补全客户端字段失败：type={row.type} id={row.id} {exc}")
            self.debug_timing("点击 3D 补全客户端字段失败", started, row=f"{row.type}:{row.id}")

    def update_row_cells(self, row: OutfitRow) -> None:
        for table in (self.all_table, self.delta_table, self.preview_table):
            table.blockSignals(True)
            try:
                for index in range(table.rowCount()):
                    item = table.item(index, 0)
                    if item is None:
                        continue
                    target = item.data(Qt.ItemDataRole.UserRole)
                    if target is not row and not (
                        isinstance(target, OutfitRow) and target.type == row.type and target.id == row.id
                    ):
                        continue
                    for column_name in ("internal_name", "icon", "mesh", "season"):
                        column_index = COLUMNS.index(column_name)
                        cell = table.item(index, column_index)
                        if cell is not None:
                            cell.setText(str(getattr(row, column_name)))
            finally:
                table.blockSignals(False)

    def cleanup_mesh_thread(self) -> None:
        if self.mesh_worker:
            self.mesh_worker.deleteLater()
        if self.mesh_thread:
            self.mesh_thread.deleteLater()
        self.mesh_worker = None
        self.mesh_thread = None

    def cleanup_mesh_preview_thread(self, mode: str) -> None:
        worker = self.mesh_preview_workers.pop(mode, None)
        thread = self.mesh_preview_threads.pop(mode, None)
        if worker:
            worker.deleteLater()
        if thread:
            thread.deleteLater()
        if self.mesh_preview_pending_modes:
            QTimer.singleShot(0, self.start_next_mesh_preview_mode)
