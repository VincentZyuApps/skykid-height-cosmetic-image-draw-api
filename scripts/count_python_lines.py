#!/usr/bin/env python
"""Print physical line counts for Python source trees in an erd-like layout."""
from __future__ import annotations

import argparse
import os
import sys
import tokenize
from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_SOURCE_DIRS = ("server/src", "ui/src")
IGNORED_DIRECTORIES = {".git", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".venv", "__pycache__", "venv"}


class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"


@dataclass(frozen=True)
class SourceFile:
    path: Path
    lines: int


@dataclass
class SourceDirectory:
    path: Path
    files: list[SourceFile] = field(default_factory=list)
    directories: list["SourceDirectory"] = field(default_factory=list)

    @property
    def lines(self) -> int:
        return sum(source.lines for source in self.files) + sum(directory.lines for directory in self.directories)

    @property
    def file_count(self) -> int:
        return len(self.files) + sum(directory.file_count for directory in self.directories)

    @property
    def directory_count(self) -> int:
        return len(self.directories) + sum(directory.directory_count for directory in self.directories)


def parse_args() -> argparse.Namespace:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="按 erd 风格统计 server/src 与 ui/src 中每个 Python 文件的物理行数。",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="要扫描的目录；相对路径按仓库根目录解析。默认扫描 server/src 和 ui/src。",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=repo_root,
        help="仓库根目录，默认根据当前脚本位置自动确定。",
    )
    parser.add_argument(
        "--sort",
        choices=("lines", "name"),
        default="lines",
        help="同一目录下按行数或名称排序，默认按行数，接近 erd 的输出方式。",
    )
    parser.add_argument(
        "--warn-lines",
        type=int,
        default=500,
        help="文件超过该行数时显示警告，默认 500；设为 0 可关闭。",
    )
    parser.add_argument("--no-color", action="store_true", help="禁用 ANSI 颜色。")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    requested_paths = args.paths or list(DEFAULT_SOURCE_DIRS)
    use_color = not args.no_color and "NO_COLOR" not in os.environ and sys.stdout.isatty()

    roots: list[SourceDirectory] = []
    for requested_path in requested_paths:
        source_root = Path(requested_path)
        if not source_root.is_absolute():
            source_root = repo_root / source_root
        source_root = source_root.resolve()
        if not source_root.is_dir():
            print(paint(f"❌ 源代码目录不存在：{source_root}", use_color, Style.RED, Style.BOLD), file=sys.stderr)
            return 1
        roots.append(scan_directory(source_root))

    grand_files = 0
    grand_lines = 0
    warned_files: list[SourceFile] = []
    for index, root in enumerate(roots):
        if index:
            print()
        display_root(root, repo_root, args.sort, args.warn_lines, use_color)
        grand_files += root.file_count
        grand_lines += root.lines
        warned_files.extend(find_large_files(root, args.warn_lines))

    if len(roots) > 1:
        print()
        print(paint("📚 Python 源代码合计", use_color, Style.CYAN, Style.BOLD))
        print(
            f"{paint(format_number(grand_files), use_color, Style.GREEN, Style.BOLD)} files, "
            f"{paint(format_number(grand_lines), use_color, Style.GREEN, Style.BOLD)} lines"
        )
        if args.warn_lines > 0:
            warning_style = Style.YELLOW if warned_files else Style.GREEN
            print(
                paint(
                    f"{'⚠️' if warned_files else '✅'} 超过 {args.warn_lines:,} 行：{len(warned_files)} 个文件",
                    use_color,
                    warning_style,
                    Style.BOLD,
                )
            )
    return 0


def scan_directory(path: Path) -> SourceDirectory:
    node = SourceDirectory(path=path)
    for child in path.iterdir():
        if child.is_dir() and not child.is_symlink() and child.name not in IGNORED_DIRECTORIES:
            directory = scan_directory(child)
            if directory.file_count:
                node.directories.append(directory)
        elif child.is_file() and child.suffix.lower() == ".py":
            node.files.append(SourceFile(path=child, lines=count_physical_lines(child)))
    return node


def count_physical_lines(path: Path) -> int:
    with tokenize.open(path) as source:
        return sum(1 for _ in source)


def display_root(root: SourceDirectory, repo_root: Path, sort_mode: str, warn_lines: int, use_color: bool) -> None:
    try:
        label = root.path.relative_to(repo_root).as_posix()
    except ValueError:
        label = str(root.path)
    print(paint(f"🐍 {label}", use_color, Style.CYAN, Style.BOLD))

    width = max(1, len(format_number(root.lines)))
    display_entries(root, "", width, sort_mode, warn_lines, use_color)
    print(
        paint(
            f"{root.directory_count:,} directories, {root.file_count:,} files, {root.lines:,} lines",
            use_color,
            Style.DIM,
        )
    )


def display_entries(
    directory: SourceDirectory,
    prefix: str,
    width: int,
    sort_mode: str,
    warn_lines: int,
    use_color: bool,
) -> None:
    entries: list[SourceFile | SourceDirectory] = [*directory.files, *directory.directories]
    entries.sort(key=lambda entry: entry_sort_key(entry, sort_mode))
    for index, entry in enumerate(entries):
        is_last = index == len(entries) - 1
        branch = "└─" if is_last else "├─"
        count = format_number(entry.lines).rjust(width)
        if isinstance(entry, SourceDirectory):
            name = paint(f"{entry.path.name}/", use_color, Style.CYAN, Style.BOLD)
            print(f"{paint(count, use_color, Style.CYAN)} lines {prefix}{branch} {name}")
            child_prefix = prefix + ("   " if is_last else "│  ")
            display_entries(entry, child_prefix, width, sort_mode, warn_lines, use_color)
            continue

        is_large = warn_lines > 0 and entry.lines > warn_lines
        count_styles = (Style.RED, Style.BOLD) if is_large else (Style.GREEN,)
        warning = paint(f"  ⚠️ > {warn_lines:,}", use_color, Style.YELLOW, Style.BOLD) if is_large else ""
        print(f"{paint(count, use_color, *count_styles)} lines {prefix}{branch} {entry.path.name}{warning}")


def entry_sort_key(entry: SourceFile | SourceDirectory, sort_mode: str) -> tuple[int | str, str]:
    name = entry.path.name.casefold()
    if sort_mode == "name":
        return (name, name)
    return (entry.lines, name)


def find_large_files(directory: SourceDirectory, warn_lines: int) -> list[SourceFile]:
    if warn_lines <= 0:
        return []
    result = [source for source in directory.files if source.lines > warn_lines]
    for child in directory.directories:
        result.extend(find_large_files(child, warn_lines))
    return result


def format_number(value: int) -> str:
    return f"{value:,}"


def paint(text: str, enabled: bool, *styles: str) -> str:
    if not enabled or not styles:
        return text
    return "".join(styles) + text + Style.RESET


if __name__ == "__main__":
    raise SystemExit(main())
