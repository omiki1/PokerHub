"""好友房和快捷互动的接口自检。

在项目根目录执行：

    python -m backend.rooms_smoke
"""

import os
import tempfile
import time
import warnings
from pathlib import Path

warnings.filterwarnings(
    "ignore",
    message=r"Using `httpx` with `starlette.testclient` is deprecated",
)

_db = Path(tempfile.gettempdir()) / "pokerhub-rooms-smoke.db"
if _db.exists():
    _db.unlink()
os.environ["POKERHUB_DB"] = str(_db)
os.environ.setdefault("POKERHUB_BOT_SPEED", "0.05")

from fastapi.testclient import TestClient

from .main import QUICK_MESSAGES, app, hub


def expect(condition: bool, text: str) -> None:
    if not condition:
        raise SystemExit("失败: " + text)


def register(client: TestClient, username: str) -> tuple[str, int]:
    response = client.post("/api/register", json={"username": username, "password": "pass1234"})
    expect(response.status_code == 200, username + " 注册失败: " + response.text)
    data = response.json()
    return data["token"], data["user"]["id"]


def recv(socket, wanted: str | None = None) -> dict:
    """读一条消息；wanted 给了就跳过别的类型，直到读到它。

    意外收到服务端报错时直接失败，方便定位。
    """
    for _ in range(40):
        message = socket.receive_json()
        if message["type"] == "error" and wanted != "error":
            raise SystemExit("服务器报错: " + message["message"])
        if wanted is None or message["type"] == wanted:
            return message
    raise SystemExit("没等到想要的消息: " + str(wanted))


def recv_error(socket) -> str:
    for _ in range(40):
        message = socket.receive_json()
        if message["type"] == "error":
            return message["message"]
    raise SystemExit("没等到服务器拒绝")


def hello(socket, token: str) -> None:
    socket.send_json({"type": "hello", "token": token})
    ready = recv(socket, "ready")
    expect(ready["type"] == "ready", "WebSocket 登录失败")


def check_poker_room_and_quick_messages(client: TestClient) -> None:
    host_token, host_id = register(client, "room_poker_host")
    guest_token, guest_id = register(client, "room_poker_guest")
    outsider_token, _ = register(client, "room_poker_extra")

    with (
        client.websocket_connect("/ws") as host,
        client.websocket_connect("/ws") as guest,
        client.websocket_connect("/ws") as outsider,
    ):
        hello(host, host_token)
        hello(guest, guest_token)
        hello(outsider, outsider_token)

        host.send_json({"type": "room_create", "game": "poker"})
        room = recv(host, "room_state")
        code = room["code"]
        expect(len(code) == 6 and code.isupper(), "房间号应该是 6 位大写字符")
        expect(room["game"] == "poker" and room["capacity"] == 2, "抽牌比点好友房应该是双人房")
        expect(room["host_id"] == host_id and len(room["members"]) == 1, "房主应该是创建者")
        expect(room["members"][0]["is_host"] is True, "第一位成员应该标记为房主")
        expect(room["members"][0]["nickname"] == "room_poker_host", "房间成员昵称不对")

        host.send_json({"type": "room_leave"})
        left = recv(host, "room_left")
        expect(left["code"] == code, "离开房间回执里的房间号不对")
        # 只有一个人的房间离开后直接解散。
        guest.send_json({"type": "room_join", "code": code})
        gone = recv_error(guest)
        expect("不存在" in gone or "解散" in gone, "解散的房间不应该还能加入")

        host.send_json({"type": "room_create", "game": "poker"})
        room = recv(host, "room_state")
        code = room["code"]
        # 房间号不区分大小写。
        guest.send_json({"type": "room_join", "code": code.lower()})
        host_state = recv(host, "state")
        guest_state = recv(guest, "state")
        expect(host_state["mode"] == "match" and guest_state["mode"] == "match", "两人到齐应该自动开始匹配对局")
        expect(host_state["opponent"]["name"] == "room_poker_guest", "房主应该看到加入者的名字")
        expect(guest_state["opponent"]["name"] == "room_poker_host", "加入者应该看到房主的名字")
        expect(len(host_state["you"]["hand"]) == 3, "好友房开局应该统一发 3 张牌")
        expect(code not in hub.friend_rooms, "开局后等待房应该被收起")

        # 房间已经变成对局，第三个人不能再用旧房间号挤进来。
        outsider.send_json({"type": "room_join", "code": code})
        couldn_join = recv_error(outsider)
        expect("不存在" in couldn_join or "解散" in couldn_join, "旧房间号不应该还能加入")

        hub.quick_at.clear()
        host.send_json({"type": "quick_message", "game": "poker", "id": "well_played"})
        host_quick = recv(host, "quick_message")
        guest_quick = recv(guest, "quick_message")
        for message in (host_quick, guest_quick):
            expect(message["game"] == "poker", "快捷消息应该标出玩法")
            expect(message["from"] == host_id and message["name"] == "room_poker_host", "快捷消息发送者不对")
            expect(message["kind"] == "phrase" and message["text"] == "打得好", "快捷短语应该来自服务端白名单")
            expect(message["id"] == "well_played", "快捷消息编号不对")

        hub.quick_at.clear()
        guest.send_json({"type": "quick_message", "game": "poker", "id": "thumbs_up"})
        for socket in (host, guest):
            message = recv(socket, "quick_message")
            expect(message["from"] == guest_id, "表情发送者不对")
            expect(message["kind"] == "emoji" and message["text"] == "👍", "表情内容不对")

        # 服务端不转发任意文字。
        host.send_json({"type": "quick_message", "game": "poker", "id": "自由聊天内容"})
        refused = recv_error(host)
        expect("预设" in refused, "非白名单快捷消息应该被拒绝")

        # 连续刷屏受到冷却限制。
        hub.quick_at[host_id] = time.monotonic()
        host.send_json({"type": "quick_message", "game": "poker", "id": "beautiful"})
        too_fast = recv_error(host)
        expect("太快" in too_fast, "快捷消息应该有冷却")

        hub.quick_at.clear()
        guest.send_json({"type": "quick_message", "game": "poker", "id": "again"})
        for socket in (host, guest):
            message = recv(socket, "quick_message")
            expect(message["text"] == "再来一局", "结算前也应该能发送「再来一局」")

        host.send_json({"type": "surrender"})
        end_host = recv(host, "state")
        end_guest = recv(guest, "state")
        expect(end_host["status"] == "finished" and end_guest["status"] == "finished", "认输后对局应该结束")

        # 人机局不是房间对局，不能发快捷互动。
        host.send_json({"type": "start_solo"})
        solo = recv(host, "state")
        expect(solo["mode"] == "solo", "好友房对局结束后应该可以开人机局")
        host.send_json({"type": "quick_message", "game": "poker", "id": "well_played"})
        solo_refused = recv_error(host)
        expect("房间对局" in solo_refused, "人机局不应该允许快捷互动")
    print("抽牌比点好友房通过：创建、错误房间号、加入、人齐自动开局、快捷短语/表情、白名单、冷却都正确。")


def check_room_leave_and_logout(client: TestClient) -> None:
    host_token, host_id = register(client, "room_leave_host")
    guest_token, guest_id = register(client, "room_leave_guest")
    with (
        client.websocket_connect("/ws") as host,
        client.websocket_connect("/ws") as guest,
    ):
        hello(host, host_token)
        hello(guest, guest_token)
        host.send_json({"type": "room_create", "game": "ddz"})
        room = recv(host, "room_state")
        code = room["code"]
        expect(room["capacity"] == 3, "斗地主好友房应该是三人房")
        guest.send_json({"type": "room_join", "code": code})
        host_room = recv(host, "room_state")
        guest_room = recv(guest, "room_state")
        expect(len(host_room["members"]) == 2 and len(guest_room["members"]) == 2, "第二位玩家加入后应该有两位成员")
        expect(guest_room["host_id"] == host_id, "第二位玩家加入不该更换房主")

        host.send_json({"type": "room_leave"})
        left = recv(host, "room_left")
        expect(left["message"] == "已离开好友房", "离开房间的提示不对")
        remaining = recv(guest, "room_state")
        expect(remaining["host_id"] == guest_id, "房主离开后应该把房主交给下一位")
        expect(len(remaining["members"]) == 1 and remaining["members"][0]["id"] == guest_id, "剩余成员不对")
        expect(remaining["members"][0]["is_host"] is True, "新房主应该被标记")

        # 再创建、加入一次，用 HTTP 退出登录验证服务端也会清理好友房。
        host.send_json({"type": "room_create", "game": "ddz"})
        room = recv(host, "room_state")
        code = room["code"]
        guest.send_json({"type": "room_join", "code": code})
        recv(host, "room_state")
        recv(guest, "room_state")
        logout = client.post("/api/logout", headers={"Authorization": "Bearer " + host_token})
        expect(logout.status_code == 200, "退出登录失败")
        remaining = recv(guest, "room_state")
        expect(remaining["host_id"] == guest_id and len(remaining["members"]) == 1, "退出登录后应该从好友房移除并转交房主")
        guest.send_json({"type": "room_leave"})
        recv(guest, "room_left")
    print("好友房离开通过：主动离开、房主顺延、退出登录清理都正确。")


def check_ddz_room(client: TestClient) -> None:
    host_token, host_id = register(client, "room_ddz_host")
    second_token, second_id = register(client, "room_ddz_second")
    third_token, third_id = register(client, "room_ddz_third")
    with (
        client.websocket_connect("/ws") as host,
        client.websocket_connect("/ws") as second,
        client.websocket_connect("/ws") as third,
    ):
        for socket, token in ((host, host_token), (second, second_token), (third, third_token)):
            hello(socket, token)

        host.send_json({"type": "room_create", "game": "ddz"})
        room = recv(host, "room_state")
        code = room["code"]
        second.send_json({"type": "room_join", "code": code})
        for socket in (host, second):
            state = recv(socket, "room_state")
            expect(len(state["members"]) == 2 and state["host_id"] == host_id, "第二个人入席后的房间状态不对")

        third.send_json({"type": "room_join", "code": code})
        states = [recv(socket, "ddz_state") for socket in (host, second, third)]
        expect(all(state["mode"] == "match" for state in states), "三到齐应该开始斗地主房间对局")
        expect(all(len(state["others"]) == 2 for state in states), "斗地主应该有两位对手")
        expect(len({state["you"]["name"] for state in states}) == 3, "三位玩家的名字不应该重复")
        expect(all(len(state["you"]["hand"]) == 17 for state in states), "开局每人应该 17 张牌")

        hub.quick_at.clear()
        host.send_json({"type": "quick_message", "game": "ddz", "id": "your_turn"})
        for socket in (host, second, third):
            message = recv(socket, "quick_message")
            expect(message["game"] == "ddz" and message["from"] == host_id, "斗地主快捷消息来源不对")
            expect(message["text"] == "等你出牌" and message["kind"] == "phrase", "斗地主快捷短语内容不对")

        hub.quick_at.clear()
        second.send_json({"type": "quick_message", "game": "ddz", "id": "clap"})
        for socket in (host, second, third):
            message = recv(socket, "quick_message")
            expect(message["from"] == second_id and message["text"] == "👏", "斗地主快捷表情内容不对")

        # 斗地主对局里不能拿抽牌比点的快捷通道。
        third.send_json({"type": "quick_message", "game": "poker", "id": "well_played"})
        refused = recv_error(third)
        expect("房间对局" in refused, "没有抽牌比点房间局时不该能发抽牌比点快捷消息")

        # 快捷消息列表与前端约定的编号一致，服务端全部能转发。
        expect(len(QUICK_MESSAGES) == 14, "快捷互动白名单数量不对")
        for expected in ("well_played", "your_turn", "again", "thumbs_up", "clap"):
            expect(expected in QUICK_MESSAGES, "缺少快捷互动: " + expected)

        hub.quick_at.clear()
        third.send_json({"type": "quick_message", "game": "ddz", "id": "party"})
        for socket in (host, second, third):
            message = recv(socket, "quick_message")
            expect(message["from"] == third_id and message["text"] == "🎉", "第三位玩家也应该收到表情")
    print(f"斗地主好友房通过：三人房创建、逐位加入（{host_id}/{second_id}/{third_id}）、人齐自动开局、三人快捷互动都正确。")


def main() -> None:
    with TestClient(app) as client:
        check_poker_room_and_quick_messages(client)
        check_room_leave_and_logout(client)
        check_ddz_room(client)
    print("好友房与快捷互动自检通过。")


if __name__ == "__main__":
    main()
