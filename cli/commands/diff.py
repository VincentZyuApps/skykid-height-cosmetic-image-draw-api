"""
cli/commands/diff.py
对比客户端与生产 JSON 的装扮差量，计算 FNV-1a ID，并自动关联中文名
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from collections import defaultdict
from typing import Dict

from cosmetic_core.schema import PENDING, SLOTS, build_record, check_unique, normalize, suggest_parts
from cosmetic_core.storage import encode

from cli.providers import create_asset_provider
from cli.utils import fnv1a_32, clean_rich_text, repo_path

OUTFIT_TYPES = SLOTS


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("diff", help="对比客户端定义与已有装扮 JSON 差量")
    parser.add_argument(
        "--game-dir",
        "-g",
        type=Path,
        required=True,
        help="Steam 国际服或网易国服游戏安装目录",
    )
    parser.add_argument(
        "--json",
        "-j",
        type=Path,
        default=repo_path("assets", "cosmetic", "json", "cosmetic_data.json"),
        help="生产 cosmetic_data.json 路径（默认为仓库根的 assets/cosmetic/json/cosmetic_data.json）",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="可选：将分析和推荐结果输出为 JSON 报告",
    )
    parser.set_defaults(handler=handle_diff)


def handle_diff(args: argparse.Namespace) -> int:
    game_dir = args.game_dir
    json_path = args.json.resolve()

    if not json_path.is_file():
        print(f"错误: 生产装扮文件不存在: {json_path}")
        return 1

    with json_path.open("r", encoding="utf-8") as f:
        existing_data = json.load(f)

    _, report = scan_changes(args.game_dir, existing_data)
    print_summary(report)
    if args.output:
        save_preview(args.output, report)
    return 0


def save_preview(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(encode(data))
    print(f"已导出 {path}")


def scan_changes(game_dir: Path, existing: dict) -> tuple[dict, dict]:
    provider = create_asset_provider(game_dir)
    try:
        outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
        strings = provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")
    finally:
        provider.close()
    return compare(existing, outfits, strings)


def compare(existing: dict, outfits: list, strings: dict) -> tuple[dict, dict]:
    """diff 和 sync 共用同一份候选。相同 ID 可以出现在不同部位。"""
    check_unique(existing)
    existing_slots = defaultdict(set)
    for slot, rows in existing.items():
        for row in rows:
            existing_slots[int(row["id"])].add(slot)
    client = {}
    for item in outfits:
        slot, name = item.get("type"), item.get("name")
        if slot not in SLOTS or not name:
            continue
        key = (slot, fnv1a_32(name))
        if key in client and client[key] != item:
            raise ValueError(f"同部位客户端 ID 冲突：{key}")
        client[key] = item

    updated = {}
    recovered, special, added = [], [], defaultdict(list)
    normalized_sources = []
    for slot, entries in existing.items():
        updated[slot] = []
        for old in entries:
            row = normalize(old)
            if old.get("source_type") == "":
                normalized_sources.append({"slot": slot, "id": row["id"]})
            match = client.pop((slot, int(row["id"])), None)
            if not row["internal_name"] and match:
                row["internal_name"] = match["name"]
                for key in ("icon", "mesh", "season"):
                    row[key] = row[key] or match.get(key) or ""
                row = build_record(row, row["source_type"], row["name_cn_source"], row["name_cn_self"])
                recovered.append({"slot": slot, "row": row})
            elif not row["internal_name"]:
                special.append((slot, row["id"]))
            updated[slot].append(row)

    conflicts = []
    for (slot, item_id), item in client.items():
        name = item["name"]
        if item_id in existing_slots and slot not in existing_slots[item_id]:
            conflicts.append({"slot": slot, "id": item_id, "internal_name": name,
                              "existing_slots": sorted(existing_slots[item_id])})
            continue
        cn = match_chinese_name(name, strings) or PENDING
        season = item.get("season") or ""
        raw = dict(id=item_id, internal_name=name, icon=item.get("icon") or "",
                   mesh=item.get("mesh") or "", season=season)
        row = build_record(raw, *suggest_parts(cn, season))
        updated.setdefault(slot, []).append(row)
        added[slot].append(row)
    check_unique(updated)
    summary = dict(total_client=len(outfits), total_existing=sum(map(len, existing.values())),
                   recoverable=len(recovered), special_legacy=len(special), total_new=len(client) - len(conflicts),
                   slot_conflicts=len(conflicts), normalized_sources=len(normalized_sources))
    return updated, {"summary": summary, "new_items": dict(added),
                     "recovered": recovered, "slot_conflicts": conflicts, "normalized_sources": normalized_sources}


def print_summary(report: dict) -> None:
    summary = report["summary"]
    print(f"已有 {summary['total_existing']} 条，补内部名 {summary['recoverable']} 条，新增 {summary['total_new']} 条")
    if summary["normalized_sources"]:
        print(f"另有 {summary['normalized_sources']} 条 source_type 将从空串改为 other")
    if report["slot_conflicts"]:
        print(f"另有 {summary['slot_conflicts']} 条跨部位 ID 仅列入报告，未写入候选")
        for conflict in report["slot_conflicts"][:5]:
            print(f"  {conflict['slot']} {conflict['id']} 已在 {conflict['existing_slots']}")
    for slot, rows in report["new_items"].items():
        print(f"  {slot} +{len(rows)}")
        for row in rows[:2]:
            print(f"    {row['id']} {row['name_cn']} {row['name_en_camel']} {row['season']}")
    for change in report["recovered"][:5]:
        row = change["row"]
        print(f"  {change['slot']} {row['id']} → {row['internal_name']}")


def match_chinese_name(internal_name: str, strings_map: Dict[str, str]) -> str:
    """基于内部名称和本地化字典推测中文名，严格优先匹配 name/title 键，避开 description 描述"""
    if not internal_name:
        return ""
    clean = internal_name.replace("CharSkyKid_", "").replace("NPC_", "")
    clean_lower = clean.lower()

    # 1. 第一优先级：包含 clean_lower 且包含 _name_ 的键（例如 consumable_name_... / commerce_item_name_...）
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and "_name" in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    # 2. 第二优先级：包含 clean_lower 且以 name 开头或包含 title 的键
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and ("name" in k_lower or "title" in k_lower) and "desc" not in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    # 3. 第三优先级：退化匹配任意非 desc 包含项
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and "desc" not in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    return ""
