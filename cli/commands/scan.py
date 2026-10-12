"""
cli/commands/scan.py
扫描客户端资源与定义
"""
from __future__ import annotations
import argparse
from pathlib import Path
from cli.providers import create_asset_provider


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("scan", help="扫描游戏客户端资源，统计 Outfit、Placeable 和 Strings 数量")
    parser.add_argument(
        "--game-dir",
        "-g",
        type=Path,
        required=True,
        help="Steam 国际服或网易国服游戏安装目录",
    )
    parser.set_defaults(handler=handle_scan)


def handle_scan(args: argparse.Namespace) -> int:
    game_dir = args.game_dir
    print(f"正在扫描客户端目录: {game_dir}")

    try:
        provider = create_asset_provider(game_dir)
    except Exception as e:
        print(f"初始化 Provider 失败: {e}")
        return 1

    try:
        outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
        placeables = provider.read_json("Data/Resources/PlaceableDefs.json") or []
        npcs = provider.read_json("Data/Resources/NpcDefs.json") or []
        strings = provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")

        print(f"客户端识别类型: {provider.__class__.__name__}")
        print(f"  • 装扮总数 (OutfitDefs): {len(outfits)}")
        print(f"  • 放置物总数 (PlaceableDefs): {len(placeables)}")
        print(f"  • NPC 定义数 (NpcDefs): {len(npcs)}")
        print(f"  • 本地化条目数 (zh-Hans): {len(strings)}")
        return 0
    finally:
        provider.close()
