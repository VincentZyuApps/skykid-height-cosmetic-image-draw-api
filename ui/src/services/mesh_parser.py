# 本文件负责解析 Sky 客户端 mesh 二进制、校验网格并导出 OBJ。
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Any

from services.name_utils import safe_name


def parse_mesh(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    payload, header = decompress_payload(raw)
    p = 4
    _aabb_a, p = read_vec3(payload, p)
    _aabb_b, p = read_vec3(payload, p)
    aabb_a2, p = read_vec3(payload, p)
    aabb_b2, p = read_vec3(payload, p)
    quant_min, p = read_float_array(payload, p, 8)
    quant_max, p = read_float_array(payload, p, 8)
    shared_vertices = read_u32(payload, p)
    p += 4
    total_vertices = read_u32(payload, p)
    p += 4
    is_idx32 = read_u32(payload, p) != 0
    p += 4
    num_points = read_u32(payload, p)
    p += 4
    prop11 = read_u32(payload, p)
    p += 4
    prop12 = read_u32(payload, p)
    p += 4
    prop13 = read_u32(payload, p)
    p += 4
    prop14 = read_u32(payload, p)
    p += 4
    load_mesh_norms = payload[p] != 0
    p += 1
    load_info2 = payload[p] != 0
    p += 2
    skip_mesh_pos = read_u32(payload, p)
    p += 4
    skip_uvs = read_u32(payload, p)
    p += 4
    flag3 = read_u32(payload, p)
    p += 4 + 0x10

    vertices: list[tuple[float, float, float]] = []
    uv0: list[tuple[float, float]] = []
    face_count = total_vertices // 3
    idx_unit = 4 if is_idx32 else 2

    if skip_mesh_pos == 0:
        ensure_range(payload, p, shared_vertices * 16, "顶点块")
        for index in range(shared_vertices):
            off = p + index * 16
            vertices.append((read_f32(payload, off), read_f32(payload, off + 4), read_f32(payload, off + 8)))
        p += shared_vertices * 16
    if load_mesh_norms:
        ensure_range(payload, p, shared_vertices * 4, "法线块")
        p += shared_vertices * 4
    if skip_uvs == 0:
        ensure_range(payload, p, shared_vertices * 16, "UV 块")
        for index in range(shared_vertices):
            off = p + index * 16
            uv0.append((read_f16(payload, off), read_f16(payload, off + 2)))
        p += shared_vertices * 16
    if header["animated"]:
        ensure_range(payload, p, shared_vertices * 8, "骨骼权重块")
        p += shared_vertices * 8

    ensure_range(payload, p, face_count * 3 * idx_unit, "索引块")
    indices: list[tuple[int, int, int]] = []
    for _ in range(face_count):
        if is_idx32:
            indices.append((read_i32(payload, p), read_i32(payload, p + 4), read_i32(payload, p + 8)))
            p += 12
        else:
            indices.append((read_u16(payload, p), read_u16(payload, p + 2), read_u16(payload, p + 4)))
            p += 6

    if load_info2:
        p += total_vertices * idx_unit
    if num_points > 0:
        p += shared_vertices * idx_unit
    if prop11 > 0:
        p += shared_vertices * idx_unit
    if prop12 > 0:
        p += prop12 * idx_unit
    if prop13 > 0:
        p += prop13 * 4
    if prop14 > 0:
        p += prop14 * (8 if is_idx32 else 4)
    p += face_count * 4

    if skip_mesh_pos > 0:
        ax, ay, az = aabb_a2
        sx = aabb_b2[0] - ax
        sy = aabb_b2[1] - ay
        sz = aabb_b2[2] - az
        ensure_range(payload, p, shared_vertices * 4, "压缩顶点块")
        for index in range(shared_vertices):
            packed = read_u32(payload, p + index * 4)
            qz = packed & 0x3FF
            qy = (packed >> 10) & 0x3FF
            qx = (packed >> 20) & 0x3FF
            vertices.append((ax + (qx / 1023.0) * sx, ay + (qy / 1023.0) * sy, az + (qz / 1023.0) * sz))
        p += shared_vertices * 4
        ensure_range(payload, p, shared_vertices, "压缩顶点尾随数据")
        p += shared_vertices

    if skip_uvs > 0:
        uv_min_u = quant_min[0]
        uv_min_v = quant_min[1]
        uv_size_u = quant_max[0] - uv_min_u
        uv_size_v = quant_max[1] - uv_min_v
        ensure_range(payload, p, shared_vertices * 4, "压缩 UV 块")
        for index in range(shared_vertices):
            off = p + index * 4
            u_norm = ((payload[off] << 8) | payload[off + 2]) / 65535.0
            v_norm = ((payload[off + 1] << 8) | payload[off + 3]) / 65535.0
            uv0.append((uv_min_u + u_norm * uv_size_u, uv_min_v + v_norm * uv_size_v))
        p += shared_vertices * 4

    if flag3 > 0:
        p += shared_vertices * 4

    return {"name": path.stem, "source_path": str(path), "vertices": vertices, "uv0": uv0, "indices": indices, "header": header}


def decompress_payload(raw: bytes) -> tuple[bytes, dict[str, Any]]:
    if len(raw) < 0x58:
        raise ValueError("文件太小，不像有效 .mesh。")
    version = read_i32(raw, 0)
    preferred_offset = 0x4E if version >= 0x20 else 0x4A
    offsets = [preferred_offset]
    if version >= 0x20:
        scan_limit = min(len(raw) - 12, 4096)
        offsets.extend(offset for offset in range(0x20, scan_limit) if offset != preferred_offset)

    best: tuple[int, int, bytes, dict[str, Any]] | None = None
    first_error: Exception | None = None
    for order, offset in enumerate(offsets):
        try:
            payload, header = decode_payload_at(raw, version, offset)
            score = mesh_payload_score(payload)
            if score <= 0:
                continue
            if offset == preferred_offset:
                score += 1000
            candidate = (score, -order, payload, header)
            if best is None or candidate[:2] > best[:2]:
                best = candidate
        except Exception as exc:
            if offset == preferred_offset:
                first_error = exc
    if best is not None:
        return best[2], best[3]
    if first_error is not None:
        raise first_error
    raise ValueError("找不到有效 .mesh payload。")


def decode_payload_at(raw: bytes, version: int, payload_offset: int) -> tuple[bytes, dict[str, Any]]:
    ensure_range(raw, payload_offset, 12, "payload header")
    is_compressed = read_i32(raw, payload_offset)
    compressed_size = read_i32(raw, payload_offset + 4)
    uncompressed_size = read_i32(raw, payload_offset + 8)
    if is_compressed not in (0, 1):
        raise ValueError(f"payload 压缩标记无效：offset={payload_offset} value={is_compressed}")
    ensure_range(raw, payload_offset + 12, compressed_size, "压缩 payload")
    src = raw[payload_offset + 12 : payload_offset + 12 + compressed_size]
    payload = lz4_block_decompress(src, uncompressed_size) if is_compressed else src
    return payload, {
        "version": version,
        "animated": raw[0x48] != 0,
        "payload_offset": payload_offset,
        "is_compressed": bool(is_compressed),
        "compressed_size": compressed_size,
        "uncompressed_size": uncompressed_size,
    }


def mesh_payload_score(payload: bytes) -> int:
    if len(payload) < 180:
        return 0
    try:
        shared_vertices = read_u32(payload, 116)
        total_vertices = read_u32(payload, 120)
        is_idx32 = read_u32(payload, 124)
        load_mesh_norms = payload[148] != 0
        skip_mesh_pos = read_u32(payload, 151)
        skip_uvs = read_u32(payload, 155)
    except (struct.error, IndexError):
        return 0
    if not (0 < shared_vertices < 200_000):
        return 0
    if not (0 < total_vertices < 2_000_000) or total_vertices % 3 != 0:
        return 0
    if is_idx32 not in (0, 1):
        return 0
    face_count = total_vertices // 3
    idx_unit = 4 if is_idx32 else 2
    base = 179
    if skip_mesh_pos == 0:
        base += shared_vertices * 16
    if load_mesh_norms:
        base += shared_vertices * 4
    if skip_uvs == 0:
        base += shared_vertices * 16
    no_anim_end = base + face_count * 3 * idx_unit
    anim_end = base + shared_vertices * 8 + face_count * 3 * idx_unit
    if no_anim_end > len(payload) and anim_end > len(payload):
        return 0
    return 100 + min(shared_vertices, 10_000) // 100 + min(face_count, 10_000) // 100


def validate_mesh(mesh: dict[str, Any]) -> dict[str, Any]:
    vertices = mesh["vertices"]
    indices = mesh["indices"]
    invalid = sum(1 for a, b, c in indices if a < 0 or b < 0 or c < 0 or a >= len(vertices) or b >= len(vertices) or c >= len(vertices))
    bounds = {}
    if vertices:
        finite = [v for v in vertices if all(math.isfinite(n) for n in v)]
        if finite:
            bounds = {
                "min": [min(v[0] for v in finite), min(v[1] for v in finite), min(v[2] for v in finite)],
                "max": [max(v[0] for v in finite), max(v[1] for v in finite), max(v[2] for v in finite)],
            }
    return {"vertex_count": len(vertices), "face_count": len(indices), "invalid_face_count": invalid, "bounds": bounds}


def write_obj(path: Path, mesh: dict[str, Any]) -> None:
    vertices = mesh["vertices"]
    uv0 = list(mesh["uv0"])
    while len(uv0) < len(vertices):
        uv0.append((0.0, 0.0))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fp:
        fp.write("# OBJ exported with SkyModelViewer-style parser\n")
        fp.write(f"o {safe_name(mesh['name'])}\n")
        for x, y, z in vertices:
            fp.write(f"v {-x:.8f} {y:.8f} {-z:.8f}\n")
        for u, v in uv0[: len(vertices)]:
            fp.write(f"vt {u:.8f} {1.0 - v:.8f}\n")
        for a, b, c in mesh["indices"]:
            if a < 0 or b < 0 or c < 0 or a >= len(vertices) or b >= len(vertices) or c >= len(vertices):
                continue
            fp.write(f"f {a + 1}/{a + 1} {b + 1}/{b + 1} {c + 1}/{c + 1}\n")


def read_validation(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get("validation", {}) if isinstance(data, dict) else {}
    except Exception:
        return {}


def read_i32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<i", data, offset)[0]


def read_u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def read_u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def read_f32(data: bytes, offset: int) -> float:
    return struct.unpack_from("<f", data, offset)[0]


def read_f16(data: bytes, offset: int) -> float:
    return float(struct.unpack_from("<e", data, offset)[0])


def read_vec3(data: bytes, offset: int) -> tuple[tuple[float, float, float], int]:
    return (read_f32(data, offset), read_f32(data, offset + 4), read_f32(data, offset + 8)), offset + 12


def read_float_array(data: bytes, offset: int, count: int) -> tuple[list[float], int]:
    return [read_f32(data, offset + index * 4) for index in range(count)], offset + count * 4


def ensure_range(data: bytes, offset: int, size: int, label: str) -> None:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError(f"{label} 越界：{offset}+{size}>{len(data)}")


def lz4_block_decompress(src: bytes, uncompressed_size: int | None = None) -> bytes:
    try:
        import lz4.block

        return lz4.block.decompress(src, uncompressed_size=uncompressed_size)
    except Exception:
        pass
    index = 0
    out = bytearray()
    src_len = len(src)

    def read_len(base: int) -> int:
        nonlocal index
        length = base
        if length == 15:
            while True:
                if index >= src_len:
                    raise ValueError("LZ4: truncated")
                value = src[index]
                index += 1
                length += value
                if value != 255:
                    break
        return length

    while index < src_len:
        token = src[index]
        index += 1
        lit_len = read_len(token >> 4)
        if index + lit_len > src_len:
            raise ValueError("LZ4: literal OOB")
        out += src[index : index + lit_len]
        index += lit_len
        if index >= src_len:
            break
        if index + 2 > src_len:
            raise ValueError("LZ4: missing offset")
        offset = src[index] | (src[index + 1] << 8)
        index += 2
        if offset == 0:
            raise ValueError("LZ4: offset=0")
        match_len = read_len(token & 0x0F) + 4
        start = len(out) - offset
        if start < 0:
            raise ValueError("LZ4: offset beyond buffer")
        for _ in range(match_len):
            out.append(out[start])
            start += 1
    if uncompressed_size is not None and len(out) != uncompressed_size:
        raise ValueError(f"LZ4: size mismatch {len(out)} vs {uncompressed_size}")
    return bytes(out)
