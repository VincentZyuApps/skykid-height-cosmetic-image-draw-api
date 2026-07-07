from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

from PIL import Image

from .config import (
    BACKGROUND_DIR,
    COSMETIC_DATA_FILE,
    COSMETIC_ID_DIR,
    COSMETIC_TEXT_DIR,
    FONT_DIR,
    IMAGE_EXTENSIONS,
    LOGO_DIR,
    NO_IMAGE_FILE,
    SELECTED_DIR,
)
from .image import ensure_rgba, load_local_image, load_url_image, resize_and_crop


def _is_url(value: str | None) -> bool:
    """🌐 判断传入的资源名是不是远程图片地址。"""
    return bool(value and value.startswith(("http://", "https://")))


def list_images(folder: Path, recursive: bool = False) -> list[str]:
    """🗂️ 扫描指定目录里的图片文件名。"""
    if not folder.exists():
        return []
    files = folder.rglob("*") if recursive else folder.iterdir()
    result = []
    for path in files:
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            result.append(path.relative_to(folder).as_posix())
    return sorted(result)


def list_backgrounds() -> list[str]:
    """🌄 列出可用背景图。"""
    return list_images(BACKGROUND_DIR)


def list_logos() -> list[str]:
    """🏷️ 列出可用 Logo 图。"""
    return list_images(LOGO_DIR, recursive=True)


def list_selected() -> list[str]:
    """⭐ 列出 selected 展示图。"""
    return list_images(SELECTED_DIR)


def list_fonts() -> list[str]:
    """🔤 列出可用字体文件。"""
    if not FONT_DIR.exists():
        return []
    return sorted(path.name for path in FONT_DIR.iterdir() if path.suffix.lower() in {".ttf", ".otf", ".ttc"})


def random_background() -> str | None:
    """🎲 随机挑一张背景图。"""
    files = list_backgrounds()
    return random.choice(files) if files else None


def load_background(name_or_url: str | None, width: int, height: int) -> Image.Image | None:
    """🖼️ 加载背景图，并裁剪到目标画布比例。"""
    value = unquote(name_or_url) if name_or_url else None
    image = load_url_image(value) if _is_url(value) else None
    if image is None and value:
        image = load_local_image(BACKGROUND_DIR / value)
    if image is None:
        picked = random_background()
        image = load_local_image(BACKGROUND_DIR / picked) if picked else None
    if image is None:
        return None
    return resize_and_crop(image, width, height)


def load_logo(name_or_url: str | None) -> Image.Image | None:
    """🧾 加载顶部 Logo 图片。"""
    value = unquote(name_or_url) if name_or_url else None
    image = load_url_image(value, timeout=3) if _is_url(value) else None
    if image is None and value:
        image = load_local_image(LOGO_DIR / value)
    return ensure_rgba(image) if image else None


def load_selected(name_or_url: str | None) -> Image.Image | None:
    """🌟 加载底部 selected 装饰图。"""
    value = unquote(name_or_url) if name_or_url else None
    image = load_url_image(value, timeout=3) if _is_url(value) else None
    if image is None and value:
        image = load_local_image(SELECTED_DIR / value)
    return ensure_rgba(image) if image else None


def load_no_image() -> Image.Image | None:
    """❔ 加载装扮缺图时的占位图。"""
    image = load_local_image(NO_IMAGE_FILE)
    return ensure_rgba(image) if image else None


def _match_image(folder: Path, value: str) -> Path | None:
    """🔎 在目录里按完整文件名或 stem 匹配图片。"""
    if not folder.exists():
        return None
    wanted = unquote(value)
    wanted_stem = Path(wanted).stem
    wanted_lower = wanted.lower()
    for path in folder.iterdir():
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if path.name.lower() == wanted_lower or path.stem == wanted_stem:
            return path
    for path in folder.iterdir():
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS and path.stem.startswith(wanted_stem):
            return path
    return None


def load_cosmetic(item: str, name: str | None) -> Image.Image | None:
    """🧢 按装扮类型和 ID/名称加载装扮图片。"""
    if not name:
        return None
    value = unquote(name)
    is_id = value.lstrip("-").isdigit()
    folder = (COSMETIC_ID_DIR if is_id else COSMETIC_TEXT_DIR) / item
    path = _match_image(folder, value)
    if path is None:
        return None
    image = load_local_image(path)
    return ensure_rgba(image) if image else None


@lru_cache(maxsize=1)
def outfit_data() -> dict:
    """📦 读取装扮 JSON 数据，并缓存起来避免重复读盘。"""
    if not COSMETIC_DATA_FILE.exists():
        return {}
    try:
        with COSMETIC_DATA_FILE.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def outfit_name(item: str, value: str | None) -> str | None:
    """🏷️ 用装扮 ID 查询对应的中文名称。"""
    if not value:
        return None
    for entry in outfit_data().get(item, []):
        if str(entry.get("id")) == str(value):
            return entry.get("name")
    return None
