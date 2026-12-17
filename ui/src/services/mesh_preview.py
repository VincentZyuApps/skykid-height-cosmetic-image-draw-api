# 本文件负责 GUI 的 3D 入口、metadata 解析和 Blender 打开操作。
from __future__ import annotations

from dataclasses import replace
from time import perf_counter

from PyQt6.QtCore import QThread, Qt
from PyQt6.QtWidgets import QMessageBox

from models.table_columns import COLUMNS
from models.cosmetic_model import OutfitRow
from services.metadata_review import recovery_candidates
from services.metadata_resolver import ClientMetadataResolver, image_dir_from_json_path
from services.mesh_worker import MeshWorker


class PreviewMixin:
    def start_mesh_action(self, action: str, row: OutfitRow) -> None:
        if self.analyze_thread is not None:
            QMessageBox.information(self, "分析运行中", "当前正在分析客户端资源，请分析完成后再打开 3D。")
            return
        if not self.sky_dir_edit.text().strip():
            QMessageBox.warning(self, "缺少路径", "请先填写 Steam 光遇路径。")
            return
        self.resolve_row_metadata_for_mesh(row)
        if action == "preview":
            self.mesh_preview_manager.open_preview(row)
            return
        candidates = self.resolve_mesh_candidates(row)
        candidate = self.default_mesh_candidate(row, candidates)
        variants = self.resolve_mesh_variants(row, candidate)
        render_row = self.row_for_mesh_candidate(row, candidate)
        export_row = self.mesh_row_for_role(render_row, "main", variants)
        if not export_row.mesh:
            QMessageBox.information(self, "没有 mesh", "当前条目没有可用于 Blender 的代表性 mesh。")
            return
        self.start_mesh_open(export_row, "main")

    def start_mesh_candidate_preview(self, row: OutfitRow, candidate: dict) -> None:
        if self.analyze_thread is not None:
            QMessageBox.information(self, "分析运行中", "当前正在分析客户端资源，请分析完成后再预览候选。")
            return
        if not self.sky_dir_edit.text().strip():
            QMessageBox.warning(self, "缺少路径", "请先填写 Steam 光遇路径。")
            return
        self.mesh_preview_manager.open_preview(row, candidate)

    def start_mesh_open(self, row: OutfitRow, mesh_role: str) -> None:
        if self.mesh_thread is not None:
            QMessageBox.information(self, "Blender 打开运行中", "当前已有 Blender 打开任务，请稍后再试。")
            return
        started = perf_counter()
        self.mesh_thread = QThread(self)
        self.mesh_worker = MeshWorker(
            "open", row, self.sky_dir_edit.text().strip(), self.blender_path_edit.text().strip(),
            self.mesh_cache_enabled.isChecked(), mesh_role=mesh_role,
        )
        worker = self.mesh_worker
        thread = self.mesh_thread
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(lambda message: self.set_footer_status(f"🧡 Blender 打开中 | {message}"))
        worker.debug.connect(lambda message: self.log_message(message, "debug"))
        worker.finished.connect(
            lambda _action, result_row, result: self._on_mesh_open_finished(started, result_row, result)
        )
        worker.failed.connect(lambda _action, message: self._on_mesh_open_failed(message))
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(self.cleanup_mesh_thread)
        thread.start()

    def _on_mesh_open_finished(self, started: float, row: OutfitRow, result) -> None:
        self.debug_timing(
            "3D 打开 Blender", started, show_footer=True,
            row=f"{row.type}:{row.id}", mesh_role=getattr(result, "mesh_role", "main"),
        )
        self.info(
            f"已在 Blender 中打开模型：type={row.type} id={row.id} "
            f"mesh_role={getattr(result, 'mesh_role', 'main')} mesh={row.mesh} obj={result.obj_path}"
        )
        self.update_status()

    def _on_mesh_open_failed(self, message: str) -> None:
        self.error("3D 打开 Blender 失败", RuntimeError(message))

    def cleanup_mesh_thread(self) -> None:
        if self.mesh_worker is not None:
            self.mesh_worker.deleteLater()
        if self.mesh_thread is not None:
            self.mesh_thread.deleteLater()
        self.mesh_worker = None
        self.mesh_thread = None
        self.mesh_preview_manager.update_status()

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
        candidates = recovery_candidates(recovery if isinstance(recovery, dict) else None)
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

    @staticmethod
    def mesh_row_for_role(row: OutfitRow, mesh_role: str, variants: dict[str, str]) -> OutfitRow:
        return replace(row, mesh=variants.get(mesh_role) or variants.get("main") or row.mesh)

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
            score = "" if candidate is None else f" score={candidate.score:.1f}"
            self.info(
                f"点击 3D 时补全客户端字段：type={row.type} id={row.id} "
                f"fields={','.join(changed)} source={source} internal_name={row.internal_name} mesh={row.mesh}{score}"
            )
            self.debug_timing("点击 3D 补全客户端字段", started, row=f"{row.type}:{row.id}", fields=",".join(changed))
        except Exception as exc:
            self.warning(f"⚠️ 点击 3D 时补全客户端字段失败：type={row.type} id={row.id} {exc}")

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
                    for name in ("name_en_camel", "internal_name", "icon", "mesh", "season"):
                        cell = table.item(index, COLUMNS.index(name))
                        if cell is not None:
                            cell.setText(str(getattr(row, name)))
            finally:
                table.blockSignals(False)
