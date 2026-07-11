from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
UINT32_MOD = 2**32
INT32_MAX = 2**31 - 1


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parents[2]
    parser = argparse.ArgumentParser(description="把 image-id 和 image-txt 合并生成新的 assets/cosmetic/image 目录。")
    parser.add_argument("--repo-root", type=Path, default=repo_root)
    parser.add_argument("--out-dir", type=Path, default=script_dir / "reports")
    parser.add_argument("--target-root", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="真正复制图片；默认只生成合并计划。")
    parser.add_argument("--overwrite", action="store_true", help="目标文件已存在时允许覆盖。")
    return parser.parse_args()


def parse_int(value: Any) -> int | None:
    text = str(value).strip()
    if not re.fullmatch(r"-?\d+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def unsigned_text(value: Any) -> str:
    number = parse_int(value)
    if number is None:
        return str(value).strip()
    return str(number + UINT32_MOD if number < 0 else number)


def signed_text(value: Any) -> str:
    number = parse_int(value)
    if number is None:
        return str(value).strip()
    number = number + UINT32_MOD if number < 0 else number
    return str(number - UINT32_MOD) if number > INT32_MAX else str(number)


def sanitize_filename_part(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", " ", value).strip().strip(".")
    return value or "unnamed"


def image_map(folder: Path) -> dict[str, list[Path]]:
    result: dict[str, list[Path]] = {}
    if not folder.exists():
        return result
    for path in sorted(folder.iterdir(), key=lambda item: item.name.lower()):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            result.setdefault(path.stem, []).append(path)
    return result


def first(paths: list[Path]) -> Path | None:
    return sorted(paths, key=lambda item: item.name.lower())[0] if paths else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"JSON 顶层必须是 object: {path}")
    return data


def iter_entries(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item_type, entries in data.items():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("id") is None:
                continue
            outfit_id = unsigned_text(entry.get("id"))
            name_cn = str(entry.get("name_cn") or entry.get("name") or "")
            name_en = str(entry.get("name_en") or "")
            internal_name = str(entry.get("internal_name") or "")
            if name_en == f"UnknownOutfit{outfit_id}" and not internal_name:
                name_en = ""
            if not name_en and internal_name:
                name_en = internal_name.replace("_", "")
            rows.append(
                {
                    "type": str(item_type),
                    "id": outfit_id,
                    "signed_id": signed_text(outfit_id),
                    "name_cn": name_cn,
                    "name_en": name_en,
                    "internal_name": internal_name,
                }
            )
    return rows


def target_name(entry: dict[str, Any]) -> str:
    parts = [entry["id"], sanitize_filename_part(entry["name_cn"])]
    if str(entry["name_en"]).strip():
        parts.append(sanitize_filename_part(entry["name_en"]))
    return "_".join(parts) + ".png"


def choose_source(entry: dict[str, Any], image_id_root: Path, image_txt_root: Path) -> tuple[Path | None, str, list[dict[str, str]]]:
    item_type = entry["type"]
    id_files = image_map(image_id_root / item_type)
    txt_files = image_map(image_txt_root / item_type)
    candidates: list[tuple[str, Path]] = []
    for stem, label in [
        (entry["id"], "image-id unsigned"),
        (entry["signed_id"], "image-id signed"),
        (entry["id"], "image-txt numeric unsigned"),
        (entry["signed_id"], "image-txt numeric signed"),
        (entry["name_cn"], "image-txt name"),
    ]:
        if not stem:
            continue
        files = id_files.get(stem, []) if label.startswith("image-id") else txt_files.get(stem, [])
        path = first(files)
        if path:
            candidates.append((label, path))
    if not candidates:
        return None, "missing", []
    source_label, source_path = candidates[0]
    candidate_rows = []
    seen_paths: set[Path] = set()
    for label, path in candidates:
        if path in seen_paths:
            continue
        seen_paths.add(path)
        candidate_rows.append({"label": label, "path": str(path), "sha256": sha256(path)})
    return source_path, source_label, candidate_rows


def build_plan(repo_root: Path, target_root: Path) -> dict[str, Any]:
    cosmetic_json = repo_root / "assets" / "cosmetic" / "json" / "cosmetic_data.json"
    image_id_root = repo_root / "assets" / "cosmetic" / "image-id"
    image_txt_root = repo_root / "assets" / "cosmetic" / "image-txt"
    data = read_json(cosmetic_json)
    entries = iter_entries(data)
    plans = []
    status_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    target_counter: Counter[tuple[str, str]] = Counter()
    for entry in entries:
        target_counter[(entry["type"], target_name(entry))] += 1
    duplicate_targets = {
        key for key, count in target_counter.items() if count > 1
    }

    for entry in entries:
        source, source_label, candidates = choose_source(entry, image_id_root, image_txt_root)
        target = target_root / entry["type"] / target_name(entry)
        status = "copy"
        reason = ""
        if source is None:
            status = "missing_source"
            reason = "没有找到 image-id 或 image-txt 源图片"
        elif (entry["type"], target.name) in duplicate_targets:
            status = "duplicate_target_name"
            reason = "目标文件名重复"
        elif target.exists():
            status = "overwrite" if False else "target_exists"
            reason = "目标文件已存在"
        status_counts[status] += 1
        source_counts[source_label] += 1
        plans.append(
            {
                **entry,
                "source": str(source) if source else "",
                "source_label": source_label,
                "target": str(target),
                "target_name": target.name,
                "status": status,
                "reason": reason,
                "candidates": candidates,
            }
        )
    return {
        "paths": {
            "cosmetic_json": str(cosmetic_json),
            "image_id_root": str(image_id_root),
            "image_txt_root": str(image_txt_root),
            "target_root": str(target_root),
        },
        "summary": {
            "json_entries": len(entries),
            "copy": status_counts["copy"],
            "target_exists": status_counts["target_exists"],
            "missing_source": status_counts["missing_source"],
            "duplicate_target_name": status_counts["duplicate_target_name"],
            "source_counts": dict(sorted(source_counts.items())),
        },
        "plans": plans,
    }


def apply_plan(plan: dict[str, Any], overwrite: bool) -> dict[str, Any]:
    copied = []
    skipped = []
    for row in plan["plans"]:
        status = row["status"]
        source = Path(row["source"]) if row["source"] else None
        target = Path(row["target"])
        if status == "target_exists" and overwrite:
            status = "copy"
        if status != "copy" or source is None:
            skipped.append(row)
            continue
        if not source.exists():
            skipped.append({**row, "status": "source_missing_at_apply"})
            continue
        if target.exists() and not overwrite:
            skipped.append({**row, "status": "target_exists_at_apply"})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(row)
    return {"copied": copied, "skipped": skipped}


def write_markdown(report: dict[str, Any], path: Path) -> None:
    lines: list[str] = []
    lines.append("# 装扮图片目录合并计划")
    lines.append("")
    lines.append(f"- 模式：{'实写 apply' if report['applied'] else '预览 dry-run'}")
    lines.append(f"- overwrite：{report['overwrite']}")
    lines.append("")
    lines.append("## 路径")
    for key, value in report["paths"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.append("")
    lines.append("## 总览")
    for key, value in report["summary"].items():
        if key == "source_counts":
            lines.append("- source_counts:")
            for source_key, source_value in value.items():
                lines.append(f"  - {source_key}: {source_value}")
        else:
            lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## 非 copy 项")
    problem_rows = [row for row in report["plans"] if row["status"] != "copy"]
    if not problem_rows:
        lines.append("无")
    for row in problem_rows:
        lines.append(f"- [{row['status']}] type={row['type']} id={row['id']} name_cn={row['name_cn']} target={row['target_name']}")
        if row["reason"]:
            lines.append(f"  - reason: {row['reason']}")
        if row["source"]:
            lines.append(f"  - source: `{row['source']}`")
        lines.append(f"  - target: `{row['target']}`")
    lines.append("")
    lines.append("## copy 明细")
    for row in report["plans"]:
        if row["status"] != "copy":
            continue
        lines.append(
            f"- type={row['type']} id={row['id']} name_cn={row['name_cn']} source={row['source_label']} -> `{row['target_name']}`"
        )
        lines.append(f"  - source: `{row['source']}`")
        lines.append(f"  - target: `{row['target']}`")
    if report.get("apply_result"):
        lines.append("")
        lines.append("## apply 结果")
        lines.append(f"- copied: {len(report['apply_result']['copied'])}")
        lines.append(f"- skipped: {len(report['apply_result']['skipped'])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    target_root = args.target_root or args.repo_root / "assets" / "cosmetic" / "image"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    plan = build_plan(args.repo_root, target_root)
    report = {
        "applied": bool(args.apply),
        "overwrite": bool(args.overwrite),
        **plan,
        "apply_result": None,
    }
    if args.apply:
        report["apply_result"] = apply_plan(report, args.overwrite)
    json_path = args.out_dir / "merge_image_id_and_txt.json"
    md_path = args.out_dir / "merge_image_id_and_txt.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown(report, md_path)
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")
    print(f"Applied: {args.apply}")
    print(f"Copy planned: {report['summary']['copy']}")
    print(f"Missing source: {report['summary']['missing_source']}")
    print(f"Target exists: {report['summary']['target_exists']}")


if __name__ == "__main__":
    main()
