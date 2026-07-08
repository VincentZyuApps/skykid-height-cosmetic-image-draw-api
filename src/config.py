from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
BACKGROUND_DIR = ASSETS_DIR / "background"
COSMETIC_DIR = ASSETS_DIR / "cosmetic"
COSMETIC_ID_DIR = COSMETIC_DIR / "image-id"
COSMETIC_TEXT_DIR = COSMETIC_DIR / "image-txt"
LOGO_DIR = ASSETS_DIR / "logo"
SELECTED_DIR = LOGO_DIR / "selected"
COSMETIC_JSON_DIR = ASSETS_DIR / "cosmetic" / "json"
TEMPLATES_DIR = ROOT_DIR / "templates"
STATIC_DIR = ROOT_DIR / "static"
FONT_DIR = ASSETS_DIR / "fonts"
COSMETIC_DATA_FILE = COSMETIC_JSON_DIR / "cosmetic_data.json"
NO_IMAGE_FILE = COSMETIC_DIR / "no.png"
CONFIG_FILE = ROOT_DIR / "config" / "config.yaml"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}

ITEM_NAMES = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]
ITEM_LABELS = {
    "body": "身体",
    "face": "面部",
    "feet": "脚部",
    "hair": "头发",
    "hat": "帽子",
    "horn": "角",
    "mask": "面具",
    "neck": "颈部",
    "prop": "道具",
    "wing": "翅膀",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "server": {"host": "0.0.0.0", "port": 60704},
    "logging": {
        "level": "info",
        "max_files": 100,
        "filename_prefix": "app",
    },
    "render": {
        "width": 1920,
        "height": 1080,
        "panel_x": 125,
        "panel_y": 85,
        "panel_width": 1670,
        "panel_height": 900,
        "panel_radius": 60,
        "panel_opacity": 40,
        "blur_radius": 30,
        "show_full_unknown_outfit_id": False,
    },
    "brand": {
        "logo": "selected/LOGO.光遇.png",
        "logo_width": 120,
        "logo_height": 120,
        "logo_offset": 50,
        "title": "光崽档案",
        "user_name": "青柠",
    },
    "selected": {
        "image1": "LOGO.光遇.png",
        "image2": "SLOGEN.光是遇见，就很美好.png",
    },
    "style": {
        "font": "LXGWWenKaiMono-Regular.ttf",
        "title_size": 80,
        "user_size": 24,
        "metric_value_size": 50,
        "current_height_size": 120,
        "label_size": 30,
        "item_size": 150,
        "item_label_size": 24,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """🧬 递归合并默认配置和用户配置。"""
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config() -> dict[str, Any]:
    """⚙️ 加载 config.yaml，不存在时使用默认配置。"""
    if not CONFIG_FILE.exists() or yaml is None:
        return deepcopy(DEFAULT_CONFIG)
    with CONFIG_FILE.open("r", encoding="utf-8") as fp:
        loaded = yaml.safe_load(fp) or {}
    if not isinstance(loaded, dict):
        return deepcopy(DEFAULT_CONFIG)
    return _deep_merge(DEFAULT_CONFIG, loaded)


CONFIG = load_config()


def cfg(section: str, key: str, default: Any = None) -> Any:
    """🔑 从全局配置里读取一个具体配置项。"""
    value = CONFIG.get(section, {})
    if not isinstance(value, dict):
        return default
    return value.get(key, default)
