# 本文件负责组装画布并输出预览 data URI 或最终 JPEG 图片。
from __future__ import annotations

import base64
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from .asset_store import load_background, load_logo, load_selected, project_logo_image
from .app_config import cfg
from .draw_utils import draw_cosmetic, draw_gradient_line, draw_text_pair, paste_rgba, paste_rgba_contain
from .image_utils import image_to_jpeg_bytes
from .name_layout import COLORS, SOURCE_LABELS
from .render_schema import RenderParams, TextSpec
from .text_utils import current_timestamp, fit_font, get_font, gray, parse_color, truncate_text


GRID_COLUMNS = 5


def _ratio(params: RenderParams) -> float:
    """📏 与 render_params 一致的画布缩放系数，用于硬编码间距。"""
    return max(0.5, min(1.2, min(params.width / 1920, params.height / 1080)))


def render_image(params: RenderParams) -> Image.Image | None:
    """🎨 根据完整参数渲染最终图片对象。"""
    background = load_background(params.background, params.width, params.height,
                                 allow_random=not params.explicit_background)
    if background is None:
        return None

    blurred = background.filter(ImageFilter.GaussianBlur(radius=params.blur_radius)).convert("RGBA")
    overlay = Image.new("RGBA", (params.width, params.height), (0, 0, 0, 0))
    draw_overlay = ImageDraw.Draw(overlay)
    p = params.panel
    alpha = int(p.opacity * 255 / 100)
    draw_overlay.rounded_rectangle([p.x, p.y, p.x + p.width, p.y + p.height], radius=p.radius, fill=(128, 128, 128, alpha))
    canvas = Image.alpha_composite(blurred, overlay)
    draw = ImageDraw.Draw(canvas)

    _draw_logo(canvas, params)
    _draw_header(canvas, draw, params)
    _draw_metrics(draw, params)
    _draw_selected(canvas, draw, params)
    _draw_cosmetics(canvas, params)
    _draw_source_legend(canvas, params)
    _draw_timestamp(draw, params)
    return canvas.convert("RGB")


def render_data_uri(params: RenderParams) -> str | None:
    """🧬 把渲染图片编码成浏览器可直接显示的 data URI。"""
    image = render_image(params)
    if image is None:
        return None
    encoded = base64.b64encode(image_to_jpeg_bytes(image)).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def render_jpeg(params: RenderParams) -> bytes | None:
    """📦 把渲染图片编码成 JPEG bytes。"""
    image = render_image(params)
    if image is None:
        return None
    return image_to_jpeg_bytes(image)


def _draw_logo(canvas: Image.Image, params: RenderParams) -> None:
    """🏷️ 绘制左上角 Logo。"""
    if not params.logo.name:
        return
    logo = load_logo(params.logo.name)
    if logo is None:
        return
    offset = round(cfg("brand", "logo_offset", 50) * _ratio(params))
    x = params.logo.x if params.logo.x is not None else params.panel.x - offset
    y = params.logo.y if params.logo.y is not None else params.panel.y - offset
    paste_rgba_contain(canvas, logo, (x, y, params.logo.width, params.logo.height))


def _grid_left(params: RenderParams, scale: float) -> int:
    """装扮区左边界，供标题和卡片共用。"""
    right = params.panel.x + params.panel.width - round(26 * scale)
    return right - 2 * round(104 * scale) - (GRID_COLUMNS - 1) * round(220 * scale)


def _draw_header(canvas: Image.Image, draw: ImageDraw.ImageDraw, params: RenderParams) -> None:
    """📝 绘制标题和双作者署名（放在标题下方左对齐，上方 @VincentZyu，下方 @青柠）。"""
    p = params.panel
    ratio = _ratio(params)
    title = truncate_text(params.title.text, 10)
    title_x = params.title.x if params.title.x is not None else p.x + round(40 * ratio)
    title_y = params.title.y if params.title.y is not None else p.y + int(p.height * 0.05)
    title_font = get_font(params.title.font, params.title.size)
    name_x = title_x
    if params.show_project_logo and title:
        # 自动布局为徽标留位。显式指定 title_x 时仍以文字起点为准。
        size = min(round(96 * ratio), round(params.title.size * 1.2))
        gap = round(10 * ratio)
        right = _grid_left(params, ratio) if params.cosmetics else p.x + p.width
        available = right - round(20 * ratio) - title_x
        if params.title.x is None:
            available -= size + gap
        else:
            size = min(size, title_x - gap)
        if size >= 8 and available >= 8 * len(title):
            try:
                icon = project_logo_image()
            except OSError:
                pass  # 缺图时保持原来的标题位置，整张图仍可正常生成。
            else:
                title_font = fit_font(draw, title, title_font, available)
                size = min(size, round(title_font.size * 1.2))
                if params.title.x is None:
                    title_x += size + gap
                icon_x = title_x - size - gap
                _, top, _, bottom = draw.textbbox((title_x, title_y), title, font=title_font)
                icon_y = (top + bottom - size) // 2
                canvas.alpha_composite(icon.resize((size, size), Image.Resampling.LANCZOS), (icon_x, icon_y))
    draw.text((title_x, title_y), title, font=title_font, fill=parse_color(params.title.color))
    bbox = draw.textbbox((title_x, title_y), title, font=title_font)

    author_text = "@" + truncate_text(params.author.text, 20) if params.author.text else ""
    user_text = "@" + truncate_text(params.user.text, 20) if params.user.text else ""
    user_font = get_font(params.user.font or params.title.font, params.user.size)
    author_font = get_font(params.author.font or params.title.font, params.author.size)
    name_y = bbox[3] + round(20 * ratio)

    line_gap = round(8 * ratio)
    if author_text and user_text:
        ax = params.author.x if params.author.x is not None else name_x
        ay = params.author.y if params.author.y is not None else name_y
        draw.text((ax, ay), author_text, font=author_font, fill=parse_color(params.author.color, gray(90)))

        ux = params.user.x if params.user.x is not None else name_x
        uy = params.user.y if params.user.y is not None else ay + params.author.size + line_gap
        draw.text((ux, uy), user_text, font=user_font, fill=parse_color(params.user.color, gray(90)))
    elif author_text or user_text:
        single_text = author_text or user_text
        single_spec = params.author if author_text else params.user
        single_font = author_font if author_text else user_font
        sx = single_spec.x if single_spec.x is not None else name_x
        sy = single_spec.y if single_spec.y is not None else name_y
        draw.text((sx, sy), single_text, font=single_font, fill=parse_color(single_spec.color, gray(90)))


def _draw_metrics(draw: ImageDraw.ImageDraw, params: RenderParams) -> None:
    """📏 绘制当前身高（左移）、体型值和身高范围等数值（微微下移）。"""
    p = params.panel
    ratio = _ratio(params)
    left_pad = round(40 * ratio)
    current_x = params.current_height.x if params.current_height.x is not None else p.x + left_pad
    current_y = params.current_height.y if params.current_height.y is not None else p.y + int(p.height * 0.31)
    draw_text_pair(
        draw,
        params.current_height_label,
        TextSpec(
            text=params.current_height.text,
            font=params.current_height.font,
            size=params.current_height.size,
            color=params.current_height.color,
            decimals=params.current_height.decimals,
            max_width=params.current_height.max_width,
        ),
        current_x,
        current_y - params.current_height_label.size - round(4 * ratio),
    )

    metrics = [
        (params.scale_label, params.scale),
        (params.height_label, params.height_value),
        (params.min_height_label, params.min_height),
        (params.max_height_label, params.max_height),
    ]
    start_x = p.x + left_pad
    start_y = p.y + int(p.height * 0.70)
    gap = max(round(190 * ratio), int(p.width * 0.14))
    for index, (label, value) in enumerate(metrics):
        x = value.x if value.x is not None else start_x + index * gap
        y = value.y if value.y is not None else start_y
        if label.x is not None:
            x = label.x
        if label.y is not None:
            y = label.y
        draw_text_pair(draw, label, value, x, y)


def _draw_selected(canvas: Image.Image, draw: ImageDraw.ImageDraw, params: RenderParams) -> None:
    """🌟 绘制底部 selected 展示图和分割线（左移且微微下移）。"""
    p = params.panel
    ratio = _ratio(params)
    left_pad = round(40 * ratio)
    bottom_pad = round(45 * ratio)
    image1 = load_selected(params.selected.image1)
    image2 = load_selected(params.selected.image2)
    image1_box = None
    if image1 is not None:
        max_w = int(p.width * 0.16)
        max_h = int(p.height * 0.22)
        ratio_fit = min(max_w / image1.width, max_h / image1.height, 1.0)
        size = (max(1, int(image1.width * ratio_fit)), max(1, int(image1.height * ratio_fit)))
        x = params.selected.image1_x if params.selected.image1_x is not None else p.x + left_pad
        y = params.selected.image1_y if params.selected.image1_y is not None else p.y + p.height - size[1] - bottom_pad
        paste_rgba(canvas, image1, (x, y), size)
        image1_box = (x, y, x + size[0], y + size[1])

    if image1_box:
        line_x = params.line.x if params.line.x is not None else image1_box[2] + round(45 * ratio)
        line_y = params.line.y if params.line.y is not None else image1_box[1]
        line_h = params.line.height if params.line.height is not None else image1_box[3] - image1_box[1]
        draw_gradient_line(draw, line_x, line_y, line_y + line_h, params.line.min_width, params.line.max_width, gray(85))

    if image2 is not None:
        if params.selected.image2_width and params.selected.image2_height:
            size = (params.selected.image2_width, params.selected.image2_height)
        else:
            max_w = int(p.width * 0.36)
            max_h = int(p.height * 0.18)
            ratio_fit = min(max_w / image2.width, max_h / image2.height, 1.0)
            size = (max(1, int(image2.width * ratio_fit)), max(1, int(image2.height * ratio_fit)))
        x = params.selected.image2_x
        y = params.selected.image2_y
        if x is None:
            x = (image1_box[2] + round(85 * ratio)) if image1_box else p.x + round(260 * ratio)
        if y is None:
            y = image1_box[1] + (image1_box[3] - image1_box[1] - size[1]) // 2 if image1_box else p.y + p.height - size[1] - bottom_pad
        paste_rgba(canvas, image2, (x, y), size)


def _draw_cosmetics(canvas: Image.Image, params: RenderParams) -> None:
    """🧢 按网格布局绘制所有装扮卡片（四向扩张：下 > 左 > 上 > 右）。"""
    if not params.cosmetics:
        return
    p = params.panel
    ordered = sorted(params.cosmetics.values(), key=lambda item: item.order if item.order is not None else 999)
    scale = _ratio(params)
    spacing_x = round(220 * scale)
    spacing_y = round(304 * scale)
    card_half_w = round(104 * scale)
    card_half_h = round(143 * scale)
    start_x = _grid_left(params, scale) + card_half_w
    start_y = p.y + round(30 * scale) + card_half_h
    for index, spec in enumerate(ordered):
        row, col = divmod(index, GRID_COLUMNS)
        auto_x = start_x + col * spacing_x
        auto_y = start_y + row * spacing_y
        draw_cosmetic(canvas, spec, auto_x, auto_y, 90, params.title.font, scale)


@lru_cache(maxsize=1)
def _source_legend() -> Image.Image:
    """复用名称的色表。空心圆代表没有彩色前缀的其他来源。"""
    scale = 3
    width, height = 612 * scale, 62 * scale
    layer = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=18 * scale,
                           fill=(20, 32, 53, 150), outline=(255, 255, 255, 75), width=scale)
    mid = height // 2
    draw.text((68 * scale, mid), "装扮来源", anchor="mm", font=get_font(None, 22 * scale), fill="#F2F4FA")
    draw.line((135 * scale, 17 * scale, 135 * scale, height - 17 * scale),
              fill=(235, 245, 255, 100), width=scale)
    font = get_font(None, 23 * scale)
    for i, (kind, title) in enumerate(SOURCE_LABELS.items()):
        x = (163 + 91 * i) * scale
        color = COLORS[kind]
        r = 5 * scale
        draw.ellipse((x - r, mid - r, x + r, mid + r), outline=color, width=5,
                     fill=None if kind == "other" else color)
        draw.text((x + 38 * scale, mid), title, anchor="mm", font=font, fill=color, stroke_width=1)
    return layer


def _draw_source_legend(canvas: Image.Image, params: RenderParams) -> None:
    p = params.panel
    ratio = _ratio(params)
    # 给左下角题字、第二排卡片和时间戳留白。自定义小面板放不下时不遮挡内容。
    if not params.cosmetics or p.width < round(1640 * ratio) or p.height < round(790 * ratio):
        return
    w, h = round(612 * ratio), round(62 * ratio)
    x = p.x + p.width - round(45 * ratio) - w
    y = p.y + p.height - round(147 * ratio)
    legend = _source_legend().resize((w, h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(legend, (x, y))


def _draw_timestamp(draw: ImageDraw.ImageDraw, params: RenderParams) -> None:
    """🕒 绘制右下角时间戳。"""
    p = params.panel
    ratio = _ratio(params)
    text = current_timestamp(params.timestamp_format)
    font = get_font(params.timestamp.font, params.timestamp.size)
    x = params.timestamp.x
    y = params.timestamp.y
    if x is None or y is None:
        bbox = draw.textbbox((0, 0), text, font=font)
        x = p.x + p.width - (bbox[2] - bbox[0]) - round(45 * ratio)
        y = p.y + p.height - (bbox[3] - bbox[1]) - round(35 * ratio)
    draw.text((x, y), text, font=font, fill=parse_color(params.timestamp.color, gray(90)))
