"""只在显式写入时构建新版记录。读取旧库不根据季节猜测显示名。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SLOTS = ("body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing")
PENDING = "【待标】"
SOURCE_TYPES = ("season", "event", "permanent", "collab", "other")
FIELDS = ("id", "name_cn", "name_cn_source", "name_cn_self", "name_en_camel",
          "internal_name", "icon", "mesh", "season", "source_type")
NEW_KEYS = {"name_cn_source", "name_cn_self", "name_en_camel", "source_type"}
LEGACY_FIELDS = (set(FIELDS) - NEW_KEYS) | {"name_en"}
SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))


def compact_name(internal: str) -> str:
    if not isinstance(internal, str):
        raise ValueError("internal_name 必须是字符串")
    return internal.replace("_", "")


ELDER_HAIR = {f"CharSkyKid_Hair_Elder{region}" for region in
              ("Dawn", "Day", "Rain", "Bro", "Sis", "Dusk", "Night")}


def source_rule(season: str, internal_name: str = "") -> list[str] | None:
    if not season and internal_name in ELDER_HAIR:
        return ["permanent", "常驻"]
    return SOURCES.get(season)


def suggest_parts(name: str, season: str, internal_name: str = "") -> tuple[str, str, str]:
    """只对精确命中的客户端键提议来源，既有前缀优先，待标只记归属。"""
    rule = source_rule(season, internal_name)
    if not rule:
        return "other", "", name
    kind, prefix, *aliases = rule
    if name == PENDING:
        return kind, "", name
    for candidate in sorted([prefix, *aliases], key=len, reverse=True):
        if name.startswith(candidate):
            if name == candidate:
                return kind, "", name
            return kind, candidate, name[len(candidate):]
    return kind, prefix, name


def validate_parts(kind: str, source: str, body: str) -> None:
    if kind not in SOURCE_TYPES or not isinstance(source, str) or not isinstance(body, str) or not body.strip():
        raise ValueError(f"无效的来源类别或本体名：{kind!r} / {source!r} / {body!r}")
    if source and (kind == "other" or body == PENDING or body.startswith(source)):
        raise ValueError("有显示前缀时须指定来源类别，且本体不能待标或重复前缀")


def build_record(raw: dict[str, Any], kind: str, source: str, body: str) -> dict[str, Any]:
    """合成两个只读字段。保留原始元数据与未识别的扩展字段。"""
    if kind == "":  # 兼容早期草稿及历史迁移规则，写出时统一用 other。
        kind = "other"
    validate_parts(kind, source, body)
    internal = raw.get("internal_name", "")
    camel = compact_name(internal)
    if raw.get("name_en") not in (None, "", camel, f"UnknownOutfit{raw['id']}"):
        raise ValueError(f"{raw['id']} 的旧 name_en 包含自定义文本，请先单独保存并核对")
    record = {
        "id": raw["id"],
        "name_cn": source + body,
        "name_cn_source": source,
        "name_cn_self": body,
        "name_en_camel": camel,
        "internal_name": internal,
        "icon": raw.get("icon", ""),
        "mesh": raw.get("mesh", ""),
        "season": raw.get("season", ""),
        "source_type": kind,
    }
    record.update((k, v) for k, v in raw.items() if k not in record and k != "name_en")
    return record


def normalize(row: dict[str, Any]) -> dict[str, Any]:
    """旧记录无损升级，新记录完整校验。拒绝混写和不完整的派生字段。"""
    if not NEW_KEYS.intersection(row):
        return build_record(row, "other", "", row.get("name_cn") or row.get("name") or PENDING)
    if "name_en" in row or not set(FIELDS).issubset(row):
        raise ValueError(f"{row.get('id')} 混用新旧结构或缺少必要字段")
    if row["source_type"] == "":
        row = {**row, "source_type": "other"}
    rebuilt = build_record(row, row["source_type"], row["name_cn_source"], row["name_cn_self"])
    if rebuilt != row:
        raise ValueError(f"{row['id']} 的整名或紧凑标识与原字段不一致")
    return rebuilt


def check_unique(data: dict[str, list[dict]]) -> None:
    if not isinstance(data, dict):
        raise ValueError("装扮库必须按部位分组")
    for slot, rows in data.items():
        if not isinstance(rows, list) or any(
            not isinstance(row, dict) or not str(row.get("id", "")).isdigit() for row in rows
        ):
            raise ValueError(f"{slot} 的条目或 ID 无效")
        if len({str(row["id"]) for row in rows}) != len(rows):
            raise ValueError(f"{slot} 数据无效或部位内有重复 ID")
