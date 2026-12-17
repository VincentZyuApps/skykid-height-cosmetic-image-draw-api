# 本文件负责导出和读取 mesh 为空的装扮条目 cache JSON。
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config.app_settings import CACHE_IMAGE_DIR, MISSING_MESH_JSON
from models.cosmetic_model import OutfitRow


def missing_mesh_rows(rows: list[OutfitRow]) -> list[OutfitRow]:
    result: list[OutfitRow] = []
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row.type, row.id)
        if key in seen:
            continue
        seen.add(key)
        if not row.mesh.strip():
            result.append(row)
    return sorted(result, key=missing_mesh_sort_key)


def missing_mesh_payload(rows: list[OutfitRow], formal_image_base: Path) -> list[dict[str, Any]]:
    return [row_payload(row, formal_image_base) for row in missing_mesh_rows(rows)]


def write_missing_mesh_cache(rows: list[OutfitRow], formal_image_base: Path, path: Path = MISSING_MESH_JSON) -> tuple[Path, list[dict[str, Any]]]:
    payload = missing_mesh_payload(rows, formal_image_base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path, payload


def read_missing_mesh_cache(path: Path = MISSING_MESH_JSON) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def row_payload(row: OutfitRow, formal_image_base: Path) -> dict[str, Any]:
    return {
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
        "image_path": find_row_image(row, [formal_image_base, CACHE_IMAGE_DIR]),
    }


def missing_mesh_sort_key(row: OutfitRow) -> tuple[str, int, int | str]:
    if row.id.isdigit():
        return (row.type, 0, int(row.id))
    return (row.type, 1, row.id)


def find_row_image(row: OutfitRow, base_paths: list[Path]) -> str:
    for base in base_paths:
        folder = base / row.type
        if not folder.exists():
            continue
        matches = sorted(folder.glob(f"{row.id}_*.png"), key=lambda item: item.name.lower())
        if matches:
            return str(matches[0])
    return ""
