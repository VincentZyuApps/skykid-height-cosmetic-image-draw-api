# 本文件负责应用日志配置、日志级别扩展和调试数据序列化。
from __future__ import annotations

import logging
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .app_config import SERVER_DIR, cfg

TRACE_LEVEL = 5
LOG_DIR = SERVER_DIR / "logs"
LOGGER_NAME = "skykid_height_cosmetic_image_draw_api"
LEVELS = {
    "silent": None,
    "error": logging.ERROR,
    "warn": logging.WARNING,
    "warning": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
    "trace": TRACE_LEVEL,
}

logging.addLevelName(TRACE_LEVEL, "TRACE")


class AppLogger(logging.Logger):
    def trace(self, msg: str, *args: Any, **kwargs: Any) -> None:
        if self.isEnabledFor(TRACE_LEVEL):
            self._log(TRACE_LEVEL, msg, args, **kwargs)


logging.setLoggerClass(AppLogger)
logger = logging.getLogger(LOGGER_NAME)


def configure_logging() -> AppLogger:
    """Configure one timestamped log file for the current process."""
    level_name = str(cfg("logging", "level", "info")).strip().lower()
    level = LEVELS.get(level_name, logging.INFO)

    logger.handlers.clear()
    logger.propagate = False

    if level is None:
        logger.disabled = True
        return logger  # type: ignore[return-value]

    logger.disabled = False
    logger.setLevel(level)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    prefix = _safe_prefix(str(cfg("logging", "filename_prefix", "app") or "app"))
    _cleanup_old_logs(prefix, _max_files())
    log_file = LOG_DIR / f"{prefix}-{timestamp}.log"

    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    logger.addHandler(handler)
    logger.info("logging initialized level=%s file=%s", level_name, log_file)
    return logger  # type: ignore[return-value]


def serialize_for_log(value: Any) -> Any:
    """Convert dataclasses and containers to logging-friendly values."""
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, dict):
        return {key: serialize_for_log(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_for_log(item) for item in value]
    return value


def _max_files() -> int:
    value = cfg("logging", "max_files", 100)
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 100


def _cleanup_old_logs(prefix: str, max_files: int) -> None:
    files = sorted(LOG_DIR.glob(f"{prefix}-*.log"), key=lambda item: item.stat().st_mtime, reverse=True)
    for old_file in files[max_files - 1 :]:
        try:
            old_file.unlink()
        except OSError:
            pass


def _safe_prefix(value: str) -> str:
    allowed = []
    for char in value:
        if char.isalnum() or char in {"-", "_"}:
            allowed.append(char)
    return "".join(allowed) or "app"
