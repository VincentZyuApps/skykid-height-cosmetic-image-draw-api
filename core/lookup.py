"""按部位建立检索表。完整名和本体名只有唯一命中时才成为新别名。"""
from __future__ import annotations

import re
from collections import defaultdict
from urllib.parse import unquote

from .schema import PENDING
from .sources import SOURCES


def lookup_key(value: object) -> str:
    return unquote(str(value)).strip().lower()


def build_index(rows: list[dict]) -> dict[str, dict]:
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
    return index


# 存在正数空槽。光头、无面、无翼仍是有效装扮。
EMPTY_IDS = {
    "face": "3599986885", "feet": "1532093990", "hat": "1470462579",
    "horn": "3680499229", "neck": "3800884691", "prop": "2035109393",
}


def normalize_id(value: object) -> str | None:
    """仅接受完整的 signed32 或 unsigned32 十进制 ID，保留 -1 空槽语义。"""
    text = str(value).strip()
    if not re.fullmatch(r"-?[0-9]{1,10}", text):
        return None
    number = int(text)
    if not -(2**31) <= number < 2**32:
        return None
    return "0" if number == -1 else str(number & 0xffffffff)


def is_empty(slot: str, value: object) -> bool:
    key = normalize_id(value)
    return key is not None and (key == "0" or EMPTY_IDS.get(slot) == key)
