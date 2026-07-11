from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JSON = REPO_ROOT / "assets" / "cosmetic" / "json" / "cosmetic_data.json"
OUTFIT_TYPES = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]
DEFAULT_CN_NAME = "【待标】"


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate cosmetic_data.json to id/name_cn/name_en/internal_name format.")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON, help="Path to cosmetic_data.json. Defaults to this repo's assets/cosmetic/json/cosmetic_data.json.")
    parser.add_argument("--sky-dir", type=Path, help="Steam Sky client directory. If provided, fills internal_name from data/assets/initial/Data/Resources/NpcDefs.json.")
    parser.add_argument("--output", type=Path, help="Output path. Defaults to overwriting --json.")
    parser.add_argument("--dry-run", action="store_true", help="Print summary without writing.")
    parser.add_argument("--indent", type=int, default=2, help="JSON indent. Defaults to 2.")
    args = parser.parse_args()

    json_path = args.json.resolve()
    output_path = (args.output or args.json).resolve()
    cosmetic_data = read_json_object(json_path)
    internal_index = build_internal_index(args.sky_dir) if args.sky_dir else {}

    migrated, summary = migrate(cosmetic_data, internal_index)
    summary.update(
        {
            "json": str(json_path),
            "output": str(output_path),
            "sky_dir": str(args.sky_dir.resolve()) if args.sky_dir else "",
            "dry_run": args.dry_run,
        }
    )

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.dry_run:
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(migrated, ensure_ascii=False, indent=args.indent) + "\n", encoding="utf-8")
    print(f"Wrote: {output_path}")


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


def build_internal_index(sky_dir: Path) -> dict[tuple[str, str], str]:
    resources_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Resources"
    npc_defs_path = resources_dir / "NpcDefs.json"
    outfit_defs_path = resources_dir / "OutfitDefs.json"
    npc_defs = read_json_list(npc_defs_path)
    outfit_defs = read_json_list(outfit_defs_path)
    valid_internal_names = {str(item.get("name", "")) for item in outfit_defs}
    index: dict[tuple[str, str], str] = {}

    for npc in npc_defs:
        outfit = npc.get("outfit")
        outfit_list = npc.get("outfitList")
        if not isinstance(outfit, dict) or not isinstance(outfit_list, dict):
            continue
        for item_type in OUTFIT_TYPES:
            value = outfit.get(item_type)
            if not isinstance(value, dict) or value.get("id") is None:
                continue
            outfit_id = str(value.get("id"))
            candidates = [str(item) for item in outfit_list.get(item_type, []) if item]
            internal_name = choose_internal_name(candidates, valid_internal_names)
            if internal_name and (item_type, outfit_id) not in index:
                index[(item_type, outfit_id)] = internal_name
    return index


def choose_internal_name(candidates: list[str], valid_internal_names: set[str]) -> str:
    for candidate in candidates:
        if candidate in valid_internal_names:
            return candidate
    return candidates[0] if candidates else ""


def migrate(data: dict[str, Any], internal_index: dict[tuple[str, str], str]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    result: dict[str, list[dict[str, Any]]] = {}
    total = 0
    internal_filled = 0
    internal_missing = 0
    type_counts: dict[str, int] = {}

    for item_type in OUTFIT_TYPES:
        entries = data.get(item_type, [])
        if not isinstance(entries, list):
            entries = []
        migrated_entries: list[dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("id") is None:
                continue
            outfit_id = entry.get("id")
            id_key = str(outfit_id)
            internal_name = str(entry.get("internal_name") or internal_index.get((item_type, id_key), ""))
            name_cn = str(entry.get("name_cn") or entry.get("name") or DEFAULT_CN_NAME)
            name_en = str(entry.get("name_en") or "")
            if name_en == f"UnknownOutfit{id_key}" and not internal_name:
                name_en = ""
            name_en = name_en or default_english_name(internal_name, id_key)
            if internal_name:
                internal_filled += 1
            else:
                internal_missing += 1
            total += 1
            migrated_entries.append(
                {
                    "id": outfit_id,
                    "name_cn": name_cn,
                    "name_en": name_en,
                    "internal_name": internal_name,
                }
            )
        result[item_type] = migrated_entries
        type_counts[item_type] = len(migrated_entries)

    summary = {
        "total_entries": total,
        "internal_name_filled": internal_filled,
        "internal_name_missing": internal_missing,
        "type_counts": type_counts,
        "default_cn_name": DEFAULT_CN_NAME,
        "name_en_rule": "internal_name with underscores removed; if internal_name is missing, empty string",
    }
    return result, summary


def default_english_name(internal_name: str, outfit_id: str) -> str:
    if internal_name:
        return internal_name.replace("_", "")
    return ""


if __name__ == "__main__":
    main()
