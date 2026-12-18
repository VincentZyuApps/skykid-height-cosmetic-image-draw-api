"""CLI 与开发工具共享的客户端差异计算。"""
from collections import defaultdict
from pathlib import Path

from .client import cross_slot_matches, index_outfits
from .localization import match_chinese_name
from .providers import create_asset_provider
from .schema import PENDING, build_record, check_unique, normalize, suggest_parts


def scan_changes(game_dir: Path, existing: dict, *, existing_only=False, apply_sources=False) -> tuple[dict, dict]:
    provider = create_asset_provider(game_dir)
    try:
        outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
        strings = {} if existing_only else provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")
    finally:
        provider.close()
    return compare(existing, outfits, strings, existing_only=existing_only, apply_sources=apply_sources)


def compare(existing: dict, outfits: list, strings: dict, *, existing_only=False, apply_sources=False) -> tuple[dict, dict]:
    """diff 和 sync 共用同一份候选。相同 ID 可以出现在不同部位。"""
    check_unique(existing)
    existing_slots = defaultdict(set)
    for slot, rows in existing.items():
        for row in rows:
            existing_slots[int(row["id"])].add(slot)
    client = index_outfits(outfits)
    duplicates = cross_slot_matches(client, existing)
    originals = {(s, int(r["id"])): r for s, rows in existing.items() for r in rows}
    suggestions, source_changes = [], []
    updated = {}
    recovered, special, added = [], [], defaultdict(list)
    normalized_sources = []
    for slot, entries in existing.items():
        updated[slot] = []
        for old in entries:
            row = normalize(old)
            if old.get("source_type") == "":
                normalized_sources.append({"slot": slot, "id": row["id"]})
            identity = (slot, int(row["id"]))
            match = client.pop(identity, None)
            recovery = not row["internal_name"] and match is not None
            proposed = None
            if recovery:
                row["internal_name"] = match["name"]
                for key in ("icon", "mesh", "season"):
                    row[key] = row[key] or match.get(key) or ""
                if row["source_type"] == "other" and row["season"] == (match.get("season") or ""):
                    kind, prefix, body = suggest_parts(row["name_cn_self"], row["season"], match["name"])
                    if kind != "other":
                        row["source_type"] = kind  # 默认保留手写整名，前缀需显式采纳
                        proposed = (kind, prefix, body)
                row = build_record(row, row["source_type"], row["name_cn_source"], row["name_cn_self"])
            elif not row["internal_name"]:
                special.append(identity)
            elif identity in duplicates and row["source_type"] == "other":
                item = duplicates[identity]
                owner = originals.get((item["type"], identity[1]))
                if (owner and owner.get("internal_name") == item["name"]
                        and row["season"] == owner.get("season") == (item.get("season") or "")
                        and owner.get("source_type") not in (None, "", "other")):
                    proposed = (owner["source_type"], "", row["name_cn_self"])
            if proposed:
                suggestion = build_record(row, *proposed)
                suggestions.append({"slot": slot, "row": suggestion})
                if apply_sources:
                    row = suggestion
            if recovery:
                recovered.append({"slot": slot, "row": row})
            if (old.get("source_type") or "other", old.get("name_cn")) != (row["source_type"], row["name_cn"]):
                source_changes.append({"slot": slot, "id": row["id"], "old": old.get("name_cn"),
                                       "new": row["name_cn"], "source_type": row["source_type"]})
            updated[slot].append(row)

    conflicts = []
    for (slot, item_id), item in client.items():
        name = item["name"]
        if item_id in existing_slots and slot not in existing_slots[item_id]:
            conflicts.append({"slot": slot, "id": item_id, "internal_name": name,
                              "existing_slots": sorted(existing_slots[item_id])})
            continue
        if existing_only:
            continue
        cn = match_chinese_name(name, strings) or PENDING
        season = item.get("season") or ""
        raw = dict(id=item_id, internal_name=name, icon=item.get("icon") or "",
                   mesh=item.get("mesh") or "", season=season)
        row = build_record(raw, *suggest_parts(cn, season, name))
        updated.setdefault(slot, []).append(row)
        added[slot].append(row)
    check_unique(updated)
    summary = dict(total_client=len(outfits), total_existing=sum(map(len, existing.values())),
                   recoverable=len(recovered), special_legacy=len(special), total_new=sum(map(len, added.values())),
                   excluded_new=len(client) - len(conflicts) if existing_only else 0,
                   source_changes=len(source_changes), source_suggestions=len(suggestions),
                   slot_conflicts=len(conflicts), normalized_sources=len(normalized_sources))
    return updated, {"summary": summary, "new_items": dict(added),
                     "source_changes": source_changes, "source_suggestions": suggestions,
                     "recovered": recovered, "slot_conflicts": conflicts, "normalized_sources": normalized_sources}
