"""重放 beta.3 → beta.9 的数据差异。仅写新副本，不修改正式库或删除图片。"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.icons import group_images
from core.paths import CATALOG, COSMETIC_DIR
from core.schema import check_unique
from core.storage import encode

BASE = "6418395850489c7e14457a679a6cfd67c22b7f7f"
CATALOG_SHA = "43d35d785538b7899a5973f4ac2adfb05dbda750e1b0abcadacfc16b34f1fa4e"


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def require(valid: bool, message: str) -> None:
    if not valid:
        raise ValueError(message)


def rows(data: dict) -> dict:
    check_unique(data)
    return {(slot, int(row["id"])): row for slot, entries in data.items() for row in entries}


def verify_images(added: set) -> list[str]:
    """旧版删除的每个 blob 都要在同部位同 ID 下找到字节一致的留存件。"""
    groups = group_images(COSMETIC_DIR / "image")
    for key in added:
        require(len(groups.get(key, [])) == 1, f"缺少新增图标或存在多图：{key}")
    old = git("ls-tree", "-rz", BASE, "--", "assets/cosmetic/image/")
    removed, identities = [], set()
    for line in old.split(b"\0"):
        if not line:
            continue
        info, relative = line.split(b"\t", 1)
        path = ROOT / relative.decode("utf-8")
        if path.exists():
            continue
        key = path.parent.name, int(path.name.partition("_")[0])
        matches = groups.get(key, [])
        require(len(matches) == 1, f"留存图数量异常：{key}")
        raw = matches[0].read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        require(blob == info.split()[-1].decode(), f"留存图不匹配：{key}")
        removed.append(relative.decode("utf-8"))
        identities.add(key)
    require((len(removed), len(identities)) == (673, 369), "重复图标数量与审核批次不符")
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="输出到不存在的新目录，包含候选和差异清单")
    args = parser.parse_args()
    before = json.loads(git("show", f"{BASE}:assets/cosmetic/json/cosmetic_data.json"))
    raw = CATALOG.read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == CATALOG_SHA, "请在 beta.9 提交的独立副本中运行")
    after = json.loads(raw)
    old, new = rows(before), rows(after)
    require(len(old) == 1624 and len(new) == 1674, "映射总数与批次不符")
    require(all(new.get(k) == v for k, v in old.items()), "旧条目缺失或变动")
    pins = json.loads(Path(__file__).with_name("pinned_names.json").read_bytes())["entries"]
    require(len({(p["slot"], p["id"]) for p in pins}) == 34, "指定清单不完整")
    for pin in pins:
        entry = new[pin["slot"], pin["id"]]
        # e13398b 为柔软爱心抱枕追加了用户指定的来源，手写本体保留。
        prefix = "爱之日" if pin["id"] == 3127747591 else ""
        require(entry["name_cn"] == prefix + pin["name_cn"], f"指定名称不匹配：{pin['id']}")
    additions = []
    for (slot, number), entry in new.items():
        if (slot, number) not in old:
            require(entry["name_cn"] == "【待标】", "新增项名称异常")
            additions.append({"slot": slot, **entry})
            before[slot].append(entry)
    require(before == after, "重放结果与 beta.9 不同")
    removed = verify_images(new.keys() - old.keys())
    print(f"原有 {len(old)} 条，指定名 {len(pins)} 条，新增 {len(additions)} 条，去重 {len(removed)} 份")
    if args.output:
        dest = args.output.resolve()
        require(not dest.is_relative_to(COSMETIC_DIR.resolve()), "不能写入正式资源目录")
        dest.mkdir(parents=True, exist_ok=False)
        (dest / "cosmetic.json").write_bytes(encode(before))
        (dest / "diff.json").write_bytes(encode({"added": additions, "removed_copies": removed}))


if __name__ == "__main__":
    main()
