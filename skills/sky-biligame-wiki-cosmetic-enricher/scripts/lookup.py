"""Read-only evidence lookup for the Chinese Sky BWIKI and the local catalog."""
from __future__ import annotations

import argparse
from collections import defaultdict
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote

import requests

SITE = "https://wiki.biligame.com/sky/"
ROOT = Path(__file__).resolve().parents[3]
GALLERIES = ["模板:" + kind for kind in ("服装", "面具", "发型", "斗篷", "背饰")]
# Templates often contain commented-out examples of *all* equipment types.
COMMENT = re.compile(r"<!--.*?-->", re.S)
FIELD = re.compile(
    r"^\s*\|\s*(名称|所属|所属季节|节日名称|季节名|先祖中文名|先祖英文名|"
    r"详细公告|原文地址|开启时间|首次上架时间|物品|季卡物品|类型)\s*=\s*(.*)"
)


def link(title: str) -> str:
    return SITE + quote(title.replace(" ", "_"), safe="/:")


def plain(line: str) -> str:
    line = re.sub(r"<[^>]*>", " ", line)
    line = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)]]", r"\1", line)
    return " ".join(html.unescape(line).split())


def query(session, **params):
    response = session.get(SITE + "api.php", params=dict(
        action="query", format="json", formatversion=2, **params
    ), timeout=(5, 20), allow_redirects=False)
    if response.status_code != 200:
        raise ValueError(f"BWIKI HTTP {response.status_code}，请稍后重试或手动查看页面")
    try:
        data = response.json()
    except ValueError as exc:
        raise ValueError("BWIKI 返回非 JSON 内容，无法判断是否收录") from exc
    if not isinstance(data, dict) or not isinstance(data.get("query"), dict):
        raise ValueError(f"BWIKI 请求失败：{str(data)[:240]}")
    return data["query"]


def search(session, term: str, limit: int) -> list[dict]:
    result = query(session, list="search", srnamespace=0, srsearch=term,
                   srprop="snippet", srlimit=limit)
    return [{"title": hit["title"], "url": link(hit["title"]),
             "snippet": plain(hit.get("snippet", ""))[:220]} for hit in result["search"]]


def contains(text: str, terms: list[str]) -> bool:
    return any(term.casefold() in text.casefold() for term in terms)


def gallery(text: str, terms: list[str]) -> dict:
    """BWIKI stores the wardrobe in five templates. Preserve CN/INT visibility."""
    entries = []
    for line in COMMENT.sub("", text).splitlines():
        if "box-icon3" not in line or not contains(line, terms):
            continue
        icon = re.search(r"\[\[(?:文件|File):UI-([^-|]+)-([^|]+?)\.png\|([^\]]*)]]", line, re.I)
        if not icon:
            continue
        scope = re.search(r'class="box-icon3[^"]*?\b(CN|INT)\b', line)
        target = re.search(r"(?:^|\|)link=([^|]*)", icon[3])
        entries.append(dict(kind=icon[1], label=icon[2], target=target[1] if target else "",
                            region=scope[1] if scope else None))
    # Keep labels such as [[文件:UI-发型-…|link=…]] in hidden examples.
    notes = [re.sub(r"<[^>]*>", "", line).strip() for block in COMMENT.findall(text)
             for line in block[4:-3].splitlines() if contains(line, terms)]
    return {"entries": entries, "hidden_notes_only": notes}


def extract(text: str, terms: list[str]) -> dict:
    """Read literal template fields, gallery labels, exchange nodes and cited lines."""
    fields, displays, nodes, excerpts = [], [], [], []
    section = ""
    for line in COMMENT.sub("", text).splitlines():
        if heading := re.fullmatch(r"={2,}\s*([^=]+?)\s*={2,}", line.strip()):
            section = plain(heading[1])
        if match := FIELD.match(line):
            value = plain(match[2])
            if value:
                fields.append({"section": section, "key": match[1], "value": value})
        for name, kind in re.findall(r"\{\{展示图\|物品\|([^|{}]+)\|([^|{}]+)}}", line):
            displays.append({"label": name, "kind": kind})
        # UI-部位-物品-无框;;货币;价格 is common on event pages, unlike generic spirit nodes.
        for kind, name, currency, price in re.findall(
            r"UI-([^-|;{}]+)-([^|;{}]+?)-无框;;([^;|{}]+);(\d+)", line
        ):
            nodes.append(dict(kind=kind, label=name, currency=currency, price=int(price)))
        if contains(line, terms):
            content = plain(line)
            if content:
                excerpts.append({"section": section, "text": content})
    return dict(fields=fields, displays=displays, exchanges=nodes, excerpts=excerpts)


def pages(session, titles: list[str], terms: list[str], *, as_gallery=False) -> dict:
    if any(not t.strip() or "|" in t for t in titles) or not 1 <= len(titles) <= 20:
        raise ValueError("请提供 1 至 20 个独立的页面标题")
    result = query(session, titles="|".join(dict.fromkeys(titles)), redirects=1,
                   prop="revisions", rvprop="content|ids", rvslots="main")
    records = []
    for page in result["pages"]:
        title = page["title"]
        record = dict(title=title, url=link(title))
        records.append(record)
        if page.get("missing") or page.get("invalid"):
            record["status"] = "invalid" if page.get("invalid") else "missing"
            continue
        rev = page["revisions"][0]
        parse = gallery if as_gallery else extract
        record.update(status="ok", revision=rev["revid"],
                      **parse(rev["slots"]["main"]["content"], terms))
    return dict(redirects=result.get("redirects", []), pages=records)


def inspect_items(keys: list[str], game: Path | None, terms: list[str] | None = None) -> dict:
    """Keep the slot in every ID lookup, including NPC equipment."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from core.client import index_outfits
    from core.paths import CATALOG
    from core.providers import create_asset_provider
    from core.sources import source_rule

    catalog = json.loads(CATALOG.read_bytes())
    rows = {(s, int(r["id"])): r for s, entries in catalog.items() for r in entries}
    worn = defaultdict(list)
    client = {}
    props = {}
    if game:
        provider = create_asset_provider(game)
        try:
            outfits = provider.read_json("Data/Resources/OutfitDefs.json")
            npcs = provider.read_json("Data/Resources/NpcDefs.json")
            if not outfits or npcs is None:
                raise ValueError("未读取到 OutfitDefs 或 NpcDefs，请检查游戏目录")
            client = index_outfits(outfits)
            strings = provider.read_strings("Strings/zh-Hans.lproj/Localizable.strings")
            if any(key.startswith("prop:") for key in keys):
                props = {p["outfit_name"]: p for p in
                         provider.read_json("Data/Resources/PlaceableDefs.json") or []
                         if p.get("outfit_name")}
        finally:
            provider.close()
        for npc in npcs:
            for slot, part in (npc.get("outfit") or {}).items():
                if slot in catalog and isinstance(part, dict) and "id" in part:
                    name = npc.get("name", "")
                    worn[slot, int(part["id"])].append({
                        "npc": name, "name_cn": strings.get("name_" + name),
                        "pool": npc.get("npc_pool")
                    })
    records = []
    for key in dict.fromkeys(keys):
        slot, _, value = key.partition(":")
        if slot not in catalog or not re.fullmatch("[0-9]+", value):
            raise ValueError(f"装扮应为部位:十进制ID，收到 {key!r}")
        item_id = int(value)
        row = rows.get((slot, item_id))
        item = client.get((slot, item_id))
        if not row and not item:
            raise ValueError(f"没有精确匹配 {key}，请核对部位与 ID")
        internal = item["name"] if item else row["internal_name"]
        season = (item if item else row).get("season") or ""
        record = dict(key=key, internal_name=internal, season=season,
                      source_hint=source_rule(season, internal) if not game or item else None,
                      current_name=row["name_cn"] if row else None,
                      other_slots={s: r["name_cn"] for (s, i), r in rows.items()
                                   if i == item_id and s != slot})
        if game:
            traits = ("mesh", "icon", "elder_realm", "hp", "invincibilityTime", "isSkyKid")
            record.update(client_match=bool(item and (not row or not row["internal_name"]
                                                      or row["internal_name"] == internal)),
                          client_slots=[s for s, i in client if i == item_id],
                          traits={k: item[k] for k in traits if item and k in item},
                          npc_matches=worn[slot, item_id])
            if slot == "prop" and item and internal in props:
                record["placeable"] = {k: props[internal].get(k) for k in
                                       ("name", "category", "volume_type")}
        records.append(record)
    result = {"items": records}
    if game and terms:
        result["localization_hints"] = {
            key: text for key, text in strings.items()
            if contains(key + " " + text, terms)
        }
    return result


def main():
    parser = argparse.ArgumentParser(description="只读核对光遇 BWIKI 和本地装扮，输出 JSON")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--search", metavar="关键词", help="搜索正文和标题")
    modes.add_argument("--page", nargs="+", metavar="标题", help="批量读取页面及物品字段")
    modes.add_argument("--gallery", nargs="+", metavar="词", help="在五种装扮图鉴模板中检索")
    modes.add_argument("--item", nargs="+", metavar="部位:ID", help="只查本地库，不联网")
    parser.add_argument("--game-dir", type=Path, help="配合 --item 核对客户端和 NPC 穿戴")
    parser.add_argument("--match", nargs="+", default=[], help="在页面或客户端本地化中查找任一关键词")
    parser.add_argument("--limit", type=int, default=8, help="搜索结果上限，1–20")
    args = parser.parse_args()
    if (not 1 <= args.limit <= 20 or (args.match and not (args.page or args.game_dir))
            or (args.game_dir and not args.item)):
        parser.error("请核对参数范围和查询模式")
    try:
        if args.item:
            result = inspect_items(args.item, args.game_dir, args.match)
        else:
            with requests.Session() as session:
                session.headers["User-Agent"] = "SkyKidCosmeticEnricher/1.0 (read-only BWIKI lookup)"
                if args.gallery:
                    result = pages(session, GALLERIES, args.gallery, as_gallery=True)
                elif args.page:
                    result = pages(session, args.page, args.match)
                else:
                    result = search(session, args.search, args.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, IndexError, TypeError, requests.RequestException) as exc:
        parser.exit(1, f"查询失败：{exc}\n")


if __name__ == "__main__":
    main()
