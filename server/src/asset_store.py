# 本文件负责加载背景、Logo、装扮图片和装扮 JSON 数据。
from __future__ import annotations

import io
import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from PIL import Image

from core.icons import choose_image, group_images
from core.lookup import build_index, is_empty, lookup_key, normalize_id
from core.paths import PROJECT_LOGO

from .app_config import (
    BACKGROUND_DIR,
    COSMETIC_DATA_FILE,
    COSMETIC_IMAGE_DIR,
    FONT_DIR,
    IMAGE_EXTENSIONS,
    ITEM_NAMES,
    LOGO_DIR,
    NO_IMAGE_FILE,
    SELECTED_DIR,
)
from .image_utils import ensure_rgba, load_local_image, load_url_image, resize_and_crop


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


@lru_cache(maxsize=1)
def project_logo_png() -> bytes:
    """仅导出固定的项目徽标。整图的可配置 Logo 继续独立加载。"""
    with Image.open(PROJECT_LOGO) as original:
        image = original.convert("RGBA").resize((192, 192), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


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


NO_VALUE_ALIASES = {"none", "null", "0", "-1", "empty", "未穿戴", "未佩戴"}


def is_no_value(name: str | None) -> bool:
    """🈳 判断装扮取值是否代表「未穿戴」，这类值统一用 no.png 的 ∅ 占位。"""
    value = unquote(name or "").strip().lower()
    return not value or value in NO_VALUE_ALIASES


@lru_cache(maxsize=1)
def load_no_image() -> Image.Image | None:
    """卡片和缩略图共用淡色 ∅，留出四周空白，保留原始画布与文件。"""
    image = load_local_image(NO_IMAGE_FILE)
    if image is None:
        return None
    with image:
        icon = ensure_rgba(image)
    canvas = Image.new("RGBA", icon.size)
    icon.thumbnail((round(icon.width * 0.58), round(icon.height * 0.58)), Image.Resampling.LANCZOS)
    icon.putalpha(icon.getchannel("A").point(lambda alpha: round(alpha * 0.48)))
    canvas.paste(icon, ((canvas.width - icon.width) // 2, (canvas.height - icon.height) // 2))
    return canvas


@lru_cache(maxsize=1)
def outfit_index() -> dict[str, dict[str, dict[str, Any]]]:
    return {slot: build_index(rows) for slot, rows in outfit_data().items()}


def resolve_outfit_entry(item: str, value: str | None) -> dict[str, Any] | None:
    """数字精确查询。仅旧版整图参数可以使用唯一的当前名称。"""
    if not value:
        return None
    key = normalize_id(value)
    return outfit_index().get(item, {}).get(key if key is not None else lookup_key(value))


def render_label(item: str, value: str | None) -> dict:
    return resolve_outfit_entry(item, value) or {}


@lru_cache(maxsize=1)
def image_index() -> dict[tuple[str, int], Path]:
    groups = group_images(COSMETIC_IMAGE_DIR)
    return {key: choose_image(paths, render_label(key[0], str(key[1])).get("name_cn"))
            for key, paths in groups.items() if str(key[1]) in outfit_index().get(key[0], {})}


def _match_cosmetic_image(item: str, value: str) -> Path | None:
    entry = resolve_outfit_entry(item, value)
    if entry is None:
        return None
    return image_index().get((item, int(entry["id"])))


def load_cosmetic(item: str, name: str | None) -> Image.Image | None:
    """🧢 按装扮类型和 ID/名称加载合并后的装扮图片。"""
    if not name:
        return None
    value = unquote(name)
    path = _match_cosmetic_image(item, value)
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
    """🏷️ 用装扮 ID、中文名、紧凑标识或 internal_name 查询对应的中文名称。"""
    if is_empty(item, value):
        return "未穿戴"
    entry = resolve_outfit_entry(item, value)
    if entry is None:
        return None
    return entry.get("name_cn") or entry.get("name") or entry.get("name_en_camel") or entry.get("name_en")


COSMETIC_THUMBNAIL_SIZES: dict[str, tuple[int, int] | None] = {
    "minimal": (10, 10),
    "small": (36, 36),
    "medium": (48, 48),
    "large": (96, 96),
    "xlarge": (192, 192),
    "original": None,
}


@lru_cache(maxsize=1)
def load_unknown_image() -> Image.Image:
    """❓ 生成或返回未知/待标装扮的占位图（深灰底白色问号）。"""
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((24, 24, 232, 232), radius=48, fill=(90, 100, 115, 180))
    try:
        from .text_utils import get_font
        font = get_font(None, 140)
        bbox = draw.textbbox((0, 0), "?", font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(((256 - tw) / 2 - bbox[0], (256 - th) / 2 - bbox[1]), "?", fill=(255, 255, 255, 240), font=font)
    except Exception:
        pass
    return img


def get_cosmetic_image(item: str, outfit_id: str | None) -> Image.Image:
    """🔎 获取装扮图像，严格区分：正常装扮 / 未佩戴 (∅) / 未知装扮 (?)。"""
    raw_val = (outfit_id or "").strip()
    if is_no_value(raw_val) or is_empty(item, raw_val):
        return load_no_image() or load_unknown_image()

    matched = load_cosmetic(item, raw_val)
    if matched is not None:
        return matched

    return load_unknown_image()


@lru_cache(maxsize=2048)
def render_cosmetic_thumbnail_bytes(item: str, outfit_id: str | None, size_name: str = "minimal") -> bytes:
    """🖼️ 获取并缓存指定尺寸的装扮 PNG 图片字节流（带深灰色圆角衬底，保持 RGBA 透明度）。"""
    img = get_cosmetic_image(item, outfit_id).convert("RGBA")
    target_size = COSMETIC_THUMBNAIL_SIZES.get(size_name.lower(), (10, 10))

    if target_size is not None:
        target_w, target_h = target_size
        scale = 4
        big_w, big_h = target_w * scale, target_h * scale
        canvas = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
        from PIL import ImageDraw
        draw = ImageDraw.Draw(canvas)
        radius = int(min(big_w, big_h) * 0.16)
        draw.rounded_rectangle([0, 0, big_w - 1, big_h - 1], radius=radius, fill=(70, 70, 70, 230))

        padding_x = int(big_w * 0.10)
        padding_y = int(big_h * 0.10)
        icon_w = big_w - padding_x * 2
        icon_h = big_h - padding_y * 2
        resized_icon = img.resize((icon_w, icon_h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(resized_icon, (padding_x, padding_y))

        out_img = canvas.resize((target_w, target_h), Image.Resampling.LANCZOS)
    else:
        out_img = img

    bio = io.BytesIO()
    out_img.save(bio, format="PNG", optimize=True)
    return bio.getvalue()
