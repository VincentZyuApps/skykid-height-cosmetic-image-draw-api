"""JSON 写入前核对原始字节，同目录临时文件经回读后再原子替换。"""
from __future__ import annotations

import json
import os
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


def encode(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def digest(blob: bytes) -> str:
    return sha256(blob).hexdigest()


def backup(path: Path, original: bytes) -> Path:
    archive = path.parent / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d.%H%M%S.%f")
    target = archive / f"{path.stem}.bak.{stamp}{path.suffix}"
    with target.open("xb") as f:
        f.write(original)
        f.flush()
        os.fsync(f.fileno())
    if target.read_bytes() != original:
        raise OSError(f"备份校验失败：{target}")
    return target


def atomic_write(path: Path, payload: bytes, *, expected: bytes | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        with staged.open("wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if staged.read_bytes() != payload:
            raise OSError(f"临时文件校验失败：{path}")
        if expected is not None and path.read_bytes() != expected:
            raise ValueError(f"原文件已变化，取消写入：{path}")
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)
