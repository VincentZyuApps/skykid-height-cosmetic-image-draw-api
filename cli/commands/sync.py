"""
cli/commands/sync.py
将客户端差量与 internal_name 修复安全同步至生产 cosmetic_data.json
具备强制性安全机制：
1. 写入生产必须经由交互式二次确认 (y/n) 或显式传递 --confirm 命令行标志！
2. 自动备份当前生产文件到 assets/cosmetic/json/archive/！
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from typing import Dict, Any, List

from cli.providers import create_asset_provider
from cli.utils import fnv1a_32, clean_rich_text, repo_path
from cli.commands.diff import match_chinese_name, OUTFIT_TYPES


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("sync", help="安全合并客户端新装扮并修复生产 JSON")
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
        "--confirm",
        action="store_true",
        help="【安全标志】免交互直接确认写入生产文件（适合脚本/CI/Agent 自动化调用）",
    )
    parser.add_argument(
        "--preview-only",
        action="store_true",
        help="仅生成 ui/output/cosmetic_data.preview.json，不触碰生产文件",
    )
    parser.set_defaults(handler=handle_sync)


def handle_sync(args: argparse.Namespace) -> int:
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

    # 建立客户端哈希映射
    client_by_hash = {}
    client_by_name = {}
    for o in outfits:
        name = o.get("name")
        if not name:
            continue
        h = fnv1a_32(name)
        client_by_hash[h] = o
        client_by_name[name] = o

    updated_data = {}
    total_recovered = 0
    total_added = 0

    # 1. 修复与迁移已有条目
    existing_all_ids = set()
    for slot in OUTFIT_TYPES:
        slot_items = existing_data.get(slot, [])
        new_slot_items = []
        for it in slot_items:
            it_id = it.get("id")
            existing_all_ids.add(it_id)
            current_entry = dict(it)

            # 如果缺失 internal_name，尝试通过 FNV-1a 找回
            if not current_entry.get("internal_name") and it_id in client_by_hash:
                matched_outfit = client_by_hash[it_id]
                current_entry["internal_name"] = matched_outfit["name"]
                if not current_entry.get("name_en"):
                    current_entry["name_en"] = matched_outfit["name"].replace("_", "")
                if not current_entry.get("icon") and matched_outfit.get("icon"):
                    current_entry["icon"] = matched_outfit["icon"]
                if not current_entry.get("mesh") and matched_outfit.get("mesh"):
                    current_entry["mesh"] = matched_outfit["mesh"]
                total_recovered += 1

            new_slot_items.append(current_entry)
        updated_data[slot] = new_slot_items

    # 2. 追加新装扮
    new_by_slot = defaultdict(list)
    for name, o in client_by_name.items():
        h = fnv1a_32(name)
        if h not in existing_all_ids:
            slot = o.get("type", "unknown")
            if slot in updated_data:
                # 构造标准条目
                rec_cn = match_chinese_name(name, strings) or "【待标】"
                new_entry = {
                    "id": h,
                    "name_cn": rec_cn,
                    "name_en": name.replace("_", ""),
                    "internal_name": name,
                    "icon": o.get("icon", ""),
                    "mesh": o.get("mesh", ""),
                    "season": "",
                }
                updated_data[slot].append(new_entry)
                new_by_slot[slot].append(new_entry)
                total_added += 1

    print("=== 同步预演完成 ===")
    print(f"  • 自动补全 internal_name 条目数: {total_recovered}")
    print(f"  • 新增追加全新装扮条目数: {total_added}")
    for slot in OUTFIT_TYPES:
        recovered_in_slot = sum(
            1 for it in updated_data[slot]
            if it.get("internal_name") and not any(old.get("internal_name") for old in existing_data.get(slot, []) if old.get("id") == it.get("id"))
        )
        print(f"    - [{slot}]: 现有 {len(existing_data.get(slot, []))} -> 同步后 {len(updated_data[slot])} (新增 {len(new_by_slot[slot])}，补全 internal {recovered_in_slot})")

    # 打印前几个新增条目作为 diff 预览展示
    if total_added > 0:
        print("\n[待变更内容抽样预览 (Diff Preview)]:")
        preview_samples = []
        for slot in OUTFIT_TYPES:
            for item in new_by_slot[slot][:2]:
                preview_samples.append(f"  + [{slot}] ID: {item['id']} | 中文: {item['name_cn']} | 英文: {item['name_en']} | 内部名: {item['internal_name']}")
        for sample in preview_samples[:6]:
            print(sample)
        if total_added > 6:
            print(f"  ... 以及其他 {total_added - 6} 个新增条目")

    if args.preview_only:
        preview_path = repo_path("ui", "output", "cosmetic_data.preview.json")
        preview_path.parent.mkdir(parents=True, exist_ok=True)
        with preview_path.open("w", encoding="utf-8") as pf:
            json.dump(updated_data, pf, ensure_ascii=False, indent=2)
        print(f"\n[模式: preview-only] 预览文件已保存至: {preview_path}，生产文件未做任何更改。")
        return 0

    # 3. 生产写入安全检查机制
    if not args.confirm:
        print("\n" + "!" * 70)
        print("【安全告警】默认仅预览 Diff！即将对生产映射 assets/cosmetic/json/cosmetic_data.json 执行覆盖写入。")
        print("Agent 或开发者若需执行真实写入，请先向人类确认，或使用 --confirm 参数直接授权。")
        print("!" * 70)
        try:
            user_input = input("请确认是否覆盖写入生产文件？输入 'y' 确认修改，其他键取消: ").strip().lower()
        except EOFError:
            user_input = "n"

        if user_input not in ["y", "yes"]:
            print("操作已取消（未输入确认），生产文件保持不变。")
            return 0

    # 4. 执行自动备份
    timestamp = datetime.now().strftime("%Y%m%d.%H%M%S")
    archive_dir = json_path.parent / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    backup_file = archive_dir / f"cosmetic_data.bak.{timestamp}.json"
    backup_file.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"\n[备份] 已将当前生产数据安全备份至: {backup_file}")

    # 5. 写入生产文件
    with json_path.open("w", encoding="utf-8") as out_fp:
        json.dump(updated_data, out_fp, ensure_ascii=False, indent=2)
    print(f"[写入完成] 成功更新生产装扮映射: {json_path}")

    # 同时同步更新 ui/output/cosmetic_data.preview.json
    preview_file = repo_path("ui", "output", "cosmetic_data.preview.json")
    if preview_file.parent.is_dir():
        preview_file.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[同步] 已同步刷新 UI 预览映射: {preview_file}")

    return 0
