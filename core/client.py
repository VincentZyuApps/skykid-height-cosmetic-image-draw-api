"""OutfitDefs 的部位与数字 ID 索引，供 CLI、校对台与桌面端共用。"""
from __future__ import annotations

from collections import defaultdict

from .schema import SLOTS


def fnv1a_32(text: str) -> int:
    h = 2166136261
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def index_outfits(outfits: list[dict]) -> dict[tuple[str, int], dict]:
    result = {}
    for item in outfits:
        slot, name = item.get("type"), item.get("name")
        if slot not in SLOTS or not name:
            continue
        key = (slot, fnv1a_32(name))
        if key in result and result[key] != item:
            raise ValueError(f"同部位客户端 ID 冲突：{key}")
        result[key] = item
    return result


def cross_slot_matches(client: dict, existing: dict) -> dict[tuple[str, int], dict]:
    """仅标记可核实的历史重复记录，不能仅按数字 ID 跨部位合并。"""
    owners = defaultdict(list)
    for (slot, item_id), item in client.items():
        owners[item_id].append(item)
    matches = {}
    for slot, rows in existing.items():
        for row in rows:
            item_id = int(row["id"])
            if (slot, item_id) in client or len(owners[item_id]) != 1:
                continue
            item = owners[item_id][0]
            if row.get("internal_name") == item["name"]:
                matches[slot, item_id] = item
    return matches
