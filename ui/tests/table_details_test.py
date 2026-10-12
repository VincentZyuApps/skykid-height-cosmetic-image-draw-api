from __future__ import annotations

import json
import unittest

from models.cosmetic_model import OutfitRow
from services.table_details import TableDetailsMixin


class DetailHarness(TableDetailsMixin):
    def __init__(self) -> None:
        self.metadata_recovery_by_key = {
            "wing:3719395356": {
                "status": "applied_high_confidence",
                "suggested_fields": {
                    "internal_name": "CharSkyKid_Wing_Traveler_01",
                    "icon": "UiOutfitCapePSTravelerRed",
                    "mesh": "Wing_TravelerRed",
                    "season": "",
                },
                "top_candidates": [
                    {
                        "internal_name": "CharSkyKid_Wing_Traveler_01",
                        "icon": "UiOutfitCapePSTravelerRed",
                        "mesh": "Wing_TravelerRed",
                        "season": "",
                        "shape_error": 0.036393,
                        "binary_error": 0.016113,
                        "shape_margin": 0.037721,
                        "score": 473.702,
                        "score_margin": 105.37,
                        "mesh_exists": True,
                        "conflict": False,
                    }
                ],
            }
        }


class TableDetailsTest(unittest.TestCase):
    def test_missing_icon_reason_hides_long_paths_from_label(self) -> None:
        reason = (
            "全量分析已查正式 Icon 目录和 ui/cache/images。 "
            "目录存在但没有匹配 16515741_*.png：G:/very/long/assets/path/" + "nested/" * 30 + "body；"
            "目录不存在：G:/very/long/cache/path/" + "nested/" * 30 + "body"
        )

        summary = DetailHarness.compact_image_reason(reason)

        self.assertIn("全量分析已查正式 Icon 目录和 ui/cache/images。", summary)
        self.assertIn("未找到匹配文件：16515741_*.png", summary)
        self.assertIn("1 个检查目录不存在。", summary)
        self.assertNotIn("G:/very/long", summary)

    def test_detail_json_explains_applied_client_candidate(self) -> None:
        row = OutfitRow(
            "wing",
            "3719395356",
            "超凡风之旅人斗篷",
            "",
            "CharSkyKid_Wing_Traveler_01",
            icon="UiOutfitCapePSTravelerRed",
            mesh="Wing_TravelerRed",
        )
        detail = json.loads(DetailHarness().row_detail_json(row, None))
        recovery = detail["_client_metadata_recovery"]
        self.assertEqual(recovery["status"], "applied_high_confidence")
        self.assertTrue(recovery["applied_to_current_row"])
        self.assertEqual(recovery["top_candidate"]["mesh"], "Wing_TravelerRed")

    def test_detail_json_explains_manually_applied_candidate(self) -> None:
        harness = DetailHarness()
        item = harness.metadata_recovery_by_key["wing:3719395356"]
        item["status"] = "applied_manual"
        item["manual_candidate"] = {**item["top_candidates"][0], "rank": 1}
        row = OutfitRow(
            "wing",
            "3719395356",
            "超凡风之旅人斗篷",
            "CharSkyKidWingTraveler01",
            "CharSkyKid_Wing_Traveler_01",
            icon="UiOutfitCapePSTravelerRed",
            mesh="Wing_TravelerRed",
        )

        recovery = json.loads(harness.row_detail_json(row, None))["_client_metadata_recovery"]

        self.assertTrue(recovery["applied_to_current_row"])
        self.assertEqual(recovery["applied_candidate"]["internal_name"], "CharSkyKid_Wing_Traveler_01")

    def test_detail_json_lists_consensus_fields(self) -> None:
        harness = DetailHarness()
        item = harness.metadata_recovery_by_key["wing:3719395356"]
        item["status"] = "needs_review_consensus"
        item["applied_fields"] = ["icon", "mesh"]
        row = OutfitRow(
            "wing",
            "3719395356",
            "超凡风之旅人斗篷",
            "",
            "",
            icon="UiOutfitCapePSTravelerRed",
            mesh="Wing_TravelerRed",
        )

        recovery = json.loads(harness.row_detail_json(row, None))["_client_metadata_recovery"]

        self.assertFalse(recovery["applied_to_current_row"])
        self.assertTrue(recovery["partially_applied_to_current_row"])
        self.assertEqual(recovery["applied_fields"], ["icon", "mesh"])


if __name__ == "__main__":
    unittest.main()
