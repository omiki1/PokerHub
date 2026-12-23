"""把斗地主的网页接口和 WebSocket 走一遍。不打开浏览器。

在项目根目录执行：

    python -m backend.ddz_smoke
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

_db = Path(tempfile.gettempdir()) / "pokerhub-ddz-smoke.db"
if _db.exists():
    _db.unlink()
os.environ["POKERHUB_DB"] = str(_db)
# 自检不用真等机器人"思考"，把节拍调快。真跑起来默认是 1 倍速。
os.environ.setdefault("POKERHUB_BOT_SPEED", "0.05")

from fastapi.testclient import TestClient

from . import doudizhu as ddz
from .main import DDZ_PLAY_PAUSE, app

# 机器人一步该停多久。自检里调快了，所以只要求"确实停过"。
LEAST_PAUSE = DDZ_PLAY_PAUSE * 0.5


def expect(condition: bool, text: str) -> None:
    if not condition:
        raise SystemExit("失败: " + text)


def recv(socket, wanted: str | None = None) -> dict:
    """读一条消息。wanted 给了就跳过别的类型，直到读到它。

    读到服务器报错直接当失败：自检里不该出现意料之外的错误。
    """
    for _ in range(60):
        message = socket.receive_json()
        if message["type"] == "error":
            raise SystemExit("服务器报错: " + message["message"])
        if wanted is None or message["type"] == wanted:
            return message
    raise SystemExit("没等到想要的消息: " + str(wanted))


def recv_error(socket) -> str:
    """故意发一个非法动作，读回服务器的拒绝理由。"""
    for _ in range(60):
        message = socket.receive_json()
        if message["type"] == "error":
            return message["message"]
        if message["type"] == "ddz_state":
            continue
    raise SystemExit("没等到服务器的拒绝")


def register(client: TestClient, username: str) -> str:
    response = client.post("/api/register", json={"username": username, "password": "pass1234"})
    expect(response.status_code == 200, username + " 注册失败: " + response.text)
    return response.json()["token"]


def check_bottom(state: dict) -> None:
    """底牌该盖着还是该亮出来。叫分阶段盖着，定下地主之后亮出来。"""
    expect(
        state["bottom_hidden"] is (state["phase"] == "bidding"),
        "底牌该盖着的时候盖着，该亮的时候亮出来",
    )
    if state["bottom_hidden"]:
        expect(len(state["bottom"]) == 0, "盖着的底牌不该泄露内容")
    else:
        expect(len(state["bottom"]) == ddz.BOTTOM_SIZE, "亮出来的底牌应该是 3 张")


def check_hand_size(state: dict) -> None:
    """手牌张数。地主是 20 张，农民是 17 张。"""
    wanted = ddz.HAND_SIZE + (ddz.BOTTOM_SIZE if state["you"]["is_landlord"] else 0)
    expect(len(state["you"]["hand"]) == wanted, f"手牌应该是 {wanted} 张")


def my_turn(state: dict) -> bool:
    return bool(state["you"]["is_turn"] or state["you"]["is_bid_turn"])


def check_counter(client: TestClient) -> None:
    """记牌器：登录后开一局人机，核对剩余张数和自己手里的牌对得上。"""
    token = register(client, "ddz_counter_user")
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        expect(recv(socket, "ready")["type"] == "ready", "记牌器账号登录失败")
        socket.send_json({"type": "ddz_solo"})
        state = recv(socket, "ddz_state")
        expect(state["mode"] == "solo", "应该开出一局人机")
        rows = state["remaining"]
        expect(len(rows) == len(ddz.DDZ_RANKS) + 2, "记牌器要列出 13 个点数加两张王")
        mine = len(state["you"]["hand"])
        expect(
            sum(row["left"] for row in rows) == len(ddz.all_cards()) - mine,
            "记牌器上的剩余张数不对",
        )
        # 自己手里的牌，在记牌器上不该还是满的
        for card in state["you"]["hand"]:
            rank = ddz.rank_of(card)
            total = 1 if card in (ddz.JOKER_SMALL, ddz.JOKER_BIG) else 4
            row = next(item for item in rows if item["rank"] == rank)
            expect(row["left"] < total, f"{rank} 在自己手里，记牌器不该算满")
    print("记牌器通过：剩余张数和自己手里的牌对得上。")


def ws_solo(client: TestClient) -> None:
    """登录之后的人机斗地主，走 WebSocket。"""
    token = register(client, "ddz_solo_user")
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        expect(recv(socket, "ready")["type"] == "ready", "WebSocket 登录失败")

        socket.send_json({"type": "ddz_solo"})
        state = recv(socket, "ddz_state")
        expect(state["mode"] == "solo", "人机局应该是 solo")
        check_hand_size(state)
        check_bottom(state)
        expect("hand" not in state["others"][0], "不该把对手的手牌发下来")

        chatted = False
        waited = 0.0
        steps = 0
        while state["phase"] != "finished" and steps < 400:
            steps += 1
            # 机器人在动的时候，服务器会一步一步推过来，等着就行。
            if not my_turn(state):
                state = recv(socket, "ddz_state")
                continue

            if state["phase"] == "bidding":
                socket.send_json({"type": "ddz_bid", "score": 3})
                state = recv(socket, "ddz_state")
                expect(state["you"]["is_landlord"], "叫 3 分的人应该当地主")
                expect(len(state["you"]["hand"]) == ddz.HAND_SIZE + ddz.BOTTOM_SIZE, "地主应该拿到底牌")
                expect(len(state["bottom"]) == ddz.BOTTOM_SIZE, "底牌应该亮出来")
                continue

            if not chatted:
                chatted = True
                # 故意出一手不存在的牌，服务器应该拒绝，然后还能接着打。
                socket.send_json({"type": "ddz_play", "cards": ["ZZ"]})
                expect("不在你的手里" in recv_error(socket), "非法出牌应该被拒绝")

            socket.send_json({"type": "ddz_hint"})
            options = recv(socket, "hint")["options"]
            if not options:
                # 压不过就只能不出，这也是一个正常回合。
                socket.send_json({"type": "ddz_pass"})
                state = recv(socket, "ddz_state")
                continue

            started = time.monotonic()
            socket.send_json({"type": "ddz_play", "cards": options[0]["cards"]})
            mine = recv(socket, "ddz_state")
            quick = time.monotonic() - started
            if mine["phase"] == "finished":
                state = mine
                break
            expect(not my_turn(mine), "刚出完牌不该马上又轮到自己")

            # 机器人要"想"一下才动，不能秒回。
            state = recv(socket, "ddz_state")
            waited = time.monotonic() - started - quick
            expect(waited >= LEAST_PAUSE, f"机器人该停一下再出牌，实际只等了 {waited:.3f} 秒")

        expect(state["phase"] == "finished", "联网人机局没能打完")
        expect(state["result"] is not None, "联网人机局应该有结果")
        expect(waited > 0, "整局都没等到机器人思考的时间，节拍器可能没生效")

        history = client.get("/api/me/history", headers={"Authorization": "Bearer " + token}).json()
        expect(bool(history), "打完应该有历史记录")
        expect(history[0]["game"] == "ddz", "历史里应该标成斗地主")
        expect(history[0]["mode"] == "斗地主 · 单机", "历史的玩法名字不对: " + history[0]["mode"])
        expect(history[0]["result"] in ("胜", "负"), "历史结果只能是胜或负")

        # 再来一局：人机局自己说了算
        before = len(history)
        socket.send_json({"type": "ddz_rematch"})
        again = recv(socket, "ddz_state")
        expect(again["phase"] in ("bidding", "playing"), "再来一局应该直接开新局")
        expect(
            len(again["you"]["hand"]) in (ddz.HAND_SIZE, ddz.HAND_SIZE + ddz.BOTTOM_SIZE),
            "新局手牌张数不对",
        )
        expect(again["result"] is None, "新局不该带着上一局的结果")

        # 收尾：认输，把座位腾出来。叫分阶段也能认输，所以两种阶段都收。
        while not my_turn(again) and again["phase"] != "finished":
            again = recv(socket, "ddz_state")
        if again["phase"] != "finished":
            socket.send_json({"type": "ddz_surrender"})
            while again["phase"] != "finished":
                again = recv(socket, "ddz_state")
        history = client.get("/api/me/history", headers={"Authorization": "Bearer " + token}).json()
        expect(len(history) > before, "第二局也该写进历史")
    print(f"联网人机通过：{steps} 步打完，机器人等了 {waited:.2f} 秒才出牌，再来一局和历史记录都对。")


def ws_match(client: TestClient) -> None:
    """三位玩家匹配成一局，验证座位、地主、出牌顺序、认输、结算和再来一局。"""
    tokens = [register(client, name) for name in ("ddz_a", "ddz_b", "ddz_c")]
    with (
        client.websocket_connect("/ws") as first,
        client.websocket_connect("/ws") as second,
        client.websocket_connect("/ws") as third,
    ):
        sockets = [first, second, third]
        for socket, token in zip(sockets, tokens):
            socket.send_json({"type": "hello", "token": token})
            expect(recv(socket, "ready")["type"] == "ready", "有人登录失败")

        first.send_json({"type": "ddz_match"})
        expect(recv(first, "waiting")["game"] == "ddz", "第一个人应该先排队")
        second.send_json({"type": "ddz_match"})
        expect(recv(second, "waiting")["game"] == "ddz", "第二个人应该先排队")

        third.send_json({"type": "ddz_match"})
        states = [recv(socket, "ddz_state") for socket in sockets]
        for state in states:
            expect(state["mode"] == "match", "三个人应该配成一局")
            expect(len(state["you"]["hand"]) == ddz.HAND_SIZE, "开局应该 17 张")
            expect(len(state["others"]) == 2, "应该看到两个对手")
            check_bottom(state)
        expect(len({state["seat"] for state in states}) == 3, "三个人的座位不该重复")
        expect(len({state["you"]["name"] for state in states}) == 3, "三个人的名字不该重复")

        # 已经在局里，不能再开一局人机
        first.send_json({"type": "ddz_solo"})
        expect("没打完" in recv_error(first), "有局在身时不该能再开一局")

        # 轮到谁叫分，谁就叫 3 分当地主
        bidder = next(index for index, state in enumerate(states) if state["you"]["is_bid_turn"])
        sockets[bidder].send_json({"type": "ddz_bid", "score": 3})
        states = [recv(socket, "ddz_state") for socket in sockets]
        landlord = next(index for index, state in enumerate(states) if state["you"]["is_landlord"])
        expect(landlord == bidder, "叫 3 分的人应该当地主")
        expect(len(states[landlord]["you"]["hand"]) == ddz.HAND_SIZE + ddz.BOTTOM_SIZE, "地主应该拿到底牌")
        expect(len(states[landlord]["bottom"]) == ddz.BOTTOM_SIZE, "底牌应该亮给三家看")
        expect(states[landlord]["you"]["is_turn"], "地主应该先出牌")
        for index, state in enumerate(states):
            expect(state["base"] == 3, "底分应该等于叫到的分")
            expect(state["you"]["is_landlord"] == (index == landlord), "地主标记只该有一个人有")

        # 地主出牌，下家应该看到要压的牌
        sockets[landlord].send_json({"type": "ddz_hint"})
        options = recv(sockets[landlord], "hint")["options"]
        expect(bool(options), "先出牌时应该能提示")
        sockets[landlord].send_json({"type": "ddz_play", "cards": options[0]["cards"]})
        states = [recv(socket, "ddz_state") for socket in sockets]
        contender = (landlord + 1) % 3
        expect(states[contender]["you"]["is_turn"], "出牌后应该轮到下家")
        expect(states[contender]["top"] is not None, "下家应该看到要压的牌")
        expect(states[contender]["top"]["by_you"] is False, "这手牌不是自己出的")
        expect(states[landlord]["top"]["by_you"] is True, "自己出的牌应该标成自己的")

        # 两家都不出，回到地主重新起头
        sockets[contender].send_json({"type": "ddz_pass"})
        states = [recv(socket, "ddz_state") for socket in sockets]
        last = (landlord + 2) % 3
        expect(states[last]["you"]["is_turn"], "第二家不出之后应该轮到第三家")
        sockets[last].send_json({"type": "ddz_pass"})
        states = [recv(socket, "ddz_state") for socket in sockets]
        expect(states[landlord]["you"]["is_turn"], "两家都不出，应该回到出牌的人")
        expect(states[landlord]["top"] is None, "新一轮应该清空要压的牌")

        # 地主认输，两个农民获胜
        sockets[landlord].send_json({"type": "ddz_surrender"})
        states = [recv(socket, "ddz_state") for socket in sockets]
        for index, state in enumerate(states):
            expect(state["phase"] == "finished", "认输之后对局应该结束")
            expect(state["result"] is not None, "结束后应该有结果")
            expect(state["result"]["you_win"] is (index != landlord), "认输的人判负，另外两家获胜")

        for index, token in enumerate(tokens):
            rows = client.get("/api/me/history", headers={"Authorization": "Bearer " + token}).json()
            expect(bool(rows), "三位玩家都该有历史记录")
            expect(rows[0]["game"] == "ddz", "历史里应该标成斗地主")
            expect(rows[0]["mode"] == "斗地主 · 匹配", "历史的玩法名字不对: " + rows[0]["mode"])
            expected = "胜" if index != landlord else "负"
            expect(rows[0]["result"] == expected, "历史里的胜负不对")
            if index != landlord:
                expect(rows[0]["my_score"] > 0 and rows[0]["opp_score"] == 0, "赢家应该记正分")
            else:
                expect(rows[0]["my_score"] == 0 and rows[0]["opp_score"] > 0, "输家应该记负分")

        # 再来一局：三个人都得点头
        sockets[landlord].send_json({"type": "ddz_rematch"})
        waiting = [recv(socket, "rematch_waiting") for socket in sockets]
        expect(all(item["need"] == 3 for item in waiting), "三个人才够一局")
        expect({item["have"] for item in waiting} == {1}, "只有一个人点了，进度该是 1")

        sockets[contender].send_json({"type": "ddz_rematch"})
        waiting = [recv(socket, "rematch_waiting") for socket in sockets]
        expect({item["have"] for item in waiting} == {2}, "两个人点了，进度该是 2")

        sockets[last].send_json({"type": "ddz_rematch"})
        states = [recv(socket, "ddz_state") for socket in sockets]
        expect(all(state["phase"] == "bidding" for state in states), "三个人都点头了，应该开新局")
        expect(all(len(state["you"]["hand"]) == ddz.HAND_SIZE for state in states), "新局重新发牌")
        expect(all(state["result"] is None for state in states), "新局不该带着上一局的结果")
    print("三人匹配通过：座位、地主、出牌顺序、认输结算、历史和再来一局都对。")


def check_disconnect(client: TestClient) -> None:
    """人机局里网页一关，这一局就该作废，不能挡着下次开局。"""
    token = register(client, "ddz_drop_user")
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        expect(recv(socket, "ready")["type"] == "ready", "登录失败")
        socket.send_json({"type": "ddz_solo"})
        expect(recv(socket, "ddz_state")["mode"] == "solo", "应该开出一局人机")

    # 连接断了，人机局没人接手，服务器应该把它收掉。
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "hello", "token": token})
        recv(socket, "ready")
        socket.send_json({"type": "ddz_solo"})
        state = recv(socket, "ddz_state")
        expect(state["mode"] == "solo", "掉线重连后应该还能开新的人机局")
    print("掉线处理通过：网页关掉之后，人机局不会挡住下一次开局。")


def main() -> None:
    with TestClient(app) as client:
        expect(client.get("/api/health").json()["ok"] is True, "健康检查失败")
        rules_token = register(client, "ddz_rules_user")
        rules = client.get(
            "/api/rules/ddz",
            headers={"Authorization": "Bearer " + rules_token},
        ).json()
        expect(rules["title"] == "斗地主", "斗地主规则标题不对")
        expect(any("王炸" in line for line in rules["lines"]), "规则里应该讲王炸")
        expect(any(str(ddz.HAND_SIZE) in line for line in rules["lines"]), "规则里应该写清发牌张数")

        check_counter(client)
        ws_solo(client)
        ws_match(client)
        check_disconnect(client)

        # 首页的入口放在最后查：前面接口先跑完，出问题更好定位。
        expect("斗地主" in client.get("/").text, "首页应该有斗地主的入口")

    print("斗地主接口自检通过。")


if __name__ == "__main__":
    main()
