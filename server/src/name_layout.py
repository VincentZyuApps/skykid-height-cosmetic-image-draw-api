"""卡片底部排版。测量和绘制共用字形边界、基线、描边和像素间距。"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from unicodedata import east_asian_width

from PIL import Image, ImageDraw

from .text_utils import get_font

WHITE = "#FFFFFF"
COLORS = {"season": "#FFD687", "event": "#FFABCA", "permanent": "#A9D7FF", "collab": "#D6B5FF"}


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
    return _font(name, size).getbbox(text, anchor="ls", stroke_width=stroke)


def _line(label, source, body, color, font_name, size, bold, gap, value_delta):
    runs = []
    x = 0
    top = bottom = 0
    for text, fill, is_name in ((label, WHITE, False), (source, color, True), (body, WHITE, True)):
        if not text:
            continue
        stroke = int(is_name and bold)
        px = size + value_delta * stroke
        left, y1, right, y2 = _bounds(text, font_name, px, stroke)
        runs.append(Run(text, fill, px, stroke, x - left))
        x += right - left + (0 if is_name else gap)
        top, bottom = min(top, y1), max(bottom, y2)
    return Line(tuple(runs), x, bottom - top, -top)


def _breaks(label, name, boundary):
    """先在来源边界断行，然后从视觉中点向两侧尝试，避开奖杯后缀。"""
    def width(text):
        return sum(2 if east_asian_width(c) in "WFA" else 1 for c in text)

    total = width(label + name)
    prefix = width(label)
    positions = []
    for i, c in enumerate(name[:-1], 1):
        prefix += width(c)
        if name[i] in "）)]}·" or c in "（([{·" or (c.isdigit() and name[i].isdigit()):
            continue
        positions.append((i != boundary, abs(total - 2 * prefix), i))
    return [i for _, _, i in sorted(positions)]


@lru_cache(maxsize=4096)
def layout(label, source, body, kind, font_name, base, minimum, width, height, row_gap, gap, value_delta):
    color = COLORS.get(kind, WHITE)
    name = source + body
    cuts = None
    for size in range(max(minimum, min(base, height)), minimum - 1, -1):
        def make_line(start, end):
            return _line(label if start == 0 else "", source[start:end], name[max(start, len(source)):end],
                         color, font_name, size, bool(label), gap, value_delta)

        single = make_line(0, len(name))
        if single.width <= width and single.height <= height:
            return (single,)
        # 同字号下只要整行明显超过两倍可用宽度，就先缩小。
        if single.width > 2 * width + 4 or size * 1.5 > height:
            continue
        if cuts is None:
            cuts = _breaks(label, name, len(source))
        for cut in cuts:
            first = make_line(0, cut)
            if first.width > width:
                continue
            second = make_line(cut, len(name))
            if second.width <= width and first.height + row_gap + second.height <= height:
                return first, second
    # 自定义分类或未知长编号极端超宽时，完整保留文字，绘制时按比例缩放。
    return (single,)


def draw_name(canvas, *, center_x, area_top, area_height, max_width, font_name, prefix,
              source, body, kind, base_size, anchor_x, anchor_y, min_size, row_gap, run_gap, value_delta):
    draw = ImageDraw.Draw(canvas)
    lines = layout(prefix, source, body, kind, font_name, base_size, min_size,
                   max_width, area_height, row_gap, run_gap, value_delta)
    height = sum(line.height for line in lines) + row_gap * (len(lines) - 1)
    top = anchor_y if anchor_y is not None else area_top + (area_height - height) // 2
    for line in lines:
        left = anchor_x if anchor_x is not None else center_x - line.width // 2
        oversized = line.width > max_width or line.height > area_height
        if oversized:
            layer = Image.new("RGBA", (line.width, line.height))
            draw = ImageDraw.Draw(layer)
        x, y = (0, 0) if oversized else (left, top)
        for run in line.runs:
            draw.text((x + run.x, y + line.baseline), run.text, font=_font(font_name, run.size),
                      anchor="ls", fill=run.color, stroke_width=run.stroke, stroke_fill=run.color)
        if oversized:
            layer.thumbnail((max_width, area_height), Image.Resampling.LANCZOS)
            x = anchor_x if anchor_x is not None else center_x - layer.width // 2
            y = anchor_y if anchor_y is not None else area_top + (area_height - layer.height) // 2
            canvas.paste(layer, (x, y), layer)
        top += line.height + row_gap
