# 本文件负责写入 metadata 自动恢复和待复核候选 cache。
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any

from config.app_settings import METADATA_RECOVERY_JSON


def write_metadata_recovery_cache(
    summary: dict[str, object],
    items: list[dict[str, object]],
    sky_dir: Path,
    path: Path = METADATA_RECOVERY_JSON,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "metadata": {
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "sky_dir": str(sky_dir.expanduser().resolve()),
            "summary": summary,
        },
        "items": items,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
