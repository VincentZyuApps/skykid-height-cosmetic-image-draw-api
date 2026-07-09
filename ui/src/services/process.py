# 本文件负责运行外部命令并收集可写入 GUI 日志的输出。
from __future__ import annotations

import subprocess


def run_external_command(args: list[str], label: str) -> list[str]:
    completed = subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    lines = [line.rstrip() for line in completed.stdout.splitlines() if line.rstrip()]
    if completed.returncode != 0:
        tail = "\n".join(lines[-40:])
        raise RuntimeError(f"{label}失败，退出码 {completed.returncode}。\n{tail}")
    return lines
