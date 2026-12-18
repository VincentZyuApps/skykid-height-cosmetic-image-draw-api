# 本文件负责 Icon 导出的纯文件处理、客户端渲染和统计合并。
from __future__ import annotations

import shutil
from pathlib import Path
from core.icons import choose_image
from time import perf_counter
from typing import Callable

from assets.client_icon import ClientIconExtractor, image_file_name
from models.cosmetic_model import OutfitRow


def new_image_export_stats(label: str, destination: Path) -> dict[str, object]:
    return {
        "label": label,
        "destination": str(destination),
        "total": 0,
        "formal_fill": False,
        "elapsed_ms": 0.0,
        "copied": 0,
        "rendered": 0,
        "removed_stale": 0,
        "skipped_existing": [],
        "missing": [],
        "errors": [],
    }


def export_rows_images_core(
    rows: list[OutfitRow],
    destination_base: Path,
    source_bases: list[Path],
    sky_dir: Path,
    label: str,
    overwrite: bool,
    clean_same_id: bool,
    render_missing: bool,
    formal_fill: bool = False,
    progress: Callable[[str, int, int], None] | None = None,
) -> dict[str, object]:
    started = perf_counter()
    stats = new_image_export_stats(label, destination_base)
    total = len(rows)
    stats["total"] = total
    stats["formal_fill"] = formal_fill
    extractor = ClientIconExtractor(sky_dir) if render_missing and sky_dir.exists() else None
    if progress is not None:
        progress("准备 Icon 导出", 0, total)
    for index, row in enumerate(rows, 1):
        try:
            target = image_target_path(destination_base, row)
            existing = find_existing_destination_image(destination_base, row)
            if existing is not None and not overwrite:
                stats["skipped_existing"].append(f"{row_desc(row)} -> {existing}")
                emit_export_progress(progress, row, index, total)
                continue

            source = find_row_image_in_bases(row, source_bases)
            if source is not None:
                if same_path(source, target):
                    stats["skipped_existing"].append(f"{row_desc(row)} -> {target}")
                    emit_export_progress(progress, row, index, total)
                    continue
                if clean_same_id:
                    stats["removed_stale"] += remove_stale_preview_images(destination_base, row, target)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                stats["copied"] += 1
                emit_export_progress(progress, row, index, total)
                continue

            if render_missing:
                rendered = render_row_preview_image(row, destination_base, extractor)
                if rendered is not None:
                    if clean_same_id:
                        stats["removed_stale"] += remove_stale_preview_images(destination_base, row, rendered)
                    stats["rendered"] += 1
                    emit_export_progress(progress, row, index, total)
                    continue

            if existing is not None:
                stats["skipped_existing"].append(f"{row_desc(row)} -> {existing}")
                emit_export_progress(progress, row, index, total)
                continue
            stats["missing"].append(row_desc(row))
        except Exception as exc:
            stats["errors"].append(f"{row_desc(row)}：{exc}")
        emit_export_progress(progress, row, index, total)
    stats["elapsed_ms"] = (perf_counter() - started) * 1000
    return stats


def emit_export_progress(
    progress: Callable[[str, int, int], None] | None,
    row: OutfitRow,
    index: int,
    total: int,
) -> None:
    if progress is not None:
        progress(f"处理 Icon {row.type}:{row.id}", index, total)


def image_target_path(destination_base: Path, row: OutfitRow) -> Path:
    return destination_base / row.type / image_file_name(row)


def find_existing_destination_image(destination_base: Path, row: OutfitRow) -> Path | None:
    folder = destination_base / row.type
    if not folder.exists():
        return None
    matches = sorted(folder.glob(f"{row.id}_*.png"), key=lambda item: item.name.lower())
    return choose_image(matches, row.name_cn)


def remove_stale_preview_images(destination_base: Path, row: OutfitRow, target: Path) -> int:
    folder = destination_base / row.type
    if not folder.exists():
        return 0
    removed = 0
    for path in sorted(folder.glob(f"{row.id}_*.png"), key=lambda item: item.name.lower()):
        if same_path(path, target):
            continue
        path.unlink()
        removed += 1
    return removed


def find_row_image_in_bases(row: OutfitRow, base_paths: list[Path]) -> Path | None:
    for base in base_paths:
        folder = base / row.type
        if not folder.exists():
            continue
        matches = sorted(folder.glob(f"{row.id}_*.png"), key=lambda item: item.name.lower())
        if matches:
            return choose_image(matches, row.name_cn)
    return None


def render_row_preview_image(
    row: OutfitRow,
    destination_base: Path,
    extractor: ClientIconExtractor | None,
) -> Path | None:
    if extractor is None:
        return None
    return extractor.render_row(row, destination_base, overwrite=True)


def inspect_client_image_fill_candidates(rows: list[OutfitRow], sky_dir: Path) -> dict[str, object]:
    stats: dict[str, object] = {
        "total_missing": len(rows),
        "renderable": [],
        "renderable_rows": [],
        "no_icon": [],
        "no_region": [],
        "no_atlas": [],
        "errors": [],
    }
    if not sky_dir.exists():
        stats["errors"] = [f"Steam 客户端路径不存在：{sky_dir}"]
        return stats
    try:
        extractor = ClientIconExtractor(sky_dir)
        regions = extractor.regions()
    except Exception as exc:
        stats["errors"] = [f"读取客户端 atlas 失败：{exc}"]
        return stats

    for row in rows:
        try:
            icon_name = extractor.resolve_icon_name(row)
            if not icon_name:
                stats["no_icon"].append(f"{row_desc(row)} reason=OutfitDefs 中没有可用 icon")
                continue
            region = regions.get(icon_name)
            if not region:
                stats["no_region"].append(f"{row_desc(row)} icon={icon_name} reason=UIPackedAtlas.lua 中没有 icon 区域")
                continue
            atlas_path = extractor.image_dir / f"{region['atlas']}.ktx"
            if not atlas_path.exists():
                stats["no_atlas"].append(f"{row_desc(row)} icon={icon_name} atlas={atlas_path}")
                continue
            stats["renderable"].append(f"{row_desc(row)} icon={icon_name}")
            stats["renderable_rows"].append(row)
        except Exception as exc:
            stats["errors"].append(f"{row_desc(row)}：{exc}")
    return stats


def merge_image_export_stats(*items: dict[str, object]) -> dict[str, object]:
    result = new_image_export_stats("合并结果", Path(str(items[-1].get("destination", ""))) if items else Path(""))
    for item in items:
        result["total"] += int(item.get("total", 0))
        result["elapsed_ms"] += float(item.get("elapsed_ms", 0.0))
        result["copied"] += int(item.get("copied", 0))
        result["rendered"] += int(item.get("rendered", 0))
        result["removed_stale"] += int(item.get("removed_stale", 0))
        result["skipped_existing"].extend(list(item.get("skipped_existing", [])))
        result["missing"].extend(list(item.get("missing", [])))
        result["errors"].extend(list(item.get("errors", [])))
    return result


def row_desc(row: OutfitRow) -> str:
    return f"type={row.type} id={row.id} name_cn={row.name_cn} name_en_camel={row.name_en_camel}"


def same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return left.absolute() == right.absolute()
