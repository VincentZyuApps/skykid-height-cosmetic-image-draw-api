from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from models.cosmetic_model import OUTFIT_TYPES, OutfitRow
from store.json_store import apply_preview_draft, load_existing_rows, rows_to_json


class JsonStoreTest(unittest.TestCase):
    def test_load_generates_name_en_from_internal_name(self) -> None:
        data = {item_type: [] for item_type in OUTFIT_TYPES}
        data["prop"] = [
            {
                "id": 120659421,
                "name_cn": "猫咪背饰",
                "name_en": "",
                "internal_name": "CharSkyKid_Prop_MischiefCat",
                "icon": "UiOutfitPropDOM22Cat",
                "mesh": "CharSkyKid_Prop_MischiefCat",
                "season": "",
            }
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cosmetic_data.json"
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            row = load_existing_rows(path)[0]

        self.assertEqual(row.name_en, "CharSkyKidPropMischiefCat")

    def test_rows_to_json_uses_default_name_en_without_mutating_row(self) -> None:
        row = OutfitRow(
            "prop",
            "120659421",
            "猫咪背饰",
            "",
            "CharSkyKid_Prop_MischiefCat",
        )

        output = rows_to_json([row])

        self.assertEqual(output["prop"][0]["name_en"], "CharSkyKidPropMischiefCat")
        self.assertEqual(row.name_en, "")

    def test_blank_preview_name_keeps_existing_manual_name(self) -> None:
        target = OutfitRow(
            "prop",
            "120659421",
            "猫咪背饰",
            "CuratedCatName",
            "CharSkyKid_Prop_MischiefCat",
        )
        draft = OutfitRow("prop", "120659421", "猫咪背饰", "", "")

        report = apply_preview_draft([target], [], [draft], False)

        self.assertEqual(target.name_en, "CuratedCatName")
        self.assertEqual(report.existing_updates, 0)

    def test_blank_preview_name_generates_default_when_target_is_empty(self) -> None:
        target = OutfitRow(
            "prop",
            "120659421",
            "猫咪背饰",
            "",
            "CharSkyKid_Prop_MischiefCat",
        )
        draft = OutfitRow("prop", "120659421", "猫咪背饰", "", "")

        report = apply_preview_draft([target], [], [draft], False)

        self.assertEqual(target.name_en, "CharSkyKidPropMischiefCat")
        self.assertEqual(report.existing_updates, 1)


if __name__ == "__main__":
    unittest.main()
