from __future__ import annotations

import io
from pathlib import Path

import requests
from PIL import Image


def load_url_image(url: str, timeout: float = 5.0) -> Image.Image | None:
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        return Image.open(io.BytesIO(response.content))
    except Exception:
        return None


def load_local_image(path: Path) -> Image.Image | None:
    try:
        if path.exists() and path.is_file():
            return Image.open(path)
    except Exception:
        return None
    return None


def ensure_rgba(image: Image.Image) -> Image.Image:
    return image.convert("RGBA")


def ensure_rgb(image: Image.Image) -> Image.Image:
    if image.mode == "RGB":
        return image
    return image.convert("RGB")


def resize_and_crop(image: Image.Image, width: int, height: int) -> Image.Image:
    image = ensure_rgb(image)
    source_ratio = image.width / image.height
    target_ratio = width / height
    if source_ratio > target_ratio:
        new_height = height
        new_width = int(height * source_ratio)
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        left = (new_width - width) // 2
        return resized.crop((left, 0, left + width, height))

    new_width = width
    new_height = int(width / source_ratio)
    resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    top = (new_height - height) // 2
    return resized.crop((0, top, width, top + height))


def image_to_jpeg_bytes(image: Image.Image, quality: int = 85) -> bytes:
    buffer = io.BytesIO()
    ensure_rgb(image).save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()
