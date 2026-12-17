"""默认只打印差异。显式导出与写入互斥，正式写入前按字节备份。"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from cli.commands.diff import print_summary, save_preview, scan_changes
from cli.utils import repo_path
from cosmetic_core.schema import NEW_KEYS
from cosmetic_core.storage import atomic_write, backup, encode


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("sync", help="预览客户端差异，确认后备份并写入")
    parser.add_argument("--game-dir", "-g", type=Path, required=True, help="游戏目录")
    parser.add_argument("--json", "-j", type=Path,
                        default=repo_path("assets", "cosmetic", "json", "cosmetic_data.json"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--confirm", action="store_true", help="确认备份并写入正式库")
    mode.add_argument("--preview-only", action="store_true", help="导出独立候选 JSON")
    parser.add_argument("--output", "-o", type=Path, help="预览文件路径，必须是新文件")
    parser.set_defaults(handler=handle_sync)


def handle_sync(args: argparse.Namespace) -> int:
    if args.confirm and args.output:
        raise ValueError("--output 仅用于导出预览，不可与 --confirm 同用")
    path = args.json.resolve()
    original = path.read_bytes()
    existing = json.loads(original)
    updated, report = scan_changes(args.game_dir, existing)
    print_summary(report)
    if args.preview_only or args.output:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        output = args.output or repo_path("tmp", "sync", f"cosmetic_data.{stamp}.json")
        save_preview(output, updated)
    elif not args.confirm:
        print("只读预演，未写入正式库或草稿。")
    elif existing == updated:
        print("没有变化。")
    else:
        if any(not NEW_KEYS.intersection(r) for rows in existing.values() for r in rows):
            raise ValueError("请先用 0.3.0 一次性迁移脚本升级旧库，避免丢失已审核的改名")
        archived = backup(path, original)
        atomic_write(path, encode(updated), expected=original)
        print(f"已更新 {path}，备份 {archived}")
    return 0
