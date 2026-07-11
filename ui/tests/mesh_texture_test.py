from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.mesh_texture import resolve_material


class MeshTextureTest(unittest.TestCase):
    def test_shared_mesh_uses_exact_outfit_placeable_material(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            assets_root = Path(temporary_directory) / "data" / "assets"
            resources = assets_root / "initial" / "Data" / "Resources"
            mesh_dir = assets_root / "initial" / "Data" / "Meshes" / "Bin"
            resources.mkdir(parents=True)
            mesh_dir.mkdir(parents=True)
            mesh_path = mesh_dir / "P_StoneTableSmall_CompOcc.mesh"
            mesh_path.touch()
            (resources / "OutfitDefs.json").write_text("[]\n", encoding="utf-8")
            placeables = [
                {
                    "name": "StoneTableSmall",
                    "outfit_name": "CharSkyKid_Prop_StoneTableSmall",
                    "mesh": "P_StoneTableSmall",
                    "shader": "MeshSlNoShadows",
                    "diffuse1Tex": "StoneBase",
                    "normTex": "StoneBaseSh",
                },
                {
                    "name": "IceTableSmall",
                    "outfit_name": "CharSkyKid_Prop_IceTableSmall",
                    "mesh": "P_StoneTableSmall",
                    "shader": "MeshIceRefraction",
                    "diffuse1Tex": "StoneBase",
                    "diffuse2Tex": "White",
                    "normTex": "GlacierSh",
                },
            ]
            (resources / "PlaceableDefs.json").write_text(
                json.dumps(placeables, ensure_ascii=False),
                encoding="utf-8",
            )

            ice = resolve_material(mesh_path, "CharSkyKid_Prop_IceTableSmall")
            stone = resolve_material(mesh_path, "CharSkyKid_Prop_StoneTableSmall")

            self.assertEqual(ice["name"], "IceTableSmall")
            self.assertEqual(ice["shader"], "MeshIceRefraction")
            self.assertEqual(ice["normTex"], "GlacierSh")
            self.assertEqual(stone["name"], "StoneTableSmall")
            self.assertEqual(stone["shader"], "MeshSlNoShadows")


if __name__ == "__main__":
    unittest.main()
