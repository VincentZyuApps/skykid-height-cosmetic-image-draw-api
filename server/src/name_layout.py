"""卡片底部排版。测量和绘制共用字形边界、基线、描边和像素间距。"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import ceil
from unicodedata import east_asian_width

from PIL import Image, ImageDraw, ImageFilter

from .text_utils import get_font

WHITE = "#FFFFFF"
EMPTY_NAME_COLOR = (226, 229, 233, 184)
COLORS = {"season": "#A9D7FF", "event": "#FFABCA", "permanent": "#FFD687", "collab": "#D6B5FF", "other": WHITE}
SOURCE_LABELS = {"season": "季节", "event": "活动", "permanent": "常驻", "collab": "联动", "other": "其他"}
# 在高分辨率下测量和绘制文字，以兼容只接受整数描边宽度的 Pillow。
SAMPLE = 4


@dataclass(frozen=True)
class Run:
    text: str
    color: str
    size: int
    stroke: int
    x: int


@dataclass(frozen=True)
class Line:
    runs: tuple[Run, ...]
    width: int
    height: int
    baseline: int


@lru_cache(maxsize=64)
def _font(name, size):
    return get_font(name, size)


@lru_cache(maxsize=8192)
def _bounds(text, name, size, stroke):
    left, top, right, bottom = _font(name, size * SAMPLE).getbbox(text, anchor="ls", stroke_width=stroke)
    return left // SAMPLE, top // SAMPLE, ceil(right / SAMPLE), ceil(bottom / SAMPLE)


def _line(source, body, color, font_name, size, emphasize, value_delta):
    runs = []
    x = 0
    top = bottom = 0
    px = size + value_delta if emphasize else size
    # 标准卡片的名称描边为 0.5 px 或 0.25 px，分类标题不描边。
    stroke = 2 if emphasize and px >= 20 else 1
    for text, fill in ((source, color), (body, WHITE)):
        if not text:
            continue
        left, y1, right, y2 = _bounds(text, font_name, px, stroke)
        runs.append(Run(text, fill, px, stroke, x - left))
        x += right - left
        top, bottom = min(top, y1), max(bottom, y2)
    return Line(tuple(runs), x, bottom - top, -top)


def _breaks(name, boundary):
    """先在来源边界断行，然后从视觉中点向两侧尝试，避开奖杯后缀。"""
    def width(text):
        return sum(2 if east_asian_width(c) in "WFA" else 1 for c in text)

    total = width(name)
    prefix = 0
    positions = []
    for i, c in enumerate(name[:-1], 1):
        prefix += width(c)
        if name[i] in "）)]}·" or c in "（([{·" or (c.isdigit() and name[i].isdigit()):
            continue
        positions.append((i != boundary, abs(total - 2 * prefix), i))
    return [i for _, _, i in sorted(positions)]


@lru_cache(maxsize=4096)
def layout(emphasize, source, body, kind, font_name, base, minimum, width, height, row_gap, value_delta):
    color = COLORS.get(kind, WHITE)
    name = source + body
    cuts = None
    for size in range(max(minimum, min(base, height)), minimum - 1, -1):
        def make_line(start, end):
            return _line(source[start:end], name[max(start, len(source)):end],
                         color, font_name, size, emphasize, value_delta)

        single = make_line(0, len(name))
        if single.width <= width and single.height <= height:
            return (single,)
        # 同字号下只要整行明显超过两倍可用宽度，就先缩小。
        if single.width > 2 * width + 4 or size * 1.5 > height:
            continue
        if cuts is None:
            cuts = _breaks(name, len(source))
        for cut in cuts:
            first = make_line(0, cut)
            if first.width > width:
                continue
            second = make_line(cut, len(name))
            if second.width <= width and first.height + row_gap + second.height <= height:
                return first, second
    # 未知长编号极端超宽时，绘制时按比例缩放。
    return (single,)


def paste_card_text(canvas, layer, left, top):
    """给卡片上的字加一层柔和阴影，浅色背景下也能读清，不加粗字形。"""
    shadow = Image.new("L", (layer.width + 8, layer.height + 8))
    shadow.paste(layer.getchannel("A"), (4, 4))
    box = (left - 4, top - 3, left + layer.width + 4, top + layer.height + 5)
    canvas.paste((9, 20, 38, 255), box, shadow.filter(ImageFilter.GaussianBlur(1.5)))
    canvas.alpha_composite(layer, (left, top))


def draw_name(canvas, *, center_x, area_top, area_height, max_width, font_name, empty, emphasize,
              source, body, kind, base_size, anchor_x, anchor_y, min_size, row_gap, value_delta):
    if empty:
        # 空槽是状态提示，开启装扮名强调时也维持轻量样式。
        base_size = max(min_size, round(base_size * 0.82))
        emphasize = False
    lines = layout(emphasize, source, body, kind, font_name, base_size, min_size,
                   max_width, area_height, row_gap, value_delta)
    height = sum(line.height for line in lines) + row_gap * (len(lines) - 1)
    top = anchor_y if anchor_y is not None else area_top + (area_height - height) // 2
    for line in lines:
        if not line.width or not line.height:
            continue
        layer = Image.new("RGBA", (line.width * SAMPLE, line.height * SAMPLE))
        draw = ImageDraw.Draw(layer)
        for run in line.runs:
            color = EMPTY_NAME_COLOR if empty else run.color
            draw.text((run.x * SAMPLE, line.baseline * SAMPLE), run.text, font=_font(font_name, run.size * SAMPLE),
                      anchor="ls", fill=color, stroke_width=run.stroke, stroke_fill=color)
        layer.thumbnail((min(line.width, max_width), min(line.height, area_height)), Image.Resampling.LANCZOS)
        left = anchor_x if anchor_x is not None else center_x - layer.width // 2
        if height > area_height and anchor_y is None:
            top = area_top + (area_height - layer.height) // 2
        paste_card_text(canvas, layer, left, top)
        top += line.height + row_gap
