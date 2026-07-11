#!/usr/bin/env python
# 统计 assets/cosmetic/image 下实际存在的装扮图片数量。
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
TYPE_ORDER = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]


class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"


def parse_args() -> argparse.Namespace:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="统计 assets/cosmetic/image 的实际装扮图片数量。")
    parser.add_argument(
        "--image-root",
        type=Path,
        default=repo_root / "assets" / "cosmetic" / "image",
        help="装扮图片根目录，默认是 assets/cosmetic/image。",
    )
    parser.add_argument(
        "--include-root-placeholders",
        action="store_true",
        help="额外统计 assets/cosmetic 根目录下的 no.png 等占位图。",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    image_root = args.image_root.resolve()
    if not image_root.exists():
        print(color(f"❌ 图片目录不存在：{image_root}", Style.RED, Style.BOLD))
        return 1

    files_by_type: dict[str, list[Path]] = {}
    extension_counter: Counter[str] = Counter()
    duplicate_ids: dict[str, list[str]] = {}
    for item_type in sorted({*TYPE_ORDER, *(path.name for path in image_root.iterdir() if path.is_dir())}):
        folder = image_root / item_type
        if not folder.exists() or not folder.is_dir():
            files_by_type[item_type] = []
            continue
        files = sorted(
            (path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
            key=lambda path: path.name.lower(),
        )
        files_by_type[item_type] = files
        extension_counter.update(path.suffix.lower() for path in files)
        duplicate_ids.update(find_duplicate_ids(item_type, files))

    total = sum(len(files) for files in files_by_type.values())
    print(color("🌌 Sky Cosmetic Image Counter", Style.CYAN, Style.BOLD))
    print(color(f"📁 目录：{image_root}", Style.WHITE))
    print(color(f"🧮 实际装扮图片总数：{total}", Style.GREEN, Style.BOLD))
    print()
    print(color("📊 按 type 统计", Style.MAGENTA, Style.BOLD))
    max_type_len = max(len(item_type) for item_type in files_by_type) if files_by_type else 4
    for item_type in sorted(files_by_type, key=type_sort_key):
        count = len(files_by_type[item_type])
        bar = make_bar(count, total)
        print(f"  {type_icon(item_type)} {color(item_type.ljust(max_type_len), Style.CYAN, Style.BOLD)}  {color(str(count).rjust(4), Style.YELLOW, Style.BOLD)}  {bar}")

    print()
    print(color("🧾 文件扩展名", Style.MAGENTA, Style.BOLD))
    if extension_counter:
        for ext, count in sorted(extension_counter.items()):
            print(f"  {color(ext, Style.BLUE, Style.BOLD)}  {count}")
    else:
        print(color("  ⚠️ 没有发现图片文件。", Style.YELLOW))

    if args.include_root_placeholders:
        placeholder_files = count_root_placeholders(image_root.parent)
        print()
        print(color("🧩 assets/cosmetic 根目录图片", Style.MAGENTA, Style.BOLD))
        for path in placeholder_files:
            print(f"  {color(path.name, Style.DIM)}")
        print(color(f"  合计：{len(placeholder_files)}", Style.YELLOW, Style.BOLD))

    print()
    if duplicate_ids:
        print(color(f"⚠️ 同 type 下发现重复 ID：{len(duplicate_ids)} 组", Style.YELLOW, Style.BOLD))
        for key, names in list(duplicate_ids.items())[:30]:
            print(f"  {color(key, Style.YELLOW, Style.BOLD)} -> {', '.join(names)}")
        if len(duplicate_ids) > 30:
            print(color(f"  ... 还有 {len(duplicate_ids) - 30} 组未展开", Style.YELLOW))
    else:
        print(color("✅ 未发现同 type 下重复 ID 图片。", Style.GREEN, Style.BOLD))
    return 0


def find_duplicate_ids(item_type: str, files: list[Path]) -> dict[str, list[str]]:
    by_id: dict[str, list[str]] = {}
    for path in files:
        image_id = path.stem.split("_", 1)[0]
        by_id.setdefault(image_id, []).append(path.name)
    return {f"{item_type}:{image_id}": names for image_id, names in by_id.items() if len(names) > 1}


def count_root_placeholders(cosmetic_root: Path) -> list[Path]:
    if not cosmetic_root.exists():
        return []
    return sorted(
        (path for path in cosmetic_root.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
        key=lambda path: path.name.lower(),
    )


def make_bar(count: int, total: int, width: int = 24) -> str:
    if total <= 0:
        return color("░" * width, Style.DIM)
    filled = round(count / total * width)
    return color("█" * filled, Style.GREEN) + color("░" * (width - filled), Style.DIM)


def type_sort_key(item_type: str) -> tuple[int, str]:
    return (TYPE_ORDER.index(item_type) if item_type in TYPE_ORDER else len(TYPE_ORDER), item_type)


def type_icon(item_type: str) -> str:
    return {
        "body": "👕",
        "face": "🙂",
        "feet": "👣",
        "hair": "💇",
        "hat": "🎩",
        "horn": "🎺",
        "mask": "🎭",
        "neck": "📿",
        "prop": "🎒",
        "wing": "🪽",
    }.get(item_type, "🧩")


def color(text: str, *styles: str) -> str:
    return "".join(styles) + text + Style.RESET


if __name__ == "__main__":
    raise SystemExit(main())
