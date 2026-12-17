"""独立的回环开发工具，不导入生产服务或读取其配置。"""
from __future__ import annotations

import argparse
import socket
import threading
import webbrowser

from cli.utils import repo_path


def register_subcommand(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("webui", help="在本机查看装扮、图标并向 Agent 留下改名建议")
    parser.add_argument("--port", type=int, default=60705, help="本机端口，0 表示自动分配，默认 60705")
    parser.add_argument("--open", action="store_true", help="启动后打开默认浏览器")
    parser.set_defaults(handler=handle_webui)


def handle_webui(args: argparse.Namespace) -> int:
    import uvicorn

    from cli.review.app import create_app

    if not 0 <= args.port <= 65535:
        raise ValueError("端口必须为 0 到 65535")
    host = "127.0.0.1"
    draft = repo_path("tmp", "cosmetic-review", "suggestions.json")

    def stop() -> None:
        server.should_exit = True

    app = create_app(repo_path("assets", "cosmetic"), draft, stop)
    with socket.socket() as sock:
        sock.bind((host, args.port))
        sock.listen(128)
        port = sock.getsockname()[1]
        url = f"http://{host}:{port}/"
        server = uvicorn.Server(uvicorn.Config(
            app, host=host, port=port, access_log=False, log_level="warning", proxy_headers=False,
        ))
        print(f"装扮校对台  {url}\n建议文件  {draft}\n仅监听本机，按 Ctrl+C 或在页面中结束服务。", flush=True)
        if args.open:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        server.run(sockets=[sock])
    return 0
