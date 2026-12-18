"""按部位建立检索表。完整名和本体名只有唯一命中时才成为新别名。"""
from __future__ import annotations

from collections import defaultdict
from urllib.parse import unquote

from .schema import PENDING, SOURCES


def lookup_key(value: object) -> str:
    return unquote(str(value)).strip().lower()


def build_index(rows: list[dict], legacy: dict[str, int] | None = None) -> dict[str, dict]:
    by_id = {str(row["id"]): row for row in rows}
    index = dict(by_id)
    names = defaultdict(list)
    bodies = defaultdict(list)
    aliases = defaultdict(list)
    for row in rows:
        for field in ("internal_name", "name_en_camel", "name_en"):
            key = lookup_key(row.get(field) or "")
            if key:
                index.setdefault(key, row)
        name = lookup_key(row.get("name_cn") or "")
        if name and "name_en_camel" not in row:
            index.setdefault(name, row)  # 七字段库保留原来的首次命中
        elif name and name != PENDING:
            names[name].append(row)
        body = lookup_key(row.get("name_cn_self") or "")
        if body and body != PENDING:
            bodies[body].append(row)
            prefix = row.get("name_cn_source")
            rule = SOURCES.get(row.get("season"))
            if prefix == "万圣节" and row.get("source_type") == "event":
                rule = SOURCES["mischief_"]
            if rule and rule[0] == row.get("source_type") and prefix in rule[1:]:
                for alias in rule[1:]:
                    if alias != prefix:
                        aliases[lookup_key(alias) + body].append(row)
    for key, matches in names.items():
        if len(matches) == 1:
            index.setdefault(key, matches[0])
    for key, matches in bodies.items():
        if len(matches) == 1 and key not in names:
            index.setdefault(key, matches[0])
    for key, matches in aliases.items():
        if len(matches) == 1 and key not in names and key not in bodies:
            index.setdefault(key, matches[0])
    for key, item_id in (legacy or {}).items():
        target = by_id.get(str(item_id))
        if target and "name_en_camel" in target and key not in by_id:
            index[key] = target
    return index


def choose_image(paths: list, preferred_name: str | None):
    """保留历史选图次序，避免改中文名时换图。"""
    if not paths:
        return None
    formal = [p for p in paths if PENDING not in p.name]
    if preferred_name and preferred_name != PENDING:
        for path in formal:
            if preferred_name in path.name:
                return path
    return min(formal or paths, key=lambda p: p.name.lower())
