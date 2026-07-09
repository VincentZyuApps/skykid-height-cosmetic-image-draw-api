# 本文件负责协调 mesh 导出、Blender 渲染和打开 Blender 的对外入口。
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from time import time_ns
from typing import Any

from config.settings import MESH_CACHE_DIR
from models.cosmetic import OutfitRow
from services.blender import center_preview_png, resolve_blender_exe, write_blender_preview_script
from services.names import safe_name
from services.parser import parse_mesh, read_validation, validate_mesh, write_obj
from services.process import run_external_command
from services.texture import find_texture_file, prepare_texture_for_blender, resolve_material


MESH_PREVIEW_CACHE_VERSION = "v16"
PREVIEW_MODES = {"gray", "color"}


@dataclass
class MeshExportResult:
    mode: str
    mesh_file: Path
    obj_path: Path
    preview_path: Path
    script_path: Path
    report_path: Path
    validation: dict[str, Any]
    cached: bool
    process_output: list[str] = field(default_factory=list)


def export_row_mesh(row: OutfitRow, sky_dir: Path, use_cache: bool, mode: str = "gray", force: bool = False) -> MeshExportResult:
    validate_preview_mode(mode)
    if not row.mesh:
        raise ValueError("当前条目没有 mesh 字段，无法生成 3D 预览。")
    mesh_file = find_mesh_file(sky_dir, row.mesh)
    base_dir = stable_mesh_cache_dir(row, mode) if use_cache else runtime_mesh_dir(row, mode)
    obj_path = base_dir / "model.obj"
    preview_path = base_dir / "render_preview.png"
    script_path = base_dir / "render_preview.py"
    report_path = base_dir / "report.json"
    if use_cache and not force and obj_path.exists() and script_path.exists() and preview_path.exists():
        validation = read_validation(report_path)
        return MeshExportResult(mode, mesh_file, obj_path, preview_path, script_path, report_path, validation, True)

    process_output: list[str] = []
    parsed = parse_mesh(mesh_file)
    validation = validate_mesh(parsed)
    write_obj(obj_path, parsed)
    material: dict[str, Any] | None = None
    texture_path: Path | None = None
    if mode == "color":
        material = resolve_material(mesh_file)
        diffuse = material.get("diffuseTex") if material else ""
        if not diffuse:
            raise RuntimeError(f"彩色预览失败：没有解析到 diffuseTex。mesh={mesh_file}")
        source_texture = find_texture_file(mesh_file, str(diffuse))
        if source_texture is None:
            raise RuntimeError(f"彩色预览失败：找不到贴图文件。mesh={mesh_file} diffuseTex={diffuse}")
        texture_path, texture_output = prepare_texture_for_blender(source_texture, base_dir / "textures")
        process_output.extend(texture_output)
    write_blender_preview_script(script_path, obj_path.resolve(), preview_path.resolve(), mode, texture_path)
    report = {
        "mode": mode,
        "type": row.type,
        "id": row.id,
        "internal_name": row.internal_name,
        "mesh": row.mesh,
        "mesh_file": str(mesh_file),
        "obj_path": str(obj_path),
        "preview_path": str(preview_path),
        "material": material,
        "texture_path": str(texture_path) if texture_path else "",
        "validation": validation,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return MeshExportResult(mode, mesh_file, obj_path, preview_path, script_path, report_path, validation, False, process_output)


def render_mesh_preview(
    row: OutfitRow,
    sky_dir: Path,
    use_cache: bool,
    mode: str = "gray",
    force: bool = False,
    blender_path: str = "",
) -> MeshExportResult:
    result = export_row_mesh(row, sky_dir, use_cache, mode, force)
    if result.preview_path.exists() and use_cache and not force and result.cached:
        return result
    blender_exe = resolve_blender_exe(blender_path)
    result.process_output.extend(run_external_command([str(blender_exe), "-b", "--python", str(result.script_path)], "Blender 预览渲染"))
    center_preview_png(result.preview_path)
    return result


def open_mesh_in_blender(row: OutfitRow, sky_dir: Path, use_cache: bool, blender_path: str = "") -> MeshExportResult:
    result = export_row_mesh(row, sky_dir, use_cache, "gray")
    blender_exe = resolve_blender_exe(blender_path)
    subprocess.Popen([str(blender_exe), "--python", str(result.script_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return result


def validate_preview_mode(mode: str) -> None:
    if mode not in PREVIEW_MODES:
        raise ValueError(f"未知 3D 预览模式：{mode}")


def stable_mesh_cache_dir(row: OutfitRow, mode: str) -> Path:
    return MESH_CACHE_DIR / "stable" / MESH_PREVIEW_CACHE_VERSION / mode / row.type / f"{safe_name(row.id)}_{safe_name(row.internal_name or row.name_en)}"


def runtime_mesh_dir(row: OutfitRow, mode: str) -> Path:
    return MESH_CACHE_DIR / "runtime" / mode / row.type / f"{safe_name(row.id)}_{safe_name(row.internal_name or row.name_en)}_{time_ns()}"


def find_mesh_file(sky_dir: Path, mesh_name: str) -> Path:
    mesh_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Meshes" / "Bin"
    if not mesh_dir.exists():
        raise FileNotFoundError(f"找不到客户端 mesh 目录：{mesh_dir}")
    exact = mesh_dir / f"{mesh_name}.mesh"
    if exact.exists():
        return exact
    candidates = sorted(mesh_dir.glob(f"{mesh_name}_*.mesh"), key=lambda item: item.name.lower())
    if candidates:
        return candidates[0]
    lowered = mesh_name.lower()
    for candidate in sorted(mesh_dir.glob("*.mesh"), key=lambda item: item.name.lower()):
        if candidate.stem.lower().startswith(lowered + "_") or candidate.stem.lower() == lowered:
            return candidate
    raise FileNotFoundError(f"找不到 mesh 文件：{mesh_name}")
