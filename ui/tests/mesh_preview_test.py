from __future__ import annotations

import tempfile
import os
import sys
import tomllib
import unittest
from pathlib import Path
from threading import Event, Lock, Timer
from time import perf_counter, sleep

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QApplication, QCheckBox, QLineEdit, QMainWindow

from config.app_settings import AppConfig, save_config
from models.cosmetic_model import OutfitRow
from services.blender_script import write_blender_preview_script
from services.mesh_export import stable_mesh_cache_dir, validate_preview_mode
from services.mesh_session import MeshPreviewSession
from services.mesh_scheduler import MeshPreviewManager
from services.process_runner import ExternalCommandCancelled, run_external_command
import services.mesh_scheduler as mesh_scheduler_module


class FakeMeshWorker(QObject):
    finished = pyqtSignal(str, object, object)
    failed = pyqtSignal(str, str)
    canceled = pyqtSignal(str)
    progress = pyqtSignal(str)
    debug = pyqtSignal(str)
    lock = Lock()
    active = 0
    max_active = 0

    def __init__(self, action, row, *_args, **_kwargs) -> None:
        super().__init__()
        self.action = action
        self.row = row
        self.cancel_event = Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    @pyqtSlot()
    def run(self) -> None:
        with self.lock:
            type(self).active += 1
            type(self).max_active = max(type(self).max_active, type(self).active)
        try:
            for _ in range(15):
                if self.cancel_event.is_set():
                    self.canceled.emit(self.action)
                    return
                sleep(0.005)
            self.failed.emit(self.action, "fake render completed")
        finally:
            with self.lock:
                type(self).active -= 1


def preview_row(internal_name: str) -> OutfitRow:
    return OutfitRow(
        type="prop",
        id="15959877",
        name_cn="宴会节小冰桌子",
        name_en_camel="",
        internal_name=internal_name,
        mesh="P_StoneTableSmall",
    )


class MeshPreviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_wire_is_supported_preview_mode(self) -> None:
        validate_preview_mode("wire")

    def test_texture_cache_distinguishes_material_candidate(self) -> None:
        ice = preview_row("CharSkyKid_Prop_IceTableSmall")
        stone = preview_row("CharSkyKid_Prop_StoneTableSmall")
        self.assertNotEqual(
            stable_mesh_cache_dir(ice, "color", "placeable"),
            stable_mesh_cache_dir(stone, "color", "placeable"),
        )
        self.assertEqual(
            stable_mesh_cache_dir(ice, "gray", "placeable"),
            stable_mesh_cache_dir(stone, "gray", "placeable"),
        )

    def test_mesh_roles_have_separate_cache_directories(self) -> None:
        row = preview_row("CharSkyKid_Prop_IceTableSmall")
        self.assertNotEqual(
            stable_mesh_cache_dir(row, "wire", "main"),
            stable_mesh_cache_dir(row, "wire", "placeable"),
        )

    def test_wire_script_contains_polygon_edge_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            script_path = directory / "render_mesh_preview.py"
            write_blender_preview_script(
                script_path,
                directory / "model.obj",
                directory / "render_preview.png",
                "wire",
            )
            script = script_path.read_text(encoding="utf-8")
            self.assertIn('mode = "wire"', script)
            self.assertIn('type="WIREFRAME"', script)
            self.assertIn('name="PolygonEdges"', script)

    def test_session_keeps_its_own_queue_and_generation(self) -> None:
        class FakeDialog:
            def __init__(self) -> None:
                self.reset: tuple[str, ...] = ()
                self.busy = False

            def reset_modes(self, modes: tuple[str, ...]) -> None:
                self.reset = modes

            def set_busy(self, busy: bool) -> None:
                self.busy = busy

        row = preview_row("CharSkyKid_Prop_IceTableSmall")
        dialog = FakeDialog()
        session = MeshPreviewSession("prop:15959877", row, dialog, [], None, {"main": row.mesh}, row)
        self.assertEqual(session.begin(("color", "gray", "wire")), 1)
        self.assertEqual(session.next_mode(), "color")
        self.assertIsNone(session.next_mode())
        session.finish_mode()
        self.assertEqual(session.next_mode(), "gray")
        self.assertEqual(dialog.reset, ("color", "gray", "wire"))
        self.assertTrue(dialog.busy)

    def test_external_command_can_be_canceled(self) -> None:
        cancel_event = Event()
        timer = Timer(0.15, cancel_event.set)
        started = perf_counter()
        timer.start()
        try:
            with self.assertRaises(ExternalCommandCancelled):
                run_external_command(
                    [sys.executable, "-c", "import time; time.sleep(10)"],
                    "test child process",
                    cancel_event,
                    0.05,
                )
        finally:
            timer.cancel()
        self.assertLess(perf_counter() - started, 3.0)

    def test_config_writes_3d_mesh_preview_limits(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "gui.config.toml"
            save_config(
                AppConfig(mesh_preview_max_windows=12, mesh_preview_max_concurrent_renders=4),
                path,
            )
            with path.open("rb") as file:
                raw = tomllib.load(file)
        self.assertEqual(raw["3d_mesh_preview"]["max_windows"], 12)
        self.assertEqual(raw["3d_mesh_preview"]["max_concurrent_renders"], 4)

    def test_manager_opens_independent_windows_and_focuses_duplicate(self) -> None:
        class Owner(QMainWindow):
            def __init__(self) -> None:
                super().__init__()
                self.sky_dir_edit = QLineEdit()
                self.blender_path_edit = QLineEdit()
                self.mesh_cache_enabled = QCheckBox()
                self.mesh_thread = None
                self.spinner_prefix = ""

            @staticmethod
            def resolve_mesh_candidates(_row):
                return []

            @staticmethod
            def default_mesh_candidate(_row, _candidates):
                return None

            @staticmethod
            def resolve_mesh_variants(row, _candidate):
                return {"main": row.mesh, "placeable": "", "carry": row.mesh}

            @staticmethod
            def row_for_mesh_candidate(row, _candidate):
                return row

            @staticmethod
            def info(_message):
                pass

            @staticmethod
            def debug(_message):
                pass

            @staticmethod
            def set_footer_status(_message):
                pass

        owner = Owner()
        manager = MeshPreviewManager(owner, 10, 3)
        manager.request_render = lambda *_args, **_kwargs: None
        first = preview_row("CharSkyKid_Prop_IceTableSmall")
        second = OutfitRow("wing", "2", "test", "", "TestWing", mesh="Wing_Test")
        manager.open_preview(first)
        manager.open_preview(first)
        manager.open_preview(second)
        self.assertEqual(manager.active_window_count, 2)
        self.assertEqual(set(manager.sessions), {"prop:15959877", "wing:2"})
        manager.shutdown()
        owner.close()

    def test_manager_clamps_concurrency_to_window_limit(self) -> None:
        owner = QMainWindow()
        owner.set_footer_status = lambda _message: None
        owner.spinner_prefix = ""
        manager = MeshPreviewManager(owner, 2, 8)
        self.assertEqual(manager.max_windows, 2)
        self.assertEqual(manager.max_concurrent_renders, 2)
        manager.shutdown()

    def test_scheduler_never_exceeds_global_render_limit(self) -> None:
        class Owner(QMainWindow):
            def __init__(self) -> None:
                super().__init__()
                self.sky_dir_edit = QLineEdit()
                self.blender_path_edit = QLineEdit()
                self.mesh_cache_enabled = QCheckBox()
                self.mesh_thread = None
                self.spinner_prefix = ""

            resolve_mesh_candidates = staticmethod(lambda _row: [])
            default_mesh_candidate = staticmethod(lambda _row, _items: None)
            resolve_mesh_variants = staticmethod(
                lambda row, _candidate: {"main": row.mesh, "placeable": "", "carry": row.mesh}
            )
            row_for_mesh_candidate = staticmethod(lambda row, _candidate: row)
            mesh_row_for_role = staticmethod(lambda row, _role, _variants: row)
            info = staticmethod(lambda _message: None)
            debug = staticmethod(lambda _message: None)
            warning = staticmethod(lambda _message: None)
            set_footer_status = staticmethod(lambda _message: None)

        original_worker = mesh_scheduler_module.MeshWorker
        FakeMeshWorker.active = 0
        FakeMeshWorker.max_active = 0
        owner = Owner()
        manager = MeshPreviewManager(owner, 10, 2)
        try:
            mesh_scheduler_module.MeshWorker = FakeMeshWorker
            for index in range(4):
                manager.open_preview(OutfitRow("prop", str(index), f"item {index}", "", f"Item{index}", mesh=f"Mesh{index}"))
            deadline = perf_counter() + 4.0
            while manager.has_active_renders and perf_counter() < deadline:
                self.app.processEvents()
                sleep(0.005)
            self.assertFalse(manager.has_active_renders)
            self.assertEqual(FakeMeshWorker.max_active, 2)
        finally:
            manager.shutdown()
            mesh_scheduler_module.MeshWorker = original_worker
            owner.close()


if __name__ == "__main__":
    unittest.main()
