"""
wiki_matcher.py
将客户端内部名称 (internal_name) 与 Wiki 资讯、先祖、词典对齐的匹配器
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

RESOURCE_DIR = Path(__file__).resolve().parent.parent / "resources"


class WikiMatcher:
    def __init__(self):
        self.seasons_data: Dict[str, Any] = {}
        seasons_path = RESOURCE_DIR / "seasons.json"
        if seasons_path.is_file():
            self.seasons_data = json.loads(seasons_path.read_text(encoding="utf-8"))

    def match_season_info(self, internal_name: str) -> Optional[Dict[str, Any]]:
        """根据 internal_name 中的 APxx 识别所属赛季"""
        lower = internal_name.lower()
        match = re.search(r"ap(\d{2})", lower)
        if match:
            ap_key = f"ap{match.group(1)}"
            if ap_key in self.seasons_data:
                return {
                    "ap_code": ap_key,
                    **self.seasons_data[ap_key],
                }
        return None

    def suggest_wiki_page(self, internal_name: str) -> Optional[str]:
        """推测对应 Fandom Wiki 页面名称"""
        season_info = self.match_season_info(internal_name)
        if season_info:
            en_name = season_info.get("name_en", "")
            return en_name.replace(" ", "_")

        lower = internal_name.lower()
        if "sunlight" in lower:
            return "Days_of_Sunlight"
        elif "mischief" in lower:
            return "Days_of_Mischief"
        elif "fortune" in lower:
            return "Days_of_Fortune"
        elif "feast" in lower:
            return "Days_of_Feast"
        elif "color" in lower or "rainbow" in lower:
            return "Days_of_Color"
        elif "bloom" in lower:
            return "Days_of_Bloom"
        elif "moonlight" in lower:
            return "Days_of_Moonlight"
        elif "anniv" in lower:
            return "Sky_Anniversary"
        return None


if __name__ == "__main__":
    matcher = WikiMatcher()
    for test in ["CharSkyKid_Wing_AP31Starry", "CharSkyKid_Body_AP30Romper", "CharSkyKid_Hair_SunlightSurfer"]:
        s_info = matcher.match_season_info(test)
        page = matcher.suggest_wiki_page(test)
        print(f"装扮: {test}")
        print(f"  • 匹配赛季: {s_info}")
        print(f"  • 推荐 Wiki 页面: https://sky-children-of-the-light.fandom.com/wiki/{page}")
