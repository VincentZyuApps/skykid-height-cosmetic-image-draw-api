from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


UI_DIR = Path(__file__).resolve().parent
REPO_ROOT = UI_DIR.parent
CONFIG_FILE = UI_DIR / "gui.config.toml"
EXAMPLE_CONFIG_FILE = UI_DIR / "gui.example.config.toml"


@dataclass
class AppConfig:
    sky_dir: str = ""
    cosmetic_json: str = str(REPO_ROOT / "assets" / "cosmetic" / "json" / "cosmetic_data.json")
    preview_json: str = str(UI_DIR / "output" / "cosmetic_data.preview.json")


def load_config() -> AppConfig:
    path = CONFIG_FILE if CONFIG_FILE.exists() else EXAMPLE_CONFIG_FILE
    if not path.exists():
        return AppConfig()
    with path.open("rb") as fp:
        raw = tomllib.load(fp)
    paths = raw.get("paths", {}) if isinstance(raw, dict) else {}
    return AppConfig(
        sky_dir=str(paths.get("sky_dir", "")),
        cosmetic_json=str(paths.get("cosmetic_json", AppConfig().cosmetic_json)),
        preview_json=str(paths.get("preview_json", AppConfig().preview_json)),
    )


def save_config(config: AppConfig, path: Path = CONFIG_FILE) -> None:
    path.write_text(
        "\n".join(
            [
                "[paths]",
                f'sky_dir = "{escape_toml(config.sky_dir)}"',
                f'cosmetic_json = "{escape_toml(config.cosmetic_json)}"',
                f'preview_json = "{escape_toml(config.preview_json)}"',
                "",
            ]
        ),
        encoding="utf-8",
    )


def escape_toml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
