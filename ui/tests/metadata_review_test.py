from __future__ import annotations

import os
import unittest


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QPlainTextEdit

from models.cosmetic_model import OutfitRow
from services.metadata_review import MetadataReviewMixin


def winter_puffer_candidate() -> dict:
    return {
        "internal_name": "CharSkyKid_Wing_WinterPuffer",
        "icon": "UiOutfitCapeWinterPuffer",
        "mesh": "Wing_WinterPuffer",
        "season": "feast_23",
        "shape_error": 0.148931,
        "score": 410.92,
        "score_margin": 0.164,
        "mesh_exists": True,
        "conflict": False,
    }


class ReviewHarness(MetadataReviewMixin):
    def __init__(self, row: OutfitRow) -> None:
        candidate = winter_puffer_candidate()
        self.existing_rows = [row]
        self.delta_rows: list[OutfitRow] = []
        self.preview_rows: list[OutfitRow] = []
        self.draft_existing_update_keys: set[tuple[str, str]] = set()
        self.metadata_recovery_by_key = {
            f"{row.type}:{row.id}": {
                "status": "needs_review",
                "suggested_fields": {},
                "top_candidates": [candidate],
            }
        }
        self.detail = QPlainTextEdit()
        self.refresh_reasons: list[str] = []
        self.messages: list[str] = []
        self.build_metadata_review_group()
        self.update_metadata_review(row)

    def update_row_cells(self, _row: OutfitRow) -> None:
        pass

    def update_status(self) -> None:
        pass

    def find_cosmetic_image(self, _row: OutfitRow):
        return None

    def row_detail_json(self, row: OutfitRow, _image_path) -> str:
        return f'{{"internal_name": "{row.internal_name}"}}'

    def request_table_refresh(self, reason: str, invalidate: bool) -> None:
        self.refresh_reasons.append(f"{reason}:{invalidate}")

    def info(self, message: str) -> None:
        self.messages.append(message)

    def start_mesh_candidate_preview(self, _row: OutfitRow, _candidate: dict) -> None:
        pass


class MetadataReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_manual_candidate_fills_all_fields_and_can_undo(self) -> None:
        row = OutfitRow("wing", "322850602", "黄色鸭帽斗篷", "", "")
        harness = ReviewHarness(row)
        candidate = harness.selected_metadata_review_candidate()

        changed = harness.apply_client_metadata_candidate(row, candidate or {}, "测试", overwrite_conflicts=False)

        self.assertEqual(changed, ["name_en_camel", "internal_name", "icon", "mesh", "season"])
        self.assertEqual(row.name_en_camel, "CharSkyKidWingWinterPuffer")
        self.assertEqual(row.internal_name, "CharSkyKid_Wing_WinterPuffer")
        self.assertEqual(row.icon, "UiOutfitCapeWinterPuffer")
        self.assertEqual(row.mesh, "Wing_WinterPuffer")
        self.assertEqual(row.season, "feast_23")
        self.assertEqual(harness.metadata_recovery_by_key["wing:322850602"]["status"], "applied_manual")
        self.assertIn(("wing", "322850602"), harness.draft_existing_update_keys)

        harness.undo_metadata_candidate()

        self.assertEqual((row.name_en_camel, row.internal_name, row.icon, row.mesh, row.season), ("", "", "", "", ""))
        self.assertEqual(harness.metadata_recovery_by_key["wing:322850602"]["status"], "needs_review")
        self.assertNotIn(("wing", "322850602"), harness.draft_existing_update_keys)

    def test_keep_existing_conflict_only_fills_empty_fields(self) -> None:
        row = OutfitRow("wing", "322850602", "黄色鸭帽斗篷", "", "", icon="ManuallyReviewedIcon")
        harness = ReviewHarness(row)
        candidate = harness.selected_metadata_review_candidate()

        changed = harness.apply_client_metadata_candidate(row, candidate or {}, "测试", overwrite_conflicts=False)

        self.assertNotIn("icon", changed or [])
        self.assertEqual(row.icon, "ManuallyReviewedIcon")
        self.assertEqual(harness.metadata_recovery_by_key["wing:322850602"]["status"], "applied_manual_partial")


if __name__ == "__main__":
    unittest.main()
