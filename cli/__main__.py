"""
cli/__main__.py
CLI 工具主入口
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

# 支持在 cli/ 目录内用 `python .` 或 `python __main__.py` 启动，需要仓库根在 sys.path 上
_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from cli import __version__
from cli.commands import scan, diff, sync, clean_icons, webui, audit


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="sky-cosmetic-cli",
        description="光遇装扮数据提取、分析、比对与同步 CLI 工具集",
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan.register_subcommand(subparsers)
    diff.register_subcommand(subparsers)
    sync.register_subcommand(subparsers)
    clean_icons.register_subcommand(subparsers)
    webui.register_subcommand(subparsers)
    audit.register_subcommand(subparsers)

    args = parser.parse_args()
    if hasattr(args, "handler"):
        try:
            return args.handler(args)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
