# 本文件负责 GUI 配置文件路径、默认值、读取和保存。
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


UI_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = UI_DIR.parent
CONFIG_FILE = UI_DIR / "config" / "gui.config.toml"
EXAMPLE_CONFIG_FILE = UI_DIR / "config" / "gui.example.config.toml"
CACHE_IMAGE_DIR = UI_DIR / "cache" / "images"
MESH_CACHE_DIR = UI_DIR / "cache" / "mesh"
ANALYSIS_CACHE_DIR = UI_DIR / "cache" / "analysis"
LOG_DIR = UI_DIR / "logs"


@dataclass
class AppConfig:
    sky_dir: str = ""
    blender_path: str = ""
    cosmetic_json: str = str(REPO_ROOT / "assets" / "cosmetic" / "json" / "cosmetic_data.json")
    preview_json: str = str(UI_DIR / "output" / "cosmetic_data.preview.json")
    cosmetic_image_dir: str = str(REPO_ROOT / "assets" / "cosmetic" / "image")
    preview_image_dir: str = str(UI_DIR / "output" / "images")
    theme_mode: str = "system"
    partial_cache_enabled: bool = True
    full_cache_enabled: bool = True
    mesh_cache_enabled: bool = True
    log_path: str = "logs"
    log_max_files: int = 10
    log_realtime_dump: bool = True
    log_level: str = "info"


def load_config() -> AppConfig:
    if not CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"缺少 GUI 配置文件：{CONFIG_FILE}\n"
            "请先在 ui/ 目录执行：cp ./config/gui.example.config.toml ./config/gui.config.toml"
        )
    path = CONFIG_FILE
    with path.open("rb") as fp:
        raw = tomllib.load(fp)
    paths = raw.get("paths", {}) if isinstance(raw, dict) else {}
    ui = raw.get("ui", {}) if isinstance(raw, dict) else {}
    cache = raw.get("cache", {}) if isinstance(raw, dict) else {}
    log = raw.get("log", {}) if isinstance(raw, dict) else {}
    return AppConfig(
        sky_dir=str(paths.get("sky_dir", "")),
        blender_path=str(paths.get("blender_path", "")),
        cosmetic_json=str(paths.get("cosmetic_json", AppConfig().cosmetic_json)),
        preview_json=str(paths.get("preview_json", AppConfig().preview_json)),
        cosmetic_image_dir=str(paths.get("cosmetic_image_dir", AppConfig().cosmetic_image_dir)),
        preview_image_dir=str(paths.get("preview_image_dir", AppConfig().preview_image_dir)),
        theme_mode=normalize_theme_mode(str(ui.get("theme_mode", AppConfig().theme_mode))),
        partial_cache_enabled=parse_bool(cache.get("partial_analysis", AppConfig().partial_cache_enabled)),
        full_cache_enabled=parse_bool(cache.get("full_analysis", AppConfig().full_cache_enabled)),
        mesh_cache_enabled=parse_bool(cache.get("mesh_render", AppConfig().mesh_cache_enabled)),
        log_path=str(log.get("path", AppConfig().log_path)),
        log_max_files=parse_int(log.get("max_files", AppConfig().log_max_files), AppConfig().log_max_files),
        log_realtime_dump=parse_bool(log.get("realtime_dump", AppConfig().log_realtime_dump)),
        log_level=normalize_log_level(str(log.get("level", AppConfig().log_level))),
    )


def save_config(config: AppConfig, path: Path = CONFIG_FILE) -> None:
    path.write_text(
        "\n".join(
            [
                "[paths]",
                f'sky_dir = "{escape_toml(config.sky_dir)}"',
                f'blender_path = "{escape_toml(config.blender_path)}"',
                f'cosmetic_json = "{escape_toml(config.cosmetic_json)}"',
                f'preview_json = "{escape_toml(config.preview_json)}"',
                f'cosmetic_image_dir = "{escape_toml(config.cosmetic_image_dir)}"',
                f'preview_image_dir = "{escape_toml(config.preview_image_dir)}"',
                "",
                "[ui]",
                f'theme_mode = "{normalize_theme_mode(config.theme_mode)}"',
                "",
                "[cache]",
                f"partial_analysis = {toml_bool(config.partial_cache_enabled)}",
                f"full_analysis = {toml_bool(config.full_cache_enabled)}",
                f"mesh_render = {toml_bool(config.mesh_cache_enabled)}",
                "",
                "[log]",
                "# 日志路径必须是相对 ui/ 的路径。",
                f'path = "{escape_toml(config.log_path)}"',
                "# 最多保留多少个 .log 文件；<= 0 表示不限制数量。",
                f"max_files = {config.log_max_files}",
                "# false 时完全不创建磁盘日志文件。",
                f"realtime_dump = {toml_bool(config.log_realtime_dump)}",
                "# 可选项：silent / error / warn / info / debug。",
                f'level = "{normalize_log_level(config.log_level)}"',
                "",
            ]
        ),
        encoding="utf-8",
    )


def escape_toml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def normalize_theme_mode(value: str) -> str:
    return value if value in {"night", "day", "system"} else "system"


def normalize_log_level(value: str) -> str:
    value = value.strip().lower()
    return value if value in {"silent", "error", "warn", "info", "debug"} else "info"


def toml_bool(value: bool) -> str:
    return "true" if value else "false"


def parse_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def parse_int(value: object, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
