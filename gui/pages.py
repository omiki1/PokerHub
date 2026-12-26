"""Paper-and-ink pages: auth, lobby, game hubs, waiting rooms, history, profile."""

from __future__ import annotations

import re

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .session import SUITS, is_red, lore_line, lore_name
from .theme import ART_DIR
from .widgets import (
    CardWidget,
    ColorBar,
    add_shadow,
    clear_layout,
    draw_card,
    draw_pixmap_cover,
    label,
    rounded_pixmap,
    set_prop,
)


def _page_shell(max_width: int, margins=(28, 22, 28, 30), spacing: int = 16):
    scroll = QScrollArea()
    scroll.setObjectName("PageScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    outer = QWidget()
    outer.setObjectName("PageBody")
    outer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    row = QHBoxLayout(outer)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    inner = QWidget()
    inner.setObjectName("PageInner")
    inner.setMaximumWidth(max_width)
    inner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    row.addStretch(1)
    row.addWidget(inner, 100)
    row.addStretch(1)
    body = QVBoxLayout(inner)
    body.setContentsMargins(*margins)
    body.setSpacing(spacing)
    scroll.setWidget(outer)
    return scroll, inner, body


def _set_margins(layout, left, top, right, bottom) -> None:
    layout.setContentsMargins(left, top, right, bottom)


class BootPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BootPage")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)
        self.sigil = QLabel()
        self.sigil.setPixmap(rounded_pixmap(str(ART_DIR / "sigil.jpg"), 76, "#d8b577"))
        self.sigil.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.sigil, 0, Qt.AlignmentFlag.AlignCenter)
        sub = label("灰烬圣约", name="BootSub")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sub)
        text = label("正在确认你的旅人印记…", name="BootText")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(text)
        progress = QProgressBar()
        progress.setObjectName("BootProgress")
        progress.setRange(0, 0)
        progress.setTextVisible(False)
        layout.addWidget(progress, 0, Qt.AlignmentFlag.AlignCenter)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#09261f"))
        pixmap = QPixmap(str(ART_DIR / "hall.jpg"))
        if not pixmap.isNull():
            painter.setOpacity(0.52)
            draw_pixmap_cover(painter, pixmap, QRectF(self.rect()))
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, QColor(4, 22, 18, 110))
        gradient.setColorAt(0.55, QColor(4, 22, 18, 186))
        gradient.setColorAt(1.0, QColor(4, 22, 18, 228))
        painter.fillRect(self.rect(), gradient)
        painter.end()


class AuthHero(QWidget):
    """Painted gothic hall and card-back composition behind the login panel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 34, 40, 30)
        layout.setSpacing(0)

        brand = QHBoxLayout()
        brand.setSpacing(12)
        sigil = QLabel()
        sigil.setPixmap(rounded_pixmap(str(ART_DIR / "sigil.jpg"), 46, "#d8b577"))
        brand.addWidget(sigil, 0, Qt.AlignmentFlag.AlignVCenter)
        names = QVBoxLayout()
        names.setSpacing(0)
        name = label("PokerHub", name="AuthBrandName")
        sub = label("灰烬圣约", name="AuthBrandSub")
        names.addWidget(name)
        names.addWidget(sub)
        brand.addLayout(names)
        brand.addStretch(1)
        layout.addLayout(brand)
        layout.addStretch(2)
        kicker = label("牌局大厅 · 第一夜", name="AuthHeroKicker")
        layout.addWidget(kicker)
        layout.addSpacing(12)
        title = label("先得三分，\n才能活过这一夜。", name="AuthHeroTitle", wrap=True)
        title.setMaximumWidth(500)
        layout.addWidget(title)
        layout.addSpacing(15)
        lead = label(
            "古老大厅的门只为立下誓约的旅人敞开。以四色牌为契，与灰烬看守对坐，或邀另一位旅人同桌。",
            name="AuthHeroLead",
            wrap=True,
        )
        lead.setMaximumWidth(390)
        layout.addWidget(lead)
        layout.addSpacing(18)
        houses = QHBoxLayout()
        houses.setSpacing(8)
        for symbol, name_text, red in (("♠", "黑棘", False), ("♥", "赤焰", True), ("♦", "星晶", True), ("♣", "森誓", False)):
            badge = label(f"{symbol}  {name_text}", name="AuthHouse")
            badge.setProperty("red", "true" if red else "false")
            houses.addWidget(badge)
        houses.addStretch(1)
        layout.addLayout(houses)
        layout.addStretch(3)
        foot = label("抽牌比点　·　斗地主　·　实时对局", name="AuthHeroFoot")
        layout.addWidget(foot)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = QRectF(self.rect())
        painter.fillRect(rect, QColor("#0a2721"))
        hall = QPixmap(str(ART_DIR / "hall.jpg"))
        if not hall.isNull():
            draw_pixmap_cover(painter, hall, rect)
        overlay = QLinearGradient(0, 0, rect.width(), 0)
        overlay.setColorAt(0.0, QColor(5, 24, 21, 244))
        overlay.setColorAt(0.42, QColor(5, 24, 21, 210))
        overlay.setColorAt(0.72, QColor(5, 24, 21, 105))
        overlay.setColorAt(1.0, QColor(5, 24, 21, 64))
        painter.fillRect(rect, overlay)
        vertical = QLinearGradient(0, 0, 0, rect.height())
        vertical.setColorAt(0.0, QColor(4, 20, 17, 55))
        vertical.setColorAt(0.55, QColor(4, 20, 17, 12))
        vertical.setColorAt(1.0, QColor(4, 20, 17, 210))
        painter.fillRect(rect, vertical)

        back = QPixmap(str(ART_DIR / "cardback.jpg"))
        if not back.isNull() and rect.width() >= 520:
            card_w = min(150.0, rect.width() * 0.225)
            card_h = card_w * 1.51
            for center_x, center_y, angle in (
                (rect.width() * 0.80, rect.height() * 0.66, -11.0),
                (rect.width() * 0.94, rect.height() * 0.72, 9.0),
            ):
                painter.save()
                painter.translate(center_x, center_y)
                painter.rotate(angle)
                card_rect = QRectF(-card_w / 2, -card_h / 2, card_w, card_h)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(0, 0, 0, 95))
                painter.drawRoundedRect(card_rect.translated(0, 10), 12, 12)
                clip = QPainterPath()
                clip.addRoundedRect(card_rect, 12, 12)
                painter.setClipPath(clip)
                draw_pixmap_cover(painter, back, card_rect)
                painter.setClipping(False)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(216, 181, 119, 190), 1.2))
                painter.drawRoundedRect(card_rect, 12, 12)
                painter.restore()
        # Hairline frame is a quiet nod to the card-back border.
        painter.setPen(QPen(QColor(247, 240, 228, 22), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect.adjusted(18, 18, -18, -18))
        painter.end()


class AuthPage(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.field_errors = {"username": "", "password": "", "confirm": ""}
        self.show_password = False
        self.show_confirm = False
        self._last_mode: str | None = None
        self._was_user = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.hero = AuthHero()
        root.addWidget(self.hero, 11)

        self.panel = QFrame()
        self.panel.setObjectName("AuthPanel")
        self.panel.setMinimumWidth(430)
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(54, 28, 54, 24)
        panel_layout.addStretch(1)

        form = QWidget()
        form.setFixedWidth(360)
        self.form_layout = QVBoxLayout(form)
        self.form_layout.setContentsMargins(0, 0, 0, 0)
        self.form_layout.setSpacing(0)

        self.kicker = label("旅人登记处", role="kicker")
        self.form_layout.addWidget(self.kicker)
        self.form_layout.addSpacing(7)
        self.heading = label("欢迎回来", name="AuthHeading")
        self.form_layout.addWidget(self.heading)
        self.form_layout.addSpacing(7)
        self.subheading = label("出示你的旅人印记，继续未完的牌局。", name="AuthSub", wrap=True)
        self.form_layout.addWidget(self.subheading)
        self.form_layout.addSpacing(20)

        tabs = QWidget()
        tabs_layout = QHBoxLayout(tabs)
        tabs_layout.setContentsMargins(0, 0, 0, 0)
        tabs_layout.setSpacing(8)
        self.login_tab = QPushButton("登录")
        self.login_tab.setProperty("kind", "tab")
        self.login_tab.setCheckable(True)
        self.login_tab.setAutoExclusive(True)
        self.login_tab.clicked.connect(lambda _checked=False: self.session.set_auth_mode("login"))
        self.register_tab = QPushButton("注册")
        self.register_tab.setProperty("kind", "tab")
        self.register_tab.setCheckable(True)
        self.register_tab.setAutoExclusive(True)
        self.register_tab.clicked.connect(lambda _checked=False: self.session.set_auth_mode("register"))
        tabs_layout.addWidget(self.login_tab)
        tabs_layout.addWidget(self.register_tab)
        tabs_layout.addStretch(1)
        self.form_layout.addWidget(tabs)
        self.form_layout.addSpacing(16)

        self.notice = label("", name="AuthNotice", wrap=True)
        self.notice.hide()
        self.form_layout.addWidget(self.notice)
        self.error_banner = label("", name="AuthErrorBanner", wrap=True)
        self.error_banner.hide()
        self.form_layout.addWidget(self.error_banner)

        # Username
        self.username_label = label("用户名", name="FieldLabel")
        self.form_layout.addWidget(self.username_label)
        self.form_layout.addSpacing(5)
        self.username_frame = QFrame()
        self.username_frame.setObjectName("AuthInputFrame")
        uf = QHBoxLayout(self.username_frame)
        uf.setContentsMargins(13, 0, 13, 0)
        self.username_input = QLineEdit()
        self.username_input.setObjectName("AuthInput")
        self.username_input.setMaxLength(16)
        self.username_input.setPlaceholderText("输入你的旅人代号")
        self.username_input.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        uf.addWidget(self.username_input, 1)
        self.form_layout.addWidget(self.username_frame)
        self.form_layout.addSpacing(4)
        self.username_hint = label("", name="AuthHint", wrap=True)
        self.form_layout.addWidget(self.username_hint)
        self.form_layout.addSpacing(9)

        # Password
        self.form_layout.addWidget(label("密码", name="FieldLabel"))
        self.form_layout.addSpacing(5)
        self.password_frame = QFrame()
        self.password_frame.setObjectName("AuthInputFrame")
        pf = QHBoxLayout(self.password_frame)
        pf.setContentsMargins(13, 0, 5, 0)
        pf.setSpacing(4)
        self.password_input = QLineEdit()
        self.password_input.setObjectName("AuthInput")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMaxLength(32)
        self.password_input.setPlaceholderText("输入密码")
        pf.addWidget(self.password_input, 1)
        self.password_eye = QPushButton("显示")
        self.password_eye.setProperty("kind", "eye")
        self.password_eye.setAutoDefault(False)
        self.password_eye.setCursor(Qt.CursorShape.PointingHandCursor)
        self.password_eye.clicked.connect(self._toggle_password)
        pf.addWidget(self.password_eye)
        self.form_layout.addWidget(self.password_frame)
        self.form_layout.addSpacing(4)
        self.password_hint = label("", name="AuthHint", wrap=True)
        self.form_layout.addWidget(self.password_hint)
        self.form_layout.addSpacing(9)

        # Confirm (register only)
        self.confirm_wrap = QWidget()
        cf_wrap = QVBoxLayout(self.confirm_wrap)
        cf_wrap.setContentsMargins(0, 0, 0, 0)
        cf_wrap.setSpacing(4)
        cf_wrap.addWidget(label("确认密码", name="FieldLabel"))
        self.confirm_frame = QFrame()
        self.confirm_frame.setObjectName("AuthInputFrame")
        cf = QHBoxLayout(self.confirm_frame)
        cf.setContentsMargins(13, 0, 5, 0)
        cf.setSpacing(4)
        self.confirm_input = QLineEdit()
        self.confirm_input.setObjectName("AuthInput")
        self.confirm_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_input.setMaxLength(32)
        self.confirm_input.setPlaceholderText("再次输入密码")
        cf.addWidget(self.confirm_input, 1)
        self.confirm_eye = QPushButton("显示")
        self.confirm_eye.setProperty("kind", "eye")
        self.confirm_eye.setAutoDefault(False)
        self.confirm_eye.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_eye.clicked.connect(self._toggle_confirm)
        cf.addWidget(self.confirm_eye)
        cf_wrap.addWidget(self.confirm_frame)
        self.confirm_hint = label("", name="AuthHint", wrap=True)
        cf_wrap.addWidget(self.confirm_hint)
        self.form_layout.addWidget(self.confirm_wrap)

        self.form_layout.addSpacing(10)
        self.submit = QPushButton("进入牌局大厅　→")
        self.submit.setObjectName("AuthSubmit")
        self.submit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit.clicked.connect(self._submit)
        self.form_layout.addWidget(self.submit)
        self.form_layout.addSpacing(14)

        switch_row = QHBoxLayout()
        switch_row.setSpacing(3)
        self.switch_prompt = label("还没有旅人印记？", role="muted")
        self.switch_button = QPushButton("注册新账号")
        self.switch_button.setProperty("kind", "link")
        self.switch_button.setAutoDefault(False)
        self.switch_button.clicked.connect(self._switch_mode)
        switch_row.addWidget(self.switch_prompt)
        switch_row.addWidget(self.switch_button)
        switch_row.addStretch(1)
        self.form_layout.addLayout(switch_row)
        self.form_layout.addSpacing(14)
        self.assurance = label("✦　登录后可使用牌局、匹配、战绩与历史记录", name="AuthAssurance", wrap=True)
        self.form_layout.addWidget(self.assurance)

        panel_layout.addWidget(form, 0, Qt.AlignmentFlag.AlignHCenter)
        panel_layout.addStretch(1)
        root.addWidget(self.panel, 9)

        self.username_input.textEdited.connect(lambda _t: self._field_changed("username"))
        self.password_input.textEdited.connect(lambda _t: self._field_changed("password"))
        self.confirm_input.textEdited.connect(lambda _t: self._field_changed("confirm"))
        for edit in (self.username_input, self.password_input, self.confirm_input):
            edit.returnPressed.connect(self._submit)
        self._input_frames = {
            id(self.username_input): self.username_frame,
            id(self.password_input): self.password_frame,
            id(self.confirm_input): self.confirm_frame,
        }
        for edit in (self.username_input, self.password_input, self.confirm_input):
            edit.installEventFilter(self)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        frame = self._input_frames.get(id(watched))
        if frame is not None and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            set_prop(frame, "focused", "true" if event.type() == QEvent.Type.FocusIn else "false")
        return super().eventFilter(watched, event)

    @property
    def mode(self) -> str:
        return "register" if self.session.auth_mode == "register" else "login"

    def _default_hints(self) -> dict[str, str]:
        if self.mode == "register":
            return {
                "username": "仅限字母、数字和下划线",
                "password": "4–32 个字符",
                "confirm": "请与上面的密码保持一致",
            }
        return {"username": "请输入注册时使用的用户名", "password": "密码区分大小写", "confirm": ""}

    def _clear_field_errors(self) -> None:
        self.field_errors = {"username": "", "password": "", "confirm": ""}

    def _field_changed(self, field: str) -> None:
        self.field_errors[field] = ""
        if self.session.auth_error or self.session.auth_notice:
            self.session.auth_error = ""
            self.session.auth_notice = ""
        self._refresh_fields()

    def _toggle_password(self) -> None:
        self.show_password = not self.show_password
        self.password_input.setEchoMode(QLineEdit.EchoMode.Normal if self.show_password else QLineEdit.EchoMode.Password)
        self.password_eye.setText("隐藏" if self.show_password else "显示")
        self.password_eye.setAccessibleName("隐藏密码" if self.show_password else "显示密码")

    def _toggle_confirm(self) -> None:
        self.show_confirm = not self.show_confirm
        self.confirm_input.setEchoMode(QLineEdit.EchoMode.Normal if self.show_confirm else QLineEdit.EchoMode.Password)
        self.confirm_eye.setText("隐藏" if self.show_confirm else "显示")
        self.confirm_eye.setAccessibleName("隐藏确认密码" if self.show_confirm else "显示确认密码")

    def _switch_mode(self) -> None:
        self.session.set_auth_mode("register" if self.mode == "login" else "login")

    def _validate(self) -> bool:
        errors = {"username": "", "password": "", "confirm": ""}
        username = self.username_input.text().strip()
        password = self.password_input.text()
        confirm = self.confirm_input.text()
        if not username:
            errors["username"] = "请输入用户名"
        elif not re.fullmatch(r"[A-Za-z0-9_]{3,16}", username):
            errors["username"] = "用户名需为 3–16 位字母、数字或下划线"
        if not password:
            errors["password"] = "请输入密码"
        elif not 4 <= len(password) <= 32:
            errors["password"] = "密码长度需为 4–32 个字符"
        if self.mode == "register":
            if not confirm:
                errors["confirm"] = "请再次输入密码"
            elif confirm != password:
                errors["confirm"] = "两次输入的密码不一致"
        self.field_errors = errors
        self._refresh_fields()
        for field in ("username", "password", "confirm"):
            if errors[field]:
                {"username": self.username_input, "password": self.password_input, "confirm": self.confirm_input}[field].setFocus()
                break
        return not any(errors.values())

    def _submit(self) -> None:
        if self.session.auth_busy:
            return
        if not self._validate():
            return
        self.session.submit_auth(self.mode, self.username_input.text().strip(), self.password_input.text())

    def _refresh_fields(self) -> None:
        mode = self.mode
        hints = self._default_hints()
        hints.update({key: value for key, value in self.field_errors.items() if value})
        self.username_hint.setText(hints["username"])
        self.password_hint.setText(hints["password"])
        self.confirm_hint.setText(hints["confirm"])
        for field, hint in (("username", self.username_hint), ("password", self.password_hint), ("confirm", self.confirm_hint)):
            set_prop(hint, "error", "true" if self.field_errors[field] else "false")
        set_prop(self.username_frame, "invalid", "true" if self.field_errors["username"] else "false")
        set_prop(self.password_frame, "invalid", "true" if self.field_errors["password"] else "false")
        set_prop(self.confirm_frame, "invalid", "true" if self.field_errors["confirm"] else "false")

        notice = self.session.auth_notice
        self.notice.setText(notice)
        self.notice.setVisible(bool(notice))
        error = self.session.auth_error
        self.error_banner.setText(error)
        self.error_banner.setVisible(bool(error))

    def refresh(self) -> None:
        mode = self.mode
        if self._last_mode is not None and mode != self._last_mode:
            self.password_input.clear()
            self.confirm_input.clear()
            self.show_password = False
            self.show_confirm = False
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.confirm_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.password_eye.setText("显示")
            self.confirm_eye.setText("显示")
            self._clear_field_errors()
        if self.session.user and not self._was_user:
            self.password_input.clear()
            self.confirm_input.clear()
        self._was_user = bool(self.session.user)
        self._last_mode = mode
        registering = mode == "register"
        self.login_tab.setChecked(not registering)
        self.register_tab.setChecked(registering)
        self.heading.setText("立下新誓约" if registering else "欢迎回来")
        self.subheading.setText(
            "留下一个名字，领取属于你的旅人印记。" if registering else "出示你的旅人印记，继续未完的牌局。"
        )
        self.confirm_wrap.setVisible(registering)
        self.username_input.setPlaceholderText("3–16 位字母、数字或下划线" if registering else "输入你的旅人代号")
        self.password_input.setPlaceholderText("设置 4–32 位密码" if registering else "输入密码")
        self.login_tab.setEnabled(not self.session.auth_busy)
        self.register_tab.setEnabled(not self.session.auth_busy)
        self.submit.setEnabled(not self.session.auth_busy)
        if self.session.auth_busy:
            self.submit.setText("正在确认印记…" if not registering else "正在书写誓约…")
        else:
            self.submit.setText("进入牌局大厅　→" if not registering else "注册并进入大厅　→")
        self.username_input.setEnabled(not self.session.auth_busy)
        self.password_input.setEnabled(not self.session.auth_busy)
        self.confirm_input.setEnabled(not self.session.auth_busy)
        self.switch_prompt.setText("已经立下过誓约？" if registering else "还没有旅人印记？")
        self.switch_button.setText("返回登录" if registering else "注册新账号")
        self.switch_button.setEnabled(not self.session.auth_busy)
        self.password_eye.setAccessibleName("隐藏密码" if self.show_password else "显示密码")
        self.confirm_eye.setAccessibleName("隐藏确认密码" if self.show_confirm else "显示确认密码")
        self._refresh_fields()


class LobbyHero(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.setMinimumHeight(230)
        self.setMaximumHeight(260)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(36, 26, 28, 26)
        layout.setSpacing(24)

        left = QVBoxLayout()
        left.setSpacing(0)
        left.addWidget(label("灰烬圣约 · 牌局大厅", name="LobbyHeroKicker"))
        left.addSpacing(10)
        self.title = label("今晚，坐哪一桌？", name="LobbyHeroTitle")
        left.addWidget(self.title)
        left.addSpacing(10)
        self.lead = label("", name="LobbyHeroLead", wrap=True)
        self.lead.setMaximumWidth(550)
        left.addWidget(self.lead)
        left.addStretch(1)
        layout.addLayout(left, 1)

        record = QFrame()
        record.setObjectName("RecordPanel")
        record.setMinimumWidth(336)
        record.setMaximumWidth(390)
        record_layout = QVBoxLayout(record)
        record_layout.setContentsMargins(22, 16, 22, 16)
        record_layout.setSpacing(6)
        record_layout.addWidget(label("我的战绩", name="RecordTitle"))
        nums = QHBoxLayout()
        nums.setSpacing(0)
        self.wins = self._record_block(nums, "胜")
        self.losses = self._record_block(nums, "负")
        self.total = self._record_block(nums, "总场次")
        record_layout.addLayout(nums)
        layout.addWidget(record, 0, Qt.AlignmentFlag.AlignVCenter)

    @staticmethod
    def _record_block(parent_layout, caption: str) -> QLabel:
        box = QVBoxLayout()
        box.setSpacing(0)
        number = label("0", name="RecordNumber")
        number.setAlignment(Qt.AlignmentFlag.AlignLeft)
        box.addWidget(number)
        box.addWidget(label(caption, name="RecordLabel"))
        parent_layout.addLayout(box, 1)
        return number

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 24, 24)
        painter.setClipPath(path)
        painter.fillRect(rect, QColor("#0c3029"))
        hall = QPixmap(str(ART_DIR / "hall.jpg"))
        if not hall.isNull():
            draw_pixmap_cover(painter, hall, rect)
        grad = QLinearGradient(rect.left(), 0, rect.right(), 0)
        grad.setColorAt(0.0, QColor(11, 47, 40, 252))
        grad.setColorAt(0.43, QColor(11, 47, 40, 246))
        grad.setColorAt(0.72, QColor(9, 39, 33, 190))
        grad.setColorAt(1.0, QColor(7, 33, 28, 205))
        painter.fillRect(rect, grad)
        shade = QLinearGradient(0, rect.top(), 0, rect.bottom())
        shade.setColorAt(0.0, QColor(0, 0, 0, 0))
        shade.setColorAt(1.0, QColor(0, 0, 0, 78))
        painter.fillRect(rect, shade)
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(247, 240, 228, 28), 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 24, 24)
        painter.end()

    def refresh(self) -> None:
        user = self.session.user or {}
        self.lead.setText(f"欢迎回来，{user.get('nickname', '')}。选一张牌桌落座，或先看看最近的战绩。")
        wins = int(user.get("wins", 0))
        losses = int(user.get("losses", 0))
        self.wins.setText(str(wins))
        self.losses.setText(str(losses))
        self.total.setText(str(wins + losses))


class CardMotif(QWidget):
    """The two-game still-life drawn with the same cards used at the table."""

    def __init__(self, game: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.game = game
        self.setFixedSize(236, 196)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        if self.game == "poker":
            cards = [("SA", -6, 112, 102, 88, 134), ("HK", 8, 121, 172, 86, 130)]
            for card, angle, cx, cy, w, h in cards:
                painter.save()
                painter.translate(cx, cy)
                painter.rotate(angle)
                draw_card(painter, QRectF(-w / 2, -h / 2, w, h), card)
                painter.restore()
        else:
            cards = [("C3", -14, 76, 118, 68, 102), ("DJ", -2, 121, 115, 68, 102), ("BJ", 12, 166, 111, 68, 102)]
            for card, angle, cx, cy, w, h in cards:
                painter.save()
                painter.translate(cx, cy)
                painter.rotate(angle)
                draw_card(painter, QRectF(-w / 2, -h / 2, w, h), card, ddz=True)
                painter.restore()
        painter.end()


class LobbyPage(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll, self.inner, body = _page_shell(1240, margins=(28, 22, 28, 28), spacing=18)
        layout.addWidget(scroll)

        self.hero = LobbyHero(session)
        body.addWidget(self.hero)

        head = QHBoxLayout()
        head.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title_col.addWidget(label("选择玩法", role="kicker"))
        title_col.addWidget(label("挑一张你喜欢的桌子。", name="SectionTitle"))
        head.addLayout(title_col)
        head.addStretch(1)
        hint = label("进入玩法后，再选择人机对局或房间匹配", name="SectionHint")
        head.addWidget(hint, 0, Qt.AlignmentFlag.AlignBottom)
        body.addLayout(head)

        games = QHBoxLayout()
        games.setSpacing(18)
        self.poker_card = self._launch_card(
            "poker",
            "双人牌桌 · 先得三分",
            "抽牌比点",
            "双方轮流出牌比点，先拿到三分的人赢下这一夜。",
            "人机对局　·　房间匹配",
            "进入抽牌比点　→",
            "poker",
        )
        self.ddz_card = self._launch_card(
            "ddz",
            "三人牌桌 · 叫分定地主",
            "斗地主",
            "叫分抢地主，三位旅人一桌，先出完手牌的一方获胜。",
            "人机对局　·　三人房间",
            "进入斗地主　→",
            "ddz",
        )
        games.addWidget(self.poker_card, 1)
        games.addWidget(self.ddz_card, 1)
        body.addLayout(games)

        tools = QHBoxLayout()
        tools.setSpacing(8)
        history_tool = QPushButton("历史记录　　回看最近 20 局的对局结果　　→")
        history_tool.setObjectName("ToolLink")
        history_tool.setCursor(Qt.CursorShape.PointingHandCursor)
        history_tool.clicked.connect(lambda: self.session.open_panel("history"))
        profile_tool = QPushButton("个人中心　　修改昵称，查看账号与战绩　　→")
        profile_tool.setObjectName("ToolLink")
        profile_tool.setCursor(Qt.CursorShape.PointingHandCursor)
        profile_tool.clicked.connect(lambda: self.session.open_panel("profile"))
        tools.addWidget(history_tool, 1)
        tools.addWidget(profile_tool, 1)
        body.addLayout(tools)
        body.addStretch(1)
        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def _launch_card(self, theme: str, kicker: str, title: str, copy: str, tags: str, action: str, panel: str) -> QFrame:
        card = QFrame()
        card.setObjectName("LaunchCard")
        card.setProperty("theme", theme)
        card.setMinimumHeight(268)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        row = QHBoxLayout(card)
        row.setContentsMargins(30, 24, 10, 24)
        row.setSpacing(0)
        col = QVBoxLayout()
        col.setSpacing(6)
        col.addWidget(label(kicker, name="LaunchKicker"))
        col.addWidget(label(title, name="LaunchTitle"))
        desc = label(copy, name="LaunchCopy", wrap=True)
        desc.setMaximumWidth(360)
        col.addWidget(desc)
        col.addSpacing(2)
        col.addWidget(label(tags, name="LaunchTags", wrap=True))
        col.addStretch(1)
        button = QPushButton(action)
        button.setObjectName("LaunchAction")
        button.setAutoDefault(False)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False, p=panel: self.session.open_panel(p))
        col.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        row.addLayout(col, 1)
        row.addWidget(CardMotif(theme), 0, Qt.AlignmentFlag.AlignBottom)
        return card

    def refresh(self) -> None:
        if not self.session.user:
            return
        self.hero.refresh()


class HubPage(QWidget):
    rules_requested = Signal(str)
    friend_requested = Signal(str)

    def __init__(self, session, game: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.game = "ddz" if game == "ddz" else "poker"
        self.ddz = self.game == "ddz"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll, self.inner, body = _page_shell(1180, margins=(28, 18, 28, 28), spacing=12)
        layout.addWidget(scroll)

        top = QHBoxLayout()
        back = QPushButton("← 返回大厅")
        back.setProperty("kind", "link")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.setAutoDefault(False)
        back.clicked.connect(lambda: self.session.open_panel("lobby"))
        top.addWidget(back)
        top.addStretch(1)
        rules = QPushButton("规则说明　↗")
        rules.setProperty("kind", "secondary")
        rules.setAutoDefault(False)
        rules.setCursor(Qt.CursorShape.PointingHandCursor)
        rules.clicked.connect(lambda: self.rules_requested.emit(self.game))
        top.addWidget(rules)
        body.addLayout(top)

        hero = QHBoxLayout()
        hero.setSpacing(0)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_col.addWidget(label("双人牌桌 · 先得三分" if not self.ddz else "三人牌桌 · 叫分定地主", role="kicker"))
        title = label("抽牌比点" if not self.ddz else "斗地主", name="HubTitle")
        title.setProperty("game", self.game)
        title_col.addWidget(title)
        title_col.addWidget(
            label(
                "双方轮流出牌比点，先拿到三分的人赢下这一局。"
                if not self.ddz
                else "叫分抢地主，三位旅人一桌，先出完手牌的一方获胜。",
                name="HubDesc",
                wrap=True,
            )
        )
        hero.addLayout(title_col, 1)
        suit = label("♠" if not self.ddz else "♣", name="HubSuit")
        suit.setProperty("game", self.game)
        suit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        hero.addWidget(suit, 0, Qt.AlignmentFlag.AlignBottom)
        body.addLayout(hero)
        body.addSpacing(2)

        # One primary decision (play a bot now), then the two quieter ways to sit down.
        self.solo_btn = self._mode_button(
            "primary", "单人 · 立即开局", "人机对局", self._solo_desc(), "人",
            "与灰烬看守对局　→" if not self.ddz else "与两位看守对局　→",
        )
        self.solo_btn.setMinimumHeight(180)
        self.solo_btn.clicked.connect(self._click_solo)
        body.addWidget(self.solo_btn)

        second = QHBoxLayout()
        second.setSpacing(18)
        self.match_btn = self._mode_button(
            "light", "在线 · 房间匹配", "房间匹配", self._match_desc(), "房",
            "加入双人房间　→" if not self.ddz else "加入三人房间　→", theme="light"
        )
        self.friend_btn = self._mode_button(
            "warm", "熟人 · 房间号", "好友房", self._friend_desc(), "友",
            "创建或加入好友房　→", theme="warm"
        )
        for button in (self.match_btn, self.friend_btn):
            button.setMinimumHeight(164)
            second.addWidget(button, 1)
        self.match_btn.clicked.connect(self._click_match)
        self.friend_btn.clicked.connect(lambda: self.friend_requested.emit(self.game))
        body.addLayout(second)
        tip = label(
            "人机对局适合熟悉节奏；随机匹配遇到新对手，好友房可以直接约熟人。"
            if not self.ddz
            else "拿不准牌型？先看规则。想约熟人，就创建好友房或输入对方的房间号。",
            role="muted",
            wrap=True,
        )
        body.addWidget(tip)
        body.addStretch(1)

        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def _solo_desc(self) -> str:
        if self.ddz:
            return "和两位灰烬看守打一局，熟悉叫分和牌型节奏。"
        return "和灰烬看守对坐，先熟悉发牌、抓牌和比点的节奏。"

    def _match_desc(self) -> str:
        if self.ddz:
            return "等待三位在线旅人凑齐一桌，人齐后自动发牌。"
        return "等另一位在线旅人入席，两人到齐后自动开局。"

    def _friend_desc(self) -> str:
        if self.ddz:
            return "创建一个三人房，或输入朋友的房间号，人齐直接开局。"
        return "创建一个双人房，或输入朋友的房间号，两人到齐直接开局。"

    def _mode_button(self, kind: str, eyebrow: str, title: str, desc: str, icon: str, action: str, *, theme: str = "primary") -> QPushButton:
        button = QPushButton()
        button.setObjectName("ModePrimary" if kind == "primary" else ("ModeWarm" if kind == "warm" else "ModeCard"))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setAutoDefault(False)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(button)
        row.setContentsMargins(28, 18, 22, 18)
        row.setSpacing(16)
        copy = QVBoxLayout()
        copy.setSpacing(4)
        colors = self._mode_colors(kind)
        eyebrow_label = label(eyebrow, name="ModeEyebrow")
        eyebrow_label.setStyleSheet(f"color:{colors['eyebrow']}; background:transparent;")
        title_label = label(title, name="ModeTitle")
        title_label.setStyleSheet(f"color:{colors['title']}; background:transparent;")
        desc_label = label(desc, name="ModeDesc", wrap=True)
        desc_label.setStyleSheet(f"color:{colors['desc']}; background:transparent;")
        action_label = label(action, name="ModeAction")
        action_label.setStyleSheet(f"color:{colors['action']}; background:transparent;")
        for child in (eyebrow_label, title_label, desc_label, action_label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        copy.addWidget(eyebrow_label)
        copy.addWidget(title_label)
        copy.addWidget(desc_label)
        copy.addStretch(1)
        copy.addWidget(action_label)
        row.addLayout(copy, 1)
        icon_label = label(icon, name="ModeIcon")
        icon_label.setProperty("theme", theme)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        row.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        button.action_label = action_label
        button.kind = kind
        return button

    @staticmethod
    def _mode_colors(kind: str) -> dict[str, str]:
        if kind == "primary":
            return {"eyebrow": "#dec18d", "title": "#fff8ec", "desc": "rgba(247,240,228,0.76)", "action": "#f2d49d"}
        if kind == "warm":
            return {"eyebrow": "#a84a35", "title": "#4a241c", "desc": "#72534a", "action": "#8f3727"}
        return {"eyebrow": "#91723f", "title": "#1d2924", "desc": "#687068", "action": "#103c33"}

    def _click_solo(self) -> None:
        if self.ddz:
            self.session.start_ddz_solo()
        else:
            self.session.start_solo()

    def _click_match(self) -> None:
        if self.ddz:
            self.session.start_ddz_match()
        else:
            self.session.start_match()

    def refresh(self) -> None:
        starting = self.session.starting
        busy = bool(starting)
        self.solo_btn.setEnabled(not busy)
        self.match_btn.setEnabled(not busy)
        self.friend_btn.setEnabled(not busy)
        if self.ddz:
            self.solo_btn.action_label.setText("正在准备牌桌…" if starting == "ddz_solo" else "与两位看守对局　→")
            self.match_btn.action_label.setText("正在加入匹配…" if starting == "ddz_match" else "加入三人房间　→")
        else:
            self.solo_btn.action_label.setText("正在准备牌桌…" if starting == "poker_solo" else "与灰烬看守对局　→")
            self.match_btn.action_label.setText("正在加入匹配…" if starting == "poker_match" else "加入双人房间　→")
        self.friend_btn.action_label.setText("创建或加入好友房　→")


class WaitSeat(QFrame):
    def __init__(self, *, filling: bool, avatar: str, name: str, hint: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("WaitSeat")
        self.setProperty("filling", "true" if filling else "false")
        self.setFixedSize(156, 116)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar_label = label(avatar, name="WaitSeatAvatar")
        avatar_label.setProperty("filling", "true" if filling else "false")
        avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(avatar_label, 0, Qt.AlignmentFlag.AlignHCenter)
        name_label = label(name, name="WaitSeatName" if filling else "WaitSeatHint")
        name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(name_label)
        if hint:
            hint_label = label(hint, name="WaitSeatHint")
            hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(hint_label)


class WaitingPage(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll, self.inner, body = _page_shell(1100, margins=(28, 26, 28, 26), spacing=0)
        layout.addWidget(scroll)
        body.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        self.panel = QFrame()
        self.panel.setObjectName("WaitingPanel")
        self.panel.setMinimumWidth(700)
        self.panel.setMaximumWidth(820)
        self.panel.setMinimumHeight(520)
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(30, 24, 30, 28)
        panel_layout.setSpacing(10)

        top = QHBoxLayout()
        self.back_btn = QPushButton("← 返回")
        self.back_btn.setProperty("kind", "darkGhost")
        self.back_btn.setAutoDefault(False)
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self._back_or_cancel)
        top.addWidget(self.back_btn)
        top.addStretch(1)
        self.badge = label("房间匹配", name="WaitingBadge")
        top.addWidget(self.badge)
        panel_layout.addLayout(top)

        self.stack = QStackedWidget()
        panel_layout.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_queue_panel())
        self.stack.addWidget(self._build_friend_panel())
        row.addWidget(self.panel)
        row.addStretch(1)
        body.addLayout(row)
        body.addStretch(1)
        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def _build_queue_panel(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 12, 6, 8)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.queue_seats_row = QHBoxLayout()
        self.queue_seats_row.setSpacing(14)
        self.queue_seats_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(self.queue_seats_row)
        layout.addSpacing(8)
        self.queue_kicker = label("房间匹配", role="kicker")
        self.queue_kicker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.queue_kicker)
        self.queue_title = label("正在等另一位旅人。", name="WaitingTitle")
        self.queue_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.queue_title.setMinimumHeight(46)
        layout.addWidget(self.queue_title)
        self.queue_copy = label("", name="WaitingCopy", wrap=True)
        self.queue_copy.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.queue_copy.setMaximumWidth(520)
        self.queue_copy.setFixedHeight(46)
        layout.addWidget(self.queue_copy, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        self.cancel_btn = QPushButton("取消等待")
        self.cancel_btn.setProperty("kind", "light")
        self.cancel_btn.setAutoDefault(False)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.session.cancel_match)
        layout.addWidget(self.cancel_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        return page

    def _build_friend_panel(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 10, 6, 8)
        layout.setSpacing(9)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.friend_kicker = label("好友房 · 房间号", role="kicker")
        self.friend_kicker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.friend_kicker)
        self.room_code = label("", name="RoomCode")
        self.room_code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.room_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.room_code)
        self.copy_btn = QPushButton("复制房间号")
        self.copy_btn.setProperty("kind", "darkGhost")
        self.copy_btn.setAutoDefault(False)
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_code)
        layout.addWidget(self.copy_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        self.friend_title = label("", name="WaitingTitle")
        self.friend_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.friend_title.setWordWrap(True)
        self.friend_title.setMinimumHeight(46)
        layout.addWidget(self.friend_title)
        self.friend_copy = label("", name="WaitingCopy", wrap=True)
        self.friend_copy.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.friend_copy.setMaximumWidth(580)
        self.friend_copy.setFixedHeight(60)
        layout.addWidget(self.friend_copy, 0, Qt.AlignmentFlag.AlignHCenter)
        self.friend_seats_row = QHBoxLayout()
        self.friend_seats_row.setSpacing(12)
        self.friend_seats_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(4)
        layout.addLayout(self.friend_seats_row)
        self.friend_waiting_line = label("", name="WaitingCopy")
        self.friend_waiting_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.friend_waiting_line)
        return page

    def _rebuild_queue_seats(self) -> None:
        clear_layout(self.queue_seats_row)
        user = self.session.user or {}
        name = str(user.get("nickname", ""))
        initial = name[0] if name else "我"
        count = 3 if self.session.wait_game == "ddz" else 2
        for index in range(count):
            if index == 0:
                self.queue_seats_row.addWidget(WaitSeat(filling=True, avatar=initial, name="你"))
            else:
                self.queue_seats_row.addWidget(WaitSeat(filling=False, avatar="?", name="旅人"))

    def _rebuild_friend_seats(self, room: dict) -> None:
        clear_layout(self.friend_seats_row)
        user = self.session.user or {}
        members = list(room.get("members") or [])
        capacity = int(room.get("capacity", 3 if room.get("game") == "ddz" else 2))
        for index in range(capacity):
            if index < len(members):
                member = members[index]
                own = member.get("id") == user.get("id")
                nickname = lore_name(member.get("nickname", ""))
                initial = (nickname or "?")[0]
                hint = "房主" if member.get("is_host") else ""
                self.friend_seats_row.addWidget(WaitSeat(filling=True, avatar=initial, name=("你" if own else nickname), hint=hint))
            else:
                self.friend_seats_row.addWidget(WaitSeat(filling=False, avatar="?", name="等待朋友"))
    def _copy_code(self) -> None:
        if not self.session.friend_room:
            return
        code = str(self.session.friend_room.get("code", ""))
        QApplication.clipboard().setText(code)
        self.session.notify(f"房间号 {code} 已复制，发给朋友吧", False)
        self.session.audio.play("click")

    def _back_or_cancel(self) -> None:
        if self.session.friend_room:
            self.session.leave_friend_room()
        elif self.session.waiting:
            self.session.cancel_match()

    def refresh(self) -> None:
        room = self.session.friend_room
        waiting = self.session.waiting
        if room:
            game = room.get("game", "poker")
            ddz = game == "ddz"
            capacity = int(room.get("capacity", 3 if ddz else 2))
            members = list(room.get("members") or [])
            full = len(members) >= capacity
            self.stack.setCurrentIndex(1)
            self.back_btn.setText("← 离开好友房")
            self.badge.setText(("斗地主" if ddz else "抽牌比点") + " · 好友房")
            self.room_code.setText(str(room.get("code", "")))
            if full:
                self.friend_title.setText("人齐了，正在发牌…")
            else:
                self.friend_title.setText("把房间号发给两位朋友。" if ddz else "把房间号发给一位朋友。")
            if ddz:
                self.friend_copy.setText("朋友从大厅进入「斗地主」，点「好友房」并输入这个号码，就能坐进这张桌子。三人到齐后自动开局。")
            else:
                self.friend_copy.setText("朋友从大厅进入「抽牌比点」，点「好友房」并输入这个号码，就能坐进这张桌子。两人到齐后自动开局。")
            self._rebuild_friend_seats(room)
            if not full:
                self.friend_waiting_line.setText(f"已入席 {len(members)} / {capacity} · 还差 {capacity - len(members)} 位朋友")
            else:
                self.friend_waiting_line.setText("")
            return
        if waiting:
            game = "ddz" if self.session.wait_game == "ddz" else "poker"
            self.stack.setCurrentIndex(0)
            self.back_btn.setText("← 取消匹配")
            self.badge.setText(("斗地主 · 三人房间" if game == "ddz" else "抽牌比点 · 双人房间"))
            self.queue_title.setText("三缺一，等旅人入席。" if game == "ddz" else "正在等另一位旅人。")
            self.queue_copy.setText(self.session.waiting_text or self.session.wait_text)
            self._rebuild_queue_seats()
            return
        # Keep the last sensible copy when hidden; no placeholder flash.

class HistoryPage(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self._signature = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll, self.inner, body = _page_shell(1100, margins=(28, 24, 28, 28), spacing=12)
        layout.addWidget(scroll)
        body.addWidget(label("最近 20 局", role="kicker"))
        body.addWidget(label("历史记录", role="pageTitle"))
        body.addWidget(label("每一局结束，都会记在这里。", role="pageLead"))
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 6, 0, 0)
        self.list_layout.setSpacing(0)
        body.addWidget(self.list_host)
        body.addStretch(1)
        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    def _build_empty(self) -> None:
        clear_layout(self.list_layout)
        panel = QFrame()
        panel.setObjectName("EmptyPanel")
        panel.setMinimumHeight(280)
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        glyph = label("♤", name="EmptyGlyph")
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(glyph)
        title = label("还没有打完的对局。", name="EmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        hint = label("完成一局人机对局后，记录会出现在这里。", role="muted", align=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)
        self.list_layout.addWidget(panel)

    def _rebuild(self, rows: list[dict]) -> None:
        clear_layout(self.list_layout)
        if not rows:
            self._build_empty()
            return
        for row in rows:
            frame = QFrame()
            frame.setObjectName("HistoryRow")
            row_layout = QHBoxLayout(frame)
            row_layout.setContentsMargins(10, 13, 10, 13)
            row_layout.setSpacing(14)
            result = str(row.get("result", "负"))
            win = result == "胜"
            stamp = label(result, name="ResultStamp")
            stamp.setProperty("result", "win" if win else "lose")
            stamp.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row_layout.addWidget(stamp)
            copy = QVBoxLayout()
            copy.setSpacing(3)
            title = label(f"对阵 {lore_name(row.get('opponent_name', '对手'))}　·　{row.get('mode', '')}", name="HistoryOpponent")
            copy.addWidget(title)
            copy.addWidget(label(lore_line(row.get("reason", "")), name="HistoryReason", wrap=True))
            row_layout.addLayout(copy, 1)
            created = label(str(row.get("created_at", "")), role="tiny")
            created.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(created)
            if row.get("game") == "ddz":
                diff = int(row.get("my_score", 0)) - int(row.get("opp_score", 0))
                score_text = f"{diff:+d} 分" if diff else "0 分"
            else:
                score_text = f"{row.get('my_score', 0)} : {row.get('opp_score', 0)}"
            score = label(score_text, name="HistoryScore")
            score.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            score.setMinimumWidth(120)
            row_layout.addWidget(score)
            self.list_layout.addWidget(frame)

    def refresh(self) -> None:
        rows = list(self.session.history or [])
        signature = tuple(
            (r.get("id"), r.get("result"), r.get("my_score"), r.get("opp_score"), r.get("reason"), r.get("mode"))
            for r in rows
        )
        if signature == self._signature:
            return
        self._signature = signature
        self._rebuild(rows)


class ProfilePage(QWidget):
    def __init__(self, session, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll, self.inner, body = _page_shell(940, margins=(28, 24, 28, 28), spacing=12)
        layout.addWidget(scroll)

        body.addWidget(label("账号与战绩", role="kicker"))
        body.addWidget(label("个人中心", role="pageTitle"))
        body.addWidget(label("修改昵称，查看账号与已经结束的对局战绩。", role="pageLead"))
        body.addSpacing(4)

        card = QFrame()
        card.setObjectName("ProfileCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(16)

        identity = QHBoxLayout()
        identity.setSpacing(16)
        self.avatar = label("", name="ProfileAvatar")
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        identity.addWidget(self.avatar)
        names = QVBoxLayout()
        names.setSpacing(3)
        self.nickname_title = label("", name="AccountName")
        self.nickname_title.setStyleSheet("font-family:'Noto Serif SC'; font-size:24px; font-weight:800; color:#1d2924; background:transparent;")
        names.addWidget(self.nickname_title)
        self.username_line = label("", role="muted")
        names.addWidget(self.username_line)
        identity.addLayout(names, 1)
        card_layout.addLayout(identity)

        stats = QHBoxLayout()
        stats.setSpacing(0)
        self.wins_value, self.losses_value, self.total_value = self._stats_row(stats)
        card_layout.addLayout(stats)

        form_head = label("修改昵称", role="kicker")
        card_layout.addWidget(form_head)
        form = QHBoxLayout()
        form.setSpacing(10)
        self.nick_input = QLineEdit()
        self.nick_input.setMaxLength(16)
        self.nick_input.setPlaceholderText("输入新的昵称")
        self.nick_input.setAccessibleName("昵称")
        self.nick_input.returnPressed.connect(self._save)
        form.addWidget(self.nick_input, 1)
        self.save_btn = QPushButton("保存昵称")
        self.save_btn.setProperty("kind", "primary")
        self.save_btn.setAutoDefault(False)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save)
        form.addWidget(self.save_btn)
        card_layout.addLayout(form)
        card_layout.addWidget(label("用户名不能修改；昵称会显示在牌桌上。", role="muted"))
        body.addWidget(card)
        body.addStretch(1)

        self.session.state_changed.connect(self.refresh)
        self.session.auth_changed.connect(self.refresh)
        self.refresh()

    @staticmethod
    def _stats_row(layout) -> tuple[QLabel, QLabel, QLabel]:
        values = []
        captions = ("胜", "负", "总场次")
        for index, caption in enumerate(captions):
            block = QFrame()
            block.setObjectName("StatBlock")
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(24, 6, 12, 8)
            block_layout.setSpacing(0)
            value = label("0", name="StatValue")
            block_layout.addWidget(value)
            block_layout.addWidget(label(caption, name="StatName"))
            layout.addWidget(block, 1)
            values.append(value)
        return values[0], values[1], values[2]

    def _save(self) -> None:
        self.session.save_profile(self.nick_input.text())

    def refresh(self) -> None:
        user = self.session.user
        if not user:
            return
        nickname = str(user.get("nickname", ""))
        self.nickname_title.setText(nickname)
        self.username_line.setText(f"用户名 {user.get('username', '')} · 不能修改")
        self.avatar.setText((nickname or "旅")[0])
        wins = int(user.get("wins", 0))
        losses = int(user.get("losses", 0))
        self.wins_value.setText(str(wins))
        self.losses_value.setText(str(losses))
        self.total_value.setText(str(wins + losses))
        if not self.nick_input.hasFocus() or not self.nick_input.text().strip():
            self.nick_input.setText(nickname)
