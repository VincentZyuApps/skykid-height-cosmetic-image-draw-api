from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
UINT32_MOD = 2**32


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parents[2]
    parser = argparse.ArgumentParser(description="把 cosmetic_data.json 的 id 统一为字符串，并把 image-id 负数文件名改成 unsigned 字符串。")
    parser.add_argument("--repo-root", type=Path, default=repo_root)
    parser.add_argument("--out-dir", type=Path, default=script_dir / "reports")
    parser.add_argument("--apply", action="store_true", help="真正写入 JSON 并重命名 image-id 文件；默认只生成计划报告。")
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


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d.%H%M%S")
    archive_dir = path.parent / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    target = archive_dir / f"{path.stem}.bak.{stamp}{path.suffix}"
    shutil.copy2(path, target)
    return target


def plan_json_changes(data: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    changed = json.loads(json.dumps(data, ensure_ascii=False))
    changes: list[dict[str, Any]] = []
    for item_type, entries in changed.items():
        if not isinstance(entries, list):
            continue
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or "id" not in entry:
                continue
            before = entry["id"]
            after = unsigned_text(before)
            if before != after or not isinstance(before, str):
                entry["id"] = after
                changes.append(
                    {
                        "type": item_type,
                        "index": index,
                        "before": before,
                        "after": after,
                        "name_cn": entry.get("name_cn") or entry.get("name") or "",
                    }
                )
    return changed, changes


def plan_image_id_renames(image_id_root: Path) -> list[dict[str, Any]]:
    plans: list[dict[str, Any]] = []
    if not image_id_root.exists():
        return plans
    for type_dir in sorted(path for path in image_id_root.iterdir() if path.is_dir()):
        for path in sorted(type_dir.iterdir(), key=lambda item: item.name.lower()):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            number = parse_int(path.stem)
            if number is None or number >= 0:
                continue
            target = path.with_name(f"{unsigned_text(number)}{path.suffix.lower()}")
            status = "rename"
            reason = ""
            if target.exists():
                status = "skip_same_hash" if sha256(path) == sha256(target) else "collision_different_hash"
                reason = "目标文件已存在"
            plans.append(
                {
                    "type": type_dir.name,
                    "source": str(path),
                    "target": str(target),
                    "source_name": path.name,
                    "target_name": target.name,
                    "status": status,
                    "reason": reason,
                }
            )
    return plans


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def apply_changes(json_path: Path, normalized_data: dict[str, Any], rename_plans: list[dict[str, Any]]) -> dict[str, Any]:
    json_backup = backup(json_path)
    write_json(json_path, normalized_data)
    applied = []
    skipped = []
    for plan in rename_plans:
        if plan["status"] != "rename":
            skipped.append(plan)
            continue
        source = Path(plan["source"])
        target = Path(plan["target"])
        if not source.exists():
            plan = {**plan, "status": "source_missing_at_apply"}
            skipped.append(plan)
            continue
        if target.exists():
            plan = {**plan, "status": "target_exists_at_apply"}
            skipped.append(plan)
            continue
        source.rename(target)
        applied.append(plan)
    return {"json_backup": str(json_backup), "renamed": applied, "skipped": skipped}


def write_markdown(report: dict[str, Any], path: Path) -> None:
    lines: list[str] = []
    lines.append("# 装扮 ID 规范化计划")
    lines.append("")
    lines.append(f"- 模式：{'实写 apply' if report['applied'] else '预览 dry-run'}")
    lines.append(f"- JSON：`{report['paths']['cosmetic_json']}`")
    lines.append(f"- image-id：`{report['paths']['image_id_root']}`")
    lines.append("")
    lines.append("## 总览")
    summary = report["summary"]
    for key, value in summary.items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## JSON id 修改明细")
    if not report["json_id_changes"]:
        lines.append("无")
    for item in report["json_id_changes"]:
        lines.append(f"- type={item['type']} index={item['index']} name_cn={item['name_cn']} `{item['before']}` -> `{item['after']}`")
    lines.append("")
    lines.append("## image-id 负数文件名重命名计划")
    if not report["image_id_rename_plans"]:
        lines.append("无")
    for item in report["image_id_rename_plans"]:
        lines.append(f"- [{item['status']}] type={item['type']} `{item['source_name']}` -> `{item['target_name']}`")
        lines.append(f"  - source: `{item['source']}`")
        lines.append(f"  - target: `{item['target']}`")
        if item["reason"]:
            lines.append(f"  - reason: {item['reason']}")
    if report.get("apply_result"):
        lines.append("")
        lines.append("## apply 结果")
        lines.append(f"- JSON 备份：`{report['apply_result']['json_backup']}`")
        lines.append(f"- 已重命名：{len(report['apply_result']['renamed'])}")
        lines.append(f"- 已跳过：{len(report['apply_result']['skipped'])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.repo_root / "assets" / "cosmetic" / "json" / "cosmetic_data.json"
    image_id_root = args.repo_root / "assets" / "cosmetic" / "image-id"
    data = read_json(json_path)
    normalized_data, json_changes = plan_json_changes(data)
    rename_plans = plan_image_id_renames(image_id_root)
    status_counts = Counter(plan["status"] for plan in rename_plans)
    report: dict[str, Any] = {
        "applied": bool(args.apply),
        "paths": {"cosmetic_json": str(json_path), "image_id_root": str(image_id_root)},
        "summary": {
            "json_id_changes": len(json_changes),
            "negative_image_id_files": len(rename_plans),
            "image_id_rename": status_counts.get("rename", 0),
            "image_id_skip_same_hash": status_counts.get("skip_same_hash", 0),
            "image_id_collision_different_hash": status_counts.get("collision_different_hash", 0),
        },
        "json_id_changes": json_changes,
        "image_id_rename_plans": rename_plans,
        "apply_result": None,
    }
    if args.apply:
        report["apply_result"] = apply_changes(json_path, normalized_data, rename_plans)
    json_report = args.out_dir / "normalize_json_and_image_id.json"
    md_report = args.out_dir / "normalize_json_and_image_id.md"
    json_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown(report, md_report)
    print(f"JSON report: {json_report}")
    print(f"Markdown report: {md_report}")
    print(f"Applied: {args.apply}")
    print(f"JSON id changes: {len(json_changes)}")
    print(f"Negative image-id files: {len(rename_plans)}")


if __name__ == "__main__":
    main()
