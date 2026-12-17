# 本文件提供 metadata 候选转换、Icon 轮廓读取和安全判定等纯辅助逻辑。
from __future__ import annotations

import re
from pathlib import Path

from PyQt6.QtGui import QImage

from models.cosmetic_model import OutfitRow
from services.asset_signatures import IconSignature, signature_from_alpha
from services.client_asset_index import RELATED_OUTFIT_TYPES, OutfitAssetCandidate
from services.metadata_models import (
    HIGH_CONFIDENCE_MAX_BINARY_ERROR,
    HIGH_CONFIDENCE_MAX_SHAPE_ERROR,
    HIGH_CONFIDENCE_MIN_SCORE,
    HIGH_CONFIDENCE_MIN_SCORE_MARGIN,
    HIGH_CONFIDENCE_MIN_SHAPE_MARGIN,
    KEYWORD_TOKENS,
    STRICT_MAX_SHAPE_ERROR,
    STRICT_MIN_SCORE,
    STRICT_MIN_SCORE_MARGIN,
    STRICT_MIN_SHAPE_MARGIN,
    MetadataCandidate,
)


CAMEL_CASE_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
ASCII_TOKEN = re.compile(r"[A-Za-z0-9]+")


def metadata_candidate_from_asset(
    candidate: OutfitAssetCandidate,
    source: str,
    error: float,
    binary_error: float,
    score: float,
    score_margin: float = 0.0,
    conflict: bool = False,
    reasons: list[str] | None = None,
) -> MetadataCandidate:
    return MetadataCandidate(
        source=source,
        internal_name=candidate.internal_name,
        icon=candidate.icon,
        mesh=candidate.primary_mesh,
        carry_mesh=candidate.carry_mesh,
        carry_mesh_references=candidate.carry_mesh_references,
        placeable_mesh_references=candidate.placeable_mesh_references,
        placeable_mesh=candidate.placeable_mesh,
        placeable_name=candidate.placeable_name,
        outfit_shader=candidate.outfit_shader,
        outfit_diffuse=candidate.outfit_diffuse,
        outfit_normal=candidate.outfit_normal,
        placeable_shader=candidate.placeable_shader,
        placeable_diffuse=candidate.placeable_diffuse,
        placeable_diffuse2=candidate.placeable_diffuse2,
        placeable_normal=candidate.placeable_normal,
        placeable_category=candidate.placeable_category,
        season=candidate.season,
        error=error,
        binary_error=binary_error,
        score=score,
        score_margin=score_margin,
        mesh_exists=candidate.primary_mesh_exists,
        conflict=conflict,
        reasons=list(reasons or []),
    )


def is_strict_candidate(candidate: MetadataCandidate) -> bool:
    if candidate.source == "direct":
        return not candidate.conflict
    return bool(
        candidate.internal_name
        and candidate.icon
        and candidate.mesh
        and candidate.mesh_exists
        and not candidate.conflict
        and candidate.error <= STRICT_MAX_SHAPE_ERROR
        and candidate.shape_margin >= STRICT_MIN_SHAPE_MARGIN
        and candidate.score >= STRICT_MIN_SCORE
        and candidate.score_margin >= STRICT_MIN_SCORE_MARGIN
    )


def is_safe_direct_candidate(candidate: MetadataCandidate) -> bool:
    if not candidate.conflict:
        return True
    return any(reason in {"internal_name exact", "NpcDefs type+id"} for reason in candidate.reasons)


def is_high_confidence_candidate(candidate: MetadataCandidate) -> bool:
    if candidate.source == "direct":
        return False
    return bool(
        candidate.internal_name
        and candidate.icon
        and candidate.mesh
        and candidate.mesh_exists
        and not candidate.conflict
        and candidate.error <= HIGH_CONFIDENCE_MAX_SHAPE_ERROR
        and candidate.binary_error <= HIGH_CONFIDENCE_MAX_BINARY_ERROR
        and candidate.shape_margin >= HIGH_CONFIDENCE_MIN_SHAPE_MARGIN
        and candidate.score >= HIGH_CONFIDENCE_MIN_SCORE
        and candidate.score_margin >= HIGH_CONFIDENCE_MIN_SCORE_MARGIN
    )


def is_auto_applicable_candidate(candidate: MetadataCandidate) -> bool:
    return is_strict_candidate(candidate) or is_high_confidence_candidate(candidate)


def image_dir_from_json_path(json_path: Path) -> Path:
    if json_path.parent.name == "json" and json_path.parent.parent.name == "cosmetic":
        return json_path.parent.parent / "image"
    return json_path.parent.parent / "image"


def find_formal_image(image_dir: Path, row: OutfitRow) -> Path | None:
    folder = image_dir / row.type
    if not folder.exists():
        return None
    matches = sorted(folder.glob(f"{row.id}_*.png"), key=lambda path: path.name.casefold())
    return matches[0] if matches else None


def image_visible_signature(path: Path) -> IconSignature | None:
    image = QImage(str(path))
    if image.isNull():
        return None
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width = image.width()
    height = image.height()
    if width <= 0 or height <= 0:
        return None
    raw = image.constBits().asstring(image.sizeInBytes())
    stride = image.bytesPerLine()
    corner_offsets = [
        0,
        (width - 1) * 4,
        (height - 1) * stride,
        (height - 1) * stride + (width - 1) * 4,
    ]
    corners = [tuple(raw[offset + channel] for channel in range(4)) for offset in corner_offsets]
    alpha = bytearray(width * height)
    if sum(pixel[3] for pixel in corners) <= 16:
        for y in range(height):
            row_offset = y * stride
            target_offset = y * width
            alpha[target_offset : target_offset + width] = raw[row_offset + 3 : row_offset + width * 4 : 4]
    else:
        background = tuple(round(sum(pixel[channel] for pixel in corners) / len(corners)) for channel in range(3))
        for y in range(height):
            for x in range(width):
                offset = y * stride + x * 4
                distance = sum(abs(raw[offset + channel] - background[channel]) for channel in range(3))
                alpha[y * width + x] = 255 if raw[offset + 3] > 0 and distance > 24 else 0
    return signature_from_alpha(alpha, width, height)


def metadata_search_tokens(*values: str) -> set[str]:
    tokens: set[str] = set()
    for value in values:
        expanded = CAMEL_CASE_BOUNDARY.sub(" ", value)
        tokens.update(token.casefold() for token in ASCII_TOKEN.findall(expanded) if len(token) >= 3)
    return tokens


def row_search_tokens(row: OutfitRow) -> set[str]:
    tokens: set[str] = set()
    for needle, values in KEYWORD_TOKENS.items():
        if needle in row.name_cn:
            tokens.update(values)
    for value in (row.name_en_camel, row.internal_name, row.icon, row.mesh, row.season):
        tokens.update(metadata_search_tokens(value))
    return tokens


def candidate_type_matches(row_type: str, candidate_type: str) -> bool:
    return candidate_type in RELATED_OUTFIT_TYPES.get(row_type, (row_type,))


def row_missing_metadata(row: OutfitRow) -> bool:
    return not (row.internal_name and row.icon and row.mesh and row.season)


def row_missing_critical_metadata(row: OutfitRow) -> bool:
    return not (row.internal_name and row.icon and row.mesh)


def should_replace_prop_mesh(
    row: OutfitRow,
    representative_mesh: str,
    carry_mesh: str,
    placeable_mesh: str,
) -> bool:
    if row.type != "prop" or not representative_mesh or row.mesh == representative_mesh:
        return False
    if not row.mesh:
        return True
    related = {mesh.casefold() for mesh in (carry_mesh, placeable_mesh) if mesh}
    return row.mesh.casefold() in related
