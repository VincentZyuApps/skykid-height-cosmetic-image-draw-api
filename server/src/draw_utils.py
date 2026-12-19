# 本文件负责绘制装扮、文字组合、分割线和图片贴入逻辑。
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw

from .asset_store import get_cosmetic_image, is_empty_cosmetic, outfit_name, render_label
from .name_layout import draw_name, paste_card_text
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
    image = get_cosmetic_image(spec.item, spec.name)
    if image is None:
        return

    def px(value: int) -> int:
        return max(1, round(value * scale))

    # 先在局部透明层画两块底色，再与背景合成。直接写 RGBA 会在转 JPEG 时丢掉透明度。
    outer_w = px(208)
    outer_h = px(286)
    outer_r = px(18)
    card_x = center_x - outer_w // 2
    card_y = center_y - outer_h // 2
    inner_w, inner_h = px(180), px(172)
    inner_x = (outer_w - inner_w) // 2
    inner_y = card_y + px(44)
    card = Image.new("RGBA", (outer_w, outer_h))
    panel = ImageDraw.Draw(card)
    alpha = round(255 * spec.bg_opacity / 100)
    panel.rounded_rectangle((0, 0, outer_w - 1, outer_h - 1), radius=outer_r, fill=(218, 230, 244, alpha))
    panel.rounded_rectangle((inner_x, px(44), inner_x + inner_w - 1, px(44) + inner_h - 1),
                            radius=px(16), fill=(12, 20, 34, min(255, alpha * 2)))
    base.alpha_composite(card, (card_x, card_y))

    # 2. 分类固定在图标上方。Koishi 的 txt_name 只控制底部名称的强调样式。
    raw_label = _limit_custom_text(spec.label or ITEM_LABELS.get(spec.item, spec.item))
    category_text = f"【{raw_label}】"
    cat_font = get_font(spec.label_font or title_font, px(27))
    cat_color = parse_color(spec.label_color, (245, 245, 245))
    left, top, right, bottom = cat_font.getbbox(category_text)
    title = Image.new("RGBA", (right - left, bottom - top))
    ImageDraw.Draw(title).text((-left, -top), category_text, font=cat_font, fill=cat_color)
    paste_card_text(base, title, center_x - title.width // 2, card_y + px(8) + top)

    # 3. 图标单独叠加，卡片不透明度不影响图标和文字。
    icon_w = min(spec.width, px(160))
    icon_h = min(spec.height, px(160))
    icon_x = center_x - icon_w // 2
    icon_y = inner_y + (inner_h - icon_h) // 2
    paste_rgba(base, image, (icon_x, icon_y), (icon_w, icon_h))

    # 4. 底部只绘制来源和本体。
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
        empty=is_empty_cosmetic(spec.item, spec.name),
        emphasize=spec.emphasize_name,
        source=source,
        body=name_text[len(source):],
        kind=entry.get("source_type") or "other",
        base_size=base_size,
        anchor_x=spec.label_x,
        anchor_y=spec.label_y,
        min_size=px(15),
        row_gap=px(4),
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
