# 本文件负责从 Steam 客户端 KTX/atlas 资源提取装扮图标，并生成透明 PNG。
from __future__ import annotations

import json
import re
import struct
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any

from models.cosmetic_model import OutfitRow


REGION_RE = re.compile(
    r'resource\s+"ImageRegion"\s+"(?P<icon>[^"]+)"\s+\{\s+image\s+=\s+"(?P<atlas>[^"]+)",\s+uv\s+=\s+\{\s+(?P<uv>[^}]+)\s+\}\s+\}'
)
PNG_TINT = (255, 246, 216)


class ClientIconExtractor:
    def __init__(self, sky_dir: Path) -> None:
        self.sky_dir = sky_dir
        self.resources_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Resources"
        self.image_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Images" / "Bin" / "BC"
        self._regions: dict[str, dict[str, Any]] | None = None
        self._outfits: dict[str, dict[str, Any]] | None = None

    def render_row(self, row: OutfitRow, output_base: Path, overwrite: bool = False) -> Path | None:
        icon_name = self.resolve_icon_name(row)
        if not icon_name:
            return None
        region = self.regions().get(icon_name)
        if not region:
            return None

        target = output_base / row.type / image_file_name(row)
        if target.exists() and not overwrite:
            return target

        atlas_name = str(region["atlas"])
        ktx_path = self.image_dir / f"{atlas_name}.ktx"
        width, height, pixels = read_ktx1_bc4(str(ktx_path))
        crop_w, crop_h, rgba = crop_tinted_alpha(pixels, width, height, region["uv"], PNG_TINT)
        write_rgba_png(target, crop_w, crop_h, rgba)
        return target

    def resolve_icon_name(self, row: OutfitRow) -> str:
        if row.icon:
            return row.icon
        outfit = self.outfits().get(row.internal_name)
        return str(outfit.get("icon") or "") if outfit else ""

    def regions(self) -> dict[str, dict[str, Any]]:
        if self._regions is None:
            self._regions = parse_regions(self.resources_dir / "UIPackedAtlas.lua")
        return self._regions

    def outfits(self) -> dict[str, dict[str, Any]]:
        if self._outfits is None:
            data = read_json(self.resources_dir / "OutfitDefs.json")
            self._outfits = {
                str(item.get("name")): item
                for item in data
                if isinstance(item, dict) and item.get("name") and item.get("icon")
            }
        return self._outfits


def image_file_name(row: OutfitRow) -> str:
    parts = [safe_name(row.id), safe_name(row.name_cn)]
    if row.name_en_camel.strip():
        parts.append(safe_name(row.name_en_camel))
    return "_".join(parts) + ".png"


def safe_name(value: str) -> str:
    value = str(value).strip()
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", " ", value)
    value = value.strip(" .")
    return value or "unnamed"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_lua_number(value: str) -> float:
    if "/" in value:
        left, right = value.split("/", 1)
        return float(left.strip()) / float(right.strip())
    return float(value)


def parse_regions(path: Path) -> dict[str, dict[str, Any]]:
    regions: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = REGION_RE.search(line)
        if not match:
            continue
        regions[match.group("icon")] = {
            "atlas": match.group("atlas"),
            "uv": [parse_lua_number(part.strip()) for part in match.group("uv").split(",")],
        }
    return regions


def bc4_values(a0: int, a1: int) -> list[int]:
    if a0 > a1:
        return [
            a0,
            a1,
            (6 * a0 + a1) // 7,
            (5 * a0 + 2 * a1) // 7,
            (4 * a0 + 3 * a1) // 7,
            (3 * a0 + 4 * a1) // 7,
            (2 * a0 + 5 * a1) // 7,
            (a0 + 6 * a1) // 7,
        ]
    return [a0, a1, (4 * a0 + a1) // 5, (3 * a0 + 2 * a1) // 5, (2 * a0 + 3 * a1) // 5, (a0 + 4 * a1) // 5, 0, 255]


def decode_bc4(data: bytes, width: int, height: int) -> bytearray:
    blocks_x = (width + 3) // 4
    blocks_y = (height + 3) // 4
    pixels = bytearray(width * height)
    offset = 0
    for by in range(blocks_y):
        for bx in range(blocks_x):
            block = data[offset : offset + 8]
            offset += 8
            values = bc4_values(block[0], block[1])
            bits = int.from_bytes(block[2:8], "little")
            for py in range(4):
                y = by * 4 + py
                if y >= height:
                    continue
                for px in range(4):
                    x = bx * 4 + px
                    if x >= width:
                        continue
                    pixels[y * width + x] = values[bits & 0b111]
                    bits >>= 3
    return pixels


@lru_cache(maxsize=24)
def read_ktx1_bc4(path_text: str) -> tuple[int, int, bytearray]:
    path = Path(path_text)
    raw = path.read_bytes()
    if raw[:12] != b"\xABKTX 11\xBB\r\n\x1A\n":
        raise ValueError(f"不是 KTX1 文件：{path}")
    header = struct.unpack_from("<13I", raw, 12)
    gl_internal_format = header[4]
    width = header[6]
    height = header[7]
    key_value_bytes = header[12]
    if gl_internal_format != 0x8DBB:
        raise ValueError(f"暂不支持的图标 atlas 格式 0x{gl_internal_format:X}：{path}")
    image_size_offset = 64 + key_value_bytes
    image_size = struct.unpack_from("<I", raw, image_size_offset)[0]
    payload = raw[image_size_offset + 4 : image_size_offset + 4 + image_size]
    return width, height, decode_bc4(payload, width, height)


def crop_tinted_alpha(
    pixels: bytearray,
    width: int,
    height: int,
    uv: list[float],
    tint: tuple[int, int, int],
) -> tuple[int, int, bytearray]:
    x0 = max(0, min(width, round(uv[0] * width)))
    y0 = max(0, min(height, round(uv[1] * height)))
    x1 = max(0, min(width, round(uv[2] * width)))
    y1 = max(0, min(height, round(uv[3] * height)))
    out_w = max(1, x1 - x0)
    out_h = max(1, y1 - y0)
    rgba = bytearray(out_w * out_h * 4)
    for y in range(out_h):
        for x in range(out_w):
            alpha = pixels[(y0 + y) * width + (x0 + x)]
            dst = (y * out_w + x) * 4
            rgba[dst : dst + 4] = bytes((tint[0], tint[1], tint[2], alpha))
    return out_w, out_h, rgba


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_rgba_png(path: Path, width: int, height: int, rgba: bytes | bytearray) -> None:
    scanlines = bytearray()
    stride = width * 4
    for y in range(height):
        scanlines.append(0)
        scanlines.extend(rgba[y * stride : (y + 1) * stride])
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(bytes(scanlines), level=9))
        + png_chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
