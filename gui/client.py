"""Qt-native HTTP and WebSocket transport for the desktop client."""

from __future__ import annotations

import json
import traceback

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import (
    QAbstractSocket,
    QNetworkAccessManager,
    QNetworkReply,
    QNetworkRequest,
)
from PySide6.QtWebSockets import QWebSocket


class ApiClient(QObject):
    """Small callback-based wrapper around QNetworkAccessManager."""

    def __init__(self, base_url: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.base_url = base_url.rstrip("/")
        self.manager = QNetworkAccessManager(self)

    def request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        token: str = "",
        callback=None,
    ) -> QNetworkReply:
        request = QNetworkRequest(QUrl(self.base_url + path))
        request.setRawHeader(b"Accept", b"application/json")
        request.setRawHeader(b"Content-Type", b"application/json")
        if token:
            request.setRawHeader(b"Authorization", ("Bearer " + token).encode("utf-8"))
        request.setTransferTimeout(10_000)
        body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        verb = method.upper()
        if verb == "GET":
            reply = self.manager.get(request)
        elif verb == "POST":
            reply = self.manager.post(request, body)
        else:
            reply = self.manager.sendCustomRequest(request, verb.encode("ascii"), body)

        def finish() -> None:
            try:
                raw = bytes(reply.readAll()).decode("utf-8", errors="replace")
                try:
                    data = json.loads(raw) if raw else {}
                except (TypeError, ValueError):
                    data = {}
                status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                status = int(status) if status is not None else 0
                error = ""
                if status >= 200 and status < 300:
                    result = data
                else:
                    result = None
                    detail = data.get("detail") if isinstance(data, dict) else None
                    if isinstance(detail, str) and detail:
                        error = detail
                    elif status == 401:
                        error = "请先登录"
                    elif status:
                        error = "请求失败"
                    else:
                        error = "无法连接服务器，请确认服务已启动后重试"
                if callback is not None:
                    try:
                        callback(result, error, status)
                    except Exception:  # keep the Qt event loop alive if a view callback fails
                        traceback.print_exc()
            finally:
                reply.deleteLater()

        reply.finished.connect(finish)
        return reply


class SocketClient(QObject):
    """Single authenticated QWebSocket with a tiny outbox for connecting state."""

    message = Signal(dict)
    ready = Signal()
    connection_lost = Signal(int, str)

    def __init__(self, ws_url: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.ws_url = ws_url
        self.token = ""
        self.ws: QWebSocket | None = None
        self.pending: list[dict] = []

    def set_token(self, token: str) -> None:
        self.token = token

    def is_connected(self) -> bool:
        return bool(self.ws and self.ws.state() == QAbstractSocket.SocketState.ConnectedState)

    def ensure_connected(self) -> None:
        if not self.token:
            return
        if self.ws is not None:
            state = self.ws.state()
            if state in (
                QAbstractSocket.SocketState.ConnectingState,
                QAbstractSocket.SocketState.ConnectedState,
            ):
                return
            self._forget(self.ws)
        ws = QWebSocket()
        ws.setParent(self)
        self.ws = ws
        ws.connected.connect(lambda ws=ws: self._on_connected(ws))
        ws.textMessageReceived.connect(lambda text, ws=ws: self._on_text(ws, text))
        ws.disconnected.connect(lambda ws=ws: self._on_disconnected(ws))
        ws.errorOccurred.connect(lambda _error, ws=ws: self._on_error(ws))
        ws.open(QUrl(self.ws_url))

    def send(self, payload: dict) -> None:
        if self.is_connected():
            self.ws.sendTextMessage(json.dumps(payload, ensure_ascii=False))
            return
        self.pending.append(payload)
        self.ensure_connected()

    def close(self) -> None:
        self.token = ""
        self.pending.clear()
        ws, self.ws = self.ws, None
        if ws is not None:
            try:
                ws.close()
            except RuntimeError:
                pass
            ws.deleteLater()

    def _forget(self, ws: QWebSocket) -> None:
        if self.ws is ws:
            self.ws = None
        try:
            ws.deleteLater()
        except RuntimeError:
            pass

    def _on_connected(self, ws: QWebSocket) -> None:
        if ws is not self.ws:
            return
        ws.sendTextMessage(json.dumps({"type": "hello", "token": self.token}, ensure_ascii=False))
        queued, self.pending = self.pending, []
        for payload in queued:
            ws.sendTextMessage(json.dumps(payload, ensure_ascii=False))
        self.ready.emit()

    def _on_text(self, ws: QWebSocket, text: str) -> None:
        if ws is not self.ws:
            return
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return
        if isinstance(data, dict):
            self.message.emit(data)

    def _on_disconnected(self, ws: QWebSocket) -> None:
        if ws is not self.ws:
            return
        raw_code = ws.closeCode()
        code = int(getattr(raw_code, "value", raw_code))
        reason = ws.closeReason() or ""
        self.ws = None
        self.pending.clear()
        try:
            ws.deleteLater()
        except RuntimeError:
            pass
        self.connection_lost.emit(code, reason)

    def _on_error(self, ws: QWebSocket) -> None:
        if ws is not self.ws:
            return
        # A refused/failed handshake leaves the socket unconnected. In that
        # case disconnected() is not guaranteed to follow, so report it here.
        if ws.state() == QAbstractSocket.SocketState.UnconnectedState:
            raw_error = ws.errorString()
            self.ws = None
            self.pending.clear()
            try:
                ws.deleteLater()
            except RuntimeError:
                pass
            self.connection_lost.emit(1006, raw_error)
