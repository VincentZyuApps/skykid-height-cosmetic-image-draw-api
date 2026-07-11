# 本文件负责生成安全的文件名和对象名。
from __future__ import annotations

import re


def safe_name(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_\-]+", "_", value).strip("_") or "mesh"
