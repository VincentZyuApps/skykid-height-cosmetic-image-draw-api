# 本文件负责 GUI 使用的装扮 JSON 读取、合并、备份和写出。
from __future__ import annotations

import json
import shutil
from datetime import datetime
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from models.cosmetic_model import DEFAULT_CN_NAME, OUTFIT_TYPES, OutfitRow, default_english_name


@dataclass
class DraftSyncReport:
    existing_updates: int = 0
    delta_updates: int = 0
    restored_delta: int = 0
    pending_delta: int = 0
    marked_delta: int = 0
    empty_name_en_overwrites: list[str] = field(default_factory=list)
    existing_update_keys: set[tuple[str, str]] = field(default_factory=set)


def load_existing_rows(path: Path) -> list[OutfitRow]:
    data = read_json_object(path)
    rows: list[OutfitRow] = []
    for item_type in OUTFIT_TYPES:
        entries = data.get(item_type, [])
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("id") is None:
                continue
            outfit_id = str(entry.get("id"))
            internal_name = str(entry.get("internal_name") or "")
            name_cn = str(entry.get("name_cn") or entry.get("name") or DEFAULT_CN_NAME)
            if "name_en" in entry:
                name_en = str(entry.get("name_en") or "")
                if name_en == f"UnknownOutfit{outfit_id}":
                    name_en = ""
            else:
                name_en = ""
            name_en = name_en or default_english_name(internal_name, outfit_id)
            rows.append(
                OutfitRow(
                    type=item_type,
                    id=outfit_id,
                    name_cn=name_cn,
                    name_en=name_en,
                    internal_name=internal_name,
                    icon=str(entry.get("icon") or ""),
                    mesh=str(entry.get("mesh") or ""),
                    season=str(entry.get("season") or ""),
                )
            )
    return rows


def rows_to_json(rows: list[OutfitRow], preserve_order: bool = False) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {item_type: [] for item_type in OUTFIT_TYPES}
    for row in rows:
        if row.type not in result:
            result[row.type] = []
        result[row.type].append(
            {
                "id": int(row.id) if row.id.isdigit() else row.id,
                "name_cn": row.name_cn or DEFAULT_CN_NAME,
                "name_en": row.name_en or default_english_name(row.internal_name, row.id),
                "internal_name": row.internal_name,
                "icon": row.icon,
                "mesh": row.mesh,
                "season": row.season,
            }
        )
    if not preserve_order:
        for item_type in result:
            result[item_type].sort(key=lambda item: int(item["id"]) if str(item["id"]).isdigit() else 0)
    return result


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def backup_json(path: Path) -> Path:
    archive_dir = path.parent / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d.%H%M%S")
    target = archive_dir / f"{path.stem}.bak.{stamp}{path.suffix}"
    shutil.copy2(path, target)
    return target


def merge_rows(existing: list[OutfitRow], delta: list[OutfitRow]) -> list[OutfitRow]:
    result = list(existing)
    seen = {(row.type, row.id) for row in result}
    for row in delta:
        key = (row.type, row.id)
        if key in seen:
            continue
        result.append(row)
        seen.add(key)
    result.sort(key=lambda row: (row.type, int(row.id) if row.id.isdigit() else 0))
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

    for draft in preview_rows:
        key = row_key(draft)
        existing = existing_by_key.get(key)
        if existing is not None:
            if apply_draft_names(existing, draft, report):
                report.existing_updates += 1
                report.existing_update_keys.add(key)
            continue

        delta = delta_by_key.get(key)
        if delta is not None:
            if apply_draft_names(delta, draft, report):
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


def apply_draft_names(target: OutfitRow, draft: OutfitRow, report: DraftSyncReport) -> bool:
    changed = False
    if target.name_cn != draft.name_cn:
        target.name_cn = draft.name_cn
        changed = True
    draft_name_en = draft.name_en
    if not draft_name_en and target.internal_name:
        draft_name_en = target.name_en or default_english_name(target.internal_name, target.id)
    if target.name_en != draft_name_en:
        if draft_name_en == "" and target.name_en != "":
            report.empty_name_en_overwrites.append(
                f"type={target.type} id={target.id} old_name_en={target.name_en}"
            )
        target.name_en = draft_name_en
        changed = True
    return changed


def row_key(row: OutfitRow) -> tuple[str, str]:
    return (row.type, row.id)
