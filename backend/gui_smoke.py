"""Native desktop front-end smoke test.

Run from the project root:

    python -m backend.gui_smoke

The test opens a real Qt window against an embedded temporary FastAPI backend
and a temporary SQLite file. It covers registration, both solo games, the
two-player matchmaking flow, rematch voting, quick messages, friend rooms,
rules, sound settings, history and profile editing. No production data is used.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time

_DB_DIR = tempfile.mkdtemp(prefix="pokerhub-gui-smoke-")
os.environ["POKERHUB_DB"] = os.path.join(_DB_DIR, "pokerhub-gui-smoke.db")
os.environ["POKERHUB_DISABLE_AUDIO"] = "1"
os.environ["POKERHUB_BOT_SPEED"] = "0.02"
os.environ["POKERHUB_SETTINGS_FILE"] = os.path.join(_DB_DIR, "pokerhub-gui-smoke.ini")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from gui.app import EmbeddedBackend, find_free_port
from gui.dialogs import QuickDialog, RulesDialog, SoundDialog
from gui.settings import settings_store
from gui.theme import apply_appearance


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("失败：" + message)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    apply_appearance(app)

    from gui.audio import AudioManager
    from gui.session import PokerSession
    from gui.window import MainWindow

    port = find_free_port()
    backend = EmbeddedBackend("127.0.0.1", port)
    backend.start()
    backend.wait_ready()
    base = f"http://127.0.0.1:{port}"
    ws = f"ws://127.0.0.1:{port}/ws"
    audio = AudioManager()
    sessions: list[PokerSession] = []
    windows: list[MainWindow] = []

    def pump(ms: int = 80) -> None:
        end = time.monotonic() + ms / 1000.0
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.008)

    def wait(predicate, timeout: float = 10.0, label: str = "") -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            app.processEvents()
            if predicate():
                pump(70)
                return True
            time.sleep(0.01)
        print("等待超时：" + label)
        return False

    def click(widget) -> None:
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        pump(30)

    def modal_action(handler) -> None:
        def attempt(attempts: int = 35) -> None:
            dialog = QApplication.activeModalWidget()
            if dialog is None:
                if attempts > 0:
                    QTimer.singleShot(80, lambda: attempt(attempts - 1))
                return
            handler(dialog)

        QTimer.singleShot(120, attempt)

    def open_client() -> tuple[PokerSession, MainWindow]:
        # Simulated clients are independent accounts in one process. Do not let
        # the next client restore the previous client's saved desktop token.
        settings_store().remove("auth/token")
        session = PokerSession(base, ws, audio)
        window = MainWindow(session, audio)
        window.show()
        session.bootstrap()
        expect(wait(lambda: session.auth_ready and not session.user, label="auth page"), "登录页未出现")
        sessions.append(session)
        windows.append(window)
        return session, window

    def register(session: PokerSession, window: MainWindow, prefix: str) -> str:
        username = prefix + "_" + str(time.time_ns() % 10_000_000)
        window.auth_page.register_tab.click()
        pump(100)
        window.auth_page.username_input.setText(username)
        window.auth_page.password_input.setText("pass1234")
        window.auth_page.confirm_input.setText("pass1234")
        click(window.auth_page.submit)
        expect(wait(lambda: session.user is not None, label="register"), f"注册失败：{session.auth_error}")
        expect(wait(lambda: session.socket.is_connected(), label="websocket"), "WebSocket 未连接")
        pump(220)
        return username

    def finish_ddz_by_hints(session: PokerSession, window: MainWindow) -> None:
        steps = 0
        while session.ddz["phase"] != "finished" and steps < 260:
            steps += 1
            expect(
                wait(
                    lambda: session.ddz["phase"] == "finished"
                    or session.ddz["you"]["is_turn"]
                    or session.ddz["you"]["is_bid_turn"],
                    timeout=10,
                    label="ddz turn",
                ),
                "斗地主未轮到玩家或未结束",
            )
            game = session.ddz
            if game["phase"] == "finished":
                return
            previous = game
            if game["phase"] == "bidding":
                click(window.ddz_page.bid_buttons[3])
            else:
                click(window.ddz_page.hint_btn)
                pump(100)
                if session.ddz_selection:
                    preview = session.ddz_preview
                    expect(bool(preview and preview["ok"]), "提示选中的牌应有合法牌型")
                    expect(window.ddz_page.play_btn.isEnabled(), "合法牌型应可出牌")
                    click(window.ddz_page.play_btn)
                else:
                    expect(window.ddz_page.pass_btn.isEnabled(), "没有提示时应可不出")
                    click(window.ddz_page.pass_btn)
            expect(wait(lambda: session.ddz is not previous, timeout=6, label="ddz action"), "斗地主动作没有回包")
        expect(session.ddz["phase"] == "finished", "斗地主在限定步数内没有结束")

    try:
        s1, w1 = open_client()

        # Auth validation, password visibility and registration through the form.
        s1.set_auth_mode("register")
        pump(100)
        click(w1.auth_page.submit)
        expect(w1.auth_page.field_errors["username"] == "请输入用户名", "用户名为空时应提示")
        expect(w1.auth_page.field_errors["confirm"] == "请再次输入密码", "确认密码为空时应提示")
        w1.auth_page.username_input.setText("ab")
        w1.auth_page.password_input.setText("123")
        w1.auth_page.confirm_input.setText("456")
        click(w1.auth_page.submit)
        expect("3–16" in w1.auth_page.field_errors["username"], "用户名格式校验错误")
        expect("4–32" in w1.auth_page.field_errors["password"], "密码长度校验错误")
        expect(w1.auth_page.field_errors["confirm"] == "两次输入的密码不一致", "确认密码应保持一致")
        w1.auth_page.password_eye.click()
        expect(w1.auth_page.password_input.echoMode() == w1.auth_page.password_input.EchoMode.Normal, "显示密码失败")
        w1.auth_page.password_eye.click()
        w1.auth_page.username_input.setText("smoke_" + str(time.time_ns() % 10_000_000))
        w1.auth_page.password_input.setText("pass1234")
        w1.auth_page.confirm_input.setText("pass1234")
        click(w1.auth_page.submit)
        expect(wait(lambda: s1.user is not None, label="register ui"), "注册未成功")
        expect(wait(lambda: s1.socket.is_connected()), "WebSocket 未连接")
        pump(250)
        expect(w1._current_key == "lobby", "注册后应进入大厅")

        # ---- 抽牌比点：UI 点击抓牌、出牌、结算、再来一局、离开
        click(w1.topbar.nav_buttons["poker"])
        expect(w1._current_key == "hub_poker", "应进入抽牌比点玩法页")
        click(w1.hub_poker.solo_btn)
        expect(wait(lambda: s1.game is not None, label="poker start"), "抽牌比点没有开局")
        expect(len(w1.poker_page.hand.buttons) == 3, "开局应有 3 张手牌")
        previous = s1.game
        click(w1.poker_page.draw_btn)
        expect(wait(lambda: s1.game is not previous, label="poker draw"), "抓牌没有回包")
        expect(s1.game["you"]["deck_left"] == previous["you"]["deck_left"] - 1, "牌库应减少一张")
        previous = s1.game
        click(w1.poker_page.hand.buttons[-1])
        expect(
            wait(lambda: s1.game is not previous and (s1.game["you"]["is_turn"] or s1.game["status"] == "finished"), label="poker play"),
            "出牌后没有回到玩家回合",
        )
        previous = s1.game
        s1.surrender("poker")
        expect(wait(lambda: s1.game is not previous and s1.game["status"] == "finished", label="poker finish"), "投降未结算")
        expect(w1.poker_page.result_bar.isVisible(), "结算条应显示")
        previous = s1.game
        click(w1.poker_page.rematch_btn)
        expect(wait(lambda: s1.game is not previous and s1.game["status"] == "playing", label="poker rematch"), "人机再来一局失败")
        expect(s1.game["round_no"] == 1 and s1.game["you"]["score"] == 0, "再来一局应重置比分")
        s1.surrender("poker")
        expect(wait(lambda: s1.game["status"] == "finished"), "第二局未结算")
        click(w1.poker_page.leave_btn)
        expect(wait(lambda: s1.game is None and w1._current_key == "hub_poker"), "离开牌桌失败")

        # ---- 斗地主：上面用真实按钮完成一整局
        click(w1.topbar.nav_buttons["ddz"])
        expect(w1._current_key == "hub_ddz", "应进入斗地主玩法页")
        click(w1.hub_ddz.solo_btn)
        expect(wait(lambda: s1.ddz is not None, label="ddz start"), "斗地主没有开局")
        expect(len(w1.ddz_page.hand.buttons) == 17, "斗地主开局应有 17 张手牌")
        finish_ddz_by_hints(s1, w1)
        expect(w1.ddz_page.result_bar.isVisible(), "斗地主结算应显示")
        previous = s1.ddz
        click(w1.ddz_page.rematch_btn)
        expect(wait(lambda: s1.ddz is not previous and s1.ddz["phase"] != "finished", label="ddz rematch"), "斗地主再来一局失败")
        s1.surrender("ddz")
        expect(wait(lambda: s1.ddz["phase"] == "finished"), "斗地主认输未结算")
        click(w1.ddz_page.leave_btn)
        expect(wait(lambda: s1.ddz is None and w1._current_key == "hub_ddz"), "斗地主离开失败")
        print("单机对局通过：抽牌比点抓牌/出牌/结算/再来一局，斗地主整局自动出牌")

        # ---- 历史、个人中心
        click(w1.topbar.nav_buttons["history"])
        expect(wait(lambda: w1._current_key == "history"), "历史页未打开")
        expect(wait(lambda: len(s1.history) >= 4, label="history rows"), "历史记录不足")
        click(w1.topbar.nav_buttons["profile"])
        expect(wait(lambda: w1._current_key == "profile"), "个人中心未打开")
        w1.profile_page.nick_input.setText("夜航牌手")
        click(w1.profile_page.save_btn)
        expect(wait(lambda: s1.user["nickname"] == "夜航牌手", label="nickname"), "昵称未保存")
        expect(w1.topbar.name_label.text() == "夜航牌手", "顶栏昵称未同步")
        print("历史与个人中心通过")

        # ---- 规则弹层与声音设置
        rules = RulesDialog(s1, w1)
        s1.open_rules("poker")
        expect(wait(lambda: bool(s1.rules.get("lines")), label="rules poker"), "抽牌比点规则未加载")
        rules.show()
        pump(80)
        rules.ddz_tab.click()
        expect(wait(lambda: s1.rules_game == "ddz" and not s1.rules_loading and len(s1.rules.get("lines", [])) >= 10), "斗地主规则未加载")
        rules.close()
        pump(60)
        bgm_before = audio.bgm
        sound = SoundDialog(audio, w1)
        sound.show()
        pump(80)
        click(sound.bgm_switch)
        expect(audio.bgm is (not bgm_before), "声音开关未切换")
        expect(str(settings_store().value("audio/bgm")).lower() == str(audio.bgm).lower(), "声音开关未持久化")
        sound.bgm_slider.setValue(61)
        pump(50)
        expect(abs(audio.bgm_volume - 0.61) < 0.001, "声音滑杆未生效")
        click(sound.bgm_switch)
        sound.close()
        print("规则与声音设置通过")

        # ---- 第二个客户端：匹配、快捷互动、一局牌、双方再来一局、好友房
        s2, w2 = open_client()
        register(s2, w2, "peer")
        s1.open_panel("poker")
        pump(100)
        click(w1.hub_poker.match_btn)
        expect(wait(lambda: s1.waiting, label="match wait"), "先进入匹配的一方应在等待")
        expect(w1._current_key == "waiting", "等待页未显示")
        s2.open_panel("poker")
        pump(100)
        click(w2.hub_poker.match_btn)
        expect(wait(lambda: s1.game is not None and s2.game is not None, label="match start"), "双人匹配没有开局")
        expect(s1.game["mode"] == "match" and s2.game["mode"] == "match", "应为房间匹配对局")

        def use_quick(dialog) -> None:
            expect(isinstance(dialog, QuickDialog), "应打开快捷互动弹窗")
            buttons = [b for b in dialog.findChildren(QPushButton) if b.property("kind") == "quick"]
            expect(len(buttons) == 6, "快捷短语应有 6 个")
            click(buttons[0])

        modal_action(use_quick)
        click(w1.poker_page.quick_btn)
        expect(wait(lambda: s1.quick_feed["poker"] and s2.quick_feed["poker"], label="quick message"), "快捷消息未广播")
        expect(s2.quick_feed["poker"][-1]["own"] is False, "对方消息不应标记为自己")
        expect(w1.poker_page.quick_bar.isVisible() and w2.poker_page.quick_bar.isVisible(), "快捷气泡未显示")

        expect(wait(lambda: s1.game["you"]["is_turn"] or s2.game["you"]["is_turn"]), "应有一方可以出牌")
        first, second = (s1, s2) if s1.game["you"]["is_turn"] else (s2, s1)
        first_window, second_window = (w1, w2) if first is s1 else (w2, w1)
        previous = first.game
        click(first_window.poker_page.hand.buttons[-1])
        expect(wait(lambda: second.game["you"]["is_turn"] or second.game["status"] == "finished", label="trick second"), "对手没有获得回合")
        if second.game["status"] == "playing":
            click(second_window.poker_page.hand.buttons[-1])
            expect(wait(lambda: first.game["round_no"] > previous["round_no"] or first.game["status"] == "finished", label="trick resolve"), "一回合没有结算")
        first.surrender("poker")
        expect(wait(lambda: s1.game["status"] == "finished" and s2.game["status"] == "finished", label="match finish"), "匹配局未结算")
        expect(s2.game["winner"] == "you", "投降方的对手应获胜")
        click(w1.poker_page.rematch_btn)
        expect(wait(lambda: s1.rematch_waiting and s2.rematch_waiting, label="rematch wait"), "再来一局投票未同步")
        expect(not w1.poker_page.rematch_btn.isEnabled(), "已点头的一方不应重复投票")
        expect(w2.poker_page.rematch_btn.isEnabled(), "未点头的一方应仍可再来一局")
        click(w2.poker_page.rematch_btn)
        expect(wait(lambda: s1.game["status"] == "playing" and s2.game["status"] == "playing" and s1.game["round_no"] == 1, label="rematch new game"), "双方点头后没有开新局")
        s1.surrender("poker")
        expect(wait(lambda: s1.game["status"] == "finished" and s2.game["status"] == "finished"), "新局未结算")
        click(w1.poker_page.leave_btn)
        click(w2.poker_page.leave_btn)
        expect(wait(lambda: s1.game is None and s2.game is None), "离开匹配牌桌失败")
        print("双人匹配、快捷互动和再来一局投票通过")

        def create_friend(dialog) -> None:
            click(dialog.create_btn)

        modal_action(create_friend)
        click(w1.hub_poker.friend_btn)
        expect(wait(lambda: s1.friend_room is not None, label="friend create"), f"创建好友房失败：{s1.friend_error}")
        expect(w1._current_key == "waiting", "好友房等待页未显示")
        code = s1.friend_room["code"]
        expect(len(code) == 6, "好友房号应为 6 位")

        def join_friend(dialog) -> None:
            dialog.code_input.setText(code.lower())
            expect(dialog.code_input.text() == code, "房间号输入应自动转大写")
            click(dialog.join_btn)

        modal_action(join_friend)
        click(w2.hub_poker.friend_btn)
        expect(wait(lambda: s1.game is not None and s2.game is not None and s1.game["mode"] == "match", label="friend game"), "好友房人齐后没有自动开局")
        expect(s1.friend_room is None and s2.friend_room is None, "开局后等待房应关闭")
        s1.surrender("poker")
        expect(wait(lambda: s1.game["status"] == "finished" and s2.game["status"] == "finished"), "好友房对局未结算")
        click(w1.poker_page.leave_btn)
        click(w2.poker_page.leave_btn)
        expect(wait(lambda: s1.game is None and s2.game is None), "好友房对局后离开失败")
        print("好友房创建、输入房间号加入、人齐自动开局通过")
        print("GUI 自检全部通过")
        return 0
    finally:
        for window in windows:
            window.close()
        backend.stop()
        pump(120)
        shutil.rmtree(_DB_DIR, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
