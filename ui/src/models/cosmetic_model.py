# 本文件负责从 Steam 客户端资源中提取装扮 ID 和元数据候选。
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cosmetic_core.client import index_outfits
from cosmetic_core.schema import PENDING, SLOTS, compact_name, suggest_parts, validate_parts

OUTFIT_TYPES = list(SLOTS)
DEFAULT_CN_NAME = PENDING


@dataclass
class OutfitRow:
    type: str
    id: str
    name_cn: str
    name_en_camel: str
    internal_name: str
    icon: str = ""
    mesh: str = ""
    season: str = ""
    localized_candidates: str = ""
    npc_names: str = ""
    name_cn_source: str = ""
    name_cn_self: str = ""
    source_type: str = "other"
    legacy: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.name_en_camel = compact_name(self.internal_name)
        self.set_parts(self.source_type, self.name_cn_source, self.name_cn_self or self.name_cn or PENDING)

    def set_parts(self, kind: str, source: str, body: str) -> None:
        validate_parts(kind, source, body)
        self.source_type = kind
        self.name_cn_source = source
        self.name_cn_self = body
        self.name_cn = source + body


def extract_client_rows(sky_dir: Path) -> list[OutfitRow]:
    resources_dir = sky_dir / "data" / "assets" / "initial" / "Data" / "Resources"
    npc_defs = read_json_list(resources_dir / "NpcDefs.json")
    outfit_defs = read_json_list(resources_dir / "OutfitDefs.json")
    localized = parse_strings(sky_dir / "data" / "Strings" / "zh-Hans.lproj" / "Localizable.strings")
    # 装扮不一定由 NPC 穿戴。NPC 只补充显示线索，不能决定装扮 ID 和部位。
    npc_names = defaultdict(set)
    for npc in npc_defs:
        for names in (npc.get("outfitList") or {}).values():
            for name in names or []:
                if isinstance(name, str) and npc.get("name"):
                    npc_names[name].add(npc["name"])
    localized = {k: v for k, v in localized.items()
                 if k.startswith(("commerce_item_name_", "outfit_name_", "star_pin_", "consumable_name_"))}
    result = []
    for (slot, item_id), item in index_outfits(outfit_defs).items():
        name = item["name"]
        icon = item.get("icon") or ""
        mesh = item.get("mesh") or ""
        season = item.get("season") or ""
        result.append(OutfitRow(
            type=slot, id=str(item_id), name_cn=PENDING, name_en_camel=compact_name(name),
            source_type=suggest_parts(PENDING, season, name)[0],
            internal_name=name, icon=icon, mesh=mesh, season=season,
            localized_candidates=join_values(find_localized_candidates(name, icon, mesh, localized)),
            npc_names=join_values(npc_names[name]),
        ))
    result.sort(key=lambda item: (item.type, int(item.id) if item.id.isdigit() else 0))
    return result


def read_json_list(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, list):
        raise TypeError(f"Expected JSON array in {path}, got {type(data).__name__}")
    return [item for item in data if isinstance(item, dict)]


def parse_strings(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    line_re = re.compile(r'^\s*"(?P<key>(?:\\.|[^"\\])*)"\s*=\s*"(?P<value>(?:\\.|[^"\\])*)"\s*;\s*$')
    result = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = line_re.match(line)
        if not match:
            continue
        key = unescape_string(match.group("key"))
        value = strip_markup(unescape_string(match.group("value")))
        if key and value:
            result[key] = value
    return result


def unescape_string(value: str) -> str:
    return value.replace(r"\\", "\\").replace(r"\"", '"').replace(r"\n", "\n").replace(r"\t", "\t")


def strip_markup(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"\{\{\d+\}\}", "", value)
    return " ".join(value.split())


def find_localized_candidates(internal_name: str, icon: str, mesh: str, localized: dict[str, str]) -> set[str]:
    tokens = candidate_tokens(internal_name) | candidate_tokens(icon) | candidate_tokens(mesh)
    if not tokens:
        return set()
    result = set()
    for key, value in localized.items():
        lower_key = key.lower()
        if any(token in lower_key for token in tokens) and 1 <= len(value) <= 40:
            result.add(value)
    return result


def candidate_tokens(*values: str) -> set[str]:
    tokens = set()
    for value in values:
        for token in re.findall(r"[A-Za-z][A-Za-z0-9]+", value):
            token = token.lower()
            token = re.sub(r"^(charskykid|uioutfit|outfit|body|face|feet|hair|hat|horn|mask|neck|prop|wing|cape)", "", token)
            token = re.sub(r"\d+$", "", token)
            if len(token) >= 5:
                tokens.add(token)
    return tokens


def join_values(values: set[str]) -> str:
    return " | ".join(sorted(value for value in values if value))


def rows_missing_from_existing(client_rows: list[OutfitRow], existing_rows: list[OutfitRow]) -> list[OutfitRow]:
    # 与 CLI 一致，已有其他部位使用同一数字 ID 时不自动新增。
    existing_ids = {row.id for row in existing_rows}
    return [row for row in client_rows if row.id not in existing_ids]


def count_by_type(rows: list[OutfitRow]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.type] += 1
    return dict(sorted(counts.items()))
