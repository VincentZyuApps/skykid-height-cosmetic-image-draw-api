"""整理藏宝阁配置中的装扮中文名、别名、季节、分类与图标信息。"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from cbg_crawler import CBG_CONFIG_URL, NeteaseCbgCrawler

SOURCE_CONFIDENCE = {
    "outfit_from_cbg.names": 0.95,
    "valuable_appearance_from_cbg.name": 0.92,
    "hot_appearance_from_cbg.name": 0.9,
    "filters.name_str": 0.88,
    "highlight_group_list.group": 0.65,
}

NAME_SOURCE_ORDER = [
    "outfit_from_cbg.names",
    "valuable_appearance_from_cbg.name",
    "hot_appearance_from_cbg.name",
    "filters.name_str",
    "highlight_group_list.group",
]


def _clean_name(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _normalize(value: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value.lower())


def _ensure_item(items: Dict[str, Dict[str, Any]], item_id: str) -> Dict[str, Any]:
    if item_id not in items:
        items[item_id] = {
            "sources": {},
        }
    return items[item_id]


def _add_source_names(item: Dict[str, Any], source: str, names: Iterable[Any]) -> None:
    cleaned: List[str] = []
    seen = set()
    for raw in names:
        name = _clean_name(raw)
        if not name:
            continue
        key = _normalize(name)
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(name)
    if cleaned:
        existing = item["sources"].get(source, [])
        existing_seen = {_normalize(name) for name in existing}
        for name in cleaned:
            if _normalize(name) not in existing_seen:
                existing.append(name)
                existing_seen.add(_normalize(name))
        item["sources"][source] = existing


class CbgMatcher:
    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        *,
        crawler: Optional[NeteaseCbgCrawler] = None,
        update: bool = False,
    ) -> None:
        self.crawler = crawler or NeteaseCbgCrawler()
        self.config = config if config is not None else self.crawler.fetch_config(update=update)
        self.items = self._build_index()
        self._by_id = {item_id.lower(): item_id for item_id in self.items}
        self._by_normalized_id = {_normalize(item_id): item_id for item_id in self.items}

    def _build_index(self) -> Dict[str, Dict[str, Any]]:
        items: Dict[str, Dict[str, Any]] = {}
        season_names = {
            str(season.get("id")): _clean_name(season.get("name"))
            for season in self.config.get("seasons", [])
            if isinstance(season, dict) and season.get("id")
        }

        for field in ("outfit_config", "outfits"):
            mapping = self.config.get(field, {})
            if isinstance(mapping, dict):
                mapping = mapping.values()
            for entry in mapping:
                if not isinstance(entry, dict) or not entry.get("id"):
                    continue
                item = _ensure_item(items, str(entry["id"]))
                for key in ("tag", "sub_tag", "season"):
                    value = entry.get(key)
                    if value not in (None, "") and item.get(key) in (None, ""):
                        item[key] = str(value)

        for item_id, icon in self.config.get("display_content", {}).items():
            item = _ensure_item(items, str(item_id))
            if icon:
                item["icon"] = str(icon)

        for item_id, payload in self.config.get("outfit_from_cbg", {}).items():
            if not isinstance(payload, dict):
                continue
            item = _ensure_item(items, str(item_id))
            names = payload.get("names", [])
            if isinstance(names, str):
                names = [names]
            _add_source_names(item, "outfit_from_cbg.names", names)

        for item_id, payload in self.config.get("valuable_appearance_from_cbg", {}).items():
            if isinstance(payload, dict) and payload.get("name"):
                item = _ensure_item(items, str(item_id))
                item["valuable"] = True
                _add_source_names(item, "valuable_appearance_from_cbg.name", [payload["name"]])

        for entry in self.config.get("hot_appearance_from_cbg", []):
            if isinstance(entry, dict) and entry.get("id"):
                item = _ensure_item(items, str(entry["id"]))
                item["hot"] = True
                _add_source_names(item, "hot_appearance_from_cbg.name", [entry.get("name")])

        for entry in self.config.get("filters", []):
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            item = _ensure_item(items, str(entry["id"]))
            _add_source_names(item, "filters.name_str", [entry.get("name_str")])
            if entry.get("season") not in (None, "") and item.get("season") in (None, ""):
                item["season"] = str(entry["season"])
            if entry.get("highlight_group") not in (None, ""):
                item["highlight_group"] = str(entry["highlight_group"])

        for group in self.config.get("highlight_group_list", []):
            if not isinstance(group, dict):
                continue
            group_name = _clean_name(group.get("group"))
            for item_id in group.get("id", []) or []:
                item = _ensure_item(items, str(item_id))
                _add_source_names(item, "highlight_group_list.group", [group_name])

        iaps = self.config.get("iaps", [])
        if isinstance(iaps, dict):
            iaps = [
                {"id": item_id, **(payload if isinstance(payload, dict) else {"time": payload})}
                for item_id, payload in iaps.items()
            ]
        for entry in iaps:
            if (
                isinstance(entry, dict)
                and entry.get("id")
                and entry.get("time") not in (None, "")
            ):
                _ensure_item(items, str(entry["id"]))["iap_time"] = entry["time"]

        for item_id, item in items.items():
            season = item.get("season")
            if season and season in season_names:
                item["season_name"] = season_names[season]

        return items

    def _format_item(self, item_id: str) -> Dict[str, Any]:
        item = self.items[item_id]
        sources = item.get("sources", {})
        ordered_sources = []
        names: List[str] = []
        seen_names = set()
        max_confidence = 0.0
        for source in NAME_SOURCE_ORDER:
            source_names = sources.get(source, [])
            if not source_names:
                continue
            confidence = SOURCE_CONFIDENCE.get(source, 0.5)
            max_confidence = max(max_confidence, confidence)
            ordered_sources.append(
                {
                    "field": source,
                    "names": source_names,
                    "confidence": confidence,
                }
            )
            for name in source_names:
                key = _normalize(name)
                if key not in seen_names:
                    names.append(name)
                    seen_names.add(key)

        result: Dict[str, Any] = {
            "id": item_id,
            "names": names,
            "primary_name": names[0] if names else None,
            "confidence": max_confidence if names else 0.0,
            "sources": ordered_sources,
            "season": item.get("season"),
            "season_name": item.get("season_name"),
            "tag": item.get("tag"),
            "sub_tag": item.get("sub_tag"),
        }
        for key in ("icon", "iap_time", "highlight_group", "valuable", "hot"):
            if key in item:
                result[key] = item[key]
        return result

    def resolve(self, internal_name: str) -> Optional[Dict[str, Any]]:
        query = internal_name.strip()
        if not query:
            return None
        item_id = query if query in self.items else self._by_id.get(query.lower())
        if item_id is None:
            item_id = self._by_normalized_id.get(_normalize(query))
        return self._format_item(item_id) if item_id else None

    def search(self, keyword: str, limit: int = 20) -> List[Dict[str, Any]]:
        needle = _normalize(keyword)
        if not needle:
            return []
        exact: List[str] = []
        partial: List[str] = []
        for item_id, item in self.items.items():
            formatted = self._format_item(item_id)
            id_key = _normalize(item_id)
            name_keys = [_normalize(name) for name in formatted["names"]]
            if needle == id_key or needle in name_keys:
                exact.append(item_id)
            elif needle in id_key or any(needle in key for key in name_keys):
                partial.append(item_id)
        ordered = sorted(exact) + sorted(partial)
        return [self._format_item(item_id) for item_id in ordered[:limit]]

    def stats(self) -> Dict[str, Any]:
        formatted = [self._format_item(item_id) for item_id in self.items]
        named = [item for item in formatted if item["names"]]
        unnamed = [item["id"] for item in formatted if not item["names"]]
        source_counts: Dict[str, int] = {source: 0 for source in NAME_SOURCE_ORDER}
        for item in self.items.values():
            for source, names in item.get("sources", {}).items():
                if names:
                    source_counts[source] = source_counts.get(source, 0) + 1
        return {
            "resource_url": CBG_CONFIG_URL,
            "total_ids": len(self.items),
            "named_ids": len(named),
            "unnamed_ids": len(unnamed),
            "source_counts": source_counts,
            "section_counts": {
                key: len(value)
                for key, value in self.config.items()
                if isinstance(value, (dict, list))
            },
        }


def _print_item(item: Dict[str, Any]) -> None:
    print(f"ID: {item['id']}")
    if item["names"]:
        print(f"推荐中文名: {item['primary_name']}")
        if len(item["names"]) > 1:
            print(f"全部候选名: {' / '.join(item['names'])}")
        print(f"置信度: {round(item['confidence'] * 100)}%")
    else:
        print("中文名: 藏宝阁配置中无中文名来源")
    season = item.get("season") or "N/A"
    season_name = item.get("season_name")
    if season_name:
        print(f"季节: {season_name} ({season})")
    else:
        print(f"季节: {season}")
    print(f"分类: tag={item.get('tag') or 'N/A'}, sub_tag={item.get('sub_tag') or 'N/A'}")
    print(f"图标文件: {item.get('icon') or 'N/A'}")
    if item.get("iap_time"):
        print(f"IAP 时间: {item['iap_time']}")
    if item.get("sources"):
        print("名称来源:")
        for source in item["sources"]:
            names = " / ".join(source["names"])
            print(
                f"  - {source['field']} (置信度 {round(source['confidence'] * 100)}%): {names}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="查询藏宝阁光遇装扮中文名与元数据")
    parser.add_argument("query", nargs="?", help="装扮内部 ID")
    parser.add_argument("--search", help="按内部 ID 或中文名片段搜索")
    parser.add_argument("--limit", type=int, default=20, help="搜索结果上限")
    parser.add_argument("--stats", action="store_true", help="输出本地配置统计")
    parser.add_argument(
        "--update",
        action="store_true",
        help="先从藏宝阁下载最新配置并覆盖 resources/game_auto_config.js",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="更新时跳过本地代理，直接连接",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    parser.add_argument(
        "--resource-path",
        type=Path,
        default=None,
        help="自定义本地配置文件路径",
    )
    args = parser.parse_args()

    crawler = NeteaseCbgCrawler(
        resource_path=args.resource_path,
        use_proxy=not args.no_proxy,
    )
    matcher = CbgMatcher(crawler=crawler, update=args.update)

    if args.stats:
        result: Any = matcher.stats()
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"数据源: {result['resource_url']}")
            print(f"本地文件: {crawler.resource_path}")
            print(f"总 ID 数: {result['total_ids']}")
            print(f"有中文名: {result['named_ids']}")
            print(f"无中文名来源: {result['unnamed_ids']}")
            print("名称来源覆盖:")
            for source, count in result["source_counts"].items():
                print(f"  - {source}: {count}")
            print("字段条目数:")
            for key, count in result["section_counts"].items():
                print(f"  - {key}: {count}")
        return

    if args.search is not None:
        matches = matcher.search(args.search, limit=args.limit)
        if args.json:
            print(json.dumps(matches, ensure_ascii=False, indent=2))
            return
        if not matches:
            print(f"未在藏宝阁配置中找到匹配项: {args.search}")
            return
        print(f"找到 {len(matches)} 条匹配:")
        for index, item in enumerate(matches):
            if index:
                print("-" * 40)
            _print_item(item)
        return

    if not args.query:
        parser.error("请提供装扮内部 ID，或使用 --search / --stats")

    item = matcher.resolve(args.query)
    if args.json:
        print(json.dumps(item, ensure_ascii=False, indent=2))
        return
    if not item:
        print(f"未在藏宝阁配置中找到: {args.query}")
        return
    _print_item(item)


if __name__ == "__main__":
    main()
