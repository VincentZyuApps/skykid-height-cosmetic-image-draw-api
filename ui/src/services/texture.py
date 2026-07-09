# 本文件负责解析 Sky 装扮材质、查找贴图并转换 Blender 可读取的 PNG。
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from config.settings import REPO_ROOT
from services.process import run_external_command


UNKTX_DIR = REPO_ROOT.parents[1] / "that-sky-project" / "that-sky-unktx"


def resolve_material(mesh_path: Path) -> dict[str, Any] | None:
    mesh_name = mesh_path.stem
    outfit_defs = find_resource_json(mesh_path, "OutfitDefs.json")
    if outfit_defs is not None:
        outfit = lookup_outfit_for_mesh(outfit_defs, mesh_name)
        if outfit is not None:
            return {
                "source": "OutfitDefs",
                "name": str(outfit.get("name", "")),
                "shader": str(outfit.get("shader", "")),
                "diffuseTex": str(outfit.get("diffuseTex", "")),
                "normTex": str(outfit.get("normTex", "")),
                "maskTex": str(outfit.get("maskTex", "")),
                "attribTex": str(outfit.get("attribTex", "")),
            }

    image_defs = load_image_defs(mesh_path)
    for candidate in (mesh_name, strip_mesh_variant_suffix(mesh_name)):
        if candidate in image_defs:
            return {"source": "ImageDefs", "name": candidate, "shader": "Mesh", "diffuseTex": candidate}
    return None


def lookup_outfit_for_mesh(path: Path, mesh_name: str) -> dict[str, Any] | None:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return None
    for item in data:
        if isinstance(item, dict) and str(item.get("mesh", "")) == mesh_name:
            return item
    mesh_lower = mesh_name.lower()
    best: dict[str, Any] | None = None
    best_len = 0
    for item in data:
        if not isinstance(item, dict):
            continue
        entry_mesh = str(item.get("mesh", ""))
        if not entry_mesh:
            continue
        entry_lower = entry_mesh.lower()
        if mesh_lower == entry_lower or mesh_lower.startswith(entry_lower + "_"):
            if len(entry_lower) > best_len:
                best = item
                best_len = len(entry_lower)
    return best


def find_texture_file(mesh_path: Path, texture_name: str) -> Path | None:
    candidates = build_texture_name_candidates(mesh_path, texture_name)
    assets_root = find_assets_root(mesh_path)
    if assets_root is not None:
        for package in enumerate_preferred_asset_packages(assets_root, mesh_path):
            images_base = assets_root / package / "Data" / "Images"
            for directory in (images_base / "Bin" / "BC", images_base):
                match = find_texture_in_directory(directory, candidates)
                if match is not None:
                    return match
    cur = mesh_path.parent
    while cur != cur.parent:
        for sub in ("images", "initial"):
            images_base = cur / sub / "Data" / "Images"
            for directory in (images_base, images_base / "Bin" / "BC"):
                match = find_texture_in_directory(directory, candidates)
                if match is not None:
                    return match
        cur = cur.parent
    return None


def build_texture_name_candidates(mesh_path: Path, texture_name: str) -> list[str]:
    result: list[str] = []
    add_texture_name_variants(result, texture_name)
    image_defs = load_image_defs(mesh_path)
    source = image_defs.get(texture_name)
    if source:
        add_texture_name_variants(result, source)
    return result


def find_texture_in_directory(directory: Path, candidates: list[str]) -> Path | None:
    if not directory.exists():
        return None
    for name in candidates:
        relative = Path(name.replace("\\", "/"))
        if relative.suffix:
            exact = directory / relative
            if exact.exists():
                return exact
        for ext in (".ktx", ".png", ".jpg", ".jpeg"):
            candidate = directory / relative.with_suffix(ext)
            if candidate.exists():
                return candidate
    return None


def add_texture_name_variants(results: list[str], value: str) -> None:
    normalized = value.strip().strip('"').replace("\\", "/").lstrip("/")
    if not normalized:
        return
    add_unique(results, normalized)
    without_extension = str(Path(normalized).with_suffix("")).replace("\\", "/")
    add_unique(results, without_extension)
    add_unique(results, Path(normalized).stem)
    for segment in ("/data/images/bin/bc/", "/data/images/", "/images/bin/bc/", "/images/"):
        index = normalized.lower().find(segment)
        if index >= 0:
            add_unique(results, normalized[index + len(segment) :])
    for prefix in ("data/images/bin/bc/", "data/images/", "images/bin/bc/", "images/", "bin/bc/"):
        if normalized.lower().startswith(prefix):
            add_unique(results, normalized[len(prefix) :])


def add_unique(results: list[str], value: str) -> None:
    if value and value.lower() not in {item.lower() for item in results}:
        results.append(value)


def load_image_defs(mesh_path: Path) -> dict[str, str]:
    path = find_resource_lua(mesh_path, "ImageDefs.lua")
    if path is None:
        return {}
    text = path.read_text(encoding="utf-8", errors="ignore")
    result: dict[str, str] = {}
    pattern = r'resourcedef\s+"Image"\s+"([^"]+)"\s*\{[^}]*source\s*=\s*"([^"]+)"'
    for match in re.finditer(pattern, text, re.S):
        result[match.group(1)] = match.group(2)
    return result


def prepare_texture_for_blender(source: Path, out_dir: Path) -> tuple[Path, list[str]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() in {".png", ".jpg", ".jpeg"}:
        target = out_dir / source.name
        if not target.exists():
            shutil.copy2(source, target)
        return target, []
    if source.suffix.lower() != ".ktx":
        raise RuntimeError(f"彩色预览失败：Blender 不支持的贴图格式：{source}")
    png_path = out_dir / f"{source.stem}.png"
    if png_path.exists():
        return png_path, []
    cli = UNKTX_DIR / "cli.js"
    if not cli.exists():
        raise RuntimeError(f"彩色预览失败：找不到 KTX 转 PNG 工具：{cli}")
    output = run_external_command(["node", str(cli), "ktxtopng", str(source), str(out_dir)], "KTX 转 PNG")
    if not png_path.exists():
        raise RuntimeError(f"彩色预览失败：KTX 转 PNG 后没有生成文件：{png_path}")
    return png_path, output


def enumerate_preferred_asset_packages(assets_root: Path, mesh_path: Path) -> list[str]:
    result: list[str] = []
    preferred = get_asset_package_name(assets_root, mesh_path)
    for package in (preferred, "images", "initial"):
        if package and (assets_root / package).exists() and package not in result:
            result.append(package)
    for item in assets_root.iterdir():
        if item.is_dir() and item.name not in result:
            result.append(item.name)
    return result


def get_asset_package_name(assets_root: Path, mesh_path: Path) -> str | None:
    try:
        relative = mesh_path.relative_to(assets_root)
    except ValueError:
        return None
    return relative.parts[0] if relative.parts else None


def find_assets_root(mesh_path: Path) -> Path | None:
    cur = mesh_path.parent
    while cur != cur.parent:
        if cur.name.lower() == "assets":
            return cur
        cur = cur.parent
    return None


def find_resource_json(mesh_path: Path, resource_name: str) -> Path | None:
    cur = mesh_path.parent
    while cur != cur.parent:
        for candidate in (cur / "initial" / "Data" / "Resources" / resource_name, cur / "Data" / "Resources" / resource_name):
            if candidate.exists():
                return candidate
        cur = cur.parent
    return None


def find_resource_lua(mesh_path: Path, resource_name: str) -> Path | None:
    cur = mesh_path.parent
    while cur != cur.parent:
        for candidate in (cur / "initial" / "Data" / "Resources" / resource_name, cur / "Data" / "Resources" / resource_name):
            if candidate.exists():
                return candidate
        cur = cur.parent
    return None


def strip_mesh_variant_suffix(mesh_name: str) -> str:
    name = re.sub(r"_(StripAnim|CompOcc|ZipPos|ZipUvs|StripNorm|StripUv13|NoOcc|NoCollision).*$", "", mesh_name)
    return re.sub(r"_\d+$", "", name)
