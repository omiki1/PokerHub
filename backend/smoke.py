"""把网页接口和 WebSocket 走一遍。不打开浏览器。

在项目根目录执行：

    python -m backend.smoke
"""

import os
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings(
    "ignore",
    message=r"Using `httpx` with `starlette.testclient` is deprecated",
)

_db = Path(tempfile.gettempdir()) / "pokerhub-smoke.db"
if _db.exists():
    _db.unlink()
os.environ["POKERHUB_DB"] = str(_db)

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from .engine import OPENING_HAND
from .main import app


def expect(condition: bool, text: str) -> None:
    if not condition:
        raise SystemExit("失败: " + text)


def check_auth_gate(client: TestClient) -> None:
    """未登录不能查看规则、战绩，也不能开局或操作 WebSocket。"""
    protected = [
        ("GET", "/api/me"),
        ("PATCH", "/api/me"),
        ("GET", "/api/me/history"),
        ("GET", "/api/rules"),
        ("GET", "/api/rules/ddz"),
        ("GET", "/api/cards"),
        ("POST", "/api/logout"),
    ]
    for method, path in protected:
        response = client.request(method, path)
        expect(response.status_code == 401, f"未登录访问 {path} 应该返回 401")

    for path in ("/api/test/solo", "/api/test/ddz"):
        response = client.post(path)
        expect(response.status_code in (404, 405), f"免登录试玩接口 {path} 应该已经下线")

    for method, path in (("GET", "/api/me/deck"), ("PUT", "/api/me/deck")):
        response = client.request(method, path)
        expect(response.status_code in (404, 405), f"牌组管理接口 {path} 应该已经下线")

    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "start_solo"})
        expect(socket.receive_json()["type"] == "error", "未登录 WebSocket 应该被拒绝")
        socket.send_json({"type": "hello", "token": "not-a-real-token"})
        refused = socket.receive_json()
        expect(refused["type"] == "error" and "登录" in refused["message"], "无效令牌应该被拒绝")
        try:
            socket.receive_json()
            expect(False, "无效令牌的 WebSocket 应该被关闭")
        except WebSocketDisconnect:
            pass
    print("登录边界通过：未登录拿不到任何功能数据，免登录试玩接口已经下线。")


def check_logout_revokes_ws(client: TestClient) -> None:
    """退出后旧令牌和旧 WebSocket 都立刻失效。"""
    token = register(client, "logout_ws")
    headers = {"Authorization": "Bearer " + token}
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        expect(socket.receive_json()["type"] == "ready", "WebSocket 登录失败")
        expect(client.post("/api/logout", headers=headers).status_code == 200, "退出登录失败")
        try:
            socket.receive_json()
            expect(False, "退出后旧 WebSocket 还能收到消息")
        except WebSocketDisconnect:
            pass
    expect(client.get("/api/me", headers=headers).status_code == 401, "退出后旧令牌还能用")
    print("退出登录通过：旧令牌和旧 WebSocket 都已失效。")


def register(client: TestClient, username: str) -> str:
    response = client.post(
        "/api/register",
        json={"username": username, "password": "pass1234"},
    )
    expect(response.status_code == 200, username + " 注册失败: " + response.text)
    return response.json()["token"]


def check_rematch(client: TestClient) -> None:
    """打完一局点「再来一局」。人机局自己说了算，匹配局要两个人都点头。"""
    token = register(client, "rematch_solo")
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        expect(socket.receive_json()["type"] == "ready", "登录失败")
        socket.send_json({"type": "start_solo"})
        expect(socket.receive_json()["type"] == "state", "人机局没开起来")
        socket.send_json({"type": "surrender"})
        expect(socket.receive_json()["winner"] == "opponent", "投降应该判负")

        socket.send_json({"type": "rematch"})
        fresh = socket.receive_json()
        expect(fresh["type"] == "state", "再来一局应该直接开新局")
        expect(fresh["status"] == "playing", "新局应该正在打")
        expect(fresh["winner"] is None, "新局不该带着上一局的结果")
        socket.send_json({"type": "surrender"})
        socket.receive_json()

    tokens = [register(client, name) for name in ("rematch_a", "rematch_b")]
    with client.websocket_connect("/ws") as left, client.websocket_connect("/ws") as right:
        for socket, token in zip((left, right), tokens):
            socket.send_json({"type": "hello", "token": token})
            expect(socket.receive_json()["type"] == "ready", "有人登录失败")

        left.send_json({"type": "start_match"})
        expect(left.receive_json()["type"] == "waiting", "第一个人应该先排队")
        right.send_json({"type": "start_match"})
        expect(left.receive_json()["mode"] == "match", "没有配成一局")
        expect(right.receive_json()["mode"] == "match", "没有配成一局")

        left.send_json({"type": "surrender"})
        expect(left.receive_json()["winner"] == "opponent", "投降的一方判负")
        expect(right.receive_json()["winner"] == "you", "对面投降应该获胜")

        # 一个人点头不算数
        left.send_json({"type": "rematch"})
        waiting = left.receive_json()
        expect(waiting["type"] == "rematch_waiting", "一个人点头时应该等对面")
        expect(waiting["have"] == 1 and waiting["need"] == 2, "进度应该是 1/2")
        expect(right.receive_json()["type"] == "rematch_waiting", "另一个人也该看到进度")

        # 两个人都点头才开新局
        right.send_json({"type": "rematch"})
        left_again = left.receive_json()
        right_again = right.receive_json()
        expect(left_again["type"] == "state" and left_again["status"] == "playing", "两个人都点头就该开新局")
        expect(right_again["type"] == "state", "另一个人也该收到新局")
        expect(left_again["winner"] is None, "新局不该带着上一局的结果")
        expect(right_again["you"]["score"] == 0, "新局比分应该清零")
    print("再来一局通过：人机局直接开，匹配局要两个人都点头。")


def main() -> None:
    with TestClient(app) as client:
        expect(client.get("/api/health").json()["ok"] is True, "健康检查失败")
        check_auth_gate(client)
        page = client.get("/")
        expect(
            page.status_code == 200
            and 'class="auth-page"' in page.text
            and "欢迎回来" in page.text
            and "注册" in page.text,
            "登录/注册首页没有加载出来",
        )

        bad = client.post("/api/register", json={"username": "ab", "password": "123"})
        expect(bad.status_code == 400, "过短的用户名应该被拒绝")

        token = register(client, "alice")
        headers = {"Authorization": "Bearer " + token}
        rules_text = client.get("/api/rules", headers=headers).text
        expect("统一发牌" in rules_text, "规则接口缺少统一发牌")
        expect("牌组管理" not in rules_text, "规则里不该再出现牌组管理")
        expect(len(client.get("/api/cards", headers=headers).json()) == 52, "应该有 52 张牌")
        me = client.get("/api/me", headers=headers).json()
        expect(me["username"] == "alice", "个人信息不是刚注册的用户")

        renamed = client.patch("/api/me", headers=headers, json={"nickname": "爱丽丝"})
        expect(renamed.json()["nickname"] == "爱丽丝", "昵称没有保存")

        with client.websocket_connect("/ws") as socket:
            socket.send_json({"type": "hello", "token": token})
            ready = socket.receive_json()
            expect(ready["type"] == "ready", "WebSocket 没有登录成功")

            socket.send_json({"type": "start_solo"})
            state = socket.receive_json()
            expect(state["type"] == "state", "开始游戏没有返回局面")
            expect(len(state["you"]["hand"]) == OPENING_HAND, "开局手牌张数不对")
            expect(state["you"]["deck_left"] == 7, "开局牌库剩余不对")
            expect("hand" not in state["opponent"], "不应该把对手的手牌发下来")

            socket.send_json({"type": "play", "card": "NOPE"})
            refused = socket.receive_json()
            expect(refused["type"] == "error", "非法出牌没有被拒绝")

            socket.send_json({"type": "draw"})
            drawn = socket.receive_json()
            expect(drawn["type"] == "state", "抓牌没有返回局面")
            expect(len(drawn["you"]["hand"]) == OPENING_HAND + 1, "抓牌后手牌没有增加")

            socket.send_json({"type": "draw"})
            twice = socket.receive_json()
            expect(twice["type"] == "error", "同一回合抓两次应该被拒绝")

            card = drawn["you"]["hand"][0]
            socket.send_json({"type": "play", "card": card})
            after = socket.receive_json()
            expect(after["type"] == "state", "出牌没有返回局面")
            expect(after["last_trick"] is not None, "电脑没有跟牌并结算")

            socket.send_json({"type": "surrender"})
            ended = socket.receive_json()
            expect(ended["winner"] == "opponent", "投降后应该判负")

        history = client.get("/api/me/history", headers=headers).json()
        expect(len(history) == 1 and history[0]["result"] == "负", "历史没有记下投降")

        token_b = register(client, "bob")
        with client.websocket_connect("/ws") as left, client.websocket_connect("/ws") as right:
            left.send_json({"type": "hello", "token": token})
            expect(left.receive_json()["type"] == "ready", "爱丽丝重连失败")
            left.send_json({"type": "start_match"})
            expect(left.receive_json()["type"] == "waiting", "一个人不应该直接开局")

            right.send_json({"type": "hello", "token": token_b})
            expect(right.receive_json()["type"] == "ready", "鲍勃登录失败")
            right.send_json({"type": "start_match"})
            # 服务器先把局面推给先排队的人，所以先读左边，避免两边互相等待。
            left_state = left.receive_json()
            right_state = right.receive_json()
            expect(left_state["mode"] == "match" and right_state["mode"] == "match", "没有配成一局")
            expect("hand" not in left_state["opponent"], "匹配局泄露了对手手牌")
            expect(left_state["you"]["is_turn"] is True, "先进入房间的人应该先手")
            expect(right_state["you"]["is_turn"] is False, "后进入房间的人不该先手")

            left.send_json({"type": "surrender"})
            expect(left.receive_json()["winner"] == "opponent", "爱丽丝投降后应判负")
            expect(right.receive_json()["winner"] == "you", "鲍勃应该因此获胜")

        bob_headers = {"Authorization": "Bearer " + token_b}
        bob_history = client.get("/api/me/history", headers=bob_headers).json()
        expect(bob_history and bob_history[0]["result"] == "胜", "鲍勃的历史没有胜局")

        client.post("/api/logout", headers=headers)
        hidden = client.get("/api/me", headers=headers)
        expect(hidden.status_code == 401, "退出后旧令牌还能用")

        check_rematch(client)
        check_logout_revokes_ws(client)

        wrong = client.post("/api/login", json={"username": "alice", "password": "wrong-password"})
        expect(wrong.status_code == 400, "错误密码应该被拒绝")
        logged_in = client.post("/api/login", json={"username": "alice", "password": "pass1234"})
        expect(logged_in.status_code == 200 and logged_in.json()["token"], "已有账号应该能重新登录")
        expect(
            client.get("/api/me", headers={"Authorization": "Bearer " + logged_in.json()["token"]}).status_code == 200,
            "重新登录后的令牌应该有效",
        )

    print("接口自检通过。")


if __name__ == "__main__":
    main()
