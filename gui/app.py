"""Desktop entry point: embed the FastAPI backend and open the Qt window."""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
from urllib.parse import urlparse
from urllib.request import ProxyHandler, build_opener


def find_free_port(host: str = "127.0.0.1") -> int:
    """Ask the OS for an unused local port so two PokerHub windows can coexist."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((host, 0))
        return int(probe.getsockname()[1])


class EmbeddedBackend:
    """Run the existing FastAPI app in one thread; the window runs on the main thread."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self._server = None
        self._thread: threading.Thread | None = None
        self._error: BaseException | None = None

    def start(self) -> None:
        import uvicorn

        config = uvicorn.Config(
            "backend.main:app",
            host=self.host,
            port=self.port,
            log_level="critical",
            access_log=False,
        )
        server = uvicorn.Server(config)

        def run() -> None:
            try:
                server.run()
            except BaseException as exc:  # reported to the main thread by wait_ready
                self._error = exc

        self._server = server
        self._thread = threading.Thread(target=run, name="pokerhub-backend", daemon=True)
        self._thread.start()

    def wait_ready(self, timeout: float = 20.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._error is not None:
                raise RuntimeError(f"后端启动失败：{self._error}") from self._error
            server = self._server
            if server is not None and getattr(server, "started", False):
                return
            if self._thread is not None and not self._thread.is_alive():
                raise RuntimeError("后端启动失败，服务线程已退出")
            time.sleep(0.05)
        raise RuntimeError("后端启动超时，请稍后重试")

    def stop(self) -> None:
        server = self._server
        if server is not None:
            # Give the window's closeEvent a moment to flush its WebSocket close frame.
            time.sleep(0.12)
            server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            if self._thread.is_alive():
                try:
                    server.force_exit = True
                except Exception:
                    pass
                self._thread.join(timeout=1.5)


def _ws_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return f"{scheme}://{parsed.netloc}/ws"


def run_desktop(
    *,
    base_url: str | None = None,
    host: str = "127.0.0.1",
    port: int | None = None,
    connect_host: str | None = None,
) -> int:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .audio import AudioManager
    from .session import PokerSession
    from .theme import apply_appearance
    from .window import MainWindow

    os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
    server: EmbeddedBackend | None = None
    if base_url:
        url = base_url.rstrip("/")
    else:
        bind_port = int(port or 0)
        if bind_port == 0:
            bind_port = find_free_port(host)
        server = EmbeddedBackend(host, bind_port)
        server.start()
        try:
            server.wait_ready()
        except Exception:
            server.stop()
            raise
        display_host = connect_host or ("127.0.0.1" if host in {"0.0.0.0", "::", "[::]"} else host)
        url = f"http://{display_host}:{bind_port}"
    ws_url = _ws_url(url)

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
    app.setApplicationName("PokerHub")
    app.setOrganizationName("PokerHub")
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PokerHub.Desktop")
        except Exception:
            pass
    apply_appearance(app)
    audio = AudioManager()
    session = PokerSession(url, ws_url, audio)
    window = MainWindow(session, audio)
    window.show()
    app.aboutToQuit.connect(audio.stop)
    if server is not None:
        app.aboutToQuit.connect(server.stop)
    QTimer.singleShot(0, session.bootstrap)
    try:
        return int(app.exec())
    finally:
        if server is not None:
            server.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="启动 PokerHub 原生桌面客户端")
    parser.add_argument("--server", default="", help="连接已经运行的 PokerHub 后端，例如 http://127.0.0.1:8000")
    parser.add_argument("--host", default=os.environ.get("POKERHUB_HOST", "127.0.0.1"), help="内置后端的监听地址")
    parser.add_argument("--port", type=int, default=0, help="内置后端端口；默认自动选择空闲端口")
    args = parser.parse_args(argv)
    if args.server:
        return run_desktop(base_url=args.server)
    return run_desktop(host=args.host, port=args.port or 0)


if __name__ == "__main__":
    raise SystemExit(main())
