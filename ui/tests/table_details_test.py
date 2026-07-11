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


if __name__ == "__main__":
    unittest.main()
