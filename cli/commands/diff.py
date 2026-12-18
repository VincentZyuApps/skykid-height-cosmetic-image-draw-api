"""
cli/commands/diff.py
对比客户端与生产 JSON 的装扮差量，计算 FNV-1a ID，并自动关联中文名
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from core.diff import scan_changes
from core.paths import CATALOG
from core.storage import encode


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
        default=CATALOG,
        help="生产 cosmetic.json 路径（默认为仓库根的 assets/cosmetic/json/cosmetic.json）",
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
                        help="将恢复时建议的来源前缀和已核实的跨部位归属加入候选")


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
