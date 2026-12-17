# 本文件负责 GUI 后台分析结果缓存的读写和装扮行序列化。
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from config.app_settings import ANALYSIS_CACHE_DIR
from models.cosmetic_model import OutfitRow


CLIENT_ROWS_CACHE_VERSION = 4


def load_client_rows_cache(mode: str, sky_dir: Path) -> list[OutfitRow] | None:
    path = client_rows_cache_path(mode)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict) or str(metadata.get("sky_dir", "")) != normalized_path(sky_dir):
        return None
    try:
        cache_version = int(metadata.get("client_rows_cache_version", 0))
    except (TypeError, ValueError):
        return None
    if cache_version != CLIENT_ROWS_CACHE_VERSION:
        return None
    rows = data.get("rows", [])
    if not isinstance(rows, list):
        return None
    return [dict_to_row(item) for item in rows if isinstance(item, dict)]


def save_client_rows_cache(mode: str, sky_dir: Path, rows: list[OutfitRow]) -> Path:
    path = client_rows_cache_path(mode)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "metadata": {
            "mode": mode,
            "sky_dir": normalized_path(sky_dir),
            "client_rows_cache_version": CLIENT_ROWS_CACHE_VERSION,
        },
        "rows": [asdict(row) for row in rows],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def client_rows_cache_path(mode: str) -> Path:
    safe_mode = "full" if mode == "full" else "partial"
    return ANALYSIS_CACHE_DIR / f"{safe_mode}_client_rows.json"


def dict_to_row(data: dict[str, Any]) -> OutfitRow:
    return OutfitRow(
        type=str(data.get("type", "")),
        id=str(data.get("id", "")),
        name_cn=str(data.get("name_cn", "")),
        name_en_camel=str(data.get("name_en_camel", "")),
        name_cn_source=str(data.get("name_cn_source", "")),
        name_cn_self=str(data.get("name_cn_self", "")),
        source_type=str(data.get("source_type", "other")) or "other",
        extra=dict(data.get("extra", {})),
        legacy=bool(data.get("legacy", False)),
        internal_name=str(data.get("internal_name", "")),
        icon=str(data.get("icon", "")),
        mesh=str(data.get("mesh", "")),
        season=str(data.get("season", "")),
        localized_candidates=str(data.get("localized_candidates", "")),
        npc_names=str(data.get("npc_names", "")),
    )


def normalized_path(path: Path) -> str:
    return str(path.expanduser().resolve())
