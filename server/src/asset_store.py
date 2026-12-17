# 本文件负责加载背景、Logo、装扮图片和装扮 JSON 数据。
from __future__ import annotations

import json
import random
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from PIL import Image

from cosmetic_core import lookup
from cosmetic_core.lookup import build_index, choose_image, lookup_key
from cosmetic_core.schema import PENDING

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


_CORE = Path(lookup.__file__).parent
_LEGACY = json.loads((_CORE / "legacy_lookup.json").read_text(encoding="utf-8"))
_ICON_NAMES = json.loads((_CORE / "icon_preferences.json").read_text(encoding="utf-8"))


def _value_aliases(value: str) -> set[str]:
    """🧾 生成用户传入值的候选别名，兼容文件名 stem 和 signed32 数字。"""
    text = unquote(value).strip()
    aliases = {text, Path(text).stem}
    try:
        number = int(text)
    except ValueError:
        number = None
    if number is not None:
        aliases.add(str(number))
        if number < 0:
            aliases.add(str(number & 0xFFFFFFFF))
    return {alias for alias in aliases if alias}


@lru_cache(maxsize=1)
def outfit_index() -> dict[str, dict[str, dict[str, Any]]]:
    """所有别名仅在当前部位内有效。"""
    return {slot: build_index(rows, _LEGACY.get(slot))
            for slot, rows in outfit_data().items() if isinstance(rows, list)}


def resolve_outfit_entry(item: str, value: str | None) -> dict[str, Any] | None:
    """🔎 把 ID、中文名、紧凑标识或 internal_name 解析成装扮 JSON 条目。"""
    if not value:
        return None
    item_index = outfit_index().get(item, {})
    for alias in _value_aliases(value):
        entry = item_index.get(lookup_key(alias))
        if entry is not None:
            return entry
    return None


def _match_cosmetic_image_by_id(item: str, outfit_id: str, preferred_name: str | None = None) -> Path | None:
    """🖼️ 在合并后的图片目录中按 ID 前缀查找图片，优先匹配官方正名与非待标图片。"""
    if item not in ITEM_NAMES:
        return None
    folder = COSMETIC_IMAGE_DIR / item
    if not folder.exists():
        return None
    candidates = [
        path for path in folder.glob(f"{outfit_id}_*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    ]
    return choose_image(candidates, _ICON_NAMES.get(f"{item}:{outfit_id}", preferred_name))


@lru_cache(maxsize=1)
def _shared_renderings() -> dict[tuple[str, str], tuple[Path, dict]]:
    """Koishi 可能将解析出的中文名回传。仅复用同名、同分段且图片字节相同的展示结果。"""
    result = {}
    for slot, rows in outfit_data().items():
        groups = defaultdict(list)
        for row in rows:
            name = row.get("name_cn")
            if name and name != PENDING and "name_cn_self" in row:
                groups[name].append(row)
        for name, matches in groups.items():
            if len(matches) < 2 or lookup_key(name) in outfit_index()[slot]:
                continue
            fields = ("name_cn", "name_cn_source", "name_cn_self", "source_type")
            label = {k: matches[0][k] for k in fields}
            if any(row[k] != label[k] for row in matches for k in fields):
                continue
            paths = [_match_cosmetic_image_by_id(slot, str(row["id"]), name) for row in matches]
            if None in paths:
                continue
            content = paths[0].read_bytes()
            if all(p.read_bytes() == content for p in paths[1:]):
                result[slot, name] = paths[0], label
    return result


def render_label(item: str, value: str | None) -> dict:
    entry = resolve_outfit_entry(item, value)
    if entry or not value:
        return entry or {}
    shared = _shared_renderings().get((item, unquote(value).strip()))
    return shared[1] if shared else {}


def _match_cosmetic_image(item: str, value: str) -> Path | None:
    """🧢 在合并后的装扮图片目录里按 ID、中文名、紧凑标识或 internal_name 匹配图片。"""
    if item not in ITEM_NAMES:
        return None
    folder = COSMETIC_IMAGE_DIR / item
    if not folder.exists():
        return None
    wanted = unquote(value).strip()
    if not wanted:
        return None

    entry = resolve_outfit_entry(item, wanted)
    if entry is not None:
        path = _match_cosmetic_image_by_id(
            item,
            str(entry.get("id", "")).strip(),
            str(entry.get("name_cn", "")).strip(),
        )
        if path is not None:
            return path
    else:
        shared = _shared_renderings().get((item, wanted))
        if shared:
            return shared[0]

    return _match_image(folder, wanted)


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
    if is_no_value(raw_val):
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

    import io
    bio = io.BytesIO()
    out_img.save(bio, format="PNG", optimize=True)
    return bio.getvalue()
