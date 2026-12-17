# 本文件负责绘制装扮、文字组合、分割线和图片贴入逻辑。
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw

from .asset_store import is_no_value, load_cosmetic, load_no_image, outfit_name, render_label
from .name_layout import draw_name
from .app_config import ITEM_LABELS, cfg
from .render_schema import CosmeticSpec, TextSpec
from .text_utils import fit_font, format_number, get_font, gray, parse_color, truncate_text


UNKNOWN_ID_PREVIEW_LENGTH = 3
UNKNOWN_OUTFIT_ID_PATTERN = re.compile(r"(未知装扮)(\s*[（(]\s*)(\d+)(\s*[）)])")


def paste_rgba(base: Image.Image, overlay: Image.Image, xy: tuple[int, int], size: tuple[int, int] | None = None) -> None:
    """🧩 把带透明通道的图片贴到画布上。"""
    image = overlay.resize(size, Image.Resampling.LANCZOS) if size else overlay
    base.paste(image, xy, image)


def paste_rgba_contain(base: Image.Image, overlay: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """📐 把图片等比缩放进指定盒子并居中贴图。"""
    x, y, width, height = box
    if width <= 0 or height <= 0:
        return (x, y, x, y)
    ratio = min(width / overlay.width, height / overlay.height)
    resized_size = (max(1, int(overlay.width * ratio)), max(1, int(overlay.height * ratio)))
    image = overlay.resize(resized_size, Image.Resampling.LANCZOS)
    paste_x = x + (width - resized_size[0]) // 2
    paste_y = y + (height - resized_size[1]) // 2
    base.paste(image, (paste_x, paste_y), image)
    return (paste_x, paste_y, paste_x + resized_size[0], paste_y + resized_size[1])


def draw_text_pair(
    draw: ImageDraw.ImageDraw,
    label: TextSpec,
    value: TextSpec,
    x: int,
    y: int,
    default_color: tuple[int, int, int] = (255, 255, 255),
) -> None:
    """🔤 绘制一组上下排列的标签和值。"""
    label_font = get_font(label.font, label.size)
    value_font = get_font(value.font, value.size)
    label_text = truncate_text(label.text, 20)
    value_text = format_number(value.text, value.decimals)
    if value.max_width:
        value_font = fit_font(draw, value_text, value_font, value.max_width)
    draw.text((x, y), label_text, font=label_font, fill=parse_color(label.color, default_color))
    label_bbox = draw.textbbox((x, y), label_text, font=label_font)
    draw.text((x, label_bbox[3] + 7), value_text, font=value_font, fill=parse_color(value.color, default_color))


def draw_gradient_line(draw: ImageDraw.ImageDraw, x: int, y_start: int, y_end: int, min_width: int, max_width: int, color: tuple[int, int, int]) -> None:
    """📏 绘制中间粗两端细的竖向分割线。"""
    height = y_end - y_start
    if height <= 0:
        return
    for i in range(height):
        progress = i / height
        width = max(1, min_width + (max_width - min_width) * math.sin(progress * math.pi))
        y = y_start + i
        draw.rectangle([x - width / 2, y, x + width / 2, y + 1], fill=color)


def draw_cosmetic(base: Image.Image, spec: CosmeticSpec, auto_x: int, auto_y: int, user_gray: int, title_font: str | None, scale: float = 1.0) -> None:
    """🧢 绘制单个装扮卡片（双层圆角矩形：外层卡片、顶部【分类】、内层深色框+图标、底部装扮名）。"""
    center_x = spec.x if spec.x is not None else auto_x
    center_y = spec.y if spec.y is not None else auto_y
    image = load_no_image() if is_no_value(spec.name) else (load_cosmetic(spec.item, spec.name) or load_no_image())
    if image is None:
        return

    draw = ImageDraw.Draw(base)

    def px(value: int) -> int:
        return max(1, round(value * scale))

    # 1. 后面一个更大的圆角矩形（外面的灰色变得比现在更浅，透亮通透）
    outer_w = px(208)
    outer_h = px(286)
    outer_r = px(18)
    card_x = center_x - outer_w // 2
    card_y = center_y - outer_h // 2
    outer_alpha = max(15, min(120, int(spec.bg_opacity * 255 / 100 * 0.9)))
    outer_color = (165, 165, 165, outer_alpha)
    draw.rounded_rectangle([card_x, card_y, card_x + outer_w, card_y + outer_h], radius=outer_r, fill=outer_color)

    # 2. 顶部【分类】文本（txt_name 开启时分类改到底部前缀里，这里就不再重复绘制）
    raw_label = spec.label or ITEM_LABELS.get(spec.item, spec.item)
    raw_label = _limit_custom_text(raw_label)
    if spec.label_full_name:
        prefix = f"{raw_label}:"
    else:
        prefix = ""
        category_text = f"【{raw_label}】"
        category_size = px(27)
        cat_font = get_font(spec.label_font or title_font, category_size)
        cat_color = parse_color(spec.label_color, (245, 245, 245))
        cat_bbox = draw.textbbox((0, 0), category_text, font=cat_font)
        cat_w = cat_bbox[2] - cat_bbox[0]
        cat_x = center_x - cat_w // 2
        cat_y = card_y + px(8)
        draw.text((cat_x, cat_y), category_text, font=cat_font, fill=cat_color)

    # 3. 内层圆角矩形（里面的颜色变成原来外面的更浅的灰色，柔和衬托图标）+ 图标
    inner_w = px(180)
    inner_h = px(172)
    inner_r = px(16)
    inner_x = center_x - inner_w // 2
    inner_y = card_y + px(44)
    inner_alpha = max(20, min(160, int(spec.bg_opacity * 255 / 100 * 1.2)))
    inner_color = (70, 70, 70, inner_alpha)
    draw.rounded_rectangle([inner_x, inner_y, inner_x + inner_w, inner_y + inner_h], radius=inner_r, fill=inner_color)

    icon_w = min(spec.width, px(160))
    icon_h = min(spec.height, px(160))
    icon_x = center_x - icon_w // 2
    icon_y = inner_y + (inner_h - icon_h) // 2
    paste_rgba(base, image, (icon_x, icon_y), (icon_w, icon_h))

    # 4. 底部文本：默认只有装扮名，txt_name 开启时为「分类:名称」且名称略大略粗
    name_text = _cosmetic_specific_name(spec.item, spec.name)
    base_size = px(max(23, spec.label_size or 23) if (spec.label_size and spec.label_size not in (19, 24)) else 23)
    max_name_w = outer_w - px(20)
    bottom_area_h = outer_h - (inner_y - card_y + inner_h)
    entry = render_label(spec.item, spec.name)
    source = entry.get("name_cn_source", "")
    if source + entry.get("name_cn_self", "") != name_text:
        source = ""
    draw_name(
        base,
        center_x=center_x,
        area_top=inner_y + inner_h,
        area_height=bottom_area_h,
        max_width=max_name_w,
        font_name=spec.label_font or title_font,
        prefix=prefix,
        source=source,
        body=name_text[len(source):],
        kind=entry.get("source_type", ""),
        base_size=base_size,
        anchor_x=spec.label_x,
        anchor_y=spec.label_y,
        min_size=px(15),
        row_gap=px(4),
        run_gap=px(2),
        value_delta=px(2),
    )


def _limit_custom_text(text: str) -> str:
    """限制外部自定义文本的测量和临时位图大小。库内装扮名不经过这里。"""
    return text[:95] + "…" if len(text) > 96 else text


def _cosmetic_specific_name(item: str, name: str | None) -> str:
    """🔎 把装扮 ID 或名称转换成最终展示文本。"""
    if not name:
        return "无"
    text = str(name).strip()
    if not text:
        return "无"
    show_full_unknown_id = _show_full_unknown_outfit_id()
    resolved_name = outfit_name(item, text)
    if resolved_name:
        return resolved_name
    if show_full_unknown_id:
        return _limit_custom_text(text)
    if text.lstrip("-").isdigit():
        return _short_unknown_id(text)
    return _limit_custom_text(_short_unknown_outfit_text(text))


def _show_full_unknown_outfit_id() -> bool:
    """🕵️ 判断未知装扮 ID 是否允许完整显示。"""
    value = cfg("render", "show_full_unknown_outfit_id", False)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on", "enable", "enabled", "开启", "启用"}


def _short_unknown_outfit_text(value: str) -> str:
    """✂️ 缩短 未知装扮(数字) 里的数字部分。"""
    return UNKNOWN_OUTFIT_ID_PATTERN.sub(
        lambda match: f"{match.group(1)}{match.group(2)}{_short_unknown_id(match.group(3))}{match.group(4)}",
        value,
    )


def _short_unknown_id(value: str) -> str:
    """🔒 只保留未知 ID 的前三位。"""
    return f"{value[:UNKNOWN_ID_PREVIEW_LENGTH]}..."
