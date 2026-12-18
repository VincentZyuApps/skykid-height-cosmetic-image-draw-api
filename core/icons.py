"""按部位和完整 ID 选择图标，禁止数字前缀匹配。"""
from collections import defaultdict
from pathlib import Path

from .schema import PENDING, SLOTS

ICON_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def group_images(folder: Path) -> dict[tuple[str, int], list[Path]]:
    groups = defaultdict(list)
    for slot in SLOTS:
        directory = folder / slot
        if not directory.is_dir():
            continue
        for file in sorted(directory.iterdir()):
            prefix, sep, _ = file.name.partition("_")
            if sep and prefix.isascii() and prefix.isdecimal() and file.suffix.lower() in ICON_TYPES and file.is_file():
                groups[slot, int(prefix)].append(file)
    return groups


def choose_image(paths: list, preferred_name: str | None):
    """优先选择带当前名称的正式图片，剩余候选按文件名稳定排序。"""
    if not paths:
        return None
    formal = [p for p in paths if PENDING not in p.name]
    if preferred_name and preferred_name != PENDING:
        for path in sorted(formal):
            if preferred_name in path.name:
                return path
    return min(formal or paths, key=lambda p: p.name.lower())
