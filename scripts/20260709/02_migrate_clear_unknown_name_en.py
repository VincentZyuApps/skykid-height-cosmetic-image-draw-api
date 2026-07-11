# 本文件负责一次性清空 cosmetic_data.json 中由 UnknownOutfit{id} 生成的占位英文名。
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
COSMETIC_JSON = REPO_ROOT / "assets" / "cosmetic" / "json" / "cosmetic_data.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Clear placeholder name_en values like UnknownOutfit{id}.")
    parser.add_argument("--json", type=Path, default=COSMETIC_JSON, help="Path to cosmetic_data.json.")
    parser.add_argument("--dry-run", action="store_true", help="Print summary without writing.")
    parser.add_argument("--indent", type=int, default=2, help="JSON indent. Defaults to 2.")
    args = parser.parse_args()

    json_path = args.json.resolve()
    data = read_json_object(json_path)
    migrated, summary = migrate(data)
    summary.update({"json": str(json_path), "dry_run": args.dry_run})

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.dry_run:
        return

    json_path.write_text(json.dumps(migrated, ensure_ascii=False, indent=args.indent) + "\n", encoding="utf-8")
    print(f"Wrote: {json_path}")


def read_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}, got {type(data).__name__}")
    return data


def migrate(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    result: dict[str, Any] = {}
    total_entries = 0
    cleared = 0
    unknown_with_internal: list[dict[str, str]] = []
    type_counts: dict[str, dict[str, int]] = {}

    for item_type, entries in data.items():
        if not isinstance(entries, list):
            result[item_type] = entries
            continue
        migrated_entries = []
        type_total = 0
        type_cleared = 0
        for entry in entries:
            if not isinstance(entry, dict):
                migrated_entries.append(entry)
                continue
            migrated = dict(entry)
            total_entries += 1
            type_total += 1
            outfit_id = str(migrated.get("id", "")).strip()
            name_en = str(migrated.get("name_en", "")).strip()
            internal_name = str(migrated.get("internal_name", "")).strip()
            if is_unknown_outfit_name(name_en, outfit_id):
                if internal_name:
                    unknown_with_internal.append(
                        {
                            "type": str(item_type),
                            "id": outfit_id,
                            "name_en": name_en,
                            "internal_name": internal_name,
                        }
                    )
                else:
                    migrated["name_en"] = ""
                    cleared += 1
                    type_cleared += 1
            migrated_entries.append(migrated)
        result[item_type] = migrated_entries
        type_counts[str(item_type)] = {"total": type_total, "cleared": type_cleared}

    summary = {
        "total_entries": total_entries,
        "cleared_unknown_name_en": cleared,
        "unknown_with_internal_count": len(unknown_with_internal),
        "unknown_with_internal": unknown_with_internal[:50],
        "type_counts": type_counts,
    }
    return result, summary


def is_unknown_outfit_name(name_en: str, outfit_id: str) -> bool:
    return bool(outfit_id) and name_en == f"UnknownOutfit{outfit_id}"


if __name__ == "__main__":
    main()
