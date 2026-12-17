# 本文件负责 GUI 使用的装扮 JSON 读取、合并、备份和写出。
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from cosmetic_core.schema import FIELDS, NEW_KEYS, build_record, check_unique, normalize
from cosmetic_core.storage import atomic_write, backup, encode
from models.cosmetic_model import DEFAULT_CN_NAME, OUTFIT_TYPES, OutfitRow


@dataclass
class DraftSyncReport:
    existing_updates: int = 0
    delta_updates: int = 0
    restored_delta: int = 0
    pending_delta: int = 0
    marked_delta: int = 0
    skipped_legacy: int = 0
    legacy_differences: list[str] = field(default_factory=list)
    existing_update_keys: set[tuple[str, str]] = field(default_factory=set)


def load_existing_rows(path: Path) -> list[OutfitRow]:
    data = read_json_object(path)
    check_unique(data)
    rows = []
    for slot, entries in data.items():
        for entry in entries:
            normalized = normalize(entry)
            fields = {k: normalized[k] for k in FIELDS if k != "id"}
            extra = {k: v for k, v in normalized.items() if k not in FIELDS}
            rows.append(OutfitRow(type=slot, id=str(entry["id"]), **fields, extra=extra,
                                  legacy=not NEW_KEYS.intersection(entry)))
    return rows


def row_record(row: OutfitRow) -> dict[str, Any]:
    raw = dict(row.extra, id=int(row.id) if row.id.isdigit() else row.id,
               internal_name=row.internal_name, icon=row.icon, mesh=row.mesh, season=row.season)
    return build_record(raw, row.source_type, row.name_cn_source, row.name_cn_self)


def rows_to_json(rows: list[OutfitRow], preserve_order: bool = False) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {item_type: [] for item_type in OUTFIT_TYPES}
    for row in rows:
        if row.type not in result:
            result[row.type] = []
        result[row.type].append(row_record(row))
    check_unique(result)
    if not preserve_order:
        for item_type in result:
            result[item_type].sort(key=lambda item: int(item["id"]) if str(item["id"]).isdigit() else 0)
    return result


def write_json(path: Path, data: dict[str, Any]) -> None:
    atomic_write(path, encode(data))


def read_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def backup_json(path: Path) -> Path:
    return backup(path, path.read_bytes())


def merge_rows(existing: list[OutfitRow], delta: list[OutfitRow]) -> list[OutfitRow]:
    result = list(existing)
    seen = {(row.type, row.id) for row in result}
    for row in delta:
        key = (row.type, row.id)
        if key in seen:
            continue
        result.append(row)
        seen.add(key)
    return result


def apply_preview_draft(
    existing_rows: list[OutfitRow],
    delta_rows: list[OutfitRow],
    preview_rows: list[OutfitRow],
    restore_missing_delta: bool,
) -> DraftSyncReport:
    report = DraftSyncReport()
    existing_by_key = {row_key(row): row for row in existing_rows}
    delta_by_key = {row_key(row): row for row in delta_rows}

    # 旧草稿可能包含早期手工名或尚未合并的额外行，禁止自动转换后反向覆盖。
    if any(draft.legacy for draft in preview_rows):
        report.skipped_legacy = len(preview_rows)
        for draft in preview_rows:
            key = row_key(draft)
            current = existing_by_key.get(key) or delta_by_key.get(key)
            if current is None or current.name_cn != draft.name_cn:
                original = current.name_cn if current else "当前库无此条目"
                report.legacy_differences.append(f"{draft.type}/{draft.id}：{original} → {draft.name_cn}")
        preview_rows = []

    for draft in preview_rows:
        key = row_key(draft)
        existing = existing_by_key.get(key)
        if existing is not None:
            if apply_draft_names(existing, draft):
                report.existing_updates += 1
                report.existing_update_keys.add(key)
            continue

        delta = delta_by_key.get(key)
        if delta is not None:
            if apply_draft_names(delta, draft):
                report.delta_updates += 1
            continue

        if restore_missing_delta:
            restored = replace(draft)
            delta_rows.append(restored)
            delta_by_key[key] = restored
            report.restored_delta += 1

    for row in delta_rows:
        if row.name_cn == DEFAULT_CN_NAME:
            report.pending_delta += 1
        else:
            report.marked_delta += 1
    return report


def apply_draft_names(target: OutfitRow, draft: OutfitRow) -> bool:
    parts = draft.source_type, draft.name_cn_source, draft.name_cn_self
    if parts == (target.source_type, target.name_cn_source, target.name_cn_self):
        return False
    target.set_parts(*parts)
    return True


def row_key(row: OutfitRow) -> tuple[str, str]:
    return (row.type, row.id)
