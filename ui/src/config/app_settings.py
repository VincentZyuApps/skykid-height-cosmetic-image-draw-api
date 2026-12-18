# 本文件负责 GUI 配置文件路径、默认值、读取和保存。
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib

from core import __version__
from core.paths import CATALOG


UI_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = UI_DIR.parent
CONFIG_FILE = UI_DIR / "config" / "gui.config.toml"
EXAMPLE_CONFIG_FILE = UI_DIR / "config" / "gui.example.config.toml"
CACHE_IMAGE_DIR = UI_DIR / "cache" / "images"
MESH_CACHE_DIR = UI_DIR / "cache" / "mesh"
ANALYSIS_CACHE_DIR = UI_DIR / "cache" / "analysis"
CLIENT_ASSET_INDEX_CACHE = ANALYSIS_CACHE_DIR / "client_asset_index.v1.json"
MISSING_MESH_JSON = UI_DIR / "cache" / "missing_mesh" / "missing_mesh.latest.json"
METADATA_RECOVERY_JSON = UI_DIR / "cache" / "metadata_recovery" / "metadata_recovery.latest.json"
LOG_DIR = UI_DIR / "logs"
APP_VERSION = __version__


@dataclass
class AppConfig:
    sky_dir: str = ""
    blender_path: str = ""
    cosmetic_json: str = str(CATALOG)
    preview_json: str = str(UI_DIR / "output" / "cosmetic_data.preview.json")
    cosmetic_image_dir: str = str(REPO_ROOT / "assets" / "cosmetic" / "image")
    preview_image_dir: str = str(UI_DIR / "output" / "images")
    theme_mode: str = "system"
    auto_apply_preview_draft: bool = True
    auto_export_missing_mesh_json: bool = True
    partial_cache_enabled: bool = True
    full_cache_enabled: bool = True
    mesh_cache_enabled: bool = True
    mesh_preview_max_windows: int = 10
    mesh_preview_max_concurrent_renders: int = 3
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
    json_config = raw.get("json", {}) if isinstance(raw, dict) else {}
    analysis = raw.get("analysis", {}) if isinstance(raw, dict) else {}
    cache = raw.get("cache", {}) if isinstance(raw, dict) else {}
    mesh_preview = raw.get("3d_mesh_preview", {}) if isinstance(raw, dict) else {}
    log = raw.get("log", {}) if isinstance(raw, dict) else {}
    catalog = Path(paths.get("cosmetic_json") or CATALOG)
    if catalog.resolve() == CATALOG.with_name("cosmetic_data.json").resolve():
        catalog = CATALOG
    return AppConfig(
        sky_dir=str(paths.get("sky_dir", "")),
        blender_path=str(paths.get("blender_path", "")),
        cosmetic_json=str(catalog),
        preview_json=str(paths.get("preview_json", AppConfig().preview_json)),
        cosmetic_image_dir=str(paths.get("cosmetic_image_dir", AppConfig().cosmetic_image_dir)),
        preview_image_dir=str(paths.get("preview_image_dir", AppConfig().preview_image_dir)),
        theme_mode=normalize_theme_mode(str(ui.get("theme_mode", AppConfig().theme_mode))),
        auto_apply_preview_draft=parse_bool(json_config.get("auto_apply_preview", AppConfig().auto_apply_preview_draft)),
        auto_export_missing_mesh_json=parse_bool(
            analysis.get("auto_export_missing_mesh_json", AppConfig().auto_export_missing_mesh_json)
        ),
        partial_cache_enabled=parse_bool(cache.get("partial_analysis", AppConfig().partial_cache_enabled)),
        full_cache_enabled=parse_bool(cache.get("full_analysis", AppConfig().full_cache_enabled)),
        mesh_cache_enabled=parse_bool(cache.get("mesh_render", AppConfig().mesh_cache_enabled)),
        mesh_preview_max_windows=clamp_int(
            mesh_preview.get("max_windows"), AppConfig().mesh_preview_max_windows, 1, 30
        ),
        mesh_preview_max_concurrent_renders=clamp_int(
            mesh_preview.get("max_concurrent_renders"),
            AppConfig().mesh_preview_max_concurrent_renders,
            1,
            10,
        ),
        log_path=str(log.get("path", AppConfig().log_path)),
        log_max_files=parse_int(log.get("max_files", AppConfig().log_max_files), AppConfig().log_max_files),
        log_realtime_dump=parse_bool(log.get("realtime_dump", AppConfig().log_realtime_dump)),
        log_level=normalize_log_level(str(log.get("level", AppConfig().log_level))),
    )


def save_config(config: AppConfig, path: Path = CONFIG_FILE) -> None:
    path.write_text(
        "\n".join(
            [
                "# ==============================",
                "# 🛣️📁 路径相关配置 📌✨✅",
                "# ==============================",
                "[paths]",
                "# 🎮 Steam 版 Sky 客户端根目录。",
                f'sky_dir = "{escape_toml(config.sky_dir)}"',
                "# 🎛️ Blender 安装目录或可执行文件所在目录。",
                f'blender_path = "{escape_toml(config.blender_path)}"',
                "# 🧾 正式装扮 JSON 路径。",
                f'cosmetic_json = "{escape_toml(config.cosmetic_json)}"',
                "# 👁️ 预览 JSON 草稿输出路径。",
                f'preview_json = "{escape_toml(config.preview_json)}"',
                "# 🖼️ 正式装扮 Icon 目录。",
                f'cosmetic_image_dir = "{escape_toml(config.cosmetic_image_dir)}"',
                "# 🧪 预览 Icon 输出目录。",
                f'preview_image_dir = "{escape_toml(config.preview_image_dir)}"',
                "",
                "# ==============================",
                "# 🎨🖥️ 界面显示配置 🌗✨✅",
                "# ==============================",
                "[ui]",
                "# 🌗 主题模式：night / day / system。",
                f'theme_mode = "{normalize_theme_mode(config.theme_mode)}"',
                "",
                "# ==============================",
                "# 🧾📥 JSON 输出和草稿配置 👁️✨✅",
                "# ==============================",
                "[json]",
                "# 📥 true 时仅套用新版草稿的来源、本体和来源类别。旧草稿只报告差异。",
                f"auto_apply_preview = {toml_bool(config.auto_apply_preview_draft)}",
                "",
                "# ==============================",
                "# 🔎🧊 分析输出配置 📤✨✅",
                "# ==============================",
                "[analysis]",
                "# 🧊 true 时，分析完成后自动导出 mesh 为空的条目到 ui/cache/missing_mesh。",
                f"auto_export_missing_mesh_json = {toml_bool(config.auto_export_missing_mesh_json)}",
                "",
                "# ==============================",
                "# 💾⚙️ 缓存使用配置 🧩✨✅",
                "# ==============================",
                "[cache]",
                "# 🧩 true 时部分分析优先使用分析缓存。",
                f"partial_analysis = {toml_bool(config.partial_cache_enabled)}",
                "# 🔎 true 时全量分析优先使用分析缓存。",
                f"full_analysis = {toml_bool(config.full_cache_enabled)}",
                "# 🎞️ true 时 3D 预览优先使用渲染缓存。",
                f"mesh_render = {toml_bool(config.mesh_cache_enabled)}",
                "",
                "# ==============================",
                "# 🧊🧵 3D Mesh Preview 配置 🎞️✨✅",
                "# ==============================",
                "[3d_mesh_preview]",
                "# 🪟 最多同时保留多少个独立 3D 子窗口。",
                f"max_windows = {config.mesh_preview_max_windows}",
                "# 🧵 全局最多同时运行多少个 Blender 预览进程。",
                f"max_concurrent_renders = {min(config.mesh_preview_max_concurrent_renders, config.mesh_preview_max_windows)}",
                "",
                "# ==============================",
                "# 📜🧪 日志配置 📝✨✅",
                "# ==============================",
                "[log]",
                "# 📁 日志路径必须是相对 ui/ 的路径。",
                f'path = "{escape_toml(config.log_path)}"',
                "# 🧮 最多保留多少个 .log 文件，<= 0 表示不限制数量。",
                f"max_files = {config.log_max_files}",
                "# ⚡ false 时完全不创建磁盘日志文件。",
                f"realtime_dump = {toml_bool(config.log_realtime_dump)}",
                "# 🧪 可选项：silent / error / warn / info / debug。",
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


def clamp_int(value: object, default: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, parse_int(value, default)))
