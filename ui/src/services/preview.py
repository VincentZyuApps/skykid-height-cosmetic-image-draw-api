# 本文件负责 GUI 中 3D mesh 预览、重新渲染和 Blender 打开操作。
from __future__ import annotations

from PyQt6.QtCore import QThread, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from models.cosmetic import OutfitRow
from services.task import MeshWorker


class PreviewMixin:
    def start_mesh_action(self, action: str, row: OutfitRow) -> None:
        if self.analyze_thread is not None or self.mesh_thread is not None or self.mesh_preview_threads:
            QMessageBox.information(self, "任务运行中", "当前已有后台任务在运行，请稍后再试。")
            return
        if not self.sky_dir_edit.text().strip():
            QMessageBox.warning(self, "缺少路径", "请先填写 Steam 光遇路径。")
            return
        if not row.mesh:
            QMessageBox.information(self, "没有 mesh", "当前条目没有 mesh 字段，无法进行 3D 操作。")
            return
        if action == "preview":
            self.start_mesh_preview_pair(row)
            return
        self.mesh_thread = QThread(self)
        self.mesh_worker = MeshWorker(
            action,
            row,
            self.sky_dir_edit.text().strip(),
            self.blender_path_edit.text().strip(),
            self.mesh_cache_enabled.isChecked(),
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

    def start_mesh_preview_pair(self, row: OutfitRow) -> None:
        self.show_mesh_preview_dialog(row)
        self.mesh_preview_running = {"gray", "color"}
        self.start_spinner("3D预览渲染中")
        for mode in ("gray", "color"):
            self.start_mesh_preview_mode(row, mode, self.mesh_cache_enabled.isChecked(), False)

    def start_mesh_preview_mode(self, row: OutfitRow, mode: str, use_cache: bool, force: bool) -> None:
        if mode in self.mesh_preview_threads:
            return
        self.mesh_preview_running.add(mode)
        self.start_spinner("3D预览渲染中")
        thread = QThread(self)
        worker = MeshWorker(
            f"preview_{mode}",
            row,
            self.sky_dir_edit.text().strip(),
            self.blender_path_edit.text().strip(),
            use_cache,
            mode,
            force,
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

    def show_mesh_preview_dialog(self, row: OutfitRow) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(f"🧊 3D 渲染预览 - {row.internal_name or row.name_en}")
        layout = QVBoxLayout(dialog)
        preview_layout = QHBoxLayout()
        preview_layout.setSpacing(12)
        self.mesh_preview_status_labels = {}
        self.mesh_preview_image_labels = {}
        self.mesh_preview_buttons = {}
        self.mesh_preview_row = row
        for mode, title in (("gray", "⚪ 灰色"), ("color", "🌈 彩色")):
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
        self.mesh_dialog_status = None
        self.mesh_dialog_image = None
        dialog.setFixedSize(720, 470)
        dialog.show()
        self.mesh_dialog = dialog

    def on_mesh_progress(self, message: str) -> None:
        self.progress_stage = message
        self.tick_spinner()

    def on_mesh_debug(self, message: str) -> None:
        self.log_message(message, "debug")

    def on_mesh_finished(self, action: str, row: OutfitRow, result) -> None:
        if action.startswith("preview"):
            mode = result.mode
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
                self.info(f"3D {mode} 预览图加载失败：{result.preview_path}")
                self.finish_mesh_preview_if_done()
                return
            image_label = self.mesh_preview_image_labels.get(mode)
            if image_label:
                scaled = pixmap.scaled(320, 320, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                image_label.setPixmap(scaled)
            status_label = self.mesh_preview_status_labels.get(mode)
            if status_label:
                cache_text = "💾 命中缓存" if result.cached else "✅ 已渲染"
                status_label.setText(cache_text)
                status_label.setToolTip(str(result.preview_path))
            button = self.mesh_preview_buttons.get(mode)
            if button:
                button.setEnabled(True)
            self.info(f"3D {mode} 预览完成：type={row.type} id={row.id} path={result.preview_path}")
            self.finish_mesh_preview_if_done()
        else:
            self.stop_spinner()
            self.info(f"已在 Blender 中打开模型：type={row.type} id={row.id} obj={result.obj_path}")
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
