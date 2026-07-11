# 本文件负责 GUI、console 和磁盘文件的统一日志输出。
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from time import perf_counter

from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import QMessageBox
from rich.console import Console
from rich.text import Text

from config.app_settings import UI_DIR


class LogMixin:
    def setup_log_console(self) -> None:
        self.console = Console(force_terminal=True, color_system="truecolor", soft_wrap=True)

    def info(self, message: str) -> None:
        self.log_message(message, "auto")

    def debug(self, message: str) -> None:
        self.log_message(message, "debug")

    def debug_timing(self, label: str, started: float, show_footer: bool = False, **fields: object) -> None:
        elapsed_ms = (perf_counter() - started) * 1000
        suffix = "".join(f" | {key}={value}" for key, value in fields.items())
        self.debug(f"⏱️ {label} 耗时 {elapsed_ms:.1f}ms{suffix}")
        if show_footer and hasattr(self, "set_footer_status"):
            self.set_footer_status(f"⏱️ 最近耗时：{label} {elapsed_ms:.0f}ms")

    def warning(self, message: str) -> None:
        self.log_message(message, "warning")

    def error(self, title: str, exc: Exception) -> None:
        message = f"{title}: {exc}"
        self.log_message(message, "error")
        QMessageBox.critical(self, title, str(exc))

    def log_message(self, message: str, level: str = "auto") -> None:
        lines = str(message).splitlines() or [""]
        entries = []
        for line in lines:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            normalized_level = self.normalize_log_level(level, line)
            if not self.should_emit_log(normalized_level):
                continue
            level_text = normalized_level.upper()
            stamped = f"[{stamp}] [{level_text}] {line}"
            entries.append((stamp, level_text, line, normalized_level, stamped))
            self.append_gui_log_line(f"[{stamp}] ", f"[{level_text}] ", line, normalized_level)
        if not entries:
            return
        stamped_lines = [entry[4] for entry in entries]
        text = "\n".join(stamped_lines)
        self.print_console_log(entries)
        if self.log_file_path is not None:
            try:
                with self.log_file_path.open("a", encoding="utf-8") as fp:
                    fp.write(text + "\n")
            except Exception as exc:
                self.console.print(f"[bold yellow]⚠️ 写入 GUI 日志文件失败，已停止文件日志：{exc}[/bold yellow]")
                self.log_file_path = None

    def append_gui_log_line(self, stamp: str, level_text: str, message: str, level: str) -> None:
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        stamp_format = QTextCharFormat()
        stamp_format.setForeground(QColor("#8A8F98"))
        level_format = QTextCharFormat()
        level_format.setForeground(QColor(self.log_level_color(level)))
        level_format.setFontWeight(700)
        body_format = QTextCharFormat()
        body_format.setForeground(QColor(self.log_body_color(level)))
        cursor.insertText(stamp, stamp_format)
        cursor.insertText(level_text, level_format)
        cursor.insertText(message + "\n", body_format)
        self.log.setTextCursor(cursor)
        self.log.ensureCursorVisible()

    def print_console_log(self, entries: list[tuple[str, str, str, str, str]]) -> None:
        for stamp, level_text, message, level, _stamped in entries:
            text = Text()
            text.append(f"[{stamp}] ", style="dim")
            text.append(f"[{level_text}] ", style=self.rich_level_style(level))
            text.append(message, style=self.rich_body_style(level))
            self.console.print(text, highlight=False, soft_wrap=True)

    def normalize_log_level(self, level: str, message: str) -> str:
        if level in {"debug", "success", "warning", "error"}:
            return level
        if "完成" in message or message.startswith(("✅", "已")):
            return "success"
        if message.startswith(("🔴", "❌")) or "失败" in message or "错误" in message:
            return "error"
        if message.startswith(("⚠️", "🟡")) or "跳过" in message:
            return "warning"
        return "info"

    def should_emit_log(self, level: str) -> bool:
        configured = self.config.log_level.strip().lower()
        if configured == "silent":
            return False
        thresholds = {"debug": 10, "info": 20, "warn": 30, "error": 40}
        priorities = {"debug": 10, "info": 20, "success": 20, "warning": 30, "error": 40}
        return priorities.get(level, 20) >= thresholds.get(configured, 20)

    def log_level_color(self, level: str) -> str:
        return {
            "debug": "#94A3B8",
            "info": "#60A5FA",
            "success": "#2FB344",
            "warning": "#F59F00",
            "error": "#EF4444",
        }.get(level, "#60A5FA")

    def log_body_color(self, level: str) -> str:
        return {
            "debug": "#A6ADB8",
            "info": "#E6E8EB" if self.effective_theme() == "night" else "#1F2933",
            "success": "#D8F5A2" if self.effective_theme() == "night" else "#166534",
            "warning": "#FFE8A3" if self.effective_theme() == "night" else "#92400E",
            "error": "#FFC9C9" if self.effective_theme() == "night" else "#991B1B",
        }.get(level, "#E6E8EB")

    def rich_level_style(self, level: str) -> str:
        return {
            "debug": "dim",
            "info": "bold cyan",
            "success": "bold green",
            "warning": "bold yellow",
            "error": "bold red",
        }.get(level, "cyan")

    def rich_body_style(self, level: str) -> str:
        return {
            "debug": "dim",
            "info": "white",
            "success": "green",
            "warning": "yellow",
            "error": "red",
        }.get(level, "white")

    def initialize_file_logging(self) -> None:
        if self.config.log_level == "silent":
            return
        if not self.config.log_realtime_dump:
            return
        try:
            log_dir = self.resolve_log_dir(self.config.log_path)
            log_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d.%H%M%S")
            self.log_file_path = log_dir / f"gui.{stamp}.log"
            self.log_file_path.write_text("", encoding="utf-8")
            self.cleanup_log_files(log_dir, self.config.log_max_files)
            self.log_message(f"📝 GUI 文件日志已启用：{self.log_file_path}", "success")
        except Exception as exc:
            self.log_file_path = None
            self.warning(f"⚠️ GUI 文件日志未启用：{exc}")

    def resolve_log_dir(self, value: str) -> Path:
        path = Path(value.strip() or "logs")
        if path.is_absolute():
            raise ValueError(f"日志路径必须是相对 ui/ 的路径：{path}")
        target = (UI_DIR / path).resolve()
        ui_root = UI_DIR.resolve()
        if not target.is_relative_to(ui_root):
            raise ValueError(f"日志路径不能离开 ui/ 目录：{target}")
        return target

    def cleanup_log_files(self, log_dir: Path, max_files: int) -> None:
        if max_files <= 0:
            return
        files = sorted(
            (path for path in log_dir.glob("*.log") if path.is_file()),
            key=lambda path: (path.stat().st_mtime, path.name),
        )
        for path in files[:-max_files]:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
