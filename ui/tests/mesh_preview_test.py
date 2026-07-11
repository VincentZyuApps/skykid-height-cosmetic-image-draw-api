from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from models.cosmetic_model import OutfitRow
from services.blender_script import write_blender_preview_script
from services.mesh_export import stable_mesh_cache_dir, validate_preview_mode


def preview_row(internal_name: str) -> OutfitRow:
    return OutfitRow(
        type="prop",
        id="15959877",
        name_cn="宴会节小冰桌子",
        name_en="",
        internal_name=internal_name,
        mesh="P_StoneTableSmall",
    )


class MeshPreviewTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
