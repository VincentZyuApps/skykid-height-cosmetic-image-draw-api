"""只读装扮审计，按部位和完整 ID 比较正式库、客户端与图片。"""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from .icons import group_images
from .schema import check_unique, normalize
from .sources import source_rule


def audit(data: dict, images: Path, client: dict | None = None) -> dict:
    check_unique(data)
    rows = {(s, int(r["id"])): normalize(r) for s, items in data.items() for r in items}
    ids = defaultdict(list)
    reasons = defaultdict(list)
    groups = group_images(images)
    for (slot, number), row in rows.items():
        ids[number].append(slot)
        key = f"{slot}:{number}"
        files = groups.get((slot, number), [])
        if not files:
            reasons["missing"].append(key)
        elif len(files) > 1:
            identical = len({sha256(p.read_bytes()).digest() for p in files}) == 1
            reasons["identical" if identical else "variants"].append(key)
        rule = source_rule(row["season"], row["internal_name"])
        if rule and (row["source_type"] != rule[0] or
                     row["name_cn_source"] and row["name_cn_source"] not in rule[1:]):
            reasons["source"].append(key)
        if client is not None:
            item = client.get((slot, number))
            if not item:
                reasons["unmatched"].append(key)
            elif any(row[k] != (item.get(k) or "") for k in ("season", "mesh", "icon")) or row["internal_name"] != item["name"]:
                reasons["metadata"].append(key)
    reasons["cross"] = [f"{s}:{i}" for i, slots in ids.items() if len(slots) > 1 for s in slots]
    reasons["orphans"] = [f"{s}:{i}" for s, i in sorted(groups.keys() - rows.keys())]
    candidates = []
    if client is not None:
        for slot, number in sorted(client.keys() - rows.keys()):
            item = client[slot, number]
            candidates.append(dict(slot=slot, id=number, internal_name=item["name"],
                                   season=item.get("season") or "", icon=item.get("icon") or "",
                                   conflict=bool(ids.get(number))))
    return {"records": len(rows), "unique_ids": len(ids), "issues": dict(reasons), "candidates": candidates}
