from __future__ import annotations

import unittest

from assets.client_icon import decode_bc4
from services.client_asset_index import (
    OutfitAssetCandidate,
    binary_mask_error,
    decode_bc4_crop,
    grayscale_mask_error,
    signature_from_alpha,
    strip_mesh_variant_suffix,
)


def asset_candidate(
    carry_mesh: str,
    placeable_mesh: str,
    carry_references: int,
    placeable_references: int,
    carry_exists: bool = True,
    placeable_exists: bool = True,
) -> OutfitAssetCandidate:
    return OutfitAssetCandidate(
        outfit_type="prop",
        internal_name="CharSkyKid_Prop_Test",
        icon="UiOutfitPropTest",
        carry_mesh=carry_mesh,
        placeable_mesh=placeable_mesh,
        placeable_name="TestPlaceable",
        season="furniture",
        signature=None,
        carry_mesh_exists=carry_exists,
        placeable_mesh_exists=placeable_exists,
        carry_mesh_references=carry_references,
        placeable_mesh_references=placeable_references,
    )


class ClientAssetIndexTest(unittest.TestCase):
    def test_strip_mesh_variant_suffix(self) -> None:
        self.assertEqual(
            strip_mesh_variant_suffix("Prop_AP22HangingLightBack_CompOcc_ZipPos_ZipUvs_StripNorm"),
            "Prop_AP22HangingLightBack",
        )
        self.assertEqual(strip_mesh_variant_suffix("CharSkyKid_Prop_SequencerStation"), "CharSkyKid_Prop_SequencerStation")

    def test_region_decoder_matches_full_bc4_decoder(self) -> None:
        payload = bytes([255, 0, 0, 0, 0, 0, 0, 0])
        full = decode_bc4(payload, 4, 4)
        width, height, cropped = decode_bc4_crop(payload, 4, 4, [0.25, 0.25, 0.75, 0.75])
        expected = bytes([full[1 * 4 + 1], full[1 * 4 + 2], full[2 * 4 + 1], full[2 * 4 + 2]])
        self.assertEqual((width, height), (2, 2))
        self.assertEqual(cropped, expected)

    def test_icon_signature_errors(self) -> None:
        left = signature_from_alpha(bytes([0, 255, 0, 255]), 2, 2)
        same = signature_from_alpha(bytes([0, 255, 0, 255]), 2, 2)
        other = signature_from_alpha(bytes([255, 0, 255, 0]), 2, 2)
        self.assertEqual(binary_mask_error(left, same), 0.0)
        self.assertEqual(grayscale_mask_error(left, same), 0.0)
        self.assertGreater(binary_mask_error(left, other), 0.0)
        self.assertGreater(grayscale_mask_error(left, other), 0.0)

    def test_representative_mesh_prefers_more_specific_placeable(self) -> None:
        candidate = asset_candidate("Prop_Backpack", "P_StoneTableSmall", 220, 2)
        self.assertEqual(candidate.representative_mesh, "P_StoneTableSmall")

    def test_representative_mesh_keeps_specific_carry(self) -> None:
        candidate = asset_candidate("Prop_AP22HangingLightBack", "P_AP22HangingLight", 1, 12)
        self.assertEqual(candidate.representative_mesh, "Prop_AP22HangingLightBack")

    def test_representative_mesh_prefers_existing_side(self) -> None:
        candidate = asset_candidate("MissingCarry", "P_Test", 1, 99, carry_exists=False)
        self.assertEqual(candidate.representative_mesh, "P_Test")

    def test_representative_mesh_tie_keeps_carry(self) -> None:
        candidate = asset_candidate("Carry_Test", "P_Test", 2, 2)
        self.assertEqual(candidate.representative_mesh, "Carry_Test")


if __name__ == "__main__":
    unittest.main()
