"""一次性迁移仓库 8e19d92 的装扮映射。preview 和 verify 均不写正式库。"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from cosmetic_core import __version__
from cosmetic_core.lookup import build_index, choose_image
from cosmetic_core.schema import (
    FIELDS, LEGACY_FIELDS, NEW_KEYS, PENDING, SLOTS, build_record, check_unique, normalize, suggest_parts,
)
from cosmetic_core.storage import atomic_write, backup, digest, encode

CORE = ROOT / "cosmetic_core"
TARGET = ROOT / "assets/cosmetic/json/cosmetic_data.json"
INPUT_HASH = "9bf7de717884926a1d97d31fc77437bd727d3ad8df1afcf6393fa95881337720"
OUTPUT_HASH = "8ad44d577175abed8eaec8691e4f13b8f33bc359d6fdb9505a0733baf26ec2a7"
# 按键排序后计算旧服务真实查询与图片内容的快照，避免依赖字典插入顺序。
QUERY_HASH = "a3c250b6614212378f8e7683ecc56b1ae6fdb2be9b20695d507b8f0abadf8995"
IMAGE_HASH = "b1987b0373cc2f6e83113c78606974ca6c0a4813c5c244c9ea1f9d391efa071d"
OLD_KEYS = ("id", "name_cn", "name_en", "internal_name", "icon", "mesh", "season")


def read(file: Path):
    return json.loads(file.read_bytes())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def projection(data, fields):
    return {s: [{k: r[k] for k in fields} for r in rows] for s, rows in data.items()}


def only_source_upgrade(before, after):
    """十字段库保留所有人工校对，只允许将空归属改为 other。"""
    expected = {s: [dict(r, source_type="other") if r.get("source_type") == "" else r
                    for r in rows] for s, rows in before.items()}
    return before != after and expected == after


def migrate(data: dict) -> dict:
    check_unique(data)
    require(tuple(data) == SLOTS, "部位或顺序不同")
    variants = {bool(NEW_KEYS.intersection(r)) for rows in data.values() for r in rows}
    require(len(variants) == 1, "新旧记录混用或数据为空")
    if True in variants:
        return {s: [normalize(r) for r in rows] for s, rows in data.items()}
    require(digest(encode(projection(data, OLD_KEYS))) == INPUT_HASH, "原始数据已偏离本批基线")
    changes = read(HERE / "reviewed_changes.json")
    pinned = read(HERE / "pinned_names.json")["entries"]
    pins = {(p["slot"], p["id"]): p for p in pinned}
    require(len(pins) == len(pinned) == 34, "手写名清单不完整")
    output = {}
    for slot, rows in data.items():
        output[slot] = []
        for row in rows:
            key = f"{slot}:{row['id']}"
            old = row["name_cn"]
            parts = suggest_parts(old, row["season"])
            # 保留 beta.1 的历史快照。新版的万圣节前缀仅用于此后的同步。
            if row["season"].startswith("mischief_") and parts[1] == "万圣节恶作剧日":
                parts = ("event", "万圣节", parts[2])
            if key in changes:
                expected, *parts = changes.pop(key)
                require(expected == old, f"原名变化 {key}")
            new = build_record(row, *parts)
            pin = pins.pop((slot, row["id"]), None)
            if pin:
                require((old, row["internal_name"], new["name_cn"]) ==
                        (pin["old"], pin["internal_name"], pin["name_cn"]), f"手写名变化 {key}")
            output[slot].append(new)
    require(not pins and not changes, "存在未命中的手写名或单条决定")
    require(digest(encode(projection(output, FIELDS))) == OUTPUT_HASH, "与审核过的全表不同")
    return output


def snapshot_hash(values):
    return digest((json.dumps(values, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def audit(before, after):
    require(migrate(after) == after, "重复转换出现差异")
    aliases = read(CORE / "legacy_lookup.json")
    preferences = read(CORE / "icon_preferences.json")
    notes = {key: reason for reason, keys in read(HERE / "review_notes.json").items() for key in keys}
    diff, lookups, pictures, duplicates = [], {}, {}, {}
    for slot in before:
        initial = build_index(before[slot], aliases.get(slot))
        final = build_index(after[slot], aliases.get(slot))
        for key, record in initial.items():
            require(final.get(key, {}).get("id") == record["id"], f"旧查询偏移 {slot}/{key}")
        lookups[slot] = {key: row["id"] for key, row in initial.items()}
        grouped = defaultdict(list)
        for p in (ROOT / "assets/cosmetic/image" / slot).iterdir():
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}:
                grouped[p.name.split("_")[0]].append(p)
        counts = Counter(r["name_cn"] for r in after[slot])
        duplicates[slot] = {k: n for k, n in counts.items() if n > 1 and k != PENDING}
        for old, row in zip(before[slot], after[slot], strict=True):
            key = f"{slot}:{row['id']}"
            for field in ("id", "internal_name", "icon", "mesh", "season"):
                require(old[field] == row[field], f"{key} 元数据变化 {field}")
            require(final[str(row["id"])] is row, f"ID 命中异常 {key}")
            if counts[row["name_cn"]] == 1 and row["name_cn"] != PENDING:
                resolved = final.get(row["name_cn"].lower())
                # 旧库两款同名，短名一直指向先出现的周年庆款。另一款继续按 ID 区分。
                if key == "prop:1196366474" and row["name_cn"] == "奥利奥背包":
                    require(resolved and resolved["id"] == 2013620199, "奥利奥背包旧命中变化")
                else:
                    require(resolved is row, f"整名冲突 {key}")
            paths = grouped[str(row["id"])]
            prev = preferences.get(key, old["name_cn"]) if "name_en_camel" in old else old["name_cn"]
            selected = choose_image(paths, preferences.get(key, row["name_cn"]))
            require(choose_image(paths, prev) == selected, f"图标选择变化 {key}")
            pictures[key] = digest(selected.read_bytes()) if selected else ""
            diff.append({"key": key, "old": old["name_cn"], "new": row["name_cn"],
                         "old_type": old.get("source_type"), "type": row["source_type"],
                         "missing_image": selected is None,
                         "review": notes.get(key, ""),
                         "name_resolves_to": final.get(row["name_cn"].lower(), {}).get("id"),
                         "extra_keys": sorted(old.keys() - LEGACY_FIELDS - set(FIELDS))})
    if before != after and not only_source_upgrade(before, after):
        require(snapshot_hash(lookups) == QUERY_HASH, "旧服务查询基线不一致")
        require(snapshot_hash(pictures) == IMAGE_HASH, "与旧服务选图基线不一致，请核对图片内容或缺图")
    return {
        "rows": len(diff), "renamed": sum(d["old"] != d["new"] for d in diff),
        "normalized_sources": sum(d["old_type"] == "" and d["type"] == "other" for d in diff),
        "pending": sum(d["new"] == PENDING for d in diff),
        "missing_images": sum(d["missing_image"] for d in diff),
        "legacy_queries": sum(map(len, lookups.values())),
        "name_changes": diff, "duplicates": duplicates, "queries": lookups, "images": pictures,
    }


def prepare(target: Path):
    original = target.read_bytes()
    before = json.loads(original)
    after = migrate(before)
    report = audit(before, after)
    payload = original if before == after else encode(after)
    files = [Path(__file__), HERE / "pinned_names.json", HERE / "reviewed_changes.json", HERE / "review_notes.json",
             *CORE.glob("*.py"), *CORE.glob("*.json")]
    manifest = {
        "version": __version__, "before": digest(original), "after": digest(payload),
        "audit": digest(encode(report)),
        "rules": {p.name: digest(p.read_bytes()) for p in sorted(files)},
    }
    print({k: v for k, v in report.items() if isinstance(v, int)})
    print("SHA-256", manifest["before"], "->", manifest["after"])
    return original, payload, report, manifest


def execute(mode: str, target: Path, manifest_path: Path | None, confirm: bool = False):
    if mode in ("apply", "rollback"):
        require(confirm, "真实写入需要 --confirm")
    if mode == "rollback":
        require(manifest_path is not None, "回滚需要归档目录中的 --manifest")
        saved = read(manifest_path)
        current = target.read_bytes()
        require(digest(current) == saved["after"], "迁移之后已有新编辑，停止回滚")
        src = target.parent / "archive" / Path(saved["backup"]).name
        original = src.read_bytes()
        require(digest(original) == saved["before"], "备份校验失败")
        # 早期清单的迁移结果使用空类别，两份原始字节仍须通过上方的指纹检查。
        expected = migrate(json.loads(original))
        require(encode(expected) == current or only_source_upgrade(json.loads(current), expected),
                "备份与本批迁移不匹配")
        print("回滚前备份", backup(target, current))
        atomic_write(target, original, expected=current)
        return
    original, payload, report, manifest = prepare(target)
    if mode == "preview":
        if manifest_path is None:
            base = Path(tempfile.gettempdir()) / ROOT.name / "migration-030"
            manifest_path = base / datetime.now().strftime("%Y%m%d-%H%M%S-%f") / "manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        for name, content in [("candidate.json", payload), ("audit.json", encode(report)),
                              (manifest_path.name, encode(manifest))]:
            with (manifest_path.parent / name).open("xb") as f:
                f.write(content)
        print("预览清单", manifest_path)
        return
    require(manifest_path is not None, "请指定预览生成的 --manifest")
    require(read(manifest_path) == manifest, "数据、迁移规则、查询或图片有变化，请重新预览")
    require((manifest_path.parent / "candidate.json").read_bytes() == payload, "候选文件变化")
    require((manifest_path.parent / "audit.json").read_bytes() == encode(report), "报告变化")
    if mode == "verify" or original == payload:
        print("校验通过，未写入")
        return
    candidate = json.loads(payload)
    require(mode == "apply" and (digest(encode(projection(candidate, FIELDS))) == OUTPUT_HASH
                                 or only_source_upgrade(json.loads(original), candidate)),
            "只能应用本批已审核结果或单独更新空来源类别")
    archived = backup(target, original)
    receipt = archived.with_suffix(".manifest.json")
    atomic_write(receipt, encode({**manifest, "backup": archived.name}))
    atomic_write(target, payload, expected=original)
    print("已替换，回滚清单", receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="preview", choices=("preview", "verify", "apply", "rollback"))
    parser.add_argument("--json", type=Path, default=TARGET)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    try:
        execute(args.mode, args.json.resolve(), args.manifest, args.confirm)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
