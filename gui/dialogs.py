"""Modal dialogs for rules, friend rooms, quick chat and sound."""

from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .session import QUICK_PHRASES, QUICK_REACTIONS
from .theme import GREEN, MUTED
from .widgets import ToggleSwitch, clear_layout, label


def _dialog_shell(dialog: QDialog, title: str, width: int, height: int) -> tuple[QVBoxLayout, QLabel]:
    dialog.setWindowTitle(title)
    dialog.setModal(True)
    dialog.resize(width, height)
    root = QVBoxLayout(dialog)
    root.setContentsMargins(28, 24, 28, 24)
    root.setSpacing(12)
    header = QHBoxLayout()
    header.setSpacing(12)
    heading = label("", role="dialogTitle")
    header.addWidget(heading)
    header.addStretch(1)
    close = QPushButton("×")
    close.setProperty("kind", "icon")
    close.setToolTip("关闭")
    close.setAccessibleName("关闭")
    close.setAutoDefault(False)
    close.clicked.connect(dialog.reject)
    header.addWidget(close)
    root.addLayout(header)
    return root, heading


class RulesDialog(QDialog):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self._requested_game = "poker"
        root, self.heading = _dialog_shell(self, "规则说明 · PokerHub", 760, 660)
        self.heading.setText("规则说明")

        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.poker_tab = QPushButton("抽牌比点")
        self.poker_tab.setProperty("kind", "tab")
        self.poker_tab.setCheckable(True)
        self.poker_tab.setAutoExclusive(False)
        self.poker_tab.clicked.connect(lambda: self.session.show_rules("poker"))
        self.ddz_tab = QPushButton("斗地主")
        self.ddz_tab.setProperty("kind", "tab")
        self.ddz_tab.setCheckable(True)
        self.ddz_tab.setAutoExclusive(False)
        self.ddz_tab.clicked.connect(lambda: self.session.show_rules("ddz"))
        tabs.addWidget(self.poker_tab)
        tabs.addWidget(self.ddz_tab)
        tabs.addStretch(1)
        root.addLayout(tabs)

        self.browser = QTextBrowser()
        self.browser.setObjectName("RulesBrowser")
        self.browser.setOpenLinks(False)
        self.browser.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(self.browser, 1)
        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def show_for(self, game: str) -> None:
        self._requested_game = "ddz" if game == "ddz" else "poker"
        self.session.open_rules(self._requested_game)
        self.refresh()
        self.exec()

    def refresh(self) -> None:
        try:
            active = self.session.rules_game
            self.poker_tab.setChecked(active == "poker")
            self.ddz_tab.setChecked(active == "ddz")
            if self.session.rules_loading:
                self.browser.setHtml(
                    "<div style='padding:24px 2px;color:#6f746e;font-size:14px;'>正在展开规则条文…</div>"
                )
                return
            self.browser.setHtml(self._rules_html(self.session.rules, active))
        except RuntimeError:
            pass

    @staticmethod
    def _rules_html(rules: dict, game: str) -> str:
        title = html.escape(str(rules.get("title") or ("斗地主" if game == "ddz" else "抽牌比点")))
        if game == "ddz":
            intro = "一副 54 张，三个人打。地主一个人一方，另外两个农民一方。"
        else:
            intro = (
                "四家花色只是旧日的名字。比大小时花色不作数，先得到三分的人离开牌桌。"
                "<div style='margin-top:8px;color:#526258;'>♠ 黑棘　<span style='color:#b83c2c'>♥ 赤焰　♦ 星晶</span>　♣ 森誓</div>"
            )
        items = "".join(
            f"<li style='margin-top:10px;'>{html.escape(str(line))}</li>"
            for line in (rules.get("lines") or [])
        )
        return (
            "<html><head><style>"
            "body { font-family:'Microsoft YaHei UI'; color:#354239; font-size:14px; }"
            "h1 { font-family:'Noto Serif SC'; font-size:26px; font-weight:800; margin:6px 0 14px 0; color:#1d2924; }"
            "p { margin:0 0 13px 0; }"
            "ol { margin:0; padding-left:22px; }"
            "</style></head><body>"
            f"<h1>{title}</h1>"
            f"<p>{intro}</p>"
            f"<ol>{items}</ol>"
            "</body></html>"
        )


class FriendDialog(QDialog):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.game = "poker"
        self._requested = False
        root, self.heading = _dialog_shell(self, "好友房 · PokerHub", 760, 500)
        self.heading.setText("好友房")
        self.lead = label("创建一个房间，把房间号发给朋友；或者输入朋友发来的房间号。人齐之后自动发牌。", role="dialogLead", wrap=True)
        root.addWidget(self.lead)

        body = QHBoxLayout()
        body.setSpacing(22)
        left = QVBoxLayout()
        left.setSpacing(8)
        self.create_kicker = label("我来开局", name="DialogBlockLabel")
        self.create_title = label("创建好友房", name="DialogBlockTitle")
        self.create_copy = label("", name="DialogBlockCopy", wrap=True)
        self.create_btn = QPushButton("创建好友房")
        self.create_btn.setProperty("kind", "primary")
        self.create_btn.clicked.connect(self._create)
        left.addWidget(self.create_kicker)
        left.addWidget(self.create_title)
        left.addWidget(self.create_copy)
        left.addStretch(1)
        left.addWidget(self.create_btn)
        body.addLayout(left, 1)

        divider = QFrame()
        divider.setObjectName("DialogDivider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        body.addWidget(divider)

        right = QVBoxLayout()
        right.setSpacing(8)
        join_kicker = label("加入朋友的桌子", name="DialogBlockLabel")
        join_title = label("输入房间号", name="DialogBlockTitle")
        self.code_input = QLineEdit()
        self.code_input.setObjectName("CodeInput")
        self.code_input.setMaxLength(6)
        self.code_input.setPlaceholderText("例如 A7K9QW")
        self.code_input.setAccessibleName("6 位房间号")
        self.code_input.textChanged.connect(self._normalize_code)
        self.code_input.returnPressed.connect(self._join)
        self.join_btn = QPushButton("加入好友房")
        self.join_btn.setProperty("kind", "secondary")
        self.join_btn.clicked.connect(self._join)
        right.addWidget(join_kicker)
        right.addWidget(join_title)
        right.addWidget(self.code_input)
        right.addStretch(1)
        right.addWidget(self.join_btn)
        body.addLayout(right, 1)
        root.addLayout(body, 1)

        self.error_label = label("", role="error", wrap=True)
        self.error_label.hide()
        root.addWidget(self.error_label)
        self.footnote = label("房间号不区分大小写，只在等待期间有效；人齐自动开局。对局中仍可用快捷互动。", role="muted", wrap=True)
        root.addWidget(self.footnote)
        self.session.state_changed.connect(self._sync)

    def show_for(self, game: str) -> None:
        self.game = "ddz" if game == "ddz" else "poker"
        self._requested = False
        if not self.session.friend_busy:
            self.session.friend_error = ""
            self.session.friend_action = ""
        self.code_input.clear()
        self._sync()
        self.code_input.setFocus()
        self.exec()

    def _create(self) -> None:
        self._requested = True
        self.session.create_friend_room(self.game)

    def _join(self) -> None:
        self._requested = True
        self.session.join_friend_room(self.code_input.text())

    def _normalize_code(self, text: str) -> None:
        cleaned = re.sub(r"[^A-Za-z0-9]", "", text).upper()[:6]
        if cleaned != text:
            cursor = self.code_input.cursorPosition()
            self.code_input.blockSignals(True)
            self.code_input.setText(cleaned)
            self.code_input.setCursorPosition(min(cursor, len(cleaned)))
            self.code_input.blockSignals(False)

    def _sync(self) -> None:
        try:
            busy = self.session.friend_busy
            action = self.session.friend_action
            count = "三人" if self.game == "ddz" else "双人"
            self.heading.setText("好友房")
            self.lead.setText("创建一个房间，把房间号发给朋友；或者输入朋友发来的房间号。人齐之后自动发牌。")
            self.create_copy.setText("系统会生成一个 6 位房间号。朋友打开同一个游戏，输入这个号码就能入席。")
            self.create_btn.setText("正在创建…" if busy and action == "create" else f"创建{count}好友房")
            self.join_btn.setText("正在加入…" if busy and action == "join" else "加入好友房")
            self.create_btn.setEnabled(not busy)
            self.join_btn.setEnabled(not busy)
            self.code_input.setEnabled(not busy)
            error = self.session.friend_error
            self.error_label.setText(error)
            self.error_label.setVisible(bool(error))
            if self.session.friend_room is not None:
                self.accept()
                return
            if self._requested and not busy:
                active = self.session.game if self.game == "poker" else self.session.ddz
                if active is not None and self.session.friend_room is None and self.isVisible():
                    # room_state is not sent to the final player who starts the game;
                    # receiving the game state itself means the dialog can close.
                    if self.session.friend_error == "":
                        self.accept()
        except RuntimeError:
            pass

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.session.friend_busy:
            event.ignore()
        else:
            super().closeEvent(event)


class QuickDialog(QDialog):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        root, self.heading = _dialog_shell(self, "快捷互动 · PokerHub", 680, 500)
        self.heading.setText("快捷互动")
        root.addWidget(label("房间对局里只能发送下面这些固定短语和表情，不能自由输入文字。", role="dialogLead", wrap=True))

        root.addWidget(label("短语", role="kicker"))
        phrases = QGridLayout()
        phrases.setHorizontalSpacing(8)
        phrases.setVerticalSpacing(8)
        for index, item in enumerate(QUICK_PHRASES):
            button = QPushButton(item["text"])
            button.setProperty("kind", "quick")
            button.setMinimumHeight(44)
            button.clicked.connect(lambda _checked=False, mid=item["id"]: self._send(mid))
            phrases.addWidget(button, index // 3, index % 3)
        root.addLayout(phrases)

        root.addSpacing(6)
        root.addWidget(label("表情", role="kicker"))
        emojis = QGridLayout()
        emojis.setHorizontalSpacing(8)
        emojis.setVerticalSpacing(8)
        for index, item in enumerate(QUICK_REACTIONS):
            button = QPushButton(item["text"])
            button.setProperty("kind", "quickEmoji")
            button.setToolTip(item["label"])
            button.setAccessibleName(item["label"])
            button.setMinimumHeight(50)
            button.clicked.connect(lambda _checked=False, mid=item["id"]: self._send(mid))
            emojis.addWidget(button, index // 4, index % 4)
        root.addLayout(emojis)
        root.addStretch(1)
        root.addWidget(label("消息会立刻出现在所有玩家的牌桌上，约 6 秒后淡出。", role="muted", wrap=True))

    def _send(self, message_id: str) -> None:
        self.session.send_quick(message_id)
        self.accept()


class SoundDialog(QDialog):
    def __init__(self, audio, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.audio = audio
        root, self.heading = _dialog_shell(self, "声音设置 · PokerHub", 460, 520)
        self.heading.setText("声音设置")
        root.addWidget(label("大厅的声音", role="dialogLead"))

        self.bgm_switch = ToggleSwitch()
        self.bgm_switch.setAccessibleName("背景音乐")
        bgm_row = QHBoxLayout()
        bgm_copy = QVBoxLayout()
        bgm_copy.setSpacing(2)
        bgm_name = label("背景音乐", name="SoundName")
        self.bgm_sub = label("灰烬大厅 · 循环播放", name="SoundSub")
        bgm_copy.addWidget(bgm_name)
        bgm_copy.addWidget(self.bgm_sub)
        bgm_row.addLayout(bgm_copy)
        bgm_row.addStretch(1)
        bgm_row.addWidget(self.bgm_switch)
        root.addLayout(bgm_row)
        self.bgm_slider = QSlider(Qt.Orientation.Horizontal)
        self.bgm_slider.setRange(0, 100)
        self.bgm_slider.setAccessibleName("背景音乐音量")
        root.addWidget(self.bgm_slider)

        divider = QFrame()
        divider.setObjectName("SoundDivider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(divider)

        self.sfx_switch = ToggleSwitch()
        self.sfx_switch.setAccessibleName("牌桌音效")
        self.preview_btn = QPushButton("试听")
        self.preview_btn.setObjectName("SwitchPreview")
        self.preview_btn.setAutoDefault(False)
        self.preview_btn.clicked.connect(lambda: self.audio.play("card_play"))
        sfx_row = QHBoxLayout()
        sfx_copy = QVBoxLayout()
        sfx_copy.setSpacing(2)
        sfx_name = label("牌桌音效", name="SoundName")
        self.sfx_sub = label("发牌、出牌、炸弹与胜负", name="SoundSub")
        sfx_copy.addWidget(sfx_name)
        sfx_copy.addWidget(self.sfx_sub)
        sfx_row.addLayout(sfx_copy)
        sfx_row.addStretch(1)
        sfx_row.addWidget(self.preview_btn)
        sfx_row.addWidget(self.sfx_switch)
        root.addLayout(sfx_row)
        self.sfx_slider = QSlider(Qt.Orientation.Horizontal)
        self.sfx_slider.setRange(0, 100)
        self.sfx_slider.setAccessibleName("牌桌音效音量")
        root.addWidget(self.sfx_slider)

        root.addStretch(1)
        root.addWidget(label("登录后开始播放；设置会自动保存在本机。", role="muted", wrap=True))

        self._refresh()
        self.bgm_switch.toggled.connect(self._toggle_bgm)
        self.sfx_switch.toggled.connect(self._toggle_sfx)
        self.bgm_slider.valueChanged.connect(self.audio.set_bgm_volume)
        self.sfx_slider.valueChanged.connect(self.audio.set_sfx_volume)
        self.audio.settings_changed.connect(self._refresh)

    def _refresh(self) -> None:
        try:
            for control in (self.bgm_switch, self.sfx_switch, self.bgm_slider, self.sfx_slider):
                control.blockSignals(True)
            self.bgm_switch.setChecked(self.audio.bgm)
            self.sfx_switch.setChecked(self.audio.sfx)
            self.bgm_slider.setValue(round(self.audio.bgm_volume * 100))
            self.sfx_slider.setValue(round(self.audio.sfx_volume * 100))
            for control in (self.bgm_switch, self.sfx_switch, self.bgm_slider, self.sfx_slider):
                control.blockSignals(False)
            self.bgm_slider.setEnabled(self.audio.bgm)
            self.sfx_slider.setEnabled(self.audio.sfx)
            self.preview_btn.setEnabled(self.audio.sfx)
            self.bgm_sub.setText("灰烬大厅 · 循环播放" if self.audio.bgm else "已关闭")
            self.sfx_sub.setText("发牌、出牌、炸弹与胜负" if self.audio.sfx else "已关闭")
        except RuntimeError:
            pass

    def _toggle_bgm(self, checked: bool) -> None:
        self.audio.set_bgm_enabled(checked)
        if checked:
            self.audio.unlock()

    def _toggle_sfx(self, checked: bool) -> None:
        self.audio.set_sfx_enabled(checked)
        if checked:
            self.audio.play("select")
