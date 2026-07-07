from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

from PIL import ImageDraw, ImageFont

from .config import FONT_DIR, cfg

SYSTEM_FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("C:/Windows/Fonts/simsun.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
]


def get_font(font_name: str | None, size: int, fallback: str | None = None) -> ImageFont.ImageFont:
    """🔤 按配置、备用字体和系统字体顺序加载字体。"""
    candidates: list[Path] = []
    for name in (font_name, fallback, cfg("style", "font", "LXGWWenKaiMono-Regular.ttf")):
        if name:
            candidates.append(FONT_DIR / name)
    candidates.extend(SYSTEM_FONT_CANDIDATES)
    for path in candidates:
        try:
            if path.exists():
                return ImageFont.truetype(str(path), size)
        except Exception:
            continue
    return ImageFont.load_default()


def parse_color(value: str | None, default: tuple[int, int, int] = (255, 255, 255)) -> tuple[int, int, int]:
    """🎨 解析 RGB、HEX 或颜色名。"""
    if not value:
        return default
    text = value.strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    if "," in text:
        try:
            parts = [max(0, min(255, int(part.strip()))) for part in text.split(",")]
            if len(parts) == 3:
                return tuple(parts)  # type: ignore[return-value]
        except ValueError:
            pass
    if text.startswith("#"):
        hex_value = text[1:]
        try:
            if len(hex_value) == 6:
                return tuple(int(hex_value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
            if len(hex_value) == 3:
                return tuple(int(hex_value[i] * 2, 16) for i in range(3))  # type: ignore[return-value]
        except ValueError:
            pass
    names = {
        "white": (255, 255, 255),
        "black": (0, 0, 0),
        "red": (255, 0, 0),
        "green": (0, 255, 0),
        "blue": (0, 0, 255),
        "yellow": (255, 255, 0),
        "orange": (255, 165, 0),
        "purple": (128, 0, 128),
        "pink": (255, 192, 203),
        "gray": (128, 128, 128),
        "gold": (255, 215, 0),
        "silver": (192, 192, 192),
    }
    return names.get(text.lower(), default)


def gray(percent: int) -> tuple[int, int, int]:
    """⚪ 把百分比灰度转换成 RGB 元组。"""
    value = max(0, min(255, int(percent * 255 / 100)))
    return (value, value, value)


def truncate_text(text: str | None, max_length: int = 10) -> str:
    """✂️ 解码并截断过长文本。"""
    if not text:
        return ""
    decoded = unquote(text)
    if len(decoded) > max_length:
        return decoded[:max_length] + "..."
    return decoded


def format_number(text: str | None, decimals: int | None) -> str:
    """🔢 按指定小数位格式化数字文本。"""
    if text is None:
        return ""
    if decimals is None:
        return text
    try:
        return f"{float(text):.{decimals}f}"
    except ValueError:
        return f"{0.0:.{decimals}f}"


def fit_font(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> ImageFont.ImageFont:
    """📐 文本过宽时自动缩小字体。"""
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        width = bbox[2] - bbox[0]
        if width <= max_width:
            return font
        size = max(8, int(getattr(font, "size", 20) * max_width / max(width, 1)))
        path = getattr(font, "path", None)
        if path:
            return ImageFont.truetype(path, size)
    except Exception:
        pass
    return font


def current_timestamp(format_text: str) -> str:
    """🕒 按自定义模板生成当前时间文本。"""
    now = datetime.now()
    converted = format_text
    converted = converted.replace("2026", "%Y").replace("2000", "%Y")
    converted = converted.replace("07", "%m").replace("01", "%d")
    converted = converted.replace("00:00:00", "%H:%M:%S")
    converted = converted.replace("00-00-00", "%H-%M-%S")
    converted = converted.replace("00.00.00", "%H.%M.%S")
    try:
        return now.strftime(converted)
    except Exception:
        return now.strftime("%Y/%m/%d %H:%M:%S")
