"""一键启动 PokerHub。

在项目根目录执行：

    python backend/start.py

默认启动 PySide6 原生桌面客户端，并在后台启动同一个 FastAPI/WebSocket 后端。
需要原来的浏览器页面时加 ``--web``；要连接已经运行的后端，可加
``--server http://127.0.0.1:8000``。
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parent.parent
# 允许从任意目录执行 `python backend/start.py`，也能正确导入 backend 包。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def valid_port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("端口必须是整数") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("端口必须在 1 到 65535 之间")
    return port


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="一键启动 PokerHub 桌面客户端")
    parser.add_argument(
        "--host",
        default=os.environ.get("POKERHUB_HOST", DEFAULT_HOST),
        help=f"内置后端监听地址（默认 {DEFAULT_HOST}）",
    )
    parser.add_argument(
        "--port",
        type=valid_port,
        default=None,
        help=(
            "监听端口（桌面模式默认自动选择空闲端口；"
            f"--web 模式默认 {DEFAULT_PORT}）"
        ),
    )
    parser.add_argument(
        "--server",
        default="",
        help="桌面模式连接到已运行的 PokerHub 后端，例如 http://127.0.0.1:8000",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="使用原来的浏览器前端，而不是桌面窗口",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="仅 --web：修改后端代码后自动重启",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="仅 --web：只启动服务，不自动打开浏览器",
    )
    return parser


def browser_url(host: str, port: int) -> str:
    """把 0.0.0.0 / :: 这类监听地址换成浏览器能访问的本机地址。"""
    display_host = host
    if display_host in {"0.0.0.0", "::", "[::]"}:
        display_host = "127.0.0.1"
    if ":" in display_host and not display_host.startswith("["):
        display_host = f"[{display_host}]"
    return f"http://{display_host}:{port}"


def ensure_port_available(host: str, port: int) -> None:
    """提前检查端口，避免浏览器打开后才发现服务其实没有启动。"""
    try:
        addr = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0]
    except socket.gaierror as exc:
        raise SystemExit(f"启动失败：无法解析监听地址 {host!r}") from exc
    family, socktype, proto, _canonname, sockaddr = addr
    with socket.socket(family, socktype, proto) as probe:
        try:
            probe.bind(sockaddr)
        except OSError as exc:
            raise SystemExit(
                f"启动失败：{host}:{port} 已被占用。"
                f"可以换一个端口，例如：python backend/start.py --port {port + 1}"
            ) from exc


def open_browser_when_ready(url: str, stop_event: threading.Event) -> None:
    """在服务真正响应健康检查后再打开浏览器。"""
    health_url = url.rstrip("/") + "/api/health"
    # 健康检查走本机，不要被系统代理或 HTTP_PROXY 环境变量绕到外网。
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline and not stop_event.is_set():
        try:
            with opener.open(health_url, timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except (OSError, URLError):
            pass
        stop_event.wait(0.25)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.web:
        from gui.app import run_desktop

        if args.server:
            return run_desktop(base_url=args.server)
        if args.port:
            ensure_port_available(args.host, args.port)
        try:
            return run_desktop(host=args.host, port=args.port or 0)
        except RuntimeError as exc:
            raise SystemExit(f"桌面客户端启动失败：{exc}") from exc

    # 旧浏览器入口保留为显式的 --web，不改变它原来的行为。
    port = args.port or int(os.environ.get("POKERHUB_PORT", str(DEFAULT_PORT)))
    ensure_port_available(args.host, port)

    import uvicorn

    url = browser_url(args.host, port)
    stop_event = threading.Event()
    if not args.no_browser:
        threading.Thread(
            target=open_browser_when_ready,
            args=(url, stop_event),
            name="pokerhub-browser-opener",
            daemon=True,
        ).start()

    print(f"PokerHub 网页版正在启动：{url}")
    print("按 Ctrl+C 可停止服务。")
    try:
        uvicorn.run(
            "backend.main:app",
            host=args.host,
            port=port,
            reload=args.reload,
            reload_dirs=[str(Path(__file__).resolve().parent)] if args.reload else None,
        )
    finally:
        stop_event.set()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
