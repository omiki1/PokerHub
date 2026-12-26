"""Top-level native window, navigation and overlay coordination."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .dialogs import FriendDialog, QuickDialog, RulesDialog, SoundDialog
from .game_pages import DdzPage, PokerPage
from .pages import AuthPage, BootPage, HistoryPage, HubPage, LobbyPage, ProfilePage, WaitingPage
from .theme import ART_DIR
from .widgets import label, rounded_pixmap, set_prop

STORAGE_VERSION = "gui-v1"


class TopBar(QFrame):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.setObjectName("TopBar")
        self.setFixedHeight(66)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 8, 24, 8)
        layout.setSpacing(8)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        sigil = QLabel()
        sigil.setPixmap(rounded_pixmap(str(ART_DIR / "sigil.jpg"), 38, "#d8b577"))
        sigil.setFixedSize(38, 38)
        brand.addWidget(sigil)
        brand_names = QVBoxLayout()
        brand_names.setSpacing(0)
        brand_names.addWidget(label("PokerHub", name="BrandName"))
        brand_names.addWidget(label("灰烬圣约", name="BrandSub"))
        brand.addLayout(brand_names)
        layout.addLayout(brand)
        layout.addSpacing(16)
        layout.addStretch(1)

        self.nav_buttons: dict[str, QPushButton] = {}
        nav_specs = (
            ("lobby", "大厅"),
            ("poker", "抽牌比点"),
            ("ddz", "斗地主"),
            ("history", "历史记录"),
            ("profile", "个人中心"),
        )
        for key, text in nav_specs:
            button = QPushButton(text)
            button.setProperty("kind", "nav")
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, key=key: self.session.open_panel(key))
            self.nav_buttons[key] = button
            layout.addWidget(button)
        layout.addStretch(1)

        account = QWidget()
        account_layout = QHBoxLayout(account)
        account_layout.setContentsMargins(0, 0, 0, 0)
        account_layout.setSpacing(8)
        self.avatar = label("", name="Avatar")
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        account_layout.addWidget(self.avatar)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name_label = label("", name="AccountName")
        self.stats_label = label("", name="AccountStats")
        names.addWidget(self.name_label)
        names.addWidget(self.stats_label)
        account_layout.addLayout(names)
        account_layout.addSpacing(4)
        self.logout_btn = QPushButton("退出")
        self.logout_btn.setProperty("kind", "link")
        self.logout_btn.setAutoDefault(False)
        self.logout_btn.setToolTip("退出登录")
        self.logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logout_btn.clicked.connect(self.session.logout)
        account_layout.addWidget(self.logout_btn)
        layout.addWidget(account)

    def sync(self, user: dict, active: str) -> None:
        nickname = str(user.get("nickname", ""))
        self.avatar.setText((nickname or "旅")[0])
        self.name_label.setText(nickname)
        self.stats_label.setText(f"{user.get('wins', 0)} 胜 · {user.get('losses', 0)} 负")
        for key, button in self.nav_buttons.items():
            button.setChecked(key == active)


class MainWindow(QMainWindow):
    def __init__(self, session, audio, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.audio = audio
        self._current_key = ""
        self._resume_target = ""
        self.setWindowTitle("PokerHub · 灰烬圣约")
        self.setWindowIcon(QIcon(str(ART_DIR / "sigil.jpg")))
        self.setMinimumSize(1100, 680)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(
                max(1100, min(1380, available.width() - 40)),
                max(680, min(880, available.height() - 40)),
            )
        else:
            self.resize(1380, 880)

        self.central = QWidget()
        self.central.setObjectName("RootSurface")
        self.central.installEventFilter(self)
        self.setCentralWidget(self.central)
        root = QVBoxLayout(self.central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.topbar = TopBar(session)
        root.addWidget(self.topbar)

        self.resume_host = QWidget()
        resume_layout = QHBoxLayout(self.resume_host)
        resume_layout.setContentsMargins(24, 8, 24, 0)
        resume_layout.setSpacing(0)
        self.resume_btn = QPushButton("")
        self.resume_btn.setObjectName("ResumeStrip")
        self.resume_btn.setAutoDefault(False)
        self.resume_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.resume_btn.clicked.connect(self._resume)
        resume_layout.addWidget(self.resume_btn, 1)
        self.resume_host.hide()
        root.addWidget(self.resume_host)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages: dict[str, QWidget] = {}
        self.boot_page = BootPage()
        self.auth_page = AuthPage(session)
        self.lobby_page = LobbyPage(session)
        self.hub_poker = HubPage(session, "poker")
        self.hub_ddz = HubPage(session, "ddz")
        self.waiting_page = WaitingPage(session)
        self.poker_page = PokerPage(session)
        self.ddz_page = DdzPage(session)
        self.history_page = HistoryPage(session)
        self.profile_page = ProfilePage(session)
        for key, page in (
            ("boot", self.boot_page),
            ("auth", self.auth_page),
            ("lobby", self.lobby_page),
            ("hub_poker", self.hub_poker),
            ("hub_ddz", self.hub_ddz),
            ("waiting", self.waiting_page),
            ("poker", self.poker_page),
            ("ddz", self.ddz_page),
            ("history", self.history_page),
            ("profile", self.profile_page),
        ):
            self.pages[key] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(self.boot_page)

        for hub in (self.hub_poker, self.hub_ddz):
            hub.rules_requested.connect(self.open_rules)
            hub.friend_requested.connect(self.open_friend)
        self.poker_page.quick_requested.connect(self.open_quick)
        self.ddz_page.quick_requested.connect(self.open_quick)

        self.sound_fab = QPushButton("♪")
        self.sound_fab.setObjectName("SoundFab")
        self.sound_fab.setParent(self.central)
        self.sound_fab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sound_fab.setAccessibleName("声音设置")
        self.sound_fab.setToolTip("声音设置")
        self.sound_fab.clicked.connect(self.open_sound)
        effect = QGraphicsDropShadowEffect(self.sound_fab)
        effect.setBlurRadius(20)
        effect.setOffset(0, 5)
        effect.setColor(QColor(0, 0, 0, 80))
        self.sound_fab.setGraphicsEffect(effect)

        self.toast = QLabel("", self.central)
        self.toast.setObjectName("Toast")
        self.toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast.setTextFormat(Qt.TextFormat.PlainText)
        self.toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        toast_shadow = QGraphicsDropShadowEffect(self.toast)
        toast_shadow.setBlurRadius(26)
        toast_shadow.setOffset(0, 6)
        toast_shadow.setColor(QColor(0, 0, 0, 70))
        self.toast.setGraphicsEffect(toast_shadow)
        self.toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(4200)
        self._toast_timer.timeout.connect(self.toast.hide)

        self.rules_dialog = RulesDialog(session, self)
        self.friend_dialog = FriendDialog(session, self)
        self._sound_dialog: SoundDialog | None = None

        self.session.auth_changed.connect(self._sync_auth)
        self.session.state_changed.connect(self._sync_state)
        self.session.panel_changed.connect(self._on_panel_changed)
        self.session.toast_requested.connect(self.show_toast)
        self._sync_auth()

    # ---------------------------------------------------------- overlays
    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.central and event.type() == QEvent.Type.Resize:
            self._position_overlays()
        return super().eventFilter(watched, event)

    def _position_overlays(self) -> None:
        if getattr(self, "sound_fab", None) is None:
            return
        width = self.central.width()
        height = self.central.height()
        self.sound_fab.move(width - self.sound_fab.width() - 18, height - self.sound_fab.height() - 18)
        self.sound_fab.raise_()
        if self.toast.isVisible():
            self._place_toast()
            self.toast.raise_()

    def _place_toast(self) -> None:
        y = 76 if not self.topbar.isHidden() else 18
        x = max(12, (self.central.width() - self.toast.width()) // 2)
        self.toast.move(x, y)

    def show_toast(self, text: str, bad: bool = False) -> None:
        if not text:
            return
        self.toast.setText(text)
        set_prop(self.toast, "bad", "true" if bad else "false")
        self.toast.adjustSize()
        self.toast.setMaximumWidth(max(300, self.central.width() - 60))
        self.toast.adjustSize()
        self._place_toast()
        self.toast.show()
        self.toast.raise_()
        self._toast_timer.start()

    # --------------------------------------------------------------- auth
    def _sync_auth(self) -> None:
        try:
            if not self.session.auth_ready or not self.session.user:
                self._toast_timer.stop()
                self.toast.hide()
            if not self.session.auth_ready:
                self.topbar.hide()
                self.resume_host.hide()
                self.sound_fab.hide()
                self._show_page("boot")
                return
            self.sound_fab.show()
            if not self.session.user:
                self.topbar.hide()
                self.resume_host.hide()
                self._show_page("auth")
                self._position_overlays()
                return
            self.topbar.show()
            self._sync_state()
            self._position_overlays()
        except RuntimeError:
            pass

    def _sync_state(self) -> None:
        try:
            if not self.session.user:
                return
            self.topbar.sync(self.session.user, self.session.panel)
            target = self.session.resume_target
            self._resume_target = target
            if target and self.session.panel != target:
                name = "斗地主" if target == "ddz" else "抽牌比点"
                prefix = "正在匹配对手" if self.session.waiting else "有一局尚未结束"
                self.resume_btn.setText(f"{prefix} · {name}　　　返回牌桌　→")
                self.resume_host.show()
            else:
                self.resume_host.hide()

            panel = self.session.panel
            if panel == "lobby":
                key = "lobby"
            elif panel == "poker":
                if self.session.friend_room and self.session.friend_room.get("game") == "poker":
                    key = "waiting"
                elif self.session.waiting and self.session.wait_game == "poker":
                    key = "waiting"
                elif self.session.game is not None:
                    key = "poker"
                else:
                    key = "hub_poker"
            elif panel == "ddz":
                if self.session.friend_room and self.session.friend_room.get("game") == "ddz":
                    key = "waiting"
                elif self.session.waiting and self.session.wait_game == "ddz":
                    key = "waiting"
                elif self.session.ddz is not None:
                    key = "ddz"
                else:
                    key = "hub_ddz"
            elif panel == "history":
                key = "history"
            elif panel == "profile":
                key = "profile"
            else:
                key = "lobby"
            self._show_page(key)
        except RuntimeError:
            pass

    def _show_page(self, key: str) -> None:
        if key == self._current_key:
            return
        page = self.pages.get(key)
        if page is None:
            return
        self._current_key = key
        self.stack.setCurrentWidget(page)

    def _on_panel_changed(self, _name: str) -> None:
        self._toast_timer.stop()
        self.toast.hide()
        self._sync_state()

    def _resume(self) -> None:
        if self._resume_target:
            self.session.open_panel(self._resume_target)

    # -------------------------------------------------------------- dialogs
    def open_rules(self, game: str) -> None:
        self.rules_dialog.show_for(game)

    def open_friend(self, game: str) -> None:
        self.friend_dialog.show_for(game)
        self._sync_state()

    def open_quick(self) -> None:
        dialog = QuickDialog(self.session, self)
        dialog.exec()

    def open_sound(self) -> None:
        if self._sound_dialog is not None:
            try:
                self._sound_dialog.close()
            except RuntimeError:
                pass
        dialog = SoundDialog(self.audio, self)
        self._sound_dialog = dialog
        dialog.exec()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.audio.stop()
        self.session.socket.close()
        super().closeEvent(event)
