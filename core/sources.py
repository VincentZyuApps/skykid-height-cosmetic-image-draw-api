"""将按活动分组的来源文件编译为客户端原始键的精确索引。"""
import json

from .paths import SOURCE_FILE

SOURCE_TYPES = ("season", "event", "permanent", "collab", "other")


def index_sources(groups: dict) -> dict[str, list[str]]:
    result = {}
    for group, spec in groups.items():
        kind, title = spec["type"], spec["display_cn"]
        words, keys = spec["keywords_cn"], spec["keys"]
        if (kind not in SOURCE_TYPES or not isinstance(title, str) or not title.strip()
                or not isinstance(words, list) or not isinstance(keys, list) or not keys
                or not all(isinstance(w, str) and w.strip() for w in words + keys)
                or title not in words or len(words) != len(set(words))):
            raise ValueError(f"来源组不合法：{group}")
        for key in keys:
            if key in result:
                raise ValueError(f"来源键重复：{key}")
            result[key] = [kind, title, *(w for w in words if w != title)]
    return result


GROUPS = json.loads(SOURCE_FILE.read_bytes())
SOURCES = index_sources(GROUPS)

ELDER_HAIR = {f"CharSkyKid_Hair_Elder{region}" for region in
              ("Dawn", "Day", "Rain", "Bro", "Sis", "Dusk", "Night")}


def source_rule(season: str, internal_name: str = "") -> list[str] | None:
    if not season and internal_name in ELDER_HAIR:
        return ["permanent", "常驻"]
    return SOURCES.get(season)
