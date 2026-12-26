"""Native card tables for the two PokerHub games."""

from __future__ import annotations

import html
from typing import Iterable

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .session import lore_line, lore_name
from .widgets import (
    CardButton,
    CardWidget,
    FeltPanel,
    HandWidget,
    ScorePips,
    clear_layout,
    draw_card,
    label,
    set_prop,
)


def _shorten(text: str, limit: int = 7) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class BackStrip(QWidget):
    """A tightly overlapped row of card backs, with an optional +N suffix."""

    def __init__(
        self,
        width: int = 24,
        height: int = 34,
        *,
        max_show: int = 10,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.card_w = width
        self.card_h = height
        self.max_show = max_show
        self.step = max(7, int(round(width * 0.46)))
        self.count = 0
        self.shown = 0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_count(0)

    def set_count(self, count: int) -> None:
        self.count = int(count or 0)
        self.shown = min(max(self.count, 0), self.max_show)
        more = self.count > self.shown
        width = 1
        if self.shown:
            width = self.card_w + max(0, self.shown - 1) * self.step + (37 if more else 0)
        self.setFixedSize(width, self.card_h)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self.shown:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for index in range(self.shown):
            draw_card(
                painter,
                QRectF(index * self.step, 0, self.card_w, self.card_h),
                "",
                face_up=False,
                mini=True,
            )
        if self.count > self.shown:
            font = QFont("Segoe UI")
            font.setPixelSize(11)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(247, 240, 228, 175))
            text_x = self.card_w + (self.shown - 1) * self.step + 3
            painter.drawText(
                QRectF(text_x, 0, 36, self.card_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"+{self.count - self.shown}",
            )
        painter.end()


class CardGrid(QWidget):
    """Small wrap grid for already-played cards."""

    def __init__(
        self,
        *,
        columns: int = 4,
        width: int = 32,
        height: int = 45,
        ddz: bool = True,
        spacing: int = 4,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.columns = columns
        self.card_w = width
        self.card_h = height
        self.ddz = ddz
        self._cards: tuple[str, ...] = ()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(spacing)
        self.grid.setVerticalSpacing(spacing)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.hide()

    def set_cards(self, cards: Iterable[str]) -> None:
        new_cards = tuple(cards or ())
        if new_cards == self._cards:
            return
        self._cards = new_cards
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for index, card in enumerate(new_cards):
            widget = CardWidget(card, self.card_w, self.card_h, ddz=self.ddz, mini=True)
            self.grid.addWidget(widget, index // self.columns, index % self.columns, Qt.AlignmentFlag.AlignCenter)
        self.setVisible(bool(new_cards))


class QuickBar(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._signature: tuple = ()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(2, 0, 2, 0)
        self.row.setSpacing(8)
        self.row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.hide()

    def set_items(self, items: list[dict]) -> None:
        signature = tuple((item.get("key"), item.get("own"), item.get("text"), item.get("name")) for item in items)
        if signature == self._signature:
            return
        self._signature = signature
        clear_layout(self.row)
        for item in items:
            bubble = label(
                f"{'你' if item.get('own') else lore_name(item.get('name'))}：{item.get('text', '')}",
                name="QuickBubble",
            )
            bubble.setProperty("mine", "true" if item.get("own") else "false")
            self.row.addWidget(bubble)
        if items:
            self.row.addStretch(1)
        self.setVisible(bool(items))


class MetricCell(QFrame):
    def __init__(self, title: str, *, accent: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("MetricBox")
        self.setProperty("accent", "true" if accent else "false")
        self.setFixedHeight(43)
        self.setMinimumWidth(64)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 3, 9, 3)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = label(title, name="MetricName")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value = label("0", name="MetricValue")
        self.value.setProperty("accent", "true" if accent else "false")
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        layout.addWidget(self.value)


class CounterBoard(QWidget):
    RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2", "小王", "大王"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(3)
        grid.setVerticalSpacing(3)
        self.cells: dict[str, tuple[QFrame, QLabel]] = {}
        for index, rank in enumerate(self.RANKS):
            cell = QFrame()
            cell.setObjectName("CounterCell")
            cell.setFixedSize(42, 26)
            row = QHBoxLayout(cell)
            row.setContentsMargins(4, 0, 4, 0)
            row.setSpacing(1)
            row.addWidget(label(rank, name="CounterRank"))
            row.addStretch(1)
            count = label("0", name="CounterLeft")
            row.addWidget(count)
            grid.addWidget(cell, index // 8, index % 8)
            self.cells[rank] = (cell, count)

    def update_rows(self, rows: list[dict]) -> None:
        for row in rows or []:
            rank = str(row.get("rank", ""))
            if rank not in self.cells:
                continue
            cell, count = self.cells[rank]
            left = int(row.get("left", 0))
            count.setText(str(left))
            state = "gone" if left == 0 else ("warn" if left == 1 else "")
            if cell.property("state") != state:
                set_prop(cell, "state", state)


class LogPanel(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LogPanel")
        self.setFixedWidth(258)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 14, 15, 14)
        layout.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("对局记录", name="LogTitle"))
        head.addStretch(1)
        live = label("实时", role="tiny")
        live.setStyleSheet("color:#d8b577; background:transparent; font-size:11px;")
        head.addWidget(live)
        layout.addLayout(head)
        self.browser = QTextBrowser()
        self.browser.setObjectName("LogBrowser")
        self.browser.setOpenExternalLinks(False)
        self.browser.setFrameShape(QFrame.Shape.NoFrame)
        self.browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.browser, 1)
        self._html = ""

    def set_lines(self, lines: Iterable[str], *, highlight_latest: bool = True) -> None:
        lines = [str(line) for line in (lines or [])]
        paragraphs = []
        last_index = len(lines) - 1
        for index, line in enumerate(lines):
            latest = highlight_latest and index == last_index
            boom = "炸弹" in line or "王炸" in line
            color = "#f2d39a" if latest else ("#eab29d" if boom else "#d3d0c7")
            weight = "600" if latest else "400"
            marker = "◆ " if latest else "· "
            paragraphs.append(
                f"<p style='margin:0 0 9px 0; color:{color}; font-size:12px; font-weight:{weight};'>"
                f"{marker}{html.escape(lore_line(line))}</p>"
            )
        if not paragraphs:
            paragraphs.append("<p style='margin:0; color:#adada5; font-size:12px;'>牌局动态会显示在这里。</p>")
        document = (
            "<html><body style=\"font-family:'Microsoft YaHei UI'; color:#d3d0c7;\">"
            + "".join(paragraphs)
            + "</body></html>"
        )
        if document == self._html:
            return
        self._html = document
        self.browser.setHtml(document)
        QTimer.singleShot(0, self._scroll_to_end)

    def _scroll_to_end(self) -> None:
        try:
            bar = self.browser.verticalScrollBar()
            bar.setValue(bar.maximum())
        except RuntimeError:
            pass


def _confirm(parent: QWidget, title: str, message: str, accept_text: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.NoIcon)
    box.setText(message)
    box.setStyleSheet("QMessageBox { background:#f5efe4; } QMessageBox QLabel { color:#1d2924; font-size:13px; }")
    yes = box.addButton(accept_text, QMessageBox.ButtonRole.AcceptRole)
    no = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(no)
    box.exec()
    return box.clickedButton() is yes


class PokerPage(QWidget):
    """抽牌比点 table: score evidence, two-card trick, hand and action."""

    quick_requested = Signal()

    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self._build()

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("GameScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("PageBody")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 12, 22, 64)
        content_layout.setSpacing(0)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        shell = QFrame()
        shell.setObjectName("GameShell")
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(18, 15, 18, 15)
        shell_layout.setSpacing(16)
        main = QVBoxLayout()
        main.setSpacing(10)
        shell_layout.addLayout(main, 1)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.addWidget(label("抽牌比点", name="GameTitle"))
        self.toolbar_mode = label("", name="GameMode")
        title_col.addWidget(self.toolbar_mode)
        toolbar.addLayout(title_col)
        toolbar.addStretch(1)
        self.quick_btn = QPushButton("快捷互动")
        self.quick_btn.setProperty("kind", "darkGhost")
        self.quick_btn.setAutoDefault(False)
        self.quick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quick_btn.clicked.connect(self.quick_requested.emit)
        toolbar.addWidget(self.quick_btn)
        self.surrender_btn = QPushButton("投降")
        self.surrender_btn.setProperty("kind", "darkGhost")
        self.surrender_btn.setAutoDefault(False)
        self.surrender_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.surrender_btn.clicked.connect(self._surrender)
        toolbar.addWidget(self.surrender_btn)
        main.addLayout(toolbar)

        self.quick_bar = QuickBar()
        main.addWidget(self.quick_bar)

        # Score row: both players and the shared round target.
        score = QFrame()
        score.setObjectName("ScorePanel")
        score_layout = QHBoxLayout(score)
        score_layout.setContentsMargins(16, 9, 16, 9)
        score_layout.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(3)
        self.opp_name = label("", name="PlayerName")
        left.addWidget(self.opp_name)
        left_meta = QHBoxLayout()
        left_meta.setSpacing(8)
        self.opp_pips = ScorePips(3)
        self.opp_meta = label("", name="PlayerMeta")
        left_meta.addWidget(self.opp_pips)
        left_meta.addWidget(self.opp_meta)
        left_meta.addStretch(1)
        left.addLayout(left_meta)
        score_layout.addLayout(left, 1)

        center = QVBoxLayout()
        center.setSpacing(1)
        self.round_label = label("", name="RoundMeta")
        self.round_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.target_label = label("先到 3 分", name="PlayerMeta")
        self.target_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center.addWidget(self.round_label)
        center.addWidget(self.target_label)
        score_layout.addLayout(center, 0)

        right = QVBoxLayout()
        right.setSpacing(3)
        self.you_name = label("", name="PlayerName")
        self.you_name.setAlignment(Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.you_name)
        right_meta = QHBoxLayout()
        right_meta.setSpacing(8)
        right_meta.addStretch(1)
        self.you_meta = label("", name="PlayerMeta")
        right_meta.addWidget(self.you_meta)
        self.you_pips = ScorePips(3)
        right_meta.addWidget(self.you_pips)
        right.addLayout(right_meta)
        score_layout.addLayout(right, 1)
        main.addWidget(score)

        # Felt
        self.felt = FeltPanel(ddz=False)
        self.felt.setMinimumHeight(250)
        felt_layout = QVBoxLayout(self.felt)
        felt_layout.setContentsMargins(52, 13, 52, 13)
        felt_layout.setSpacing(4)
        felt_top = QHBoxLayout()
        felt_top.setSpacing(10)
        self.opp_felt_caption = label("", name="FeltCaption")
        felt_top.addWidget(self.opp_felt_caption)
        self.opp_backs = BackStrip(28, 40, max_show=8)
        felt_top.addWidget(self.opp_backs)
        felt_top.addStretch(1)
        self.opp_deck_label = label("", name="PlayerMeta")
        felt_top.addWidget(self.opp_deck_label)
        felt_layout.addLayout(felt_top)
        felt_layout.addStretch(1)
        self.board_caption = label("等待出牌", name="FeltCaption")
        self.board_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        felt_layout.addWidget(self.board_caption)
        played = QHBoxLayout()
        played.setSpacing(28)
        played.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for text, attr in (("对手", "opp_card"), ("你", "you_card")):
            slot = QVBoxLayout()
            slot.setSpacing(4)
            slot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name = label(text, name="PlayedName")
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            slot.addWidget(name)
            card = CardWidget("", 86, 122, empty=True, empty_text="未出")
            slot.addWidget(card)
            setattr(self, attr, card)
            played.addLayout(slot)
        felt_layout.addLayout(played)
        felt_layout.addStretch(1)
        main.addWidget(self.felt, 1)

        self.turn_label = label("", name="TurnLabel", wrap=True)
        main.addWidget(self.turn_label)

        self.result_bar = QFrame()
        self.result_bar.setObjectName("ResultBar")
        result_layout = QHBoxLayout(self.result_bar)
        result_layout.setContentsMargins(16, 9, 16, 9)
        result_layout.setSpacing(12)
        result_copy = QVBoxLayout()
        result_copy.setSpacing(2)
        self.result_title = label("", name="ResultTitle")
        self.result_reason = label("", name="ResultReason", wrap=True)
        result_copy.addWidget(self.result_title)
        result_copy.addWidget(self.result_reason)
        result_layout.addLayout(result_copy, 1)
        self.result_wait = label("", name="ResultReason", wrap=True)
        self.result_wait.setMaximumWidth(230)
        result_layout.addWidget(self.result_wait)
        self.rematch_btn = QPushButton("再来一局")
        self.rematch_btn.setProperty("kind", "primary")
        self.rematch_btn.setAutoDefault(False)
        self.rematch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rematch_btn.clicked.connect(self.session.rematch_poker)
        result_layout.addWidget(self.rematch_btn)
        self.leave_btn = QPushButton("选择其他模式")
        self.leave_btn.setProperty("kind", "secondary")
        self.leave_btn.setAutoDefault(False)
        self.leave_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.leave_btn.clicked.connect(self.session.leave_poker)
        result_layout.addWidget(self.leave_btn)
        main.addWidget(self.result_bar)
        self.result_bar.hide()

        # Hand and draw action
        dock = QHBoxLayout()
        dock.setSpacing(14)
        hand_col = QVBoxLayout()
        hand_col.setSpacing(1)
        hand_col.addWidget(label("你的手牌", name="GameSectionTitle"))
        self.hand = HandWidget(card_w=66, card_h=94, gap=5, centered=False)
        self.hand.card_clicked.connect(self.session.play_card)
        hand_col.addWidget(self.hand)
        dock.addLayout(hand_col, 1)
        action_col = QVBoxLayout()
        action_col.setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.draw_btn = QPushButton("从牌库抓一张")
        self.draw_btn.setProperty("kind", "light")
        self.draw_btn.setAutoDefault(False)
        self.draw_btn.setMinimumWidth(158)
        self.draw_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.draw_btn.clicked.connect(self.session.draw_card)
        action_col.addWidget(self.draw_btn)
        dock.addLayout(action_col, 0)
        main.addLayout(dock)

        self.log = LogPanel()
        shell_layout.addWidget(self.log, 0)
        content_layout.addWidget(shell, 1)
        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def _surrender(self) -> None:
        if not self.session.game or self.session.game.get("status") != "playing":
            return
        if _confirm(self, "确认投降", "确定投降？这局会记为失败。", "确定投降"):
            self.session.surrender("poker")

    def refresh(self) -> None:
        try:
            game = self.session.game
            if not game:
                return
            self.toolbar_mode.setText("人机对局" if game.get("mode") == "solo" else "房间匹配")
            you = game.get("you") or {}
            opponent = game.get("opponent") or {}
            playing = game.get("status") == "playing"
            your_turn = bool(playing and you.get("is_turn"))
            target = int(game.get("target_score", 3) or 3)

            self.opp_name.setText(lore_name(opponent.get("name")))
            self.you_name.setText(lore_name(you.get("name")))
            self.opp_pips.set_score(int(opponent.get("score", 0)), target)
            self.you_pips.set_score(int(you.get("score", 0)), target)
            self.opp_meta.setText(f"手牌 {opponent.get('hand_count', 0)} · 牌库 {opponent.get('deck_left', 0)}")
            self.you_meta.setText(f"手牌 {len(you.get('hand', []))} · 牌库 {you.get('deck_left', 0)}")
            self.round_label.setText(
                f"{'单机' if game.get('mode') == 'solo' else '匹配'} · 第 {game.get('round_no', 1)} 回合"
            )
            self.target_label.setText(f"先到 {target} 分")

            self.opp_felt_caption.setText(f"{lore_name(opponent.get('name'))}的手牌")
            self.opp_backs.set_count(int(opponent.get("hand_count", 0)))
            self.opp_backs.setVisible(bool(opponent.get("hand_count", 0)))
            self.opp_deck_label.setText(f"对手牌库 {opponent.get('deck_left', 0)}")
            board = self.session.board
            self.board_caption.setText(board.get("caption", "等待出牌"))
            self.opp_card.set_card(board.get("opponent") or "", face_up=bool(board.get("opponent")), empty=not bool(board.get("opponent")))
            self.you_card.set_card(board.get("you") or "", face_up=bool(board.get("you")), empty=not bool(board.get("you")))

            self.quick_btn.setVisible(game.get("mode") == "match")
            self.surrender_btn.setVisible(playing)
            self.quick_bar.set_items(self.session.visible_quick_feed())

            finished = game.get("status") == "finished"
            if finished:
                win = game.get("winner") == "you"
                self.turn_label.hide()
                self.result_bar.show()
                self.result_title.setText("你赢了。" if win else "你输了。")
                self.result_title.setStyleSheet(
                    f"color:{'#103c33' if win else '#8f3727'}; background:transparent;"
                )
                self.result_reason.setText(lore_line(game.get("reason") or ""))
                waiting = bool(self.session.rematch_waiting)
                voted = bool(self.session.rematch_voted)
                self.rematch_btn.setText("已点头，等待中…" if voted else "再来一局")
                self.rematch_btn.setEnabled(not voted)
                self.result_wait.setText(self.session.rematch_message if waiting else "")
            else:
                self.result_bar.hide()
                self.turn_label.show()
                self.turn_label.setText(
                    "轮到你：可以先抓一张，再点手牌打出。" if your_turn else "等待对手出牌。胜负由服务器判定。"
                )
                set_prop(self.turn_label, "live", "true" if your_turn else "false")

            self.hand.set_cards(self.session.sorted_hand, enabled=your_turn)
            self.draw_btn.setEnabled(self.session.can_draw)
            self.log.set_lines(game.get("log") or [])
        except RuntimeError:
            pass


class DdzSeatWidget(QFrame):
    """One rival's compact seat on the 斗地主 felt."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SeatBox")
        self.setProperty("active", "false")
        self.setMinimumWidth(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(4)

        head = QHBoxLayout()
        head.setSpacing(7)
        self.avatar = label("", name="Avatar")
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(0)
        name_row = QHBoxLayout()
        name_row.setSpacing(4)
        self.name_label = label("", name="PlayerName")
        self.name_label.setMaximumWidth(92)
        self.role_badge = label("待定", name="RoleBadge")
        self.role_badge.setProperty("role", "pending")
        name_row.addWidget(self.name_label)
        name_row.addWidget(self.role_badge)
        name_row.addStretch(1)
        col.addLayout(name_row)
        self.where_label = label("", name="SideTag")
        col.addWidget(self.where_label)
        head.addLayout(col, 1)
        layout.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(6)
        self.backs = BackStrip(22, 32, max_show=10)
        body.addWidget(self.backs, 0, Qt.AlignmentFlag.AlignLeft)
        body.addStretch(1)
        self.bid_tag = label("", name="BidTag")
        self.bid_tag.hide()
        body.addWidget(self.bid_tag, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(body)
        self.empty_hand = label("牌已出完", name="IdleText")
        self.empty_hand.hide()
        layout.addWidget(self.empty_hand)
        self.action_host = QWidget()
        self.action_layout = QVBoxLayout(self.action_host)
        self.action_layout.setContentsMargins(0, 0, 0, 0)
        self.action_layout.setSpacing(0)
        self.action_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.action_host.setMinimumHeight(42)
        layout.addWidget(self.action_host)
        layout.addStretch(1)

    def refresh(self, rival: dict, game: dict) -> None:
        name = lore_name(rival.get("name"))
        self.name_label.setText(_shorten(name, 6))
        self.name_label.setToolTip(name)
        self.avatar.setText((name or "客")[0])
        relation = str(rival.get("relation", "pending"))
        self.role_badge.setText(str(rival.get("role", "待定")))
        if self.role_badge.property("role") != relation:
            set_prop(self.role_badge, "role", relation)
        hand_count = int(rival.get("hand_count", 0) or 0)
        side_text = "下家" if rival.get("side") == "right" else "上家"
        relation_text = "队友" if relation == "ally" else ("对手" if relation == "rival" else "")
        where_parts = [side_text, "电脑" if rival.get("is_bot") else "玩家"]
        if relation_text:
            where_parts.append(relation_text)
        where_parts.append(f"{hand_count} 张")
        self.where_label.setText(" · ".join(where_parts))
        self.backs.set_count(hand_count)
        self.backs.setVisible(hand_count > 0)
        self.empty_hand.setVisible(hand_count == 0)
        bid = rival.get("bid")
        if bid is None:
            self.bid_tag.hide()
        else:
            self.bid_tag.setText(f"叫 {bid} 分" if bid else "不叫")
            set_prop(self.bid_tag, "passed", "true" if bid == 0 else "false")
            self.bid_tag.show()
        active = bool(rival.get("is_turn") or rival.get("is_bid_turn"))
        set_prop(self, "active", "true" if active else "false")

        clear_layout(self.action_layout)
        phase = game.get("phase")
        if phase == "bidding":
            return
        last_play = rival.get("last_play") or []
        if last_play and not rival.get("passed"):
            count = len(last_play)
            if count > 8:
                grid = CardGrid(columns=6, width=23, height=32, ddz=True, spacing=3)
            else:
                grid = CardGrid(columns=4, width=28, height=39, ddz=True, spacing=4)
            grid.set_cards(last_play)
            self.action_layout.addWidget(grid)
        elif rival.get("passed"):
            self.action_layout.addWidget(label("不出", name="PassMark"))
        elif phase == "playing" and game.get("bot_thinking") and active:
            self.action_layout.addWidget(label("思考中…", name="IdleText"))
        elif phase == "playing":
            self.action_layout.addWidget(label("等待出牌", name="IdleText"))


class DdzPage(QWidget):
    """斗地主 table with bidding, play controls, counter and hand."""

    quick_requested = Signal()

    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self._boom_timer = QTimer(self)
        self._boom_timer.setSingleShot(True)
        self._boom_timer.setInterval(1150)
        self._build()
        self._boom_timer.timeout.connect(self.boom_banner.hide)
        self.session.ddz_boom.connect(self.show_boom)

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("GameScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("PageBody")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 12, 22, 64)
        content_layout.setSpacing(0)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        shell = QFrame()
        shell.setObjectName("GameShell")
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(18, 14, 18, 14)
        shell_layout.setSpacing(16)
        main = QVBoxLayout()
        main.setSpacing(9)
        shell_layout.addLayout(main, 1)

        # Topbar: name, score formula, match actions.
        topbar = QHBoxLayout()
        topbar.setSpacing(7)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(7)
        suit = label("♠", role="gold")
        suit.setStyleSheet("color:#d8b577; font-size:21px; background:transparent;")
        brand_row.addWidget(suit)
        brand_copy = QVBoxLayout()
        brand_copy.setSpacing(0)
        brand_copy.addWidget(label("斗地主", name="GameTitle"))
        self.mode_label = label("", name="GameMode")
        brand_copy.addWidget(self.mode_label)
        brand_row.addLayout(brand_copy)
        topbar.addLayout(brand_row)
        topbar.addStretch(1)
        self.base_cell = MetricCell("底分")
        self.mult_cell = MetricCell("倍数")
        self.stake_cell = MetricCell("本局分值", accent=True)
        topbar.addWidget(self.base_cell)
        topbar.addWidget(label("×", name="MetricOp"))
        topbar.addWidget(self.mult_cell)
        topbar.addWidget(label("=", name="MetricOp"))
        topbar.addWidget(self.stake_cell)
        topbar.addStretch(1)
        self.bomb_pill = label("炸弹 0", name="BombPill")
        self.bomb_pill.setProperty("on", "false")
        topbar.addWidget(self.bomb_pill)
        self.spring_pill = label("春天", name="BombPill")
        self.spring_pill.setProperty("on", "true")
        self.spring_pill.hide()
        topbar.addWidget(self.spring_pill)
        self.quick_btn = QPushButton("快捷互动")
        self.quick_btn.setProperty("kind", "darkGhost")
        self.quick_btn.setAutoDefault(False)
        self.quick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quick_btn.clicked.connect(self.quick_requested.emit)
        topbar.addWidget(self.quick_btn)
        self.surrender_btn = QPushButton("认输")
        self.surrender_btn.setProperty("kind", "darkGhost")
        self.surrender_btn.setAutoDefault(False)
        self.surrender_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.surrender_btn.clicked.connect(self._surrender)
        topbar.addWidget(self.surrender_btn)
        main.addLayout(topbar)

        self.quick_bar = QuickBar()
        main.addWidget(self.quick_bar)

        # Bottom cards + counter strip.
        info = QFrame()
        info.setObjectName("InfoStrip")
        info_layout = QHBoxLayout(info)
        info_layout.setContentsMargins(13, 7, 13, 7)
        info_layout.setSpacing(8)
        info_layout.addWidget(label("底牌", name="InfoTitle"))
        self.bottom_cards: list[CardWidget] = []
        for _ in range(3):
            card = CardWidget("", 28, 40, ddz=True, face_up=False, mini=True)
            self.bottom_cards.append(card)
            info_layout.addWidget(card)
        self.bottom_wait = label("等地主揭晓", role="tiny")
        info_layout.addWidget(self.bottom_wait)
        info_layout.addSpacing(10)
        info_layout.addStretch(1)
        counter_col = QVBoxLayout()
        counter_col.setSpacing(2)
        counter_head = QHBoxLayout()
        counter_head.setSpacing(6)
        counter_head.addWidget(label("记牌器", name="InfoTitle"))
        counter_head.addWidget(label("还没露面的牌还剩多少张", role="tiny"))
        counter_head.addStretch(1)
        counter_col.addLayout(counter_head)
        self.counter = CounterBoard()
        counter_col.addWidget(self.counter, 0, Qt.AlignmentFlag.AlignRight)
        info_layout.addLayout(counter_col)
        main.addWidget(info)

        # Felt with three seats.
        self.felt = FeltPanel(ddz=True)
        self.felt.setMinimumHeight(240)
        self.felt.setMaximumHeight(380)
        felt_layout = QHBoxLayout(self.felt)
        felt_layout.setContentsMargins(26, 14, 26, 14)
        felt_layout.setSpacing(10)
        self.left_seat = DdzSeatWidget()
        self.right_seat = DdzSeatWidget()
        self.center_box = QWidget()
        self.center_box.setMinimumWidth(252)
        center_layout = QVBoxLayout(self.center_box)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(4)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.turn_pill = label("", name="TurnPill", wrap=True)
        self.turn_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.turn_pill.setFixedWidth(260)
        self.turn_pill.setProperty("mine", "false")
        center_layout.addStretch(1)
        center_layout.addWidget(self.turn_pill, 0, Qt.AlignmentFlag.AlignHCenter)

        self.center_bid = QWidget()
        bid_layout = QVBoxLayout(self.center_bid)
        bid_layout.setContentsMargins(0, 2, 0, 0)
        bid_layout.setSpacing(2)
        bid_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bid_title = label("", name="BidBoardTitle")
        self.bid_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bid_hint = label("叫到 3 分直接成为地主", name="BidBoardHint")
        self.bid_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bid_layout.addWidget(self.bid_title)
        bid_layout.addWidget(self.bid_hint)
        center_layout.addWidget(self.center_bid, 0, Qt.AlignmentFlag.AlignHCenter)

        self.center_top = QWidget()
        top_layout = QVBoxLayout(self.center_top)
        top_layout.setContentsMargins(0, 3, 0, 0)
        top_layout.setSpacing(4)
        top_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.top_label = label("", name="TopLabel", wrap=True)
        self.top_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.top_label.setFixedWidth(260)
        top_layout.addWidget(self.top_label)
        self.top_grid = CardGrid(columns=7, width=32, height=45, ddz=True, spacing=3)
        top_layout.addWidget(self.top_grid, 0, Qt.AlignmentFlag.AlignHCenter)
        center_layout.addWidget(self.center_top, 0, Qt.AlignmentFlag.AlignHCenter)

        self.free_text = label("", name="FreeText", wrap=True)
        self.free_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.free_text.setFixedWidth(260)
        center_layout.addWidget(self.free_text, 0, Qt.AlignmentFlag.AlignHCenter)
        center_layout.addStretch(1)

        felt_layout.addWidget(self.left_seat, 1)
        felt_layout.addWidget(self.center_box, 1)
        felt_layout.addWidget(self.right_seat, 1)
        main.addWidget(self.felt, 1)
        self.boom_banner = label("", name="BoomBanner")
        self.boom_banner.setParent(self.felt)
        self.boom_banner.adjustSize()
        self.boom_banner.hide()

        # Bidding controls
        self.bid_bar = QFrame()
        self.bid_bar.setObjectName("SelectedInfo")
        bid_bar = QHBoxLayout(self.bid_bar)
        bid_bar.setContentsMargins(14, 7, 14, 7)
        bid_bar.setSpacing(12)
        bid_copy = QVBoxLayout()
        bid_copy.setSpacing(2)
        bid_copy.addWidget(label("叫分阶段", name="GameSectionTitle"))
        self.bid_text = label("", name="ControlText", wrap=True)
        bid_copy.addWidget(self.bid_text)
        bid_bar.addLayout(bid_copy, 1)
        self.bid_buttons: dict[int, QPushButton] = {}
        bid_buttons_row = QHBoxLayout()
        bid_buttons_row.setSpacing(7)
        for score in (0, 1, 2, 3):
            text = "不叫" if score == 0 else f"{score} 分"
            button = QPushButton(text)
            button.setProperty("kind", "darkGhost" if score == 0 else "light")
            button.setAutoDefault(False)
            button.setMinimumWidth(50)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, s=score: self.session.ddz_bid(s))
            self.bid_buttons[score] = button
            bid_buttons_row.addWidget(button)
        bid_bar.addLayout(bid_buttons_row, 0)
        main.addWidget(self.bid_bar)

        # Playing controls
        self.play_bar = QFrame()
        self.play_bar.setObjectName("SelectedInfo")
        play_bar = QHBoxLayout(self.play_bar)
        play_bar.setContentsMargins(14, 7, 14, 7)
        play_bar.setSpacing(12)
        play_copy = QVBoxLayout()
        play_copy.setSpacing(1)
        self.play_step = label("", name="GameSectionTitle")
        self.play_text = label("", name="ControlText", wrap=True)
        self.selection_label = label("", name="SelectionLabel", wrap=True)
        self.selection_label.setProperty("state", "hint")
        play_copy.addWidget(self.play_step)
        play_copy.addWidget(self.play_text)
        play_copy.addWidget(self.selection_label)
        play_bar.addLayout(play_copy, 1)
        play_buttons = QHBoxLayout()
        play_buttons.setSpacing(6)
        self.play_btn = QPushButton("出牌  Enter")
        self.play_btn.setProperty("kind", "red")
        self.pass_btn = QPushButton("不出")
        self.pass_btn.setProperty("kind", "darkGhost")
        self.hint_btn = QPushButton("提示")
        self.hint_btn.setProperty("kind", "darkGhost")
        self.clear_btn = QPushButton("清空")
        self.clear_btn.setProperty("kind", "darkGhost")
        for button, callback, tip in (
            (self.play_btn, self.session.ddz_play, "快捷键 Enter"),
            (self.pass_btn, self.session.ddz_pass, "快捷键 P"),
            (self.hint_btn, self.session.ddz_hint, "快捷键 H"),
            (self.clear_btn, self.session.ddz_clear, "快捷键 Esc"),
        ):
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, cb=callback: cb())
            play_buttons.addWidget(button)
        play_bar.addLayout(play_buttons, 0)
        main.addWidget(self.play_bar)

        # Result bar
        self.result_bar = QFrame()
        self.result_bar.setObjectName("ResultBar")
        result_layout = QVBoxLayout(self.result_bar)
        result_layout.setContentsMargins(16, 9, 16, 9)
        result_layout.setSpacing(5)
        result_top = QHBoxLayout()
        result_top.setSpacing(12)
        result_copy = QVBoxLayout()
        result_copy.setSpacing(1)
        self.result_title = label("", name="ResultTitle")
        self.result_reason = label("", name="ResultReason", wrap=True)
        result_copy.addWidget(self.result_title)
        result_copy.addWidget(self.result_reason)
        result_top.addLayout(result_copy, 1)
        score_col = QVBoxLayout()
        score_col.setSpacing(0)
        score_caption = label("你的得分", name="ResultReason")
        score_caption.setAlignment(Qt.AlignmentFlag.AlignRight)
        score_col.addWidget(score_caption)
        score_row = QHBoxLayout()
        score_row.setSpacing(3)
        score_row.addStretch(1)
        self.result_score = label("0", name="DdzResultScore")
        score_row.addWidget(self.result_score)
        score_row.addWidget(label("分", name="ResultReason"), 0, Qt.AlignmentFlag.AlignBottom)
        score_col.addLayout(score_row)
        result_top.addLayout(score_col, 0)
        self.rematch_btn = QPushButton("再来一局")
        self.rematch_btn.setProperty("kind", "primary")
        self.rematch_btn.setAutoDefault(False)
        self.rematch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rematch_btn.clicked.connect(self.session.rematch_ddz)
        result_top.addWidget(self.rematch_btn)
        self.leave_btn = QPushButton("选择其他模式")
        self.leave_btn.setProperty("kind", "secondary")
        self.leave_btn.setAutoDefault(False)
        self.leave_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.leave_btn.clicked.connect(self.session.leave_ddz)
        result_top.addWidget(self.leave_btn)
        result_layout.addLayout(result_top)
        result_bottom = QHBoxLayout()
        result_bottom.setSpacing(6)
        self.result_formula = label("", name="DdzResultFormula")
        result_bottom.addWidget(self.result_formula)
        result_bottom.addStretch(1)
        self.result_tags_wrap = QWidget()
        self.result_tags_layout = QHBoxLayout(self.result_tags_wrap)
        self.result_tags_layout.setContentsMargins(0, 0, 0, 0)
        self.result_tags_layout.setSpacing(5)
        result_bottom.addWidget(self.result_tags_wrap)
        self.result_wait = label("", name="DdzResultFormula")
        self.result_wait.setMaximumWidth(230)
        self.result_wait.setWordWrap(True)
        result_bottom.addWidget(self.result_wait)
        result_layout.addLayout(result_bottom)
        main.addWidget(self.result_bar)

        # Self hand
        self.self_box = QFrame()
        self.self_box.setObjectName("SelfBox")
        self.self_box.setProperty("active", "false")
        self_layout = QVBoxLayout(self.self_box)
        self_layout.setContentsMargins(12, 7, 12, 7)
        self_layout.setSpacing(1)
        self_head = QHBoxLayout()
        self_head.setSpacing(7)
        self.self_avatar = label("我", name="Avatar")
        self.self_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self_head.addWidget(self.self_avatar)
        self.self_name = label("", name="PlayerName")
        self.self_name.setMaximumWidth(240)
        self_head.addWidget(self.self_name)
        self.self_role = label("待定", name="RoleBadge")
        self.self_role.setProperty("role", "pending")
        self_head.addWidget(self.self_role)
        self_head.addWidget(label("你", name="SideTag"))
        self_head.addStretch(1)
        self.self_bid = label("", name="BidTag")
        self.self_bid.hide()
        self_head.addWidget(self.self_bid)
        self.self_count = label("手牌 0 张", name="SeatCount")
        self_head.addWidget(self.self_count)
        self_layout.addLayout(self_head)
        self.hand = HandWidget(card_w=57, card_h=84, gap=5, centered=True, ddz=True)
        self.hand.card_clicked.connect(self.session.ddz_toggle)
        self_layout.addWidget(self.hand)
        main.addWidget(self.self_box)

        self.log = LogPanel()
        shell_layout.addWidget(self.log, 0)
        content_layout.addWidget(shell, 1)

        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)

        self._shortcut_h = QShortcut(QKeySequence("H"), self)
        self._shortcut_p = QShortcut(QKeySequence("P"), self)
        self._shortcut_esc = QShortcut(QKeySequence("Esc"), self)
        self._shortcut_enter = QShortcut(QKeySequence("Return"), self)
        self._shortcut_enter2 = QShortcut(QKeySequence("Enter"), self)
        for shortcut in (self._shortcut_h, self._shortcut_p, self._shortcut_esc, self._shortcut_enter, self._shortcut_enter2):
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._shortcut_h.activated.connect(self._sc_hint)
        self._shortcut_p.activated.connect(self._sc_pass)
        self._shortcut_esc.activated.connect(self._sc_escape)
        self._shortcut_enter.activated.connect(self._sc_enter)
        self._shortcut_enter2.activated.connect(self._sc_enter)
        self.refresh()

    # ----------------------------------------------------------- shortcuts
    def _sc_hint(self) -> None:
        game = self.session.ddz
        if game and game.get("phase") == "playing" and game["you"].get("is_turn"):
            self.session.ddz_hint()

    def _sc_pass(self) -> None:
        game = self.session.ddz
        if game and game.get("phase") == "playing" and game["you"].get("is_turn") and game.get("top"):
            self.session.ddz_pass()

    def _sc_escape(self) -> None:
        if self.session.ddz_selection:
            self.session.ddz_clear()

    def _sc_enter(self) -> None:
        game = self.session.ddz
        if not game or game.get("phase") != "playing":
            return
        focus = self.focusWidget()
        if isinstance(focus, QPushButton) and not isinstance(focus, CardButton):
            focus.click()
            return
        if game["you"].get("is_turn") and self.session.ddz_preview and self.session.ddz_preview.get("ok"):
            self.session.ddz_play()

    def _surrender(self) -> None:
        if not self.session.ddz or self.session.ddz.get("phase") == "finished":
            return
        if _confirm(self, "确认认输", "确定认输？这一局会记为失败。", "确定认输"):
            self.session.surrender("ddz")

    def show_boom(self, kind: str) -> None:
        self.boom_banner.setText(f"{kind} · 倍数翻倍 ×2")
        self.boom_banner.adjustSize()
        width = self.boom_banner.width()
        height = self.boom_banner.height()
        self.boom_banner.move(max(8, (self.felt.width() - width) // 2), max(8, (self.felt.height() - height) // 2))
        self.boom_banner.show()
        self.boom_banner.raise_()
        self._boom_timer.start()

    # ------------------------------------------------------------- refresh
    def refresh(self) -> None:
        try:
            game = self.session.ddz
            if not game:
                return
            you = game.get("you") or {}
            phase = game.get("phase")
            playing_phase = phase == "playing"
            your_turn = bool(playing_phase and you.get("is_turn"))
            bid_turn = bool(phase == "bidding" and you.get("is_bid_turn"))

            self.mode_label.setText("人机对局" if game.get("mode") == "solo" else "三人房间")
            self.base_cell.value.setText(str(game.get("base", 0)))
            self.mult_cell.value.setText(str(game.get("multiplier", 1)))
            self.stake_cell.value.setText(str(game.get("stake", 0)))
            bombs = int(game.get("bombs", 0) or 0)
            self.bomb_pill.setText(f"炸弹 {bombs}")
            set_prop(self.bomb_pill, "on", "true" if bombs > 0 else "false")
            spring = bool(game.get("spring"))
            if spring:
                farmers_win = bool(game.get("result") and game.get("result", {}).get("winner_side") == "farmers")
                self.spring_pill.setText("反春" if farmers_win else "春天")
                self.spring_pill.show()
            else:
                self.spring_pill.hide()
            self.quick_btn.setVisible(game.get("mode") == "match")
            self.surrender_btn.setVisible(phase != "finished")
            self.quick_bar.set_items(self.session.visible_quick_feed())

            # Bidding/bottom cards and counter
            hidden = bool(game.get("bottom_hidden"))
            self.bottom_wait.setVisible(hidden)
            if hidden:
                for card in self.bottom_cards:
                    card.set_card("", face_up=False, empty=False)
            else:
                bottom = game.get("bottom") or []
                for index, card in enumerate(self.bottom_cards):
                    value = bottom[index] if index < len(bottom) else ""
                    if value:
                        card.set_card(value, face_up=True, empty=False)
                    else:
                        card.set_card("", face_up=False, empty=False)
            self.counter.update_rows(game.get("remaining") or [])

            # Rival seats
            rows = self.session.ddz_rival_views()
            if len(rows) >= 2:
                self.left_seat.refresh(rows[0], game)
                self.right_seat.refresh(rows[1], game)

            # Center
            mine = bool(phase != "finished" and (you.get("is_turn") or you.get("is_bid_turn")))
            self.turn_pill.setText(self.session.ddz_caption)
            set_prop(self.turn_pill, "mine", "true" if mine else "false")
            self.center_bid.setVisible(phase == "bidding")
            if phase == "bidding":
                high = int(game.get("bid_high", 0) or 0)
                self.bid_title.setText(f"当前最高 {high} 分" if high else "还没有人叫分")
                self.bid_hint.setText("叫到 3 分直接成为地主")
            top = game.get("top")
            self.center_top.setVisible(bool(playing_phase and top))
            if playing_phase and top:
                who = "你刚刚出了" if top.get("by_you") else "桌面上的牌"
                text = f"{who} · {top.get('label', '')}"
                if top.get("by_you"):
                    text += " · 等对手接招"
                self.top_label.setText(text)
                self.top_grid.set_cards(top.get("cards") or [])
            self.free_text.setVisible(phase == "finished" or (playing_phase and not top))
            if phase == "finished":
                self.free_text.setText("所有牌都已落定")
            elif playing_phase and not top:
                self.free_text.setText("新一轮 · 先手可以出任意合法牌型")

            # Bidding bar
            self.bid_bar.setVisible(phase == "bidding")
            if phase == "bidding":
                if bid_turn:
                    self.bid_text.setText("轮到你叫分。叫得最高的人当地主，叫到的分就是本局底分。")
                else:
                    self.bid_text.setText(f"{self.session.ddz_caption}，稍等片刻。")
                high = int(game.get("bid_high", 0) or 0)
                self.bid_buttons[0].setEnabled(bid_turn)
                for score in (1, 2, 3):
                    self.bid_buttons[score].setEnabled(bid_turn and score > high)

            # Playing bar
            self.play_bar.setVisible(playing_phase)
            if playing_phase:
                self.play_step.setText("跟牌" if (your_turn and top) else ("先手" if your_turn else "等待"))
                if your_turn and top:
                    self.play_text.setText(
                        f"用更大的同型牌压过桌面上的 {top.get('label', '')}，或用炸弹、王炸。"
                    )
                elif your_turn:
                    self.play_text.setText("这一轮由你先出，任意合法牌型都可以。")
                else:
                    self.play_text.setText(self.session.ddz_caption)
                preview = self.session.ddz_preview
                if preview:
                    self.selection_label.setText(
                        f"{preview.get('label', '')} · {preview.get('detail', '')} · 已选 {preview.get('count', 0)} 张"
                    )
                    set_prop(self.selection_label, "state", "good" if preview.get("ok") else "bad")
                elif your_turn:
                    self.selection_label.setText("点手牌选牌，或点「提示」自动选一组；Enter 出牌。")
                    set_prop(self.selection_label, "state", "hint")
                else:
                    self.selection_label.setText("等待其他玩家出牌。")
                    set_prop(self.selection_label, "state", "hint")
                self.play_btn.setEnabled(bool(your_turn and preview and preview.get("ok")))
                self.pass_btn.setEnabled(bool(your_turn and top))
                self.hint_btn.setEnabled(your_turn)
                self.clear_btn.setEnabled(bool(self.session.ddz_selection))

            # Result bar
            finished = phase == "finished" and bool(game.get("result"))
            self.result_bar.setVisible(finished)
            if finished:
                result = game.get("result") or {}
                win = bool(result.get("you_win"))
                self.result_title.setText("你赢了！" if win else "惜败。")
                self.result_title.setStyleSheet(
                    f"color:{'#103c33' if win else '#8f3727'}; background:transparent;"
                )
                self.result_reason.setText(self.session.ddz_result_reason)
                score_value = int(result.get("score", 0) or 0)
                self.result_score.setText(f"{score_value:+d}" if score_value > 0 else str(score_value))
                self.result_score.setStyleSheet(
                    f"color:{'#103c33' if win else '#a63826'}; background:transparent; font-family:'Segoe UI'; font-size:36px; font-weight:700;"
                )
                role_text = "地主按两份结算" if you.get("is_landlord") else "农民按一份结算"
                self.result_formula.setText(
                    f"底分 {result.get('base', 0)} × 倍数 {result.get('multiplier', 1)} = 单份 {game.get('stake', 0)} 分 · {role_text}"
                )
                clear_layout(self.result_tags_layout)
                if bombs:
                    self.result_tags_layout.addWidget(label(f"炸弹 ×{bombs}", name="DdzResultTag"))
                if spring:
                    farmers_win = result.get("winner_side") == "farmers"
                    self.result_tags_layout.addWidget(label(("反春" if farmers_win else "春天") + " ×2", name="DdzResultTag"))
                waiting = bool(self.session.rematch_waiting)
                voted = bool(self.session.rematch_voted)
                self.rematch_btn.setText("已点头，等待中…" if voted else "再来一局")
                self.rematch_btn.setEnabled(not voted)
                self.result_wait.setText(self.session.rematch_message if waiting else "")

            # Self seat and hand
            name = lore_name(you.get("name"))
            self.self_avatar.setText((name or "我")[0])
            self.self_name.setText(_shorten(name, 12))
            self.self_name.setToolTip(name)
            role = self.session.ddz_self_role
            self.self_role.setText(role)
            role_key = "landlord" if you.get("is_landlord") and not hidden else ("farmer" if not hidden else "pending")
            if self.self_role.property("role") != role_key:
                set_prop(self.self_role, "role", role_key)
            self.self_count.setText(f"手牌 {you.get('hand_count', len(you.get('hand', [])))} 张")
            bid = you.get("bid")
            if bid is None:
                self.self_bid.hide()
            else:
                self.self_bid.setText(f"叫 {bid} 分" if bid else "不叫")
                set_prop(self.self_bid, "passed", "true" if bid == 0 else "false")
                self.self_bid.show()
            active = bool(phase != "finished" and (you.get("is_turn") or you.get("is_bid_turn")))
            set_prop(self.self_box, "active", "true" if active else "false")
            selected = self.session.ddz_selection if playing_phase else []
            bottom = game.get("bottom") or []
            bottom_cards = bottom if (you.get("is_landlord") and not hidden) else []
            self.hand.set_cards(
                self.session.ddz_hand,
                selected=selected,
                bottom_cards=bottom_cards,
                enabled=bool(playing_phase and you.get("is_turn")),
            )

            self.log.set_lines(game.get("log") or [])
        except RuntimeError:
            pass
