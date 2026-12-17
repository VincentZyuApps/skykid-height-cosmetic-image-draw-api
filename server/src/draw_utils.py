# 本文件负责绘制装扮、文字组合、分割线和图片贴入逻辑。
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw

from .asset_store import load_cosmetic, load_no_image, outfit_name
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


def draw_cosmetic(base: Image.Image, spec: CosmeticSpec, auto_x: int, auto_y: int, user_gray: int, title_font: str | None) -> None:
    """🧢 绘制单个装扮卡片（双层圆角矩形：外层卡片、顶部【分类】、内层深色框+图标、底部装扮名）。"""
    center_x = spec.x if spec.x is not None else auto_x
    center_y = spec.y if spec.y is not None else auto_y
    image = load_cosmetic(spec.item, spec.name) or load_no_image()
    if image is None:
        return

    draw = ImageDraw.Draw(base)

    # 1. 后面一个更大的圆角矩形（外面的灰色变得比现在更浅，透亮通透）
    outer_w = 208
    outer_h = 286
    outer_r = 18
    card_x = center_x - outer_w // 2
    card_y = center_y - outer_h // 2
    outer_alpha = max(15, min(120, int(spec.bg_opacity * 255 / 100 * 0.9)))
    outer_color = (165, 165, 165, outer_alpha)
    draw.rounded_rectangle([card_x, card_y, card_x + outer_w, card_y + outer_h], radius=outer_r, fill=outer_color)

    # 2. 顶部【分类】文本（字号进一步增大到 27px，粗全角方括号，高亮醒目）
    raw_label = spec.label or ITEM_LABELS.get(spec.item, spec.item)
    category_text = f"【{raw_label}】"
    category_size = 27
    cat_font = get_font(spec.label_font or title_font, category_size)
    cat_color = parse_color(spec.label_color, (245, 245, 245))
    cat_bbox = draw.textbbox((0, 0), category_text, font=cat_font)
    cat_w = cat_bbox[2] - cat_bbox[0]
    cat_x = center_x - cat_w // 2
    cat_y = card_y + 8
    draw.text((cat_x, cat_y), category_text, font=cat_font, fill=cat_color)

    # 3. 内层圆角矩形（里面的颜色变成原来外面的更浅的灰色，柔和衬托图标）+ 图标
    inner_w = 180
    inner_h = 172
    inner_r = 16
    inner_x = center_x - inner_w // 2
    inner_y = card_y + 44
    inner_alpha = max(20, min(160, int(spec.bg_opacity * 255 / 100 * 1.2)))
    inner_color = (70, 70, 70, inner_alpha)
    draw.rounded_rectangle([inner_x, inner_y, inner_x + inner_w, inner_y + inner_h], radius=inner_r, fill=inner_color)

    icon_w = min(spec.width, 160)
    icon_h = min(spec.height, 160)
    icon_x = center_x - icon_w // 2
    icon_y = inner_y + (inner_h - icon_h) // 2
    paste_rgba(base, image, (icon_x, icon_y), (icon_w, icon_h))

    # 4. 底部装扮名称（8字及以内单行完整显示；超长时第一行最多显示 7 个字，第 8 个字起显示在第二行）
    name_text = _cosmetic_specific_name(spec.item, spec.name)
    name_base_size = max(23, spec.label_size or 23) if (spec.label_size and spec.label_size not in (19, 24)) else 23
    name_font = get_font(spec.label_font or title_font, name_base_size)
    max_name_w = outer_w - 20
    bottom_area_h = outer_h - (inner_y - card_y + inner_h)

    single_bbox = draw.textbbox((0, 0), name_text, font=name_font)
    single_w = single_bbox[2] - single_bbox[0]
    single_h = single_bbox[3] - single_bbox[1]

    if len(name_text) <= 8 and single_w <= max_name_w:
        # 8 个字及以内单行放得下（如“周年庆笔记本电脑”、“连体紧身衣（橘）”）：单行大字居中展示，不拆行
        name_x = spec.label_x if spec.label_x is not None else (center_x - single_w // 2)
        name_y = spec.label_y if spec.label_y is not None else (inner_y + inner_h + max(4, (bottom_area_h - single_h) // 2))
        draw.text((name_x, name_y), name_text, font=name_font, fill=(255, 255, 255))
    else:
        # 超过 8 个字或超宽：第一行最多显示 7 个字，第 8 个字起在第二行展示
        line1 = name_text[:7]
        line2 = name_text[7:]
        if len(line2) == 1 and line2 in "）)]}":
            line1 = name_text[:6]
            line2 = name_text[6:]
        line_base_size = 21
        l_font = get_font(spec.label_font or title_font, line_base_size)
        f1 = fit_font(draw, line1, l_font, max_name_w)
        f2 = fit_font(draw, line2, l_font, max_name_w)
        chosen_size = min(getattr(f1, "size", line_base_size), getattr(f2, "size", line_base_size))
        line_font = get_font(spec.label_font or title_font, chosen_size)
        b1 = draw.textbbox((0, 0), line1, font=line_font)
        b2 = draw.textbbox((0, 0), line2, font=line_font)
        h1 = b1[3] - b1[1]
        h2 = b2[3] - b2[1]
        line_gap = 4
        total_h = h1 + line_gap + h2
        start_ly = inner_y + inner_h + max(2, (bottom_area_h - total_h) // 2)
        w1 = b1[2] - b1[0]
        w2 = b2[2] - b2[0]
        draw.text((center_x - w1 // 2, start_ly), line1, font=line_font, fill=(255, 255, 255))
        draw.text((center_x - w2 // 2, start_ly + h1 + line_gap), line2, font=line_font, fill=(255, 255, 255))


def _full_cosmetic_label(label: str, item: str, name: str | None) -> str:
    """🏷️ 拼出带分类前缀的完整装扮标签。"""
    return f"[{label}]:{_cosmetic_specific_name(item, name)}"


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
    if text.lstrip("-").isdigit():
        return text if show_full_unknown_id else _short_unknown_id(text)
    if show_full_unknown_id:
        return text
    return _short_unknown_outfit_text(text)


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
