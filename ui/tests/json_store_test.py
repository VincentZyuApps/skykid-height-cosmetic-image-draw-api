from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from models.cosmetic_model import OUTFIT_TYPES, OutfitRow
from store.json_store import apply_preview_draft, load_existing_rows, rows_to_json


class JsonStoreTest(unittest.TestCase):
    def test_load_generates_compact_name_from_internal_name(self) -> None:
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

        self.assertTrue(row.legacy)
        self.assertEqual(row.source_type, "other")
        self.assertEqual(row.name_en_camel, "CharSkyKidPropMischiefCat")
        self.assertEqual(row.name_cn_self, "猫咪背饰")

    def test_edit_roundtrip_preserves_order_and_extra_fields(self) -> None:
        rows = [OutfitRow("prop", v, "雨伞", "", "Umbrella_A", extra={"note": "keep"})
                for v in ("22", "11")]
        rows[0].set_parts("season", "追光季", "垂饰雨伞")
        data = rows_to_json(rows, preserve_order=True)
        record = data["prop"][0]
        self.assertEqual(data["prop"][1]["source_type"], "other")
        self.assertEqual(record["name_cn"], "追光季垂饰雨伞")
        self.assertEqual(record["name_en_camel"], "UmbrellaA")
        self.assertNotIn("name_en", record)
        self.assertEqual(record["note"], "keep")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(rows_to_json(load_existing_rows(path), True), data)

    def test_draft_keeps_metadata_and_old_draft_cannot_revert_names(self) -> None:
        target = OutfitRow("prop", "1", "雨伞", "", "Umbrella_A")
        draft = OutfitRow("prop", "1", "追光季雨伞", "", "Other", source_type="season",
                          name_cn_source="追光季", name_cn_self="雨伞")
        self.assertEqual(apply_preview_draft([target], [], [draft], False).existing_updates, 1)
        self.assertEqual(target.name_cn, "追光季雨伞")
        self.assertEqual(target.name_en_camel, "UmbrellaA")
        old = OutfitRow("prop", "1", "雨伞", "", "", legacy=True)
        report = apply_preview_draft([target], [], [old], True)
        self.assertEqual(report.skipped_legacy, 1)
        self.assertEqual(len(report.legacy_differences), 1)
        self.assertEqual(target.name_cn, "追光季雨伞")

    def test_legacy_custom_english_requires_review(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "draft.json"
            path.write_text('{"body":[{"id":123,"name_en":"Custom"}]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "自定义"):
                load_existing_rows(path)


if __name__ == "__main__":
    unittest.main()
