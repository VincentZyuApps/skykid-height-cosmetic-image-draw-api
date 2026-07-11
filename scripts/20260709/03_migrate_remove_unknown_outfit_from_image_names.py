# 本文件负责一次性把正式装扮图片文件名里的 UnknownOutfit{id} 占位英文名移除。
from __future__ import annotations

import argparse
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
IMAGE_ROOT = REPO_ROOT / "assets" / "cosmetic" / "image"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Rename files like id_name_cn_UnknownOutfit{id}.png to id_name_cn.png.")
    parser.add_argument("--image-root", type=Path, default=IMAGE_ROOT, help="Path to assets/cosmetic/image.")
    parser.add_argument("--dry-run", action="store_true", help="Print summary without renaming.")
    parser.add_argument("--report", type=Path, help="Optional JSON report path.")
    args = parser.parse_args()

    image_root = args.image_root.resolve()
    plan = build_plan(image_root)
    result = apply_plan(plan) if not args.dry_run else {"renamed": [], "skipped": plan["skipped"]}
    summary = {
        "image_root": str(image_root),
        "dry_run": args.dry_run,
        "planned": len(plan["renames"]),
        "renamed": len(result["renamed"]),
        "skipped": len(result["skipped"]),
        "skip_reasons": count_reasons(result["skipped"]),
    }
    report = {**summary, "renames": plan["renames"], "skipped_items": result["skipped"]}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Report: {args.report}")


def build_plan(image_root: Path) -> dict[str, list[dict[str, str]]]:
    renames: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    for path in sorted(image_root.rglob("*"), key=lambda item: str(item).lower()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        target = target_without_unknown(path)
        if target is None:
            continue
        row = {"source": str(path), "target": str(target)}
        if target.exists():
            skipped.append({**row, "reason": "target_exists"})
            continue
        renames.append(row)
    return {"renames": renames, "skipped": skipped}


def target_without_unknown(path: Path) -> Path | None:
    stem = path.stem
    first_underscore = stem.find("_")
    if first_underscore <= 0:
        return None
    outfit_id = stem[:first_underscore]
    suffix = f"_UnknownOutfit{outfit_id}"
    if not outfit_id.isdigit() or not stem.endswith(suffix):
        return None
    new_stem = stem[: -len(suffix)]
    if not new_stem:
        return None
    return path.with_name(new_stem + path.suffix)


def apply_plan(plan: dict[str, list[dict[str, str]]]) -> dict[str, list[dict[str, str]]]:
    renamed: list[dict[str, str]] = []
    skipped = list(plan["skipped"])
    for row in plan["renames"]:
        source = Path(row["source"])
        target = Path(row["target"])
        if not source.exists():
            skipped.append({**row, "reason": "source_missing"})
            continue
        if target.exists():
            skipped.append({**row, "reason": "target_exists_at_apply"})
            continue
        source.rename(target)
        renamed.append(row)
    return {"renamed": renamed, "skipped": skipped}


def count_reasons(rows: list[dict[str, str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        reason = row.get("reason", "unknown")
        counts[reason] = counts.get(reason, 0) + 1
    return dict(sorted(counts.items()))


if __name__ == "__main__":
    main()
