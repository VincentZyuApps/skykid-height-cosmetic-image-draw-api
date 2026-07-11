# 本文件负责一次性给正式 cosmetic_data.json 补充 icon、mesh、season 元数据字段。
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
COSMETIC_JSON = REPO_ROOT / "assets" / "cosmetic" / "json" / "cosmetic_data.json"
SKY_DIR = Path("G:/GGames/Steam/steamapps/common/Sky Children of the Light")
OUTFIT_TYPES = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]
META_FIELDS = ["icon", "mesh", "season"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Add icon/mesh/season metadata fields to cosmetic_data.json.")
    parser.add_argument("--json", type=Path, default=COSMETIC_JSON, help="Path to cosmetic_data.json.")
    parser.add_argument("--sky-dir", type=Path, default=SKY_DIR, help="Steam Sky client directory.")
    parser.add_argument("--dry-run", action="store_true", help="Print summary without writing.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing non-empty icon/mesh/season fields.")
    args = parser.parse_args()

    json_path = args.json.resolve()
    sky_dir = args.sky_dir.resolve()
    data = read_json_object(json_path)
    metadata = build_metadata_index(sky_dir)
    migrated, summary = migrate(data, metadata, overwrite=args.overwrite)
    summary.update(
        {
            "json": str(json_path),
            "sky_dir": str(sky_dir),
            "dry_run": args.dry_run,
            "overwrite": args.overwrite,
        }
    )

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.dry_run:
        return

    json_path.write_text(json.dumps(migrated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote: {json_path}")


def read_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def read_json_list(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, list):
        raise TypeError(f"Expected JSON array in {path}, got {type(data).__name__}")
    return [item for item in data if isinstance(item, dict)]


def build_metadata_index(sky_dir: Path) -> dict[tuple[str, str], dict[str, str]]:
    resources_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Resources"
    npc_defs = read_json_list(resources_dir / "NpcDefs.json")
    outfit_defs = read_json_list(resources_dir / "OutfitDefs.json")
    outfit_by_name = {str(item.get("name", "")): item for item in outfit_defs if item.get("name")}

    collected: dict[tuple[str, str], dict[str, set[str]]] = {}
    for npc in npc_defs:
        outfit = npc.get("outfit")
        outfit_list = npc.get("outfitList")
        if not isinstance(outfit, dict) or not isinstance(outfit_list, dict):
            continue
        for item_type in OUTFIT_TYPES:
            value = outfit.get(item_type)
            if not isinstance(value, dict) or value.get("id") is None:
                continue
            key = (item_type, str(value.get("id")))
            bucket = collected.setdefault(key, {"internal_name": set(), "icon": set(), "mesh": set(), "season": set()})
            for internal_name in [str(item) for item in outfit_list.get(item_type, []) if item]:
                bucket["internal_name"].add(internal_name)
                outfit_def = outfit_by_name.get(internal_name, {})
                for field in META_FIELDS:
                    value_text = str(outfit_def.get(field, ""))
                    if value_text:
                        bucket[field].add(value_text)

    return {
        key: {
            "internal_name": first_value(values["internal_name"]),
            "icon": first_value(values["icon"]),
            "mesh": first_value(values["mesh"]),
            "season": first_value(values["season"]),
        }
        for key, values in collected.items()
    }


def migrate(
    data: dict[str, Any],
    metadata: dict[tuple[str, str], dict[str, str]],
    overwrite: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    result: dict[str, Any] = {}
    total = 0
    matched = 0
    changed = 0
    missing_meta = 0
    field_filled = {field: 0 for field in META_FIELDS}
    type_counts: dict[str, dict[str, int]] = {}

    for item_type, entries in data.items():
        if not isinstance(entries, list):
            result[item_type] = entries
            continue
        migrated_entries = []
        type_total = 0
        type_matched = 0
        type_changed = 0
        for entry in entries:
            if not isinstance(entry, dict):
                migrated_entries.append(entry)
                continue
            migrated = dict(entry)
            outfit_id = str(migrated.get("id", ""))
            meta = metadata.get((item_type, outfit_id), {})
            if meta:
                matched += 1
                type_matched += 1
            else:
                missing_meta += 1
            total += 1
            type_total += 1
            entry_changed = False
            for field in META_FIELDS:
                old_value = str(migrated.get(field, ""))
                new_value = str(meta.get(field, ""))
                if overwrite or field not in migrated or not old_value:
                    migrated[field] = new_value
                    if old_value != new_value:
                        entry_changed = True
                        if new_value:
                            field_filled[field] += 1
            if entry_changed:
                changed += 1
                type_changed += 1
            migrated_entries.append(migrated)
        result[item_type] = migrated_entries
        type_counts[item_type] = {"total": type_total, "matched": type_matched, "changed": type_changed}

    summary = {
        "total_entries": total,
        "matched_by_type_and_id": matched,
        "missing_client_metadata": missing_meta,
        "changed_entries": changed,
        "field_filled": field_filled,
        "type_counts": type_counts,
    }
    return result, summary


def first_value(values: set[str]) -> str:
    return sorted(value for value in values if value)[0] if values else ""


if __name__ == "__main__":
    main()
