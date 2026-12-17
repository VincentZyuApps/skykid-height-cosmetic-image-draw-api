# 本文件负责从 Steam 客户端资源中提取装扮 ID 和元数据候选。
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cosmetic_core.schema import PENDING, SLOTS, compact_name, suggest_parts, validate_parts

OUTFIT_TYPES = list(SLOTS)
DEFAULT_CN_NAME = PENDING
PLACEHOLDER_ID = "2166136261"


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
    outfit_by_name = {str(item.get("name", "")): item for item in outfit_defs}

    collected: dict[tuple[str, str], dict[str, Any]] = {}
    for npc in npc_defs:
        outfit = npc.get("outfit")
        outfit_list = npc.get("outfitList")
        if not isinstance(outfit, dict) or not isinstance(outfit_list, dict):
            continue
        npc_name = str(npc.get("name", ""))
        for item_type in OUTFIT_TYPES:
            value = outfit.get(item_type)
            if not isinstance(value, dict) or value.get("id") is None:
                continue
            outfit_id = str(value.get("id"))
            if outfit_id == PLACEHOLDER_ID:
                continue
            key = (item_type, outfit_id)
            row = collected.setdefault(
                key,
                {
                    "type": item_type,
                    "id": outfit_id,
                    "internal_names": set(),
                    "icons": set(),
                    "meshes": set(),
                    "seasons": set(),
                    "localized_candidates": set(),
                    "npc_names": set(),
                },
            )
            row["npc_names"].add(npc_name)
            for internal_name in [str(item) for item in outfit_list.get(item_type, []) if item]:
                row["internal_names"].add(internal_name)
                outfit_def = outfit_by_name.get(internal_name, {})
                icon = str(outfit_def.get("icon", ""))
                mesh = str(outfit_def.get("mesh", ""))
                season = str(outfit_def.get("season", ""))
                if icon:
                    row["icons"].add(icon)
                if mesh:
                    row["meshes"].add(mesh)
                if season:
                    row["seasons"].add(season)
                row["localized_candidates"].update(find_localized_candidates(internal_name, icon, mesh, localized))

    result = []
    for row in collected.values():
        internal_name = first_value(row["internal_names"])
        result.append(
            OutfitRow(
                type=row["type"],
                id=row["id"],
                name_cn=DEFAULT_CN_NAME,
                name_en_camel=compact_name(internal_name),
                source_type=suggest_parts(PENDING, first_value(row["seasons"]))[0],
                internal_name=internal_name,
                icon=first_value(row["icons"]),
                mesh=first_value(row["meshes"]),
                season=first_value(row["seasons"]),
                localized_candidates=join_values(row["localized_candidates"]),
                npc_names=join_values(row["npc_names"]),
            )
        )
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
        if not key.startswith(("commerce_item_name_", "outfit_name_", "star_pin_", "consumable_name_")):
            continue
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


def first_value(values: set[str]) -> str:
    return sorted(value for value in values if value)[0] if values else ""


def join_values(values: set[str]) -> str:
    return " | ".join(sorted(value for value in values if value))


def rows_missing_from_existing(client_rows: list[OutfitRow], existing_rows: list[OutfitRow]) -> list[OutfitRow]:
    existing_keys = {(row.type, row.id) for row in existing_rows}
    return [row for row in client_rows if (row.type, row.id) not in existing_keys]


def count_by_type(rows: list[OutfitRow]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.type] += 1
    return dict(sorted(counts.items()))
