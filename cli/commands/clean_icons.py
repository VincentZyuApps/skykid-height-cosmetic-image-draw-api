"""
cli/commands/clean_icons.py
清理 assets/cosmetic/image/ 目录下同 ID 的【待标】冗余副本，并与生产 JSON 校验对齐
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from cli.commands.diff import OUTFIT_TYPES
from cli.utils import repo_path


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("clean-icons", help="清理图标库中同 ID 冗余【待标】图片并与 JSON 对齐")
    parser.add_argument(
        "--image-dir",
        type=Path,
        default=repo_path("assets", "cosmetic", "image"),
        help="图标目录路径（默认为仓库根的 assets/cosmetic/image）",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=repo_path("assets", "cosmetic", "json", "cosmetic_data.json"),
        help="生产 JSON 路径（默认为仓库根的 assets/cosmetic/json/cosmetic_data.json）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="演练模式，仅打印待清理项而不实际删除",
    )
    parser.set_defaults(handler=handle_clean_icons)


def handle_clean_icons(args: argparse.Namespace) -> int:
    image_dir = args.image_dir.resolve()
    json_path = args.json.resolve()

    if not image_dir.is_dir():
        print(f"错误: 图标目录不存在: {image_dir}")
        return 1

    id_map = {}
    if json_path.is_file():
        with json_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        for slot in OUTFIT_TYPES:
            for item in data.get(slot, []):
                if item.get("id") is not None:
                    id_map[(slot, str(item["id"]))] = item

    all_daibiao = list(image_dir.rglob("*【待标】*"))
    print(f"=== 图标库健康检查与清理 ===")
    print(f"扫描到带【待标】标记的图片文件数: {len(all_daibiao)}")

    deleted = 0
    renamed = 0
    kept = 0

    for path in all_daibiao:
        slot = path.parent.name
        filename = path.name
        parts = filename.split("_")
        item_id = parts[0]
        folder = path.parent

        siblings = [s for s in folder.glob(f"{item_id}_*") if "【待标】" not in s.name and s.is_file()]
        if siblings:
            if not args.dry_run:
                path.unlink()
            deleted += 1
            print(f"  [删除冗余副本] {slot}/{filename} (已有正式文件: {siblings[0].name})")
            continue

        json_entry = id_map.get((slot, item_id))
        if json_entry:
            name_cn = json_entry.get("name_cn", "").strip()
            internal_name = json_entry.get("name_en_camel") or json_entry.get("name_en") or json_entry.get("internal_name", "").replace("_", "") or ""
            if name_cn and name_cn != "【待标】":
                new_filename = f"{item_id}_{name_cn}_{internal_name}.png"
                if not args.dry_run:
                    path.rename(folder / new_filename)
                renamed += 1
                print(f"  [对齐重命名] {slot}/{filename} -> {new_filename}")
                continue

        kept += 1

    print("\n=== 执行完毕 ===")
    print(f"  • 删除冗余【待标】副本: {deleted}")
    print(f"  • 对齐重命名为正名: {renamed}")
    print(f"  • 真正尚未定名保留数: {kept}")
    return 0
