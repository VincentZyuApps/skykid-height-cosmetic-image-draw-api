# 本文件负责用客户端定义、Mesh 索引和 Icon 轮廓解析单条装扮 metadata。
from __future__ import annotations

from pathlib import Path

from core.schema import compact_name
from core.sources import source_rule
from models.cosmetic_model import OutfitRow
from services.asset_signatures import IconSignature, binary_mask_error, grayscale_mask_error
from services.client_asset_index import (
    RELATED_OUTFIT_TYPES,
    ClientAssetIndex,
    OutfitAssetCandidate,
    ProgressCallback,
    get_client_asset_index,
)
from services.metadata_helpers import (
    candidate_type_matches,
    find_formal_image,
    image_dir_from_json_path,
    image_visible_signature,
    is_auto_applicable_candidate,
    is_high_confidence_candidate,
    is_safe_direct_candidate,
    is_strict_candidate,
    metadata_candidate_from_asset,
    metadata_search_tokens,
    row_search_tokens,
    should_replace_prop_mesh,
)
from services.metadata_models import COARSE_CANDIDATE_LIMIT, MetadataCandidate, MetadataResolutionReport


class ClientMetadataResolver:
    def __init__(self, sky_dir: Path, image_dir: Path, existing_rows: list[OutfitRow]) -> None:
        self.sky_dir = sky_dir
        self.image_dir = image_dir
        self.index: ClientAssetIndex = get_client_asset_index(sky_dir)
        self.used_internal_names: dict[str, tuple[str, str]] = {}
        self.used_icons: dict[str, tuple[str, str]] = {}
        self.register_rows(existing_rows)

    def prepare_full_index(self, progress: ProgressCallback | None = None) -> None:
        self.index.ensure_mesh_catalog(progress)
        self.index.ensure_icon_signatures(progress)

    def resolve_direct_candidate(self, row: OutfitRow) -> MetadataCandidate | None:
        weighted: dict[str, tuple[OutfitAssetCandidate, float, list[str]]] = {}

        def add(candidate: OutfitAssetCandidate, weight: float, reason: str) -> None:
            if not candidate_type_matches(row.type, candidate.outfit_type):
                return
            current = weighted.get(candidate.internal_name)
            if current is None:
                weighted[candidate.internal_name] = (candidate, weight, [reason])
                return
            weighted[candidate.internal_name] = (candidate, current[1] + weight, current[2] + [reason])

        exact = self.index.outfits_by_id.get((row.type, int(row.id))) if row.id.isdigit() else None
        if exact and not row.internal_name:
            asset = self.index.candidate_from_outfit(exact)
            if asset:
                return metadata_candidate_from_asset(
                    asset, source="direct", error=0.0, binary_error=0.0,
                    score=1000.0, reasons=["OutfitDefs type+id"],
                )
        if row.internal_name:
            candidate = self.index.candidate_by_name(row.internal_name)
            if candidate is not None:
                add(candidate, 1000.0, "internal_name exact")
        for candidate in self.index.candidates_for_id(row.type, row.id):
            add(candidate, 500.0, "NpcDefs type+id")
        if row.icon:
            for candidate in self.index.candidates_for_icon(row.icon):
                add(candidate, 300.0, "icon exact")
        if row.mesh:
            for candidate in self.index.candidates_for_mesh(row.mesh):
                add(candidate, 180.0, "mesh exact")
        if not weighted:
            return None

        ranked = sorted(weighted.values(), key=lambda item: (item[1], item[0].internal_name.casefold()), reverse=True)
        best, score, reasons = ranked[0]
        margin = score - ranked[1][1] if len(ranked) > 1 else 999.0
        if len(ranked) > 1 and margin <= 0:
            return None
        return metadata_candidate_from_asset(
            best,
            source="direct",
            error=0.0,
            binary_error=0.0,
            score=score,
            score_margin=margin,
            conflict=self.candidate_conflict(row, best),
            reasons=reasons,
        )

    def resolve_row(self, row: OutfitRow, include_text_tokens: bool = True) -> MetadataCandidate | None:
        direct = self.resolve_direct_candidate(row)
        if direct is not None and is_safe_direct_candidate(direct):
            return direct
        image_path = find_formal_image(self.image_dir, row)
        if image_path is None:
            return None
        signature = image_visible_signature(image_path)
        if signature is None:
            return None
        candidates = self.rank_candidates(row, signature, row_search_tokens(row) if include_text_tokens else set())
        return candidates[0] if candidates and is_auto_applicable_candidate(candidates[0]) else None

    def rank_candidates(
        self,
        row: OutfitRow,
        reference: IconSignature,
        search_tokens: set[str] | None = None,
    ) -> list[MetadataCandidate]:
        search_tokens = search_tokens or set()
        asset_candidates = self.index.candidates_for_types(RELATED_OUTFIT_TYPES.get(row.type, (row.type,)))
        coarse: list[tuple[float, OutfitAssetCandidate]] = []
        for candidate in asset_candidates:
            if candidate.signature is None:
                continue
            coarse.append((binary_mask_error(reference, candidate.signature), candidate))
        coarse.sort(key=lambda item: (item[0], item[1].internal_name.casefold()))

        ranked: list[MetadataCandidate] = []
        for binary_error, candidate in coarse[:COARSE_CANDIDATE_LIMIT]:
            if candidate.signature is None:
                continue
            error = grayscale_mask_error(reference, candidate.signature)
            score, reasons, conflict = self.score_candidate(row, candidate, error, search_tokens)
            ranked.append(
                metadata_candidate_from_asset(
                    candidate,
                    source="icon_shape",
                    error=error,
                    binary_error=binary_error,
                    score=score,
                    conflict=conflict,
                    reasons=reasons,
                )
            )
        ranked.sort(key=lambda item: (item.score, -item.error, item.internal_name.casefold()), reverse=True)
        for index, candidate in enumerate(ranked):
            candidate.score_margin = candidate.score - ranked[index + 1].score if index + 1 < len(ranked) else 999.0
            other_errors = [other.error for other in ranked if other.internal_name != candidate.internal_name]
            candidate.shape_margin = min(other_errors) - candidate.error if other_errors else 999.0
        return ranked

    def score_candidate(
        self,
        row: OutfitRow,
        candidate: OutfitAssetCandidate,
        error: float,
        search_tokens: set[str],
    ) -> tuple[float, list[str], bool]:
        score = max(0.0, 380.0 - error * 860.0)
        reasons = [f"icon shape error={error:.4f}"]
        candidate_tokens = metadata_search_tokens(
            candidate.internal_name,
            candidate.icon,
            candidate.carry_mesh,
            candidate.placeable_mesh,
            candidate.placeable_name,
            candidate.season,
            candidate.outfit_shader,
            candidate.outfit_diffuse,
            candidate.outfit_normal,
            candidate.placeable_shader,
            candidate.placeable_diffuse,
            candidate.placeable_diffuse2,
            candidate.placeable_normal,
            candidate.placeable_category,
        )
        token_hits = sorted(search_tokens.intersection(candidate_tokens))
        for token in token_hits[:4]:
            score += 34.0
            reasons.append(f"token:{token}")
        if candidate.primary_mesh_exists:
            score += 45.0
            reasons.append("primary mesh exists")
        if candidate.placeable_mesh and candidate.placeable_mesh_exists:
            score += 20.0
            reasons.append("placeable mesh exists")
        if candidate.internal_name.startswith("CharSkyKid_"):
            score += 12.0
            reasons.append("player outfit")
        if candidate.internal_name.startswith(("NPC_", "CharSkyNPC_")):
            score -= 70.0
            reasons.append("npc outfit")
        conflict = self.candidate_conflict(row, candidate)
        if conflict:
            score -= 120.0
            reasons.append("formal metadata already used")
        return score, reasons, conflict

    def apply_to_row(self, row: OutfitRow, candidate: MetadataCandidate) -> list[str]:
        changed: list[str] = []
        recovered = "OutfitDefs type+id" in candidate.reasons and not row.internal_name
        for field_name, value in (
            ("internal_name", candidate.internal_name),
            ("name_en_camel", compact_name(row.internal_name or candidate.internal_name)),
            ("icon", candidate.icon),
            ("mesh", candidate.carry_mesh if recovered else candidate.mesh),
            ("season", candidate.season),
        ):
            current = str(getattr(row, field_name))
            if current:
                if recovered or field_name != "mesh" or not should_replace_prop_mesh(
                    row,
                    candidate.mesh,
                    candidate.carry_mesh,
                    candidate.placeable_mesh,
                ):
                    continue
            if not value or current == value:
                continue
            setattr(row, field_name, value)
            changed.append(field_name)
        if recovered and row.source_type == "other" and row.season == candidate.season:
            rule = source_rule(row.season, row.internal_name)
            if rule:
                row.set_parts(rule[0], "", row.name_cn_self)
                changed.append("source_type")
        if changed:
            self.register_row(row)
        return changed

    def apply_direct_outfit_metadata(self, row: OutfitRow) -> list[str]:
        candidate = self.resolve_direct_candidate(row)
        return self.apply_to_row(row, candidate) if candidate is not None and is_safe_direct_candidate(candidate) else []

    def mesh_variants_for_row(self, row: OutfitRow) -> dict[str, str]:
        candidate = self.resolve_direct_candidate(row)
        carry_mesh = candidate.carry_mesh if candidate is not None else ""
        placeable_mesh = candidate.placeable_mesh if candidate is not None else ""
        main_mesh = candidate.mesh if candidate is not None else row.mesh
        return {
            "main": main_mesh,
            "placeable": placeable_mesh,
            "carry": carry_mesh,
        }

    def candidate_conflict(self, row: OutfitRow, candidate: OutfitAssetCandidate) -> bool:
        row_key = (row.type, row.id)
        internal_owner = self.used_internal_names.get(candidate.internal_name)
        icon_owner = self.used_icons.get(candidate.icon)
        return bool(
            (internal_owner is not None and internal_owner != row_key)
            or (icon_owner is not None and icon_owner != row_key)
        )

    def register_rows(self, rows: list[OutfitRow]) -> None:
        for row in rows:
            self.register_row(row)

    def register_row(self, row: OutfitRow) -> None:
        key = (row.type, row.id)
        if row.internal_name:
            self.used_internal_names.setdefault(row.internal_name, key)
        if row.icon:
            self.used_icons.setdefault(row.icon, key)


def enrich_missing_metadata(
    rows: list[OutfitRow],
    sky_dir: Path,
    image_dir: Path,
    full_scan: bool = False,
    progress: ProgressCallback | None = None,
) -> MetadataResolutionReport:
    from services.metadata_enrichment import enrich_missing_metadata as run_enrichment

    return run_enrichment(rows, sky_dir, image_dir, full_scan, progress)
