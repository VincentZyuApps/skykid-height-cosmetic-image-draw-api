"""抓取并解析网易藏宝阁《光·遇》game_auto_config.js 配置。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

CBG_CONFIG_URL = "https://cbg-sky.res.netease.com/js/game_auto_config.js"
DEFAULT_RESOURCE_PATH = (
    Path(__file__).resolve().parent.parent / "resources" / "game_auto_config.js"
)
DEFAULT_PROXY = "http://127.0.0.1:7890"
DEFAULT_TIMEOUT = 20.0


def parse_cbg_config(text: str) -> Dict[str, Any]:
    """从 `var CBG_GAME_CONFIG={...};` 中提取并解析 JSON 对象。"""
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("CBG config text does not contain a JSON object")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("CBG config root must be a JSON object")
    return data


class NeteaseCbgCrawler:
    def __init__(
        self,
        resource_path: Optional[Path] = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        use_proxy: bool = True,
        proxy: str = DEFAULT_PROXY,
    ) -> None:
        self.resource_path = Path(resource_path) if resource_path else DEFAULT_RESOURCE_PATH
        self.timeout = timeout
        self.use_proxy = use_proxy
        self.proxy = proxy

    def _request(self) -> httpx.Response:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; SkyCbgCosmeticEnricher/1.0)",
            "Accept": "application/javascript,text/javascript,*/*",
        }
        attempts: list[Dict[str, Any]] = []
        if self.use_proxy:
            attempts.append({"proxy": self.proxy})
        attempts.append({})

        last_error: Optional[Exception] = None
        for kwargs in attempts:
            try:
                with httpx.Client(
                    timeout=self.timeout,
                    headers=headers,
                    follow_redirects=True,
                    **kwargs,
                ) as client:
                    response = client.get(CBG_CONFIG_URL)
                    response.raise_for_status()
                    return response
            except Exception as exc:  # noqa: BLE001 - 依次尝试代理与直连
                last_error = exc
        raise RuntimeError(f"Failed to download CBG config: {last_error}") from last_error

    def fetch_text(self, *, update: bool = False) -> str:
        """默认读取本地持久化文件；update=True 时下载并覆盖本地文件。"""
        if not update and self.resource_path.exists():
            return self.resource_path.read_text(encoding="utf-8")

        response = self._request()
        text = response.text
        parse_cbg_config(text)
        self.resource_path.parent.mkdir(parents=True, exist_ok=True)
        self.resource_path.write_text(text, encoding="utf-8")
        return text

    def fetch_config(self, *, update: bool = False) -> Dict[str, Any]:
        return parse_cbg_config(self.fetch_text(update=update))


def summarize_config(config: Dict[str, Any]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for key, value in config.items():
        if isinstance(value, (dict, list)):
            summary[key] = len(value)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="抓取并解析藏宝阁光遇配置")
    parser.add_argument(
        "--update",
        action="store_true",
        help="从藏宝阁下载最新配置并覆盖 resources/game_auto_config.js",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="更新时跳过本地代理，直接连接",
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=None,
        help="自定义配置保存/读取路径",
    )
    args = parser.parse_args()

    crawler = NeteaseCbgCrawler(
        resource_path=args.path,
        use_proxy=not args.no_proxy,
    )
    config = crawler.fetch_config(update=args.update)
    action = "Updated" if args.update else "Loaded"
    print(f"{action}: {crawler.resource_path}")
    print(json.dumps(summarize_config(config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
