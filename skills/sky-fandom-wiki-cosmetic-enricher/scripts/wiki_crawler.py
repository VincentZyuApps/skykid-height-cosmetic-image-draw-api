"""
wiki_crawler.py
光遇 Fandom Wiki (MediaWiki API) 资讯爬虫模块
支持读取本机 HTTP 代理 (http://127.0.0.1:7890) 与本地持久化 JSON 缓存
"""
from __future__ import annotations
import json
import os
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

API_ENDPOINT = "https://sky-children-of-the-light.fandom.com/api.php"
CACHE_DIR = Path(__file__).resolve().parent.parent / "resources" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# 默认代理配置
PROXIES = {
    "http://": "http://127.0.0.1:7890",
    "https://": "http://127.0.0.1:7890",
}


class FandomWikiCrawler:
    """Fandom MediaWiki API 爬虫客户端"""

    def __init__(self, use_proxy: bool = True):
        self.use_proxy = use_proxy
        self.client_kwargs = {
            "timeout": 20.0,
            "headers": {
                "User-Agent": "SkyKidCosmeticEnricher/1.0 (https://github.com/VincentZyu233/skykid-height-cosmetic-image-draw-api)",
                "Accept": "application/json",
            },
        }
        if self.use_proxy:
            self.client_kwargs["proxy"] = "http://127.0.0.1:7890"

    def _get_cache_path(self, cache_key: str) -> Path:
        safe_name = urllib.parse.quote_plus(cache_key) + ".json"
        return CACHE_DIR / safe_name

    def fetch_api(self, params: Dict[str, Any], cache_key: Optional[str] = None) -> Dict[str, Any]:
        """发起 MediaWiki API 查询，带本地缓存"""
        if cache_key:
            cache_file = self._get_cache_path(cache_key)
            if cache_file.is_file():
                try:
                    return json.loads(cache_file.read_text(encoding="utf-8"))
                except Exception:
                    pass

        params["format"] = "json"
        try:
            with httpx.Client(**self.client_kwargs) as client:
                resp = client.get(API_ENDPOINT, params=params)
                resp.raise_for_status()
                data = resp.json()
                if cache_key:
                    cache_file = self._get_cache_path(cache_key)
                    cache_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                return data
        except Exception as e:
            # 代理不通时降级直连重试一次
            if self.use_proxy:
                try:
                    kwargs_no_proxy = dict(self.client_kwargs)
                    kwargs_no_proxy.pop("proxy", None)
                    with httpx.Client(**kwargs_no_proxy) as client:
                        resp = client.get(API_ENDPOINT, params=params)
                        resp.raise_for_status()
                        data = resp.json()
                        if cache_key:
                            cache_file = self._get_cache_path(cache_key)
                            cache_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                        return data
                except Exception as inner_e:
                    print(f"[WikiCrawler] 请求失败: {e} (直连降级亦失败: {inner_e})")
            else:
                print(f"[WikiCrawler] 请求失败: {e}")
            return {}

    def get_category_members(self, category_name: str, limit: int = 50) -> List[Dict[str, Any]]:
        """获取指定分类下的页面列表 (如 Category:Cosmetics)"""
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": f"Category:{category_name}",
            "cmlimit": limit,
        }
        res = self.fetch_api(params, cache_key=f"cat_{category_name}")
        return res.get("query", {}).get("categorymembers", [])

    def parse_page_sections(self, page_title: str) -> Dict[str, Any]:
        """获取特定页面的分节与纯文本内容 (如 Season_of_Duets)"""
        params = {
            "action": "parse",
            "page": page_title,
            "prop": "sections|wikitext|parsewarnings",
        }
        return self.fetch_api(params, cache_key=f"page_{page_title}")


if __name__ == "__main__":
    crawler = FandomWikiCrawler()
    print("测试抓取 Fandom Wiki 分类...")
    items = crawler.get_category_members("Cosmetics", limit=10)
    print(f"成功获取 {len(items)} 条条目:")
    for it in items[:5]:
        print(f"  • {it.get('title')}")
