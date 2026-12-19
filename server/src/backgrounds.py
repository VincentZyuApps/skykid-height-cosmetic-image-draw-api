"""按稳定编号或任一主色选择本地背景。仅在服务端使用文件名。"""
import json
import random
from functools import lru_cache

from fastapi import HTTPException
from starlette.datastructures import QueryParams

from .app_config import BACKGROUND_DIR, IMAGE_EXTENSIONS, asset_path

COLORS = {
    "黑": "black", "灰": "gray", "银": "silver", "白": "white", "奶油": "cream",
    "藏青": "navy", "深蓝": "navy", "靛蓝": "indigo", "蓝": "blue", "青": "cyan",
    "红": "red", "粉": "pink", "珊瑚": "coral", "橙": "orange", "金": "gold", "黄": "yellow",
    "棕": "brown", "褐": "brown", "米": "beige", "绿": "green", "青绿": "teal",
    "橄榄": "olive", "橄榄绿": "olive", "黄绿": "lime", "紫": "purple", "薰衣草": "lavender",
    "淡紫": "lavender", "grey": "gray",
}


@lru_cache(maxsize=1)
def catalog() -> tuple[dict[int, str], dict[str, list[int]]]:
    rows = json.loads((BACKGROUND_DIR / "json/background.json").read_text(encoding="utf-8"))
    names, colors = {}, {}
    for name, row in rows.items():
        if row.get("retired"):
            continue
        path = asset_path(BACKGROUND_DIR, name)
        if not path or path.suffix.lower() not in IMAGE_EXTENSIONS or not path.is_file():
            continue
        index = row["index"]
        if index in names or not isinstance(index, int) or index < 1:
            raise ValueError(f"背景编号无效或重复 {index}")
        names[index] = name
        for color in set(row["color"]):
            colors.setdefault(color, []).append(index)
    return names, colors


def select_background(query: QueryParams) -> tuple[int, str] | None:
    index = query.get("bg_index", query.get("bg_id"))
    color = query.get("bg_color")
    if index is None and color is None:
        return None
    names, colors = catalog()
    if index is not None:
        if not index.isascii() or not index.isdecimal() or len(index) > 10 or int(index) not in names:
            raise HTTPException(422, "背景编号不存在，请使用有效的正整数编号")
        selected = int(index)
    else:
        key = color.strip().lower().removesuffix("色")
        matches = colors.get(COLORS.get(key, key))
        if not matches:
            raise HTTPException(422, "没有匹配该颜色的背景，请换一种颜色")
        selected = random.choice(matches)
    return selected, names[selected]
