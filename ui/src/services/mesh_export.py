# 本文件负责协调 mesh 导出、Blender 渲染和打开 Blender 的对外入口。
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from time import time_ns
from threading import Event
from typing import Any

from config.app_settings import MESH_CACHE_DIR
from models.cosmetic_model import OutfitRow
from services.blender_script import center_preview_png, resolve_blender_exe, write_blender_preview_script
from services.name_utils import safe_name
from services.mesh_parser import parse_mesh, read_validation, validate_mesh, write_obj
from services.process_runner import ExternalCommandCancelled, run_external_command
from services.mesh_texture import find_texture_file, prepare_texture_for_blender, resolve_material


MESH_PREVIEW_CACHE_VERSION = "v19"
PREVIEW_MODES = {"gray", "color", "wire"}


@dataclass
class MeshExportResult:
    mode: str
    mesh_role: str
    mesh_file: Path
    obj_path: Path
    preview_path: Path
    script_path: Path
    report_path: Path
    validation: dict[str, Any]
    cached: bool
    process_output: list[str] = field(default_factory=list)


def export_row_mesh(
    row: OutfitRow,
    sky_dir: Path,
    use_cache: bool,
    mode: str = "gray",
    force: bool = False,
    mesh_role: str = "main",
) -> MeshExportResult:
    validate_preview_mode(mode)
    if not row.mesh:
        raise ValueError("当前条目没有 mesh 字段，无法生成 3D 预览。")
    mesh_file = find_mesh_file(sky_dir, row.mesh)
    base_dir = stable_mesh_cache_dir(row, mode, mesh_role) if use_cache else runtime_mesh_dir(row, mode, mesh_role)
    obj_path = base_dir / "model.obj"
    preview_path = base_dir / "render_preview.png"
    script_path = base_dir / "render_mesh_preview.py"
    report_path = base_dir / "report.json"
    if use_cache and not force and obj_path.exists() and script_path.exists() and preview_path.exists():
        validation = read_validation(report_path)
        return MeshExportResult(mode, mesh_role, mesh_file, obj_path, preview_path, script_path, report_path, validation, True)

    process_output: list[str] = []
    parsed = parse_mesh(mesh_file)
    validation = validate_mesh(parsed)
    write_obj(obj_path, parsed)
    material: dict[str, Any] | None = None
    texture_path: Path | None = None
    if mode == "color":
        material = resolve_material(mesh_file, row.internal_name)
        diffuse = material.get("diffuseTex") if material else ""
        if not diffuse:
            raise RuntimeError(f"彩色预览失败：没有解析到 diffuseTex。mesh={mesh_file}")
        source_texture = find_texture_file(mesh_file, str(diffuse))
        if source_texture is None:
            raise RuntimeError(f"彩色预览失败：找不到贴图文件。mesh={mesh_file} diffuseTex={diffuse}")
        texture_path, texture_output = prepare_texture_for_blender(source_texture, base_dir / "textures")
        process_output.extend(texture_output)
    write_blender_preview_script(
        script_path,
        obj_path.resolve(),
        preview_path.resolve(),
        mode,
        texture_path,
        material,
    )
    report = {
        "mode": mode,
        "mesh_role": mesh_role,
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
    return MeshExportResult(mode, mesh_role, mesh_file, obj_path, preview_path, script_path, report_path, validation, False, process_output)


def render_mesh_preview(
    row: OutfitRow,
    sky_dir: Path,
    use_cache: bool,
    mode: str = "gray",
    force: bool = False,
    blender_path: str = "",
    mesh_role: str = "main",
    cancel_event: Event | None = None,
) -> MeshExportResult:
    if cancel_event is not None and cancel_event.is_set():
        raise ExternalCommandCancelled("Blender 预览渲染已取消。")
    result = export_row_mesh(row, sky_dir, use_cache, mode, force, mesh_role)
    if result.preview_path.exists() and use_cache and not force and result.cached:
        return result
    blender_exe = resolve_blender_exe(blender_path)
    try:
        output = run_external_command(
            [str(blender_exe), "-b", "--python", str(result.script_path)],
            "Blender 预览渲染",
            cancel_event,
        )
    except ExternalCommandCancelled:
        cleanup_incomplete_preview(result, use_cache)
        raise
    result.process_output.extend(output)
    if any("Traceback (most recent call last):" in line for line in output) or not result.preview_path.exists():
        raise RuntimeError(f"Blender 预览渲染失败，没有生成有效 PNG：{result.preview_path}")
    center_preview_png(result.preview_path)
    return result


def cleanup_incomplete_preview(result: MeshExportResult, use_cache: bool) -> None:
    if use_cache:
        result.preview_path.unlink(missing_ok=True)
        return
    shutil.rmtree(result.preview_path.parent, ignore_errors=True)


def open_mesh_in_blender(
    row: OutfitRow,
    sky_dir: Path,
    use_cache: bool,
    blender_path: str = "",
    mesh_role: str = "main",
) -> MeshExportResult:
    result = export_row_mesh(row, sky_dir, use_cache, "gray", mesh_role=mesh_role)
    blender_exe = resolve_blender_exe(blender_path)
    subprocess.Popen([str(blender_exe), "--python", str(result.script_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return result


def validate_preview_mode(mode: str) -> None:
    if mode not in PREVIEW_MODES:
        raise ValueError(f"未知 3D 预览模式：{mode}")


def stable_mesh_cache_dir(row: OutfitRow, mode: str, mesh_role: str) -> Path:
    identity = (row.internal_name or row.name_en_camel) if mode == "color" else "geometry"
    return (
        MESH_CACHE_DIR
        / "stable"
        / MESH_PREVIEW_CACHE_VERSION
        / mode
        / row.type
        / safe_name(mesh_role)
        / f"{safe_name(row.id)}_{safe_name(identity)}_{safe_name(row.mesh)}"
    )


def runtime_mesh_dir(row: OutfitRow, mode: str, mesh_role: str) -> Path:
    identity = (row.internal_name or row.name_en_camel) if mode == "color" else "geometry"
    return (
        MESH_CACHE_DIR
        / "runtime"
        / mode
        / row.type
        / safe_name(mesh_role)
        / f"{safe_name(row.id)}_{safe_name(identity)}_{safe_name(row.mesh)}_{time_ns()}"
    )


def find_mesh_file(sky_dir: Path, mesh_name: str) -> Path:
    return Path(find_mesh_file_cached(str(sky_dir.resolve()), mesh_name))


@lru_cache(maxsize=4096)
def find_mesh_file_cached(sky_dir: str, mesh_name: str) -> str:
    sky_root = Path(sky_dir)
    assets_root = sky_root / "data" / "assets"
    mesh_dir = assets_root / "initial" / "Data" / "Meshes" / "Bin"
    if not mesh_dir.exists():
        if not assets_root.exists():
            raise FileNotFoundError(f"找不到客户端 assets 目录：{assets_root}")
    preferred = find_mesh_file_in_dir(mesh_dir, mesh_name)
    if preferred is not None:
        return str(preferred)
    recursive = find_mesh_file_recursive(assets_root, mesh_name)
    if recursive is not None:
        return str(recursive)
    raise FileNotFoundError(f"找不到 mesh 文件：{mesh_name}，已查找 initial/Data/Meshes/Bin 和整个 data/assets。")


def find_mesh_file_in_dir(mesh_dir: Path, mesh_name: str) -> Path | None:
    if not mesh_dir.exists():
        return None
    exact = mesh_dir / f"{mesh_name}.mesh"
    if exact.exists():
        return exact
    candidates = sorted(mesh_dir.glob(f"{mesh_name}_*.mesh"), key=mesh_path_sort_key)
    if candidates:
        return candidates[0]
    lowered = mesh_name.lower()
    for candidate in sorted(mesh_dir.glob(f"{mesh_name}*.mesh"), key=mesh_path_sort_key):
        if candidate.stem.lower().startswith(lowered + "_") or candidate.stem.lower() == lowered:
            return candidate
    return None


def find_mesh_file_recursive(assets_root: Path, mesh_name: str) -> Path | None:
    if not assets_root.exists():
        return None
    lowered = mesh_name.lower()
    exact_matches: list[Path] = []
    variant_matches: list[Path] = []
    for candidate in assets_root.rglob("*.mesh"):
        if "data" not in {part.lower() for part in candidate.parts}:
            continue
        stem = candidate.stem.lower()
        if stem == lowered:
            exact_matches.append(candidate)
        elif stem.startswith(lowered + "_"):
            variant_matches.append(candidate)
    if exact_matches:
        return sorted(exact_matches, key=mesh_path_sort_key)[0]
    if variant_matches:
        return sorted(variant_matches, key=mesh_path_sort_key)[0]
    return None


def mesh_path_sort_key(path: Path) -> tuple[int, str]:
    normalized = path.as_posix().lower()
    initial_rank = 0 if "/initial/" in normalized else 1
    character_rank = 0 if "/data/meshes/bin/" in normalized else 1
    return (initial_rank, character_rank, normalized)
