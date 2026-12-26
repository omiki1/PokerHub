"""Application state and protocol adapter for the PySide6 client.

The controller mirrors the Vue client's rules but keeps every side effect in
Qt's event loop. All game outcomes still come from the FastAPI backend.
"""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from backend import doudizhu as ddz_rules
from backend.doudizhu import Combo

from .audio import AudioManager
from .client import ApiClient, SocketClient
from .settings import settings_store

QUICK_PHRASES = [
    {"id": "well_played", "text": "打得好"},
    {"id": "your_turn", "text": "等你出牌"},
    {"id": "again", "text": "再来一局"},
    {"id": "beautiful", "text": "漂亮"},
    {"id": "take_your_time", "text": "慢慢想"},
    {"id": "good_luck", "text": "祝你好运"},
]
QUICK_REACTIONS = [
    {"id": "thumbs_up", "text": "👍", "label": "赞"},
    {"id": "clap", "text": "👏", "label": "鼓掌"},
    {"id": "laugh", "text": "😄", "label": "开心"},
    {"id": "think", "text": "🤔", "label": "思考"},
    {"id": "fire", "text": "🔥", "label": "火热"},
    {"id": "cheer", "text": "💪", "label": "加油"},
    {"id": "party", "text": "🎉", "label": "庆祝"},
    {"id": "sweat", "text": "😅", "label": "汗"},
]

SUITS = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}
POKER_POINTS = {"J": 11, "Q": 12, "K": 13, "A": 14}
PANELS = ("lobby", "poker", "ddz", "history", "profile")


def lore_name(name: Any) -> str:
    text = str(name or "")
    if text == "电脑":
        return "灰烬看守"
    if text == "游客":
        return "无名旅人"
    return text or "旅人"


def lore_line(line: Any) -> str:
    return str(line or "").replace("电脑", "灰烬看守").replace("游客", "无名旅人")


def is_red(card: str) -> bool:
    return bool(card) and (card == "RJ" or card[0] in {"H", "D"})


def poker_point(card: str) -> int:
    rank = card[1:]
    return POKER_POINTS.get(rank, int(rank) if rank.isdigit() else 0)


def poker_rank(card: str) -> str:
    return card[1:] if len(card) > 1 else card


def poker_suit(card: str) -> str:
    return SUITS.get(card[0], card[0]) if card else ""


def ddz_rank(card: str) -> str:
    if card == "BJ":
        return "小王"
    if card == "RJ":
        return "大王"
    return card[1:]


def ddz_corner(card: str) -> str:
    if card == "BJ":
        return "小"
    if card == "RJ":
        return "大"
    return card[1:]


def ddz_suit(card: str) -> str:
    if card in {"BJ", "RJ"}:
        return "王"
    return SUITS.get(card[0], card[0])


class PokerSession(QObject):
    """Owns user-facing state, network calls and state transitions."""

    auth_changed = Signal()
    state_changed = Signal()
    panel_changed = Signal(str)
    toast_requested = Signal(str, bool)
    ddz_boom = Signal(str)

    def __init__(
        self,
        base_url: str,
        ws_url: str,
        audio: AudioManager,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.base_url = base_url.rstrip("/")
        self._settings = settings_store()
        self.http = ApiClient(self.base_url, self)
        self.socket = SocketClient(ws_url, self)
        self.audio = audio
        self._auth_epoch = 0
        self._rules_request = 0
        self._quick_seq = 0
        self._quick_timers: dict[int, QTimer] = {}
        self._reconnecting = False
        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.setInterval(2200)
        self._reconnect_timer.timeout.connect(self._reconnect_if_needed)

        # Authentication.
        self.token = str(self._settings.value("auth/token", "") or "")
        self.user: dict | None = None
        self.auth_ready = False
        self.auth_busy = False
        self.auth_mode = "login"
        self.auth_error = ""
        self.auth_notice = ""

        # Shared navigation/state.
        self.panel = "lobby"
        self.history: list[dict] = []
        self.rules: dict = {"title": "", "lines": []}
        self.rules_game = "poker"
        self.rules_loading = False

        # Poker.
        self.game: dict | None = None
        self.starting = ""
        self.waiting = False
        self.wait_game = "poker"
        self.waiting_text = ""
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""

        # Friend rooms.
        self.friend_room: dict | None = None
        self.friend_busy = False
        self.friend_action = ""
        self.friend_error = ""

        # DDZ.
        self.ddz: dict | None = None
        self.ddz_selection: list[str] = []
        self.ddz_hint_options: list[dict] = []
        self.ddz_hint_index = 0

        # Quick messages.
        self.quick_feed: dict[str, list[dict]] = {"poker": [], "ddz": []}

        self.socket.message.connect(self.on_message)
        self.socket.connection_lost.connect(self._on_socket_lost)
        self.socket.ready.connect(self._on_socket_ready)

    # ------------------------------------------------------------------ auth
    def bootstrap(self) -> None:
        """Restore a saved login, or show the sign-in page."""
        self._auth_epoch += 1
        epoch = self._auth_epoch
        self.auth_ready = False
        self.auth_busy = False
        self.auth_error = ""
        self.auth_changed.emit()
        if not self.token:
            self.auth_ready = True
            self.auth_changed.emit()
            return
        self.http.request(
            "GET",
            "/api/me",
            token=self.token,
            callback=lambda data, error, status: self._finish_bootstrap(epoch, data, error, status),
        )

    def _finish_bootstrap(self, epoch: int, data: Any, error: str, status: int) -> None:
        if epoch != self._auth_epoch:
            return
        self.auth_ready = True
        if error:
            self.token = ""
            self._settings.remove("auth/token")
            self._settings.sync()
            self.auth_mode = "login"
            self.auth_notice = ""
            self.auth_error = error if status != 401 else "登录已失效，请重新登录"
            self.auth_changed.emit()
            return
        self.user = data
        self.auth_error = ""
        self._enter_shell(toast_text="", play_turn=False)

    def set_auth_mode(self, mode: str) -> None:
        if self.auth_busy or mode not in {"login", "register"} or mode == self.auth_mode:
            return
        self.audio.play("click")
        self.auth_mode = mode
        self.auth_error = ""
        self.auth_notice = ""
        self.auth_changed.emit()

    def submit_auth(self, mode: str, username: str, password: str) -> None:
        if self.auth_busy:
            return
        self._auth_epoch += 1
        epoch = self._auth_epoch
        self.auth_busy = True
        self.auth_error = ""
        self.auth_notice = ""
        self.auth_mode = mode
        self.auth_changed.emit()
        path = "/api/register" if mode == "register" else "/api/login"
        self.http.request(
            "POST",
            path,
            payload={"username": username, "password": password},
            callback=lambda data, error, status: self._finish_auth(epoch, mode, data, error),
        )

    def _finish_auth(self, epoch: int, mode: str, data: Any, error: str) -> None:
        if epoch != self._auth_epoch:
            return
        self.auth_busy = False
        if error or not isinstance(data, dict) or "token" not in data:
            self.auth_error = error or "操作失败，请稍后重试"
            self.auth_changed.emit()
            return
        self.token = str(data["token"])
        self.user = data.get("user")
        self._settings.setValue("auth/token", self.token)
        self._settings.sync()
        self.auth_mode = "login"
        self.auth_error = ""
        self.auth_notice = ""
        self._reset_game_state()
        self.panel = "lobby"
        message = "注册成功，欢迎来到灰烬大厅" if mode == "register" else "欢迎回来，" + str((self.user or {}).get("nickname", ""))
        self._enter_shell(toast_text=message, play_turn=True)

    def _enter_shell(self, toast_text: str, play_turn: bool) -> None:
        self.auth_ready = True
        self.auth_busy = False
        self.auth_error = ""
        self.auth_notice = ""
        self._reconnecting = False
        self.socket.set_token(self.token)
        self.socket.ensure_connected()
        self.audio.unlock()
        if play_turn:
            self.audio.play("turn")
        self.auth_changed.emit()
        self.panel_changed.emit(self.panel)
        self.state_changed.emit()
        if toast_text:
            self.notify(toast_text, False)

    def logout(self) -> None:
        old_token = self.token
        if old_token:
            self.http.request("POST", "/api/logout", token=old_token, callback=lambda *_args: None)
        self._auth_epoch += 1
        self._reconnect_timer.stop()
        self.token = ""
        self._settings.remove("auth/token")
        self._settings.sync()
        self.socket.close()
        self.user = None
        self.auth_mode = "login"
        self.auth_error = ""
        self.auth_notice = "已安全退出，期待下次入席。"
        self._reset_game_state()
        self.panel = "lobby"
        self.auth_ready = True
        self.auth_busy = False
        self.auth_changed.emit()

    def expire_session(self, reason: str) -> None:
        self._auth_epoch += 1
        self._reconnect_timer.stop()
        self.token = ""
        self._settings.remove("auth/token")
        self._settings.sync()
        self.socket.close()
        self.user = None
        self.auth_mode = "login"
        self.auth_notice = ""
        self.auth_error = reason or "登录已失效，请重新登录"
        self._reset_game_state()
        self.panel = "lobby"
        self.auth_ready = True
        self.auth_busy = False
        self.auth_changed.emit()

    # ----------------------------------------------------------- state reset
    def _reset_game_state(self) -> None:
        self.game = None
        self.ddz = None
        self.ddz_selection = []
        self.ddz_hint_options = []
        self.ddz_hint_index = 0
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""
        self.starting = ""
        self.waiting = False
        self.wait_game = "poker"
        self.waiting_text = ""
        self.friend_room = None
        self.friend_busy = False
        self.friend_action = ""
        self.friend_error = ""
        self.history = []
        self.rules = {"title": "", "lines": []}
        self.rules_loading = False
        self.rules_game = "poker"
        for timer in self._quick_timers.values():
            timer.stop()
        self._quick_timers.clear()
        self.quick_feed = {"poker": [], "ddz": []}

    # --------------------------------------------------------------- helpers
    def _api(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        callback=None,
        *,
        require_auth: bool = True,
        expire_on_401: bool = True,
    ) -> None:
        token = self.token if require_auth else ""
        epoch = self._auth_epoch

        def done(data: Any, error: str, status: int) -> None:
            if expire_on_401 and status == 401 and require_auth and epoch == self._auth_epoch:
                self.expire_session(error or "登录已失效，请重新登录")
                return
            if epoch != self._auth_epoch and require_auth:
                return
            if callback is not None:
                callback(data, error, status)

        self.http.request(method, path, payload, token, done)

    def notify(self, text: str, bad: bool = False) -> None:
        if text:
            self.toast_requested.emit(str(text), bool(bad))

    def play_sfx(self, name: str) -> None:
        self.audio.play(name)

    def open_panel(self, name: str) -> None:
        if not self.user or not self.token or name not in PANELS:
            return
        if self.panel != name:
            self.audio.play("click")
        self.panel = name
        self.panel_changed.emit(name)
        self.state_changed.emit()
        if name == "profile":
            self.load_me(silent=True)
        elif name == "history":
            self.load_history()

    def load_me(self, silent: bool = True) -> None:
        def done(data: Any, error: str, _status: int) -> None:
            if error:
                if not silent and self.user:
                    self.notify(error, True)
                return
            self.user = data
            self.state_changed.emit()

        self._api("GET", "/api/me", callback=done)

    def load_history(self) -> None:
        def done(data: Any, error: str, _status: int) -> None:
            if error:
                if self.user:
                    self.notify(error, True)
                return
            self.history = list(data or [])
            self.state_changed.emit()
            self.load_me(silent=True)

        self._api("GET", "/api/me/history", callback=done)

    def save_profile(self, nickname: str) -> None:
        nick = nickname.strip()
        if not nick:
            self.notify("昵称不能为空", True)
            return
        if len(nick) > 16:
            self.notify("昵称最多 16 个字符", True)
            return
        self._api(
            "PATCH",
            "/api/me",
            {"nickname": nick},
            callback=self._finish_save_profile,
        )

    def _finish_save_profile(self, data: Any, error: str, _status: int) -> None:
        if error:
            self.notify(error, True)
            return
        self.user = data
        self.notify("昵称已保存", False)
        self.state_changed.emit()

    def load_rules(self) -> None:
        self._rules_request += 1
        request_id = self._rules_request
        game = self.rules_game
        path = "/api/rules/ddz" if game == "ddz" else "/api/rules"
        self.rules_loading = True
        self.rules = {"title": "", "lines": []}
        self.state_changed.emit()

        def done(data: Any, error: str, _status: int) -> None:
            if request_id != self._rules_request:
                return
            self.rules_loading = False
            if error:
                if self.user:
                    self.notify(error, True)
            else:
                self.rules = data or {"title": "", "lines": []}
            self.state_changed.emit()

        self._api("GET", path, callback=done)

    def open_rules(self, game: str) -> None:
        self.audio.play("click")
        self.rules_game = "ddz" if game == "ddz" else "poker"
        self.load_rules()

    def show_rules(self, game: str) -> None:
        if game == self.rules_game:
            return
        self.audio.play("click")
        self.rules_game = "ddz" if game == "ddz" else "poker"
        self.load_rules()

    # -------------------------------------------------------------- computed
    @property
    def resume_target(self) -> str:
        if self.waiting:
            return self.wait_game if self.wait_game in {"poker", "ddz"} else "poker"
        if self.friend_room:
            return self.friend_room.get("game", "poker")
        if self.ddz and self.ddz.get("phase") != "finished":
            return "ddz"
        if self.game and self.game.get("status") == "playing":
            return "poker"
        return ""

    @property
    def can_draw(self) -> bool:
        game = self.game
        if not game or game.get("status") != "playing" or not game["you"].get("is_turn"):
            return False
        you = game["you"]
        return bool(
            not you.get("drew_this_turn")
            and you.get("deck_left", 0) > 0
            and len(you.get("hand", [])) < game.get("limits", {}).get("hand", 5)
        )

    @property
    def sorted_hand(self) -> list[str]:
        if not self.game:
            return []
        return sorted(self.game["you"]["hand"], key=poker_point, reverse=True)

    @property
    def ddz_hand(self) -> list[str]:
        if not self.ddz:
            return []
        return sorted(self.ddz["you"]["hand"], key=ddz_rules.point_of, reverse=True)

    @property
    def board(self) -> dict:
        game = self.game
        if not game:
            return {"you": None, "opponent": None, "caption": ""}
        table = game.get("table") or {}
        if table.get("you") or table.get("opponent"):
            return {"you": table.get("you"), "opponent": table.get("opponent"), "caption": "本回合"}
        trick = game.get("last_trick")
        if trick:
            words = {"you": "你赢得这一回合", "opponent": "你输掉这一回合", "draw": "这一回合平局"}
            return {
                "you": trick.get("you"),
                "opponent": trick.get("opponent"),
                "caption": words.get(trick.get("result"), "本回合"),
            }
        return {"you": None, "opponent": None, "caption": "等待出牌"}

    @property
    def ddz_self_role(self) -> str:
        game = self.ddz
        if not game:
            return ""
        if game.get("bottom_hidden"):
            return "待定"
        return "地主" if game["you"].get("is_landlord") else "农民"

    def ddz_rival_views(self) -> list[dict]:
        game = self.ddz
        if not game:
            return []
        settled = not game.get("bottom_hidden")
        rows = []
        for rival in game.get("others", []):
            role = "待定"
            relation = "pending"
            if settled:
                if rival.get("is_landlord"):
                    role = "地主"
                    relation = "landlord"
                else:
                    role = "农民"
                    relation = "rival" if game["you"].get("is_landlord") else "ally"
            row = dict(rival)
            row.update({"role": role, "relation": relation})
            rows.append(row)
        rows.sort(key=lambda r: 0 if r.get("side") == "left" else 1)
        return rows

    @property
    def ddz_preview(self) -> dict | None:
        game = self.ddz
        if not game or game.get("phase") != "playing" or not self.ddz_selection:
            return None
        count = len(self.ddz_selection)
        combo = ddz_rules.parse_combo(list(self.ddz_selection))
        if combo is None:
            return {"ok": False, "label": "不成牌型", "detail": "这几张牌凑不出合法牌型", "count": count}
        top = game.get("top")
        if not top:
            return {"ok": True, "label": combo.label, "detail": "你先手，可以出", "count": count}
        target = None
        if top.get("kind"):
            target = Combo(top["kind"], int(top.get("main", 0)), int(top.get("size", 0)), str(top.get("label", "")))
        if target is None:
            target = ddz_rules.parse_combo(top.get("cards") or [])
        if target is None:
            return {"ok": True, "label": combo.label, "detail": "选牌可出，以服务器判定为准", "count": count}
        if not ddz_rules.combo_beats(combo, target):
            return {"ok": False, "label": combo.label, "detail": f"压不过上家的{target.label}", "count": count}
        return {"ok": True, "label": combo.label, "detail": f"可以压过{target.label}", "count": count}

    @property
    def ddz_result_reason(self) -> str:
        result = (self.ddz or {}).get("result") or {}
        reason = lore_line(result.get("reason", ""))
        suffix = "（春天，倍数翻倍）"
        return reason[:-len(suffix)] if reason.endswith(suffix) else reason

    @property
    def ddz_caption(self) -> str:
        game = self.ddz
        if not game:
            return ""
        if game.get("phase") == "finished":
            return "本局结束 · 尘埃落定"
        rival = next((item for item in game.get("others", []) if item.get("is_turn") or item.get("is_bid_turn")), None)
        mine = bool(game["you"].get("is_turn") or game["you"].get("is_bid_turn"))
        who = lore_name(rival.get("name", "")) if rival else ""
        if game.get("phase") == "bidding":
            if mine:
                return f"轮到你叫分 · 当前最高 {game.get('bid_high')} 分" if game.get("bid_high") else "轮到你叫分"
            return f"{who or '其他玩家'} 正在叫分…"
        if mine:
            return "轮到你出牌 · 压过桌面上的牌" if game.get("top") else "轮到你出牌 · 你先手"
        return f"{who} 正在思考…" if game.get("bot_thinking") else f"等待 {who} 出牌…"

    @property
    def wait_text(self) -> str:
        return "三位旅人凑齐后会自动开局。" if self.wait_game == "ddz" else "另一位旅人入席后会自动开局。"

    def visible_quick_feed(self) -> list[dict]:
        game = "ddz" if self.panel == "ddz" else "poker"
        return self.quick_feed.get(game, [])

    # -------------------------------------------------------------- gameplay
    def send(self, payload: dict) -> None:
        if not self.token or not self.user:
            self.notify("请先登录", True)
            return
        self.socket.send(payload)

    def start_solo(self) -> None:
        if not self.user or self.starting:
            return
        self.audio.play("click")
        self.panel = "poker"
        self.starting = "poker_solo"
        self.waiting = False
        self.waiting_text = ""
        self.panel_changed.emit("poker")
        self.state_changed.emit()
        self.send({"type": "start_solo"})

    def start_match(self) -> None:
        if not self.user or self.starting:
            return
        self.audio.play("click")
        self.panel = "poker"
        self.wait_game = "poker"
        self.starting = "poker_match"
        self.waiting = False
        self.waiting_text = ""
        self.panel_changed.emit("poker")
        self.state_changed.emit()
        self.send({"type": "start_match"})

    def start_ddz_solo(self) -> None:
        if not self.user or self.starting:
            return
        self.audio.play("click")
        self.panel = "ddz"
        self.starting = "ddz_solo"
        self.waiting = False
        self.waiting_text = ""
        self.ddz_selection = []
        self.panel_changed.emit("ddz")
        self.state_changed.emit()
        self.send({"type": "ddz_solo"})

    def start_ddz_match(self) -> None:
        if not self.user or self.starting:
            return
        self.audio.play("click")
        self.panel = "ddz"
        self.wait_game = "ddz"
        self.starting = "ddz_match"
        self.waiting = False
        self.waiting_text = ""
        self.panel_changed.emit("ddz")
        self.state_changed.emit()
        self.send({"type": "ddz_match"})

    def cancel_match(self) -> None:
        self.send({"type": "ddz_cancel_match" if self.wait_game == "ddz" else "cancel_match"})
        self.audio.play("click")

    def draw_card(self) -> None:
        self.send({"type": "draw"})

    def play_card(self, card: str) -> None:
        self.send({"type": "play", "card": card})
        self.audio.play("play")

    def surrender(self, kind: str) -> None:
        if kind == "ddz":
            if not self.ddz or self.ddz.get("phase") == "finished":
                self.notify("当前没有进行中的斗地主", True)
                return
            self.ddz_selection = []
            self.send({"type": "ddz_surrender"})
            self.state_changed.emit()
            return
        if not self.game or self.game.get("status") != "playing":
            self.notify("当前没有进行中的抽牌比点对局", True)
            return
        self.send({"type": "surrender"})

    def leave_poker(self) -> None:
        self._clear_quick_feed("poker")
        self.game = None
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""
        self.starting = ""
        self.waiting_text = ""
        self.waiting = False
        self.panel = "poker"
        self.panel_changed.emit("poker")
        self.state_changed.emit()

    def leave_ddz(self) -> None:
        self._clear_quick_feed("ddz")
        self.friend_error = ""
        self.ddz = None
        self.ddz_selection = []
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""
        self.starting = ""
        self.waiting_text = ""
        self.waiting = False
        self.panel = "ddz"
        self.panel_changed.emit("ddz")
        self.state_changed.emit()

    def rematch_poker(self) -> None:
        self.rematch_waiting = True
        self.rematch_voted = True
        self.rematch_message = "已点头，等对面…" if self.game and self.game.get("mode") == "match" else "正在开新的一局…"
        self.notify(self.rematch_message, False)
        self.state_changed.emit()
        self.send({"type": "rematch"})

    def rematch_ddz(self) -> None:
        self.ddz_selection = []
        self.ddz_hint_options = []
        self.rematch_waiting = True
        self.rematch_voted = True
        self.rematch_message = "已点头，等其他人…" if self.ddz and self.ddz.get("mode") == "match" else "正在开新的一局…"
        self.notify(self.rematch_message, False)
        self.state_changed.emit()
        self.send({"type": "ddz_rematch"})

    def ddz_bid(self, score: int) -> None:
        self.ddz_selection = []
        self.state_changed.emit()
        self.send({"type": "ddz_bid", "score": int(score)})
        self.audio.play("chip")

    def ddz_play(self) -> None:
        if not self.ddz_selection:
            self.notify("先点手牌选牌", True)
            return
        cards = list(self.ddz_selection)
        self.ddz_selection = []
        self.send({"type": "ddz_play", "cards": cards})
        self.audio.play("play")
        self.state_changed.emit()

    def ddz_pass(self) -> None:
        self.ddz_selection = []
        self.send({"type": "ddz_pass"})
        self.audio.play("pass")
        self.state_changed.emit()

    def ddz_hint(self) -> None:
        self.send({"type": "ddz_hint"})
        self.audio.play("click")

    def ddz_toggle(self, card: str) -> None:
        if not self.ddz or self.ddz.get("phase") != "playing" or not self.ddz["you"].get("is_turn"):
            return
        if card in self.ddz_selection:
            self.ddz_selection.remove(card)
        else:
            self.ddz_selection.append(card)
        self.audio.play("select")
        self.state_changed.emit()

    def ddz_clear(self) -> None:
        if self.ddz_selection:
            self.audio.play("click")
        self.ddz_selection = []
        self.state_changed.emit()

    def ddz_is_bottom_card(self, card: str) -> bool:
        game = self.ddz
        if not game or not game["you"].get("is_landlord") or game.get("bottom_hidden"):
            return False
        return card in (game.get("bottom") or [])

    # ------------------------------------------------------------- friend rooms
    def create_friend_room(self, game: str) -> None:
        if self.friend_busy or not self.user:
            return
        self.friend_busy = True
        self.friend_action = "create"
        self.friend_error = ""
        self.state_changed.emit()
        self.send({"type": "room_create", "game": "ddz" if game == "ddz" else "poker"})

    def join_friend_room(self, raw_code: str) -> None:
        if self.friend_busy or not self.user:
            return
        code = raw_code.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{6}", code):
            self.friend_error = "请输入 6 位房间号（字母和数字）"
            self.audio.play("pass")
            self.state_changed.emit()
            return
        self.friend_busy = True
        self.friend_action = "join"
        self.friend_error = ""
        self.state_changed.emit()
        self.send({"type": "room_join", "code": code})

    def leave_friend_room(self) -> None:
        if not self.friend_room:
            return
        self.send({"type": "room_leave"})
        self.audio.play("click")

    # ----------------------------------------------------------- quick messages
    def send_quick(self, message_id: str) -> None:
        if not self.user:
            return
        game = "ddz" if self.panel == "ddz" else "poker"
        self.send({"type": "quick_message", "game": game, "id": message_id})

    def _clear_quick_feed(self, game: str | None = None) -> None:
        names = [game] if game else ["poker", "ddz"]
        for name in names:
            for item in self.quick_feed.get(name, []):
                timer = self._quick_timers.pop(int(item["key"]), None)
                if timer is not None:
                    timer.stop()
                    timer.deleteLater()
            self.quick_feed[name] = []

    def _expire_quick(self, game: str, key: int) -> None:
        timer = self._quick_timers.pop(key, None)
        if timer is not None:
            timer.deleteLater()
        items = self.quick_feed.get(game, [])
        for index, item in enumerate(items):
            if item.get("key") == key:
                del items[index]
                self.state_changed.emit()
                return

    def _receive_quick(self, payload: dict) -> None:
        game = payload.get("game")
        if game not in {"poker", "ddz"} or payload.get("kind") not in {"phrase", "emoji"}:
            return
        text = str(payload.get("text") or "")
        if not text:
            return
        self._quick_seq += 1
        key = self._quick_seq
        own = bool(self.user and payload.get("from") == self.user.get("id"))
        item = {
            "key": key,
            "game": game,
            "from": payload.get("from"),
            "name": str(payload.get("name") or "旅人"),
            "kind": payload.get("kind"),
            "text": text,
            "own": own,
        }
        items = self.quick_feed[game]
        items.append(item)
        if len(items) > 4:
            items.pop(0)
        self.audio.play("select" if payload.get("kind") == "emoji" else "point")
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(6150)
        timer.timeout.connect(lambda game=game, key=key: self._expire_quick(game, key))
        self._quick_timers[key] = timer
        timer.start()
        self.state_changed.emit()

    # ------------------------------------------------------------ socket input
    def _on_socket_ready(self) -> None:
        if self._reconnecting:
            self._reconnecting = False
            self.notify("实时连接已恢复", False)

    def _on_socket_lost(self, code: int, reason: str) -> None:
        if not self.token or not self.user:
            return
        if code == 4001:
            self.expire_session("账号已在另一处登录，请重新登录")
            return
        if code == 4401:
            self.expire_session("登录已失效，请重新登录")
            return
        if not self._reconnecting:
            self._reconnecting = True
            self.notify("实时连接已断开，正在重新连接…", True)
        if not self._reconnect_timer.isActive():
            self._reconnect_timer.start()

    def _reconnect_if_needed(self) -> None:
        if not self.token or not self.user:
            return
        if not self.socket.is_connected():
            self.socket.set_token(self.token)
            self.socket.ensure_connected()

    def on_message(self, message: dict) -> None:
        kind = message.get("type")
        if kind == "ready":
            return
        if kind == "room_state":
            self.friend_room = message
            self.friend_busy = False
            self.friend_action = ""
            self.friend_error = ""
            self.waiting = False
            self.waiting_text = ""
            self.starting = ""
            self.panel = message.get("game") if message.get("game") in {"poker", "ddz"} else "poker"
            self.panel_changed.emit(self.panel)
            self.state_changed.emit()
            return
        if kind == "room_left":
            self.friend_room = None
            if not self.friend_busy:
                self.friend_error = ""
                self.friend_action = ""
                self.notify(str(message.get("message") or "已离开好友房"), False)
            self.state_changed.emit()
            return
        if kind == "quick_message":
            self._receive_quick(message)
            return
        if kind == "waiting":
            self.waiting = True
            self.wait_game = message.get("game") if message.get("game") == "ddz" else "poker"
            self.waiting_text = str(message.get("message") or "")
            self.starting = ""
            self.friend_room = None
            self.friend_busy = False
            self.friend_action = ""
            self.friend_error = ""
            self.panel = self.wait_game
            self.panel_changed.emit(self.panel)
            self.state_changed.emit()
            return
        if kind == "cancelled":
            self.waiting = False
            self.waiting_text = ""
            self.starting = ""
            self.notify(str(message.get("message") or "已取消匹配"), False)
            self.state_changed.emit()
            return
        if kind == "error":
            self.starting = ""
            text = str(message.get("message") or "操作失败")
            if self.friend_busy:
                self.friend_busy = False
                self.friend_action = ""
                self.friend_error = text
                self.audio.play("pass")
                self.state_changed.emit()
                return
            self.rematch_waiting = False
            self.rematch_voted = False
            self.rematch_message = ""
            self.notify(text, True)
            self.state_changed.emit()
            return
        if kind == "rematch_waiting":
            self.rematch_waiting = True
            self.rematch_message = str(message.get("message") or "有人想再来一局，等你点头")
            self.notify(self.rematch_message, False)
            self.state_changed.emit()
            return
        if kind == "state":
            self.apply_state(message)
            return
        if kind == "ddz_state":
            self.apply_ddz(message)
            return
        if kind == "hint":
            self.apply_hint(message.get("options") or [])
            return

    def apply_state(self, state: dict) -> None:
        previous = self.game
        was_my_turn = bool(previous and previous.get("status") == "playing" and previous["you"].get("is_turn"))
        old_score = (previous["you"].get("score", 0) + previous["opponent"].get("score", 0)) if previous else -1
        new_score = state["you"].get("score", 0) + state["opponent"].get("score", 0)
        fresh_deal = (
            state.get("status") == "playing"
            and state.get("round_no") == 1
            and (not previous or previous.get("status") == "finished")
        )
        drew_card = bool(
            previous
            and previous.get("status") == "playing"
            and state.get("status") == "playing"
            and state["you"].get("deck_left") == previous["you"].get("deck_left", 0) - 1
            and len(state["you"].get("hand", [])) == len(previous["you"].get("hand", [])) + 1
        )
        finished_now = bool(previous and previous.get("status") == "playing" and state.get("status") == "finished")
        scored = bool(previous and state.get("last_trick") and new_score > old_score and not finished_now)
        reacted = False
        if fresh_deal:
            self.audio.play("deal")
            reacted = True
        if drew_card:
            self.audio.play("draw")
            reacted = True
        if scored:
            self.audio.play("point")
            reacted = True
        if finished_now:
            self.audio.play("win" if state.get("winner") == "you" else "lose")
            reacted = True
        if not reacted and previous and state.get("status") == "playing" and state["you"].get("is_turn") and not was_my_turn:
            self.audio.play("turn")

        self.waiting = False
        self.waiting_text = ""
        self.starting = ""
        self.friend_busy = False
        self.friend_action = ""
        self.friend_error = ""
        self.game = state
        self.panel = "poker"
        if self.friend_room and self.friend_room.get("game") == "poker":
            self.friend_room = None
        if fresh_deal:
            self._clear_quick_feed("poker")
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""
        self.panel_changed.emit("poker")
        self.state_changed.emit()
        if state.get("status") == "finished" and self.user:
            self.load_history()

    def apply_ddz(self, state: dict) -> None:
        previous = self.ddz
        before = int(previous.get("bombs", 0)) if previous else 0
        fresh_deal = not previous or previous.get("phase") == "finished"
        bomb_event = int(state.get("bombs", 0)) > before
        finished_now = bool(previous and previous.get("phase") != "finished" and state.get("phase") == "finished" and state.get("result"))
        was_my_turn = bool(previous and (previous["you"].get("is_turn") or previous["you"].get("is_bid_turn")))
        now_my_turn = bool(state["you"].get("is_turn") or state["you"].get("is_bid_turn"))

        self.waiting = False
        self.waiting_text = ""
        self.starting = ""
        self.friend_busy = False
        self.friend_action = ""
        self.friend_error = ""
        self.ddz = state
        self.panel = "ddz"
        if self.friend_room and self.friend_room.get("game") == "ddz":
            self.friend_room = None
        if fresh_deal:
            self._clear_quick_feed("ddz")
        self.rematch_waiting = False
        self.rematch_voted = False
        self.rematch_message = ""

        self.ddz_selection = [card for card in self.ddz_selection if card in state["you"].get("hand", [])]
        self.ddz_hint_options = []
        self.ddz_hint_index = 0
        if state.get("phase") != "playing" or not state["you"].get("is_turn"):
            self.ddz_selection = []

        self.panel_changed.emit("ddz")
        self.state_changed.emit()

        if bomb_event:
            latest = (state.get("log") or [""])[-1]
            kind = "王炸" if "王炸" in latest else "炸弹"
            self.audio.play("bomb")
            self.ddz_boom.emit(kind)
        if fresh_deal and state.get("phase") != "finished":
            self.audio.play("deal")
        if finished_now:
            self.audio.play("win" if (state.get("result") or {}).get("you_win") else "lose")
        elif previous and previous.get("phase") != "finished" and state.get("phase") != "finished" and now_my_turn and not was_my_turn and not bomb_event:
            self.audio.play("turn")
        if state.get("phase") == "finished" and self.user:
            self.load_history()

    def apply_hint(self, options: list[dict]) -> None:
        self.ddz_hint_options = list(options or [])
        if not self.ddz_hint_options:
            self.ddz_selection = []
            self.notify("没有能压过的牌，只能点「不出」", False)
            self.state_changed.emit()
            return
        option = self.ddz_hint_options[self.ddz_hint_index % len(self.ddz_hint_options)]
        order = self.ddz_hint_index + 1
        self.ddz_hint_index = order % len(self.ddz_hint_options)
        self.ddz_selection = list(option.get("cards") or [])
        total = len(self.ddz_hint_options)
        if total > 1:
            self.notify(f"提示 {((order - 1) % total) + 1}/{total}：{option.get('label', '')}，再点一次换一种", False)
        else:
            self.notify(f"提示：{option.get('label', '')}", False)
        self.state_changed.emit()
