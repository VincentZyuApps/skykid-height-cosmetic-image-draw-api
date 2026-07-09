from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
UINT32_MOD = 2**32
INT32_MAX = 2**31 - 1


@dataclass(frozen=True)
class Entry:
    item_type: str
    id_raw: Any
    id_text: str
    id_unsigned: str
    id_signed: str
    name_cn: str
    name_old: str
    name_en: str
    internal_name: str


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parents[2]
    parser = argparse.ArgumentParser(description="校验 cosmetic_data.json、image-id、image-txt 三者是否对应。")
    parser.add_argument("--repo-root", type=Path, default=repo_root)
    parser.add_argument("--out-dir", type=Path, default=script_dir / "reports")
    return parser.parse_args()


def int_text(value: Any) -> str:
    return str(value).strip()


def parse_int(value: Any) -> int | None:
    text = int_text(value)
    if not re.fullmatch(r"-?\d+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def unsigned_text(value: Any) -> str:
    number = parse_int(value)
    if number is None:
        return int_text(value)
    if number < 0:
        return str(number + UINT32_MOD)
    return str(number)


def signed_text(value: Any) -> str:
    number = parse_int(value)
    if number is None:
        return int_text(value)
    number = number + UINT32_MOD if number < 0 else number
    return str(number - UINT32_MOD) if number > INT32_MAX else str(number)


def read_data(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise TypeError(f"JSON 顶层必须是 object: {path}")
    return data


def flatten_entries(data: dict[str, Any]) -> list[Entry]:
    rows: list[Entry] = []
    for item_type, entries in data.items():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("id") is None:
                continue
            rows.append(
                Entry(
                    item_type=str(item_type),
                    id_raw=entry.get("id"),
                    id_text=int_text(entry.get("id")),
                    id_unsigned=unsigned_text(entry.get("id")),
                    id_signed=signed_text(entry.get("id")),
                    name_cn=str(entry.get("name_cn") or ""),
                    name_old=str(entry.get("name") or ""),
                    name_en=str(entry.get("name_en") or ""),
                    internal_name=str(entry.get("internal_name") or ""),
                )
            )
    return rows


def image_map(folder: Path) -> dict[str, list[Path]]:
    result: dict[str, list[Path]] = defaultdict(list)
    if not folder.exists():
        return result
    for path in folder.iterdir():
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            result[path.stem].append(path)
    return dict(result)


def first(paths: list[Path]) -> Path | None:
    return sorted(paths, key=lambda item: item.name.lower())[0] if paths else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sanitize_filename_part(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", " ", value).strip().strip(".")
    return value or "unnamed"


def analyze(repo_root: Path) -> dict[str, Any]:
    cosmetic_json = repo_root / "assets" / "cosmetic" / "json" / "cosmetic_data.json"
    image_id_root = repo_root / "assets" / "cosmetic" / "image-id"
    image_txt_root = repo_root / "assets" / "cosmetic" / "image-txt"
    data = read_data(cosmetic_json)
    entries = flatten_entries(data)
    by_type: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_type[entry.item_type].append(entry)

    report: dict[str, Any] = {
        "paths": {
            "cosmetic_json": str(cosmetic_json),
            "image_id_root": str(image_id_root),
            "image_txt_root": str(image_txt_root),
        },
        "summary": {
            "json_entries": len(entries),
            "types": {},
        },
        "duplicate_ids": [],
        "duplicate_names": [],
        "future_filename_collisions": [],
        "problem_items": [],
        "orphans": {"image_id": {}, "image_txt": {}},
        "numeric_txt_files": {},
        "hash_mismatches": [],
    }

    id_counter = Counter((entry.item_type, entry.id_unsigned) for entry in entries)
    name_counter = Counter((entry.item_type, entry.name_cn) for entry in entries if entry.name_cn)
    future_counter: Counter[tuple[str, str]] = Counter()
    for entry in entries:
        future_name = f"{entry.id_unsigned}_{sanitize_filename_part(entry.name_cn)}_{sanitize_filename_part(entry.name_en)}.png"
        future_counter[(entry.item_type, future_name)] += 1

    report["duplicate_ids"] = [
        {"type": item_type, "id": outfit_id, "count": count}
        for (item_type, outfit_id), count in sorted(id_counter.items())
        if count > 1
    ]
    report["duplicate_names"] = [
        {"type": item_type, "name_cn": name, "count": count}
        for (item_type, name), count in sorted(name_counter.items())
        if count > 1
    ]
    report["future_filename_collisions"] = [
        {"type": item_type, "filename": filename, "count": count}
        for (item_type, filename), count in sorted(future_counter.items())
        if count > 1
    ]

    for item_type in sorted(by_type):
        id_files = image_map(image_id_root / item_type)
        txt_files = image_map(image_txt_root / item_type)
        used_id_stems: set[str] = set()
        used_txt_stems: set[str] = set()
        type_stats = Counter()
        numeric_txt = sorted(stem for stem in txt_files if re.fullmatch(r"-?\d+", stem))
        report["numeric_txt_files"][item_type] = [
            str(path) for stem in numeric_txt for path in sorted(txt_files[stem], key=lambda item: item.name.lower())
        ]

        for entry in by_type[item_type]:
            unsigned_paths = id_files.get(entry.id_unsigned, [])
            signed_paths = id_files.get(entry.id_signed, []) if entry.id_signed != entry.id_unsigned else []
            id_match_paths = unsigned_paths or signed_paths
            txt_name_stems = [name for name in [entry.name_cn, entry.name_old] if name]
            txt_name_paths = [path for stem in txt_name_stems for path in txt_files.get(stem, [])]
            txt_numeric_stems = [entry.id_unsigned]
            if entry.id_signed != entry.id_unsigned:
                txt_numeric_stems.append(entry.id_signed)
            txt_numeric_paths = [path for stem in txt_numeric_stems for path in txt_files.get(stem, [])]

            if unsigned_paths:
                used_id_stems.add(entry.id_unsigned)
                type_stats["id_unsigned_hit"] += 1
            if signed_paths:
                used_id_stems.add(entry.id_signed)
                type_stats["id_signed_hit"] += 1
            if id_match_paths:
                type_stats["id_any_hit"] += 1
            else:
                type_stats["id_missing"] += 1

            for stem in txt_name_stems:
                if txt_files.get(stem):
                    used_txt_stems.add(stem)
            if txt_name_paths:
                type_stats["txt_name_hit"] += 1
            else:
                type_stats["txt_name_missing"] += 1
            if txt_numeric_paths:
                used_txt_stems.add(entry.id_unsigned)
                used_txt_stems.add(entry.id_signed)
                type_stats["txt_numeric_hit"] += 1
            if id_match_paths and txt_name_paths:
                type_stats["both_id_and_txt_hit"] += 1
                id_path = first(id_match_paths)
                txt_path = first(txt_name_paths)
                if id_path and txt_path and sha256(id_path) != sha256(txt_path):
                    type_stats["hash_mismatch"] += 1
                    report["hash_mismatches"].append(
                        {
                            "type": item_type,
                            "id": entry.id_unsigned,
                            "name_cn": entry.name_cn,
                            "id_path": str(id_path),
                            "txt_path": str(txt_path),
                        }
                    )

            problems = []
            if not id_match_paths:
                problems.append("缺 id 图")
            if not txt_name_paths:
                problems.append("缺 txt 名称图")
            if signed_paths and not unsigned_paths:
                problems.append("id 图使用 signed 负数命名")
            if unsigned_paths and signed_paths:
                problems.append("id 图同时存在 unsigned 和 signed 命名")
            if txt_numeric_paths:
                problems.append("image-txt 存在数字命名候选")
            if problems:
                report["problem_items"].append(
                    {
                        "problems": problems,
                        "type": item_type,
                        "id_raw": entry.id_text,
                        "id_unsigned": entry.id_unsigned,
                        "id_signed": entry.id_signed,
                        "name_cn": entry.name_cn,
                        "name_en": entry.name_en,
                        "internal_name": entry.internal_name,
                        "image_id_unsigned": [str(path) for path in unsigned_paths],
                        "image_id_signed": [str(path) for path in signed_paths],
                        "image_txt_name": [str(path) for path in txt_name_paths],
                        "image_txt_numeric": [str(path) for path in txt_numeric_paths],
                        "has_id_image": bool(id_match_paths),
                        "has_txt_name_image": bool(txt_name_paths),
                    }
                )

        report["orphans"]["image_id"][item_type] = [
            str(path)
            for stem, paths in sorted(id_files.items())
            if stem not in used_id_stems
            for path in sorted(paths, key=lambda item: item.name.lower())
        ]
        report["orphans"]["image_txt"][item_type] = [
            str(path)
            for stem, paths in sorted(txt_files.items())
            if stem not in used_txt_stems
            for path in sorted(paths, key=lambda item: item.name.lower())
        ]
        report["summary"]["types"][item_type] = {
            "json_entries": len(by_type[item_type]),
            "image_id_files": sum(len(paths) for paths in id_files.values()),
            "image_txt_files": sum(len(paths) for paths in txt_files.values()),
            "id_unsigned_hit": type_stats["id_unsigned_hit"],
            "id_signed_hit": type_stats["id_signed_hit"],
            "id_any_hit": type_stats["id_any_hit"],
            "id_missing": type_stats["id_missing"],
            "txt_name_hit": type_stats["txt_name_hit"],
            "txt_name_missing": type_stats["txt_name_missing"],
            "txt_numeric_hit": type_stats["txt_numeric_hit"],
            "both_id_and_txt_hit": type_stats["both_id_and_txt_hit"],
            "hash_mismatch": type_stats["hash_mismatch"],
            "orphan_image_id_files": len(report["orphans"]["image_id"][item_type]),
            "orphan_image_txt_files": len(report["orphans"]["image_txt"][item_type]),
            "numeric_txt_files": len(report["numeric_txt_files"][item_type]),
        }

    return report


def write_markdown(report: dict[str, Any], path: Path) -> None:
    lines: list[str] = []
    lines.append("# 装扮图片对应关系校验报告")
    lines.append("")
    lines.append("## 路径")
    for key, value in report["paths"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.append("")
    lines.append("## 总览")
    lines.append(f"- JSON 条目数：{report['summary']['json_entries']}")
    lines.append("")
    lines.append("| type | JSON | image-id 文件 | image-txt 文件 | id unsigned 命中 | id signed 命中 | id 任意命中 | id 缺失 | txt 名称命中 | txt 名称缺失 | txt 数字命中 | 双命中 | hash 不同 | id 孤儿 | txt 孤儿 | txt 数字文件 |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for item_type, stats in report["summary"]["types"].items():
        lines.append(
            f"| {item_type} | {stats['json_entries']} | {stats['image_id_files']} | {stats['image_txt_files']} | "
            f"{stats['id_unsigned_hit']} | {stats['id_signed_hit']} | {stats['id_any_hit']} | {stats['id_missing']} | "
            f"{stats['txt_name_hit']} | {stats['txt_name_missing']} | {stats['txt_numeric_hit']} | "
            f"{stats['both_id_and_txt_hit']} | {stats['hash_mismatch']} | {stats['orphan_image_id_files']} | "
            f"{stats['orphan_image_txt_files']} | {stats['numeric_txt_files']} |"
        )

    def section(title: str, rows: list[dict[str, Any]], formatter) -> None:
        if not rows:
            return
        lines.append("")
        lines.append(f"## {title}")
        lines.append("")
        for row in rows:
            lines.append(formatter(row))

    section(
        "重复 ID",
        report["duplicate_ids"],
        lambda row: f"- type={row['type']} id={row['id']} count={row['count']}",
    )
    section(
        "重复中文名",
        report["duplicate_names"],
        lambda row: f"- type={row['type']} name_cn={row['name_cn']} count={row['count']}",
    )
    section(
        "未来新文件名冲突",
        report["future_filename_collisions"],
        lambda row: f"- type={row['type']} filename={row['filename']} count={row['count']}",
    )
    section(
        "id 图和 txt 图内容不同",
        report["hash_mismatches"],
        lambda row: f"- type={row['type']} id={row['id']} name_cn={row['name_cn']}\n  - id: `{row['id_path']}`\n  - txt: `{row['txt_path']}`",
    )

    lines.append("")
    lines.append("## JSON 条目问题明细")
    lines.append("")
    if not report["problem_items"]:
        lines.append("无")
    for item in report["problem_items"]:
        flag_text = "；".join(item["problems"])
        lines.append(
            f"- [{flag_text}] type={item['type']} id={item['id_unsigned']} signed={item['id_signed']} "
            f"name_cn={item['name_cn']} name_en={item['name_en']}"
        )
        lines.append(f"  - image_id_unsigned: {item['image_id_unsigned'] or '(无)'}")
        lines.append(f"  - image_id_signed: {item['image_id_signed'] or '(无)'}")
        lines.append(f"  - image_txt_name: {item['image_txt_name'] or '(无)'}")
        if item["image_txt_numeric"]:
            lines.append(f"  - image_txt_numeric: {item['image_txt_numeric']}")

    lines.append("")
    lines.append("## image-txt 数字命名文件")
    any_numeric = False
    for item_type, paths in report["numeric_txt_files"].items():
        if not paths:
            continue
        any_numeric = True
        lines.append("")
        lines.append(f"### {item_type}")
        for item in paths:
            lines.append(f"- `{item}`")
    if not any_numeric:
        lines.append("")
        lines.append("无")

    lines.append("")
    lines.append("## image-id 孤儿文件")
    any_orphan_id = False
    for item_type, paths in report["orphans"]["image_id"].items():
        if not paths:
            continue
        any_orphan_id = True
        lines.append("")
        lines.append(f"### {item_type}")
        for item in paths:
            lines.append(f"- `{item}`")
    if not any_orphan_id:
        lines.append("")
        lines.append("无")

    lines.append("")
    lines.append("## image-txt 孤儿文件")
    any_orphan_txt = False
    for item_type, paths in report["orphans"]["image_txt"].items():
        if not paths:
            continue
        any_orphan_txt = True
        lines.append("")
        lines.append(f"### {item_type}")
        for item in paths:
            lines.append(f"- `{item}`")
    if not any_orphan_txt:
        lines.append("")
        lines.append("无")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def compact_json_report(report: dict[str, Any]) -> dict[str, Any]:
    compact = json.loads(json.dumps(report, ensure_ascii=False))
    for key in ["duplicate_ids", "duplicate_names", "future_filename_collisions", "hash_mismatches", "problem_items"]:
        if not compact.get(key):
            compact.pop(key, None)
    compact["numeric_txt_files"] = {key: value for key, value in compact["numeric_txt_files"].items() if value}
    compact["orphans"]["image_id"] = {key: value for key, value in compact["orphans"]["image_id"].items() if value}
    compact["orphans"]["image_txt"] = {key: value for key, value in compact["orphans"]["image_txt"].items() if value}
    if not compact["numeric_txt_files"]:
        compact.pop("numeric_txt_files", None)
    if not compact["orphans"]["image_id"] and not compact["orphans"]["image_txt"]:
        compact.pop("orphans", None)
    return compact


def main() -> None:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    report = analyze(args.repo_root)
    json_report = compact_json_report(report)
    json_path = args.out_dir / "cosmetic_image_check.json"
    md_path = args.out_dir / "cosmetic_image_check.md"
    json_path.write_text(json.dumps(json_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_markdown(report, md_path)
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")
    print(f"Entries: {report['summary']['json_entries']}")


if __name__ == "__main__":
    main()
