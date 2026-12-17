"""
cli/commands/diff.py
对比客户端与生产 JSON 的装扮差量，计算 FNV-1a ID，并自动关联中文名
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from collections import defaultdict
from typing import Dict, Any

from cli.providers import create_asset_provider
from cli.utils import fnv1a_32, clean_rich_text, repo_path

OUTFIT_TYPES = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]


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

    provider = create_asset_provider(game_dir)
    try:
        outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
        strings = provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")
    finally:
        provider.close()

    print(f"=== 客户端与生产数据差量分析 ===")
    print(f"客户端 Outfit 数量: {len(outfits)}")

    # 1. 建立客户端哈希映射
    client_by_hash = {}
    client_by_name = {}
    for o in outfits:
        name = o.get("name")
        if not name:
            continue
        h = fnv1a_32(name)
        client_by_hash[h] = o
        client_by_name[name] = o

    # 2. 统计已有数据
    existing_all_ids = set()
    recoverable_items = []
    special_legacy_items = []
    has_internal_count = 0

    for slot in OUTFIT_TYPES:
        items = existing_data.get(slot, [])
        for it in items:
            it_id = it.get("id")
            existing_all_ids.add(it_id)
            internal = it.get("internal_name")
            if internal:
                has_internal_count += 1
            else:
                if it_id in client_by_hash:
                    recoverable_items.append((slot, it, client_by_hash[it_id]))
                else:
                    special_legacy_items.append((slot, it))

    # 3. 寻找全新装扮
    new_items_by_slot = defaultdict(list)
    for name, o in client_by_name.items():
        h = fnv1a_32(name)
        if h not in existing_all_ids:
            slot = o.get("type", "unknown")
            new_items_by_slot[slot].append((h, o))

    total_existing = sum(len(existing_data.get(s, [])) for s in OUTFIT_TYPES)
    total_new = sum(len(lst) for lst in new_items_by_slot.values())

    print(f"生产环境条目总数: {total_existing}")
    print(f"  • 已具备 internal_name: {has_internal_count}")
    print(f"  • 可 100% 自动找回 internal_name: {len(recoverable_items)}")
    print(f"  • 国服/联动无客户端原生 internal_name 的条目: {len(special_legacy_items)}")
    print(f"\n未收录的全新装扮总数: {total_new}")
    for slot, lst in sorted(new_items_by_slot.items(), key=lambda x: len(x[1]), reverse=True):
        print(f"  • {slot}: {len(lst)} 个")

    # 4. 尝试关联本地化推荐名称
    print("\n--- 全新装扮推荐中文名抽样展示 ---")
    shown = 0
    for slot, lst in new_items_by_slot.items():
        for h, o in lst:
            name = o.get("name", "")
            rec_cn = match_chinese_name(name, strings)
            if rec_cn and shown < 8:
                shown += 1
                print(f"  [{slot}] {name} (ID: {h}) => 推导中文: {rec_cn}")

    if args.output:
        report = {
            "summary": {
                "total_client": len(client_by_name),
                "total_existing": total_existing,
                "recoverable": len(recoverable_items),
                "special_legacy": len(special_legacy_items),
                "total_new": total_new,
            },
            "new_items": {
                slot: [
                    {
                        "id": h,
                        "name_en": o.get("name", "").replace("_", ""),
                        "internal_name": o.get("name", ""),
                        "recommended_cn": match_chinese_name(o.get("name", ""), strings),
                        "mesh": o.get("mesh", ""),
                        "icon": o.get("icon", ""),
                    }
                    for h, o in lst
                ]
                for slot, lst in new_items_by_slot.items()
            },
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8") as out_fp:
            json.dump(report, out_fp, ensure_ascii=False, indent=2)
        print(f"\n报告已保存至: {args.output}")

    return 0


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
