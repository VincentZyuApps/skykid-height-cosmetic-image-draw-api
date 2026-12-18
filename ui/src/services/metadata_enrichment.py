# 本文件负责批量扫描缺失 metadata，并生成自动应用和待复核报告。
from __future__ import annotations

from pathlib import Path

from models.cosmetic_model import OutfitRow
from services.client_asset_index import ProgressCallback
from services.metadata_helpers import (
    find_formal_image,
    image_visible_signature,
    is_auto_applicable_candidate,
    is_high_confidence_candidate,
    is_safe_direct_candidate,
    is_strict_candidate,
    row_missing_critical_metadata,
    row_missing_metadata,
    row_search_tokens,
)
from services.metadata_models import (
    CONSENSUS_MAX_SHAPE_ERROR,
    RECOVERY_CANDIDATE_LIMIT,
    MetadataCandidate,
    MetadataResolutionReport,
)
from services.metadata_resolver import ClientMetadataResolver


def enrich_missing_metadata(
    rows: list[OutfitRow],
    sky_dir: Path,
    image_dir: Path,
    full_scan: bool = False,
    progress: ProgressCallback | None = None,
) -> MetadataResolutionReport:
    report = MetadataResolutionReport()
    if not sky_dir.exists():
        return report
    resolver = ClientMetadataResolver(sky_dir, image_dir, rows)
    if full_scan:
        resolver.prepare_full_index(progress)
        report.mesh_catalog_count = resolver.index.mesh_count

    target_rows = [row for row in rows if row_missing_metadata(row)]
    total = len(target_rows)
    for index, row in enumerate(target_rows, 1):
        report.scanned += 1
        if progress is not None and (index == 1 or index % 20 == 0 or index == total):
            progress("恢复缺失 metadata", index, total)
        try:
            direct = resolver.resolve_direct_candidate(row)
            if direct is not None and is_safe_direct_candidate(direct):
                changed = resolver.apply_to_row(row, direct)
                if changed:
                    report.resolved += 1
                    report.direct_resolved += 1
                    report.applied.append(applied_description(row, changed, direct))
                    report.recovery_items.append(
                        recovery_item(row, "applied_direct", None, direct, [direct], applied_fields=changed)
                    )
                    continue
            if not full_scan or not image_dir.exists() or not row_missing_critical_metadata(row):
                report.skipped_no_candidate += 1
                continue

            image_path = find_formal_image(image_dir, row)
            if image_path is None:
                report.skipped_no_image += 1
                report.recovery_items.append(recovery_item(row, "no_image", None, None, []))
                continue
            reference = image_visible_signature(image_path)
            if reference is None:
                report.skipped_no_image += 1
                report.recovery_items.append(recovery_item(row, "image_load_failed", image_path, None, []))
                continue

            ranked = resolver.rank_candidates(row, reference, row_search_tokens(row))
            best = ranked[0] if ranked else None
            if best is None:
                report.skipped_no_candidate += 1
                report.recovery_items.append(recovery_item(row, "no_candidate", image_path, None, []))
                continue
            if not is_auto_applicable_candidate(best):
                changed = apply_consensus_fields(row, ranked[:2])
                if changed:
                    report.resolved += 1
                    report.consensus_resolved += 1
                    report.applied.append(applied_consensus_description(row, changed, ranked[:2]))
                report.needs_review += 1
                report.recovery_items.append(
                    recovery_item(
                        row,
                        "needs_review_consensus" if changed else "needs_review",
                        image_path,
                        best,
                        ranked[:RECOVERY_CANDIDATE_LIMIT],
                        applied_fields=changed,
                    )
                )
                continue

            changed = resolver.apply_to_row(row, best)
            if not changed:
                report.skipped_no_candidate += 1
                continue
            report.resolved += 1
            high_confidence = is_high_confidence_candidate(best) and not is_strict_candidate(best)
            if high_confidence:
                report.high_confidence_resolved += 1
            else:
                report.strict_resolved += 1
            report.applied.append(applied_description(row, changed, best))
            report.recovery_items.append(
                recovery_item(
                    row,
                    "applied_high_confidence" if high_confidence else "applied_strict",
                    image_path,
                    best,
                    ranked[:RECOVERY_CANDIDATE_LIMIT],
                    applied_fields=changed,
                )
            )
        except Exception as exc:
            report.failed.append(f"type={row.type} id={row.id} {exc}")
            report.recovery_items.append(recovery_item(row, "failed", None, None, [], str(exc)))
    return report


def recovery_item(
    row: OutfitRow,
    status: str,
    image_path: Path | None,
    suggested: MetadataCandidate | None,
    candidates: list[MetadataCandidate],
    error: str = "",
    applied_fields: list[str] | None = None,
) -> dict[str, object]:
    return {
        "status": status,
        "row": {
            "type": row.type,
            "id": row.id,
            "name_cn": row.name_cn,
            "name_cn_source": row.name_cn_source,
            "name_cn_self": row.name_cn_self,
            "source_type": row.source_type,
            "name_en_camel": row.name_en_camel,
            "internal_name": row.internal_name,
            "icon": row.icon,
            "mesh": row.mesh,
            "season": row.season,
        },
        "image_path": str(image_path) if image_path is not None else "",
        "suggested_fields": candidate_fields(suggested),
        "top_candidates": [candidate.as_dict() for candidate in candidates],
        "applied_fields": list(applied_fields or []),
        "error": error,
    }


def candidate_fields(candidate: MetadataCandidate | None) -> dict[str, str]:
    if candidate is None:
        return {"name_en_camel": "", "internal_name": "", "icon": "", "mesh": "", "season": ""}
    return {
        "name_en_camel": candidate.internal_name.replace("_", ""),
        "internal_name": candidate.internal_name,
        "icon": candidate.icon,
        "mesh": candidate.mesh,
        "season": candidate.season,
    }


def applied_description(row: OutfitRow, changed: list[str], candidate: MetadataCandidate) -> str:
    return (
        f"type={row.type} id={row.id} fields={','.join(changed)} source={candidate.source} "
        f"internal_name={candidate.internal_name} mesh={candidate.mesh} "
        f"score={candidate.score:.1f} error={candidate.error:.4f} "
        f"shape_margin={candidate.shape_margin:.4f} score_margin={candidate.score_margin:.1f}"
    )


def apply_consensus_fields(row: OutfitRow, candidates: list[MetadataCandidate]) -> list[str]:
    if len(candidates) < 2:
        return []
    first, second = candidates[:2]
    if (
        first.conflict
        or second.conflict
        or first.error > CONSENSUS_MAX_SHAPE_ERROR
        or second.error > CONSENSUS_MAX_SHAPE_ERROR
    ):
        return []
    changed: list[str] = []
    if not row.icon and first.icon and first.icon == second.icon:
        row.icon = first.icon
        changed.append("icon")
    if not row.mesh and first.mesh and first.mesh == second.mesh and first.mesh_exists and second.mesh_exists:
        row.mesh = first.mesh
        changed.append("mesh")
    if not row.season and first.season and first.season == second.season:
        row.season = first.season
        changed.append("season")
    return changed


def applied_consensus_description(
    row: OutfitRow,
    changed: list[str],
    candidates: list[MetadataCandidate],
) -> str:
    names = ",".join(candidate.internal_name for candidate in candidates[:2])
    return (
        f"type={row.type} id={row.id} fields={','.join(changed)} source=candidate_consensus "
        f"mesh={row.mesh} season={row.season} candidates={names}"
    )
