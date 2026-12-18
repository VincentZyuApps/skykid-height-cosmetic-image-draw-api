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

from cosmetic_core.client import cross_slot_matches, index_outfits
from cosmetic_core.schema import PENDING, SLOTS, SOURCES, build_record, check_unique, normalize, suggest_parts
from cosmetic_core.storage import encode

from cli.providers import create_asset_provider
from cli.utils import clean_rich_text, repo_path

OUTFIT_TYPES = SLOTS
# 只对已核对的部位、ID 和原名统一前缀。补回活动键不代表同意下次同步改名。
REVIEWED_MISCHIEF = json.loads(repo_path("cosmetic_core", "reviewed_mischief_names.json").read_bytes())


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("diff-outfits", aliases=["diff"], help="对比客户端与已有装扮")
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
    add_sync_options(parser)
    parser.set_defaults(handler=handle_diff)


def add_sync_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--existing-only", action="store_true", help="只修复现有记录，排除新增装扮")
    parser.add_argument("--apply-sources", action="store_true",
                        help="将恢复时建议的来源前缀、万圣节新前缀和已核实的跨部位归属加入候选")


def handle_diff(args: argparse.Namespace) -> int:
    game_dir = args.game_dir
    json_path = args.json.resolve()

    if not json_path.is_file():
        print(f"错误: 生产装扮文件不存在: {json_path}")
        return 1

    with json_path.open("r", encoding="utf-8") as f:
        existing_data = json.load(f)

    _, report = scan_changes(game_dir, existing_data, existing_only=args.existing_only,
                             apply_sources=args.apply_sources)
    print_summary(report)
    if args.output:
        save_preview(args.output, report)
    return 0


def save_preview(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(encode(data))
    print(f"已导出 {path}")


def scan_changes(game_dir: Path, existing: dict, *, existing_only=False, apply_sources=False) -> tuple[dict, dict]:
    provider = create_asset_provider(game_dir)
    try:
        outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
        strings = {} if existing_only else provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")
    finally:
        provider.close()
    return compare(existing, outfits, strings, existing_only=existing_only, apply_sources=apply_sources)


def compare(existing: dict, outfits: list, strings: dict, *, existing_only=False, apply_sources=False) -> tuple[dict, dict]:
    """diff 和 sync 共用同一份候选。相同 ID 可以出现在不同部位。"""
    check_unique(existing)
    existing_slots = defaultdict(set)
    for slot, rows in existing.items():
        for row in rows:
            existing_slots[int(row["id"])].add(slot)
    client = index_outfits(outfits)
    duplicates = cross_slot_matches(client, existing)
    originals = {(s, int(r["id"])): r for s, rows in existing.items() for r in rows}
    suggestions, source_changes = [], []
    updated = {}
    recovered, special, added = [], [], defaultdict(list)
    normalized_sources = []
    for slot, entries in existing.items():
        updated[slot] = []
        for old in entries:
            row = normalize(old)
            if old.get("source_type") == "":
                normalized_sources.append({"slot": slot, "id": row["id"]})
            identity = (slot, int(row["id"]))
            match = client.pop(identity, None)
            recovery = not row["internal_name"] and match is not None
            proposed = None
            if recovery:
                row["internal_name"] = match["name"]
                for key in ("icon", "mesh", "season"):
                    row[key] = row[key] or match.get(key) or ""
                if row["source_type"] == "other" and row["season"] == (match.get("season") or ""):
                    kind, prefix, body = suggest_parts(row["name_cn_self"], row["season"], match["name"])
                    if kind != "other":
                        row["source_type"] = kind  # 默认保留手写整名，前缀需显式采纳
                        proposed = (kind, prefix, body)
                row = build_record(row, row["source_type"], row["name_cn_source"], row["name_cn_self"])
            elif not row["internal_name"]:
                special.append(identity)
            elif (match and row["internal_name"] == match["name"] and row["source_type"] == "event"
                  and row["season"] == match.get("season") and row["season"].startswith("mischief_")
                  and row["name_cn_source"] == "万圣节"
                  and REVIEWED_MISCHIEF.get(f"{slot}:{row['id']}") == row["name_cn"]):
                proposed = ("event", SOURCES["mischief_"][1], row["name_cn_self"])
            elif identity in duplicates and row["source_type"] == "other":
                item = duplicates[identity]
                owner = originals.get((item["type"], identity[1]))
                if (owner and owner.get("internal_name") == item["name"]
                        and row["season"] == owner.get("season") == (item.get("season") or "")
                        and owner.get("source_type") not in (None, "", "other")):
                    proposed = (owner["source_type"], "", row["name_cn_self"])
            if proposed:
                suggestion = build_record(row, *proposed)
                suggestions.append({"slot": slot, "row": suggestion})
                if apply_sources:
                    row = suggestion
            if recovery:
                recovered.append({"slot": slot, "row": row})
            if (old.get("source_type") or "other", old.get("name_cn")) != (row["source_type"], row["name_cn"]):
                source_changes.append({"slot": slot, "id": row["id"], "old": old.get("name_cn"),
                                       "new": row["name_cn"], "source_type": row["source_type"]})
            updated[slot].append(row)

    conflicts = []
    for (slot, item_id), item in client.items():
        name = item["name"]
        if item_id in existing_slots and slot not in existing_slots[item_id]:
            conflicts.append({"slot": slot, "id": item_id, "internal_name": name,
                              "existing_slots": sorted(existing_slots[item_id])})
            continue
        if existing_only:
            continue
        cn = match_chinese_name(name, strings) or PENDING
        season = item.get("season") or ""
        raw = dict(id=item_id, internal_name=name, icon=item.get("icon") or "",
                   mesh=item.get("mesh") or "", season=season)
        row = build_record(raw, *suggest_parts(cn, season, name))
        updated.setdefault(slot, []).append(row)
        added[slot].append(row)
    check_unique(updated)
    summary = dict(total_client=len(outfits), total_existing=sum(map(len, existing.values())),
                   recoverable=len(recovered), special_legacy=len(special), total_new=sum(map(len, added.values())),
                   excluded_new=len(client) - len(conflicts) if existing_only else 0,
                   source_changes=len(source_changes), source_suggestions=len(suggestions),
                   slot_conflicts=len(conflicts), normalized_sources=len(normalized_sources))
    return updated, {"summary": summary, "new_items": dict(added),
                     "source_changes": source_changes, "source_suggestions": suggestions,
                     "recovered": recovered, "slot_conflicts": conflicts, "normalized_sources": normalized_sources}


def print_summary(report: dict) -> None:
    summary = report["summary"]
    print(f"已有 {summary['total_existing']} 条，补内部名 {summary['recoverable']} 条，新增 {summary['total_new']} 条")
    if summary["excluded_new"]:
        print(f"仅更新已有记录，排除 {summary['excluded_new']} 条新增装扮")
    if summary["source_suggestions"]:
        print(f"归属建议 {summary['source_suggestions']} 条，候选中实际改变归属或整名 {summary['source_changes']} 条")
        for change in report["source_changes"][:5]:
            print(f"  {change['slot']} {change['id']} {change['old']} → {change['new']} ({change['source_type']})")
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
