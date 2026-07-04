from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .assets import load_cosmetic, load_no_image, outfit_name
from .config import ITEM_LABELS
from .schemas import CosmeticSpec, TextSpec
from .text import fit_font, format_number, get_font, gray, parse_color, truncate_text


def paste_rgba(base: Image.Image, overlay: Image.Image, xy: tuple[int, int], size: tuple[int, int] | None = None) -> None:
    image = overlay.resize(size, Image.Resampling.LANCZOS) if size else overlay
    base.paste(image, xy, image)


def paste_rgba_contain(base: Image.Image, overlay: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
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
    height = y_end - y_start
    if height <= 0:
        return
    for i in range(height):
        progress = i / height
        width = max(1, min_width + (max_width - min_width) * math.sin(progress * math.pi))
        y = y_start + i
        draw.rectangle([x - width / 2, y, x + width / 2, y + 1], fill=color)


def draw_cosmetic(base: Image.Image, spec: CosmeticSpec, auto_x: int, auto_y: int, user_gray: int, title_font: str | None) -> None:
    center_x = spec.x if spec.x is not None else auto_x
    center_y = spec.y if spec.y is not None else auto_y
    image = load_cosmetic(spec.item, spec.name) or load_no_image()
    if image is None:
        return

    bg_x = spec.bg_x if spec.bg_x is not None else center_x - spec.bg_width // 2
    bg_y = spec.bg_y if spec.bg_y is not None else center_y - spec.bg_height // 2
    draw = ImageDraw.Draw(base)
    color_value = max(0, min(255, int(spec.bg_opacity * 255 / 100)))
    bg_color = (color_value, color_value, color_value, 180)
    box = [bg_x, bg_y, bg_x + spec.bg_width, bg_y + spec.bg_height]
    if spec.bg_square:
        draw.rectangle(box, fill=bg_color)
    else:
        draw.rounded_rectangle(box, radius=spec.bg_radius, fill=bg_color)

    img_x = center_x - spec.width // 2
    img_y = center_y - spec.height // 2
    paste_rgba(base, image, (img_x, img_y), (spec.width, spec.height))

    label = spec.label or ITEM_LABELS.get(spec.item, spec.item)
    if spec.label_full_name:
        specific = outfit_name(spec.item, spec.name) if spec.name and spec.name.lstrip("-").isdigit() else spec.name
        label = f"{label}:{specific or '无'}"
    label = truncate_text(label, 24)
    font = get_font(spec.label_font or title_font, spec.label_size)
    label_color = parse_color(spec.label_color, gray(user_gray))
    if spec.label_x is None or spec.label_y is None:
        bbox = draw.textbbox((0, 0), label, font=font)
        text_width = bbox[2] - bbox[0]
        text_x = img_x + (spec.width - text_width) // 2
        text_y = img_y + spec.height + 5
    else:
        text_x = spec.label_x
        text_y = spec.label_y
    draw.text((text_x, text_y), label, font=font, fill=label_color)
