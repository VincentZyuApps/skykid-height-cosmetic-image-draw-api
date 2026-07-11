# 本文件负责客户端 Icon atlas 的 BC4 解码、轮廓签名和磁盘缓存。
from __future__ import annotations

import base64
import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter

from assets.client_icon import bc4_values
from config.app_settings import CLIENT_ASSET_INDEX_CACHE


MASK_SIZE = 64
SIGNATURE_CACHE_VERSION = 1


@dataclass(frozen=True)
class IconSignature:
    gray: bytes
    bits: int
    active_pixels: int


def load_signature_cache(expected_metadata: dict[str, object]) -> dict[str, IconSignature] | None:
    if not CLIENT_ASSET_INDEX_CACHE.exists():
        return None
    try:
        payload = json.loads(CLIENT_ASSET_INDEX_CACHE.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("metadata") != expected_metadata:
            return None
        encoded = payload.get("signatures")
        if not isinstance(encoded, dict):
            return None
        result: dict[str, IconSignature] = {}
        for icon, value in encoded.items():
            if not isinstance(icon, str) or not isinstance(value, str):
                return None
            gray = zlib.decompress(base64.b64decode(value.encode("ascii")))
            if len(gray) != MASK_SIZE * MASK_SIZE:
                return None
            bits = mask_bits(gray)
            result[icon] = IconSignature(gray=gray, bits=bits, active_pixels=bits.bit_count())
        if len(result) != int(expected_metadata.get("icons", 0)):
            return None
        return result
    except (OSError, ValueError, TypeError, json.JSONDecodeError, zlib.error):
        return None


def save_signature_cache(metadata: dict[str, object], signatures: dict[str, IconSignature]) -> None:
    try:
        CLIENT_ASSET_INDEX_CACHE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "metadata": metadata,
            "signatures": {
                icon: base64.b64encode(zlib.compress(signature.gray, level=9)).decode("ascii")
                for icon, signature in sorted(signatures.items(), key=lambda item: item[0].casefold())
            },
        }
        CLIENT_ASSET_INDEX_CACHE.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return


def signature_from_alpha(alpha: bytes | bytearray, width: int, height: int) -> IconSignature:
    gray = normalize_alpha_mask(alpha, width, height, MASK_SIZE)
    bits = mask_bits(gray)
    return IconSignature(gray=gray, bits=bits, active_pixels=bits.bit_count())


def read_ktx1_bc4_payload(path: Path) -> tuple[int, int, bytes]:
    raw = path.read_bytes()
    if raw[:12] != b"\xABKTX 11\xBB\r\n\x1A\n":
        raise ValueError(f"不是 KTX1 文件：{path}")
    header = struct.unpack_from("<13I", raw, 12)
    gl_internal_format = header[4]
    width = header[6]
    height = header[7]
    key_value_bytes = header[12]
    if gl_internal_format != 0x8DBB:
        raise ValueError(f"暂不支持的 Icon atlas 格式 0x{gl_internal_format:X}：{path}")
    image_size_offset = 64 + key_value_bytes
    image_size = struct.unpack_from("<I", raw, image_size_offset)[0]
    payload = raw[image_size_offset + 4 : image_size_offset + 4 + image_size]
    return width, height, payload


def decode_bc4_crop(
    payload: bytes,
    width: int,
    height: int,
    uv: list[float],
) -> tuple[int, int, bytes]:
    x0 = max(0, min(width, round(uv[0] * width)))
    y0 = max(0, min(height, round(uv[1] * height)))
    x1 = max(0, min(width, round(uv[2] * width)))
    y1 = max(0, min(height, round(uv[3] * height)))
    crop_width = max(1, x1 - x0)
    crop_height = max(1, y1 - y0)
    alpha = bytearray(crop_width * crop_height)
    blocks_x = (width + 3) // 4
    first_block_x = x0 // 4
    last_block_x = max(x0, x1 - 1) // 4
    first_block_y = y0 // 4
    last_block_y = max(y0, y1 - 1) // 4
    for block_y in range(first_block_y, last_block_y + 1):
        for block_x in range(first_block_x, last_block_x + 1):
            offset = (block_y * blocks_x + block_x) * 8
            block = payload[offset : offset + 8]
            if len(block) < 8:
                continue
            values = bc4_values(block[0], block[1])
            bits = int.from_bytes(block[2:8], "little")
            for pixel_y in range(4):
                source_y = block_y * 4 + pixel_y
                if source_y < y0 or source_y >= y1 or source_y >= height:
                    continue
                for pixel_x in range(4):
                    source_x = block_x * 4 + pixel_x
                    if source_x < x0 or source_x >= x1 or source_x >= width:
                        continue
                    value_index = (bits >> ((pixel_y * 4 + pixel_x) * 3)) & 0b111
                    alpha[(source_y - y0) * crop_width + source_x - x0] = values[value_index]
    return crop_width, crop_height, bytes(alpha)


def normalize_alpha_mask(alpha: bytes | bytearray, width: int, height: int, size: int = MASK_SIZE) -> bytes:
    if width <= 0 or height <= 0 or len(alpha) < width * height:
        return bytes(size * size)
    source = QImage(bytes(alpha), width, height, width, QImage.Format.Format_Grayscale8).copy()
    scaled = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    canvas = QImage(size, size, QImage.Format.Format_Grayscale8)
    canvas.fill(0)
    painter = QPainter(canvas)
    painter.drawImage((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    painter.end()
    raw = canvas.constBits().asstring(canvas.sizeInBytes())
    stride = canvas.bytesPerLine()
    return b"".join(raw[y * stride : y * stride + size] for y in range(size))


def mask_bits(gray: bytes, threshold: int = 32) -> int:
    packed = bytearray((len(gray) + 7) // 8)
    for index, value in enumerate(gray):
        if value >= threshold:
            packed[index // 8] |= 1 << (index % 8)
    return int.from_bytes(packed, "little")


def binary_mask_error(left: IconSignature, right: IconSignature) -> float:
    if len(left.gray) != len(right.gray) or not left.gray:
        return 1.0
    return (left.bits ^ right.bits).bit_count() / len(left.gray)


def grayscale_mask_error(left: IconSignature, right: IconSignature) -> float:
    if len(left.gray) != len(right.gray) or not left.gray:
        return 1.0
    return sum(abs(a - b) for a, b in zip(left.gray, right.gray)) / (len(left.gray) * 255)
