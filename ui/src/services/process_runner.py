# 本文件负责运行外部命令并收集可写入 GUI 日志的输出。
from __future__ import annotations

import subprocess
from threading import Event


class ExternalCommandCancelled(RuntimeError):
    """Raised when a caller cancels an external process."""


def run_external_command(
    args: list[str],
    label: str,
    cancel_event: Event | None = None,
    poll_seconds: float = 0.1,
) -> list[str]:
    process = subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = ""
    while True:
        if cancel_event is not None and cancel_event.is_set():
            terminate_process(process)
            raise ExternalCommandCancelled(f"{label}已取消。")
        try:
            output, _ = process.communicate(timeout=poll_seconds)
            break
        except subprocess.TimeoutExpired:
            continue
    lines = [line.rstrip() for line in output.splitlines() if line.rstrip()]
    if process.returncode != 0:
        tail = "\n".join(lines[-40:])
        raise RuntimeError(f"{label}失败，退出码 {process.returncode}。\n{tail}")
    return lines


def terminate_process(process: subprocess.Popen, timeout: float = 2.0) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=timeout)
