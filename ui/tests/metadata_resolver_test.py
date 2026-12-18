from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from models.cosmetic_model import OutfitRow, extract_client_rows
from services.metadata_enrichment import apply_consensus_fields
from services.metadata_resolver import (
    ClientMetadataResolver,
    MetadataCandidate,
    is_auto_applicable_candidate,
    is_high_confidence_candidate,
    is_safe_direct_candidate,
    is_strict_candidate,
)
from services.metadata_helpers import metadata_search_tokens, should_replace_prop_mesh


def strict_candidate(**overrides: object) -> MetadataCandidate:
    values = {
        "source": "icon_shape",
        "internal_name": "CharSkyKid_Prop_Test",
        "icon": "UiOutfitPropTest",
        "mesh": "Prop_Test",
        "season": "season_01",
        "error": 0.01,
        "binary_error": 0.01,
        "shape_margin": 0.01,
        "score": 420.0,
        "score_margin": 50.0,
        "mesh_exists": True,
    }
    values.update(overrides)
    return MetadataCandidate(**values)


class MetadataResolverTest(unittest.TestCase):
    def test_client_definition_without_npc_is_recoverable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            resources = root / "data/assets/initial/Data/Resources"
            resources.mkdir(parents=True)
            (resources / "NpcDefs.json").write_text("[]", encoding="utf-8")
            (resources / "OutfitDefs.json").write_text(
                '[{"type":"hair","name":"CharSkyKid_Hair_ElderNight","season":"","mesh":"veil"}]',
                encoding="utf-8",
            )
            rows = extract_client_rows(root)
            self.assertEqual([(r.id, r.source_type) for r in rows], [("3721236258", "permanent")])
            row = OutfitRow("hair", "3721236258", "指甲盖发型", "", "")
            resolver = ClientMetadataResolver.__new__(ClientMetadataResolver)
            resolver.used_internal_names, resolver.used_icons = {}, {}
            candidate = strict_candidate(source="direct", internal_name=rows[0].internal_name, season="",
                                         carry_mesh="veil", reasons=["OutfitDefs type+id"])
            resolver.apply_to_row(row, candidate)
            self.assertEqual((row.name_cn, row.source_type, row.season, row.mesh),
                             ("指甲盖发型", "permanent", "", "veil"))

    def test_strict_candidate_accepts_clear_shape_match(self) -> None:
        self.assertTrue(is_strict_candidate(strict_candidate()))

    def test_strict_candidate_rejects_identical_shape_competitor(self) -> None:
        self.assertFalse(is_strict_candidate(strict_candidate(shape_margin=0.0)))

    def test_strict_candidate_rejects_missing_mesh(self) -> None:
        self.assertFalse(is_strict_candidate(strict_candidate(mesh_exists=False)))

    def test_clear_first_place_can_use_high_confidence_rule(self) -> None:
        candidate = strict_candidate(
            error=0.036393,
            binary_error=0.016113,
            shape_margin=0.037721,
            score=473.702,
            score_margin=105.37,
        )
        self.assertFalse(is_strict_candidate(candidate))
        self.assertTrue(is_high_confidence_candidate(candidate))
        self.assertTrue(is_auto_applicable_candidate(candidate))

    def test_high_confidence_rule_rejects_weak_binary_shape(self) -> None:
        candidate = strict_candidate(
            error=0.036,
            binary_error=0.03,
            shape_margin=0.04,
            score=470.0,
            score_margin=100.0,
        )
        self.assertFalse(is_high_confidence_candidate(candidate))

    def test_conflicting_direct_icon_is_not_safe(self) -> None:
        candidate = strict_candidate(source="direct", conflict=True, reasons=["icon exact"])
        self.assertFalse(is_safe_direct_candidate(candidate))

    def test_conflicting_direct_id_is_still_safe(self) -> None:
        candidate = strict_candidate(source="direct", conflict=True, reasons=["NpcDefs type+id"])
        self.assertTrue(is_safe_direct_candidate(candidate))

    def test_apply_candidate_generates_default_name_en_camel(self) -> None:
        resolver = ClientMetadataResolver.__new__(ClientMetadataResolver)
        resolver.used_internal_names = {}
        resolver.used_icons = {}
        row = OutfitRow("prop", "1", "测试道具", "", "")
        candidate = strict_candidate()

        changed = resolver.apply_to_row(row, candidate)

        self.assertEqual(changed, ["internal_name", "name_en_camel", "icon", "mesh", "season"])
        self.assertEqual(row.name_en_camel, "CharSkyKidPropTest")

    def test_prop_common_carry_is_replaced_by_representative_mesh(self) -> None:
        row = OutfitRow("prop", "1", "冰桌", "", "", mesh="Prop_Backpack")
        self.assertTrue(should_replace_prop_mesh(row, "P_StoneTableSmall", "Prop_Backpack", "P_StoneTableSmall"))

    def test_unrelated_existing_mesh_is_not_replaced(self) -> None:
        row = OutfitRow("prop", "1", "冰桌", "", "", mesh="ManuallyReviewedMesh")
        self.assertFalse(should_replace_prop_mesh(row, "P_StoneTableSmall", "Prop_Backpack", "P_StoneTableSmall"))

    def test_cap_keyword_does_not_match_cape_token(self) -> None:
        tokens = metadata_search_tokens("UiOutfitCapeWinterPuffer", "CharSkyKid_Wing_WinterPuffer")
        self.assertIn("cape", tokens)
        self.assertNotIn("cap", tokens)

    def test_cap_keyword_matches_real_cap_token(self) -> None:
        self.assertIn("cap", metadata_search_tokens("UiOutfitHairWinterCap"))

    def test_consensus_can_fill_shared_mesh_and_season(self) -> None:
        row = OutfitRow("prop", "1", "桌子", "", "")
        first = strict_candidate(
            internal_name="CharSkyKid_Prop_IceTableSmall",
            mesh="P_StoneTableSmall",
            season="furniture",
            error=0.01,
        )
        second = strict_candidate(
            internal_name="CharSkyKid_Prop_StoneTableSmall",
            mesh="P_StoneTableSmall",
            season="furniture",
            error=0.02,
        )
        self.assertEqual(apply_consensus_fields(row, [first, second]), ["icon", "mesh", "season"])
        self.assertEqual((row.icon, row.mesh, row.season), ("UiOutfitPropTest", "P_StoneTableSmall", "furniture"))

    def test_consensus_can_fill_shared_cat_icon_without_choosing_alias(self) -> None:
        row = OutfitRow("prop", "120659421", "猫咪背饰", "", "")
        first = strict_candidate(
            internal_name="CharSkyKid_Prop_MischiefCat_02",
            icon="UiOutfitPropDOM22Cat",
            mesh="CharSkyKid_Prop_MischiefCat",
            season="",
            error=0.006641,
        )
        second = strict_candidate(
            internal_name="CharSkyKid_Prop_MischiefCat",
            icon="UiOutfitPropDOM22Cat",
            mesh="CharSkyKid_Prop_MischiefCat",
            season="",
            error=0.006641,
        )

        changed = apply_consensus_fields(row, [first, second])

        self.assertEqual(changed, ["icon", "mesh"])
        self.assertEqual(row.icon, "UiOutfitPropDOM22Cat")
        self.assertEqual(row.mesh, "CharSkyKid_Prop_MischiefCat")
        self.assertEqual((row.name_en_camel, row.internal_name), ("", ""))

    def test_consensus_does_not_fill_disputed_icon(self) -> None:
        row = OutfitRow("prop", "1", "测试道具", "", "")
        first = strict_candidate(icon="UiOutfitPropFirst", mesh="SharedMesh", error=0.01)
        second = strict_candidate(icon="UiOutfitPropSecond", mesh="SharedMesh", error=0.02)

        self.assertEqual(apply_consensus_fields(row, [first, second]), ["mesh", "season"])
        self.assertEqual(row.icon, "")


if __name__ == "__main__":
    unittest.main()
