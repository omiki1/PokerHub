"""Reusable painted widgets: cards, hands, felt panels and small controls."""

from __future__ import annotations

import random

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .session import SUITS, ddz_corner, ddz_suit, is_red, poker_rank, poker_suit
from .theme import ART_DIR, GOLD, GREEN, IVORY, RED

_CARDBACK: QPixmap | None = None


def cardback_pixmap() -> QPixmap:
    global _CARDBACK
    if _CARDBACK is None:
        _CARDBACK = QPixmap(str(ART_DIR / "cardback.jpg"))
    return _CARDBACK


def draw_pixmap_cover(painter: QPainter, pixmap: QPixmap, target: QRectF) -> None:
    """Paint pixmap covering target without distorting its aspect ratio."""
    if pixmap.isNull() or target.width() <= 0 or target.height() <= 0:
        return
    pw, ph = pixmap.width(), pixmap.height()
    scale = max(target.width() / pw, target.height() / ph)
    source_w = target.width() / scale
    source_h = target.height() / scale
    sx = (pw - source_w) / 2.0
    sy = (ph - source_h) / 2.0
    painter.drawPixmap(target, pixmap, QRectF(sx, sy, source_w, source_h))


def rounded_pixmap(path: str, size: int, border_color: str | None = None) -> QPixmap:
    src = QPixmap(path)
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    if src.isNull():
        return result
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    circle = QPainterPath()
    circle.addEllipse(QRectF(0, 0, size, size))
    painter.setClipPath(circle)
    draw_pixmap_cover(painter, src, QRectF(0, 0, size, size))
    painter.setClipping(False)
    if border_color:
        painter.setPen(QPen(QColor(border_color), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(0.75, 0.75, size - 1.5, size - 1.5))
    painter.end()
    return result


def set_prop(widget: QWidget, name: str, value) -> None:
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def add_shadow(widget: QWidget, blur: int = 28, y_offset: int = 8, alpha: int = 50) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y_offset)
    effect.setColor(QColor(3, 20, 16, alpha))
    widget.setGraphicsEffect(effect)


def label(
    text: str = "",
    *,
    name: str | None = None,
    role: str | None = None,
    wrap: bool = False,
    align=None,
) -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    if role:
        widget.setProperty("role", role)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    if align is not None:
        widget.setAlignment(align)
    return widget


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        else:
            child = item.layout()
            if child is not None:
                clear_layout(child)


def _corner_text(card: str, *, ddz: bool = False) -> tuple[str, str, bool]:
    if ddz:
        return ddz_corner(card), ddz_suit(card), is_red(card)
    return poker_rank(card), poker_suit(card), is_red(card)


def draw_card_back(painter: QPainter, rect: QRectF, *, small: bool = False) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    radius = max(4.0, min(10.0, rect.width() * 0.10))
    shadow = QRectF(rect).translated(0, 2.2 if not small else 1.0)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 52 if not small else 32))
    painter.drawRoundedRect(shadow, radius, radius)
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.setClipPath(path)
    painter.fillRect(rect, QColor("#102f28"))
    pixmap = cardback_pixmap()
    if not pixmap.isNull():
        draw_pixmap_cover(painter, pixmap, rect)
    else:
        painter.fillRect(rect, QColor("#173d33"))
    painter.setClipping(False)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(216, 181, 119, 170), 1))
    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    painter.restore()


def draw_card(
    painter: QPainter,
    rect: QRectF,
    card: str,
    *,
    ddz: bool = False,
    face_up: bool = True,
    selected: bool = False,
    enabled: bool = True,
    hovered: bool = False,
    focused: bool = False,
    bottom: bool = False,
    empty: bool = False,
    empty_text: str = "未出",
    mini: bool = False,
    dark: bool = True,
) -> None:
    """Paint a card face, card back, or an empty slot in the same visual system."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    if empty:
        pen = QPen(QColor(247, 240, 228, 72) if dark else QColor(16, 60, 51, 55), 1)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = max(6.0, min(12.0, rect.width() * 0.11))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(max(10, int(rect.height() * 0.13)))
        painter.setFont(font)
        painter.setPen(QColor(247, 240, 228, 115) if dark else QColor(16, 60, 51, 110))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, empty_text)
        painter.restore()
        return
    if not face_up:
        draw_card_back(painter, rect, small=mini)
        painter.restore()
        return

    if not enabled:
        painter.setOpacity(0.74 if not mini else 0.84)

    radius = max(4.0, min(11.0, rect.width() * 0.105))
    # Ground shadow, drawn inside the control's padding.
    if not mini:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 46))
        painter.drawRoundedRect(QRectF(rect).translated(0, 2.5), radius, radius)

    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    gradient.setColorAt(0.0, QColor("#fffefa" if not hovered else "#ffffff"))
    gradient.setColorAt(0.55, QColor("#fbf4e8"))
    gradient.setColorAt(1.0, QColor("#f0e4d1"))
    painter.fillPath(path, QBrush(gradient))

    border = QColor("#d4c4ac")
    border_width = 1.0
    if selected:
        border = QColor(GOLD)
        border_width = 2.0
    elif hovered and enabled:
        border = QColor("#c1a16d")
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(border, border_width))
    painter.drawPath(path)
    if focused:
        painter.setPen(QPen(QColor("#f0c474"), 2.5))
        painter.drawRoundedRect(rect.adjusted(1.3, 1.3, -1.3, -1.3), max(4, radius - 1), max(4, radius - 1))

    if ddz and card in {"BJ", "RJ"}:
        top_text = ddz_corner(card)
        lower_text = "王"
        center_text = "王"
    else:
        top_text, lower_text, _ = _corner_text(card, ddz=ddz)
        center_text = lower_text
    red = is_red(card)
    ink = QColor("#b7392b") if red else QColor("#202b2a")
    # Jokers have a slightly warmer red / ink tint.
    if card == "RJ":
        ink = QColor("#b52d25")
    w, h = rect.width(), rect.height()

    if mini:
        # Tight chips keep the rank and suit legible at 28–44 px wide.
        rank_font = QFont("Microsoft YaHei UI" if card in {"BJ", "RJ"} else "Segoe UI")
        rank_font.setPixelSize(max(9, int(h * (0.36 if card in {"BJ", "RJ"} else 0.34))))
        rank_font.setWeight(QFont.Weight.Bold)
        painter.setFont(rank_font)
        painter.setPen(ink)
        corner = QRectF(rect.left() + w * 0.08, rect.top() + h * 0.03, w * 0.84, h * 0.45)
        painter.drawText(corner, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, top_text if card not in {"BJ", "RJ"} else center_text)
        suit_font = QFont("Segoe UI Symbol")
        suit_font.setPixelSize(max(9, int(h * 0.30)))
        suit_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(suit_font)
        suit_rect = QRectF(rect.left() + w * 0.08, rect.top() + h * 0.46, w * 0.84, h * 0.45)
        painter.drawText(suit_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lower_text)
        if w >= 40 and card not in {"BJ", "RJ"}:
            pip_font = QFont("Segoe UI Symbol")
            pip_font.setPixelSize(max(8, int(h * 0.25)))
            painter.setFont(pip_font)
            painter.drawText(QRectF(rect.right() - w * 0.42, rect.bottom() - h * 0.39, w * 0.34, h * 0.34), Qt.AlignmentFlag.AlignCenter, lower_text)
    else:
        scale = max(0.72, min(1.35, w / 70.0))
        corner_rank = QFont("Microsoft YaHei UI" if card in {"BJ", "RJ"} else "Segoe UI")
        corner_rank.setPixelSize(max(12, int(h * (0.175 if card not in {"BJ", "RJ"} else 0.135))))
        corner_rank.setWeight(QFont.Weight.Bold)
        painter.setFont(corner_rank)
        painter.setPen(ink)
        left = rect.left() + w * 0.10
        top = rect.top() + h * 0.06
        rank_w = max(w * 0.26, QFontMetrics(corner_rank).horizontalAdvance(center_text if card in {"BJ", "RJ"} else top_text) + 2)
        painter.drawText(QRectF(left, top, rank_w, h * 0.26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, center_text if card in {"BJ", "RJ"} else top_text)
        suit_font = QFont("Segoe UI Symbol")
        suit_font.setPixelSize(max(10, int(h * 0.155)))
        suit_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(suit_font)
        painter.drawText(QRectF(left, rect.top() + h * 0.23, w * 0.28, h * 0.22), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, lower_text)

        # Mirror corner in the lower right for a tactile playing-card silhouette.
        if w >= 58:
            painter.save()
            painter.translate(rect.right() - w * 0.10, rect.bottom() - h * 0.06)
            painter.rotate(180)
            painter.setFont(corner_rank)
            painter.setPen(ink)
            painter.drawText(QRectF(0, 0, rank_w, h * 0.24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, center_text if card in {"BJ", "RJ"} else top_text)
            painter.setFont(suit_font)
            painter.drawText(QRectF(0, h * 0.24, w * 0.28, h * 0.21), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, lower_text)
            painter.restore()

        # Large central suit (or a single strong 王 for jokers).
        center_font = QFont("Noto Serif SC" if card in {"BJ", "RJ"} else "Segoe UI Symbol")
        center_font.setPixelSize(max(22, int(h * (0.42 if card not in {"BJ", "RJ"} else 0.37))))
        center_font.setWeight(QFont.Weight.DemiBold if card not in {"BJ", "RJ"} else QFont.Weight.Black)
        painter.setFont(center_font)
        painter.setPen(QColor(ink.red(), ink.green(), ink.blue(), 235))
        center_rect = QRectF(rect.left() + w * 0.24, rect.top() + h * 0.23, w * 0.58, h * 0.60)
        painter.drawText(center_rect, Qt.AlignmentFlag.AlignCenter, center_text)

    if bottom:
        r = max(9.0, min(12.0, w * 0.14))
        badge = QRectF(rect.right() - r - 4, rect.top() + 4, r, r)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(GOLD))
        painter.drawEllipse(badge)
        badge_font = QFont("Microsoft YaHei UI")
        badge_font.setPixelSize(max(8, int(r * 0.72)))
        badge_font.setWeight(QFont.Weight.Bold)
        painter.setFont(badge_font)
        painter.setPen(QColor("#2c2a1d"))
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, "底")

    painter.restore()


class CardWidget(QWidget):
    """Non-interactive painted card (played table cards, bottom cards, chips)."""

    def __init__(
        self,
        card: str = "",
        width: int = 70,
        height: int = 98,
        *,
        ddz: bool = False,
        face_up: bool = True,
        empty: bool = False,
        empty_text: str = "未出",
        bottom: bool = False,
        mini: bool = False,
        dark: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.card = card
        self.ddz = ddz
        self.face_up = face_up
        self.empty = empty
        self.empty_text = empty_text
        self.bottom = bottom
        self.mini = mini
        self.dark = dark
        self.setFixedSize(width, height)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_card(self, card: str, *, face_up: bool | None = None, empty: bool = False, bottom: bool | None = None) -> None:
        self.card = card
        if face_up is not None:
            self.face_up = face_up
        self.empty = empty
        if bottom is not None:
            self.bottom = bottom
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        draw_card(
            painter,
            QRectF(1, 1, self.width() - 2, self.height() - 2),
            self.card,
            ddz=self.ddz,
            face_up=self.face_up,
            empty=self.empty,
            empty_text=self.empty_text,
            bottom=self.bottom,
            mini=self.mini,
            dark=self.dark,
        )
        painter.end()


class CardButton(QPushButton):
    """Focusable, keyboard-operable card used inside hand widgets."""

    def __init__(
        self,
        card: str,
        width: int = 64,
        height: int = 90,
        *,
        ddz: bool = False,
        bottom: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.card = card
        self.ddz = ddz
        self.selected = False
        self.bottom = bottom
        self.hovered = False
        self._face_w = width
        self._face_h = height
        self.setFixedSize(width + 8, height + 14)
        self.setFlat(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(self._accessible_name())
        self.setToolTip("点击选牌" if ddz else "点击出牌")

    def _accessible_name(self) -> str:
        if self.ddz:
            from .session import ddz_rank

            return ddz_rank(self.card)
        return f"{poker_rank(self.card)} {poker_suit(self.card)}"

    def set_selected(self, selected: bool) -> None:
        if self.selected != selected:
            self.selected = bool(selected)
            self.update()

    def set_bottom(self, bottom: bool) -> None:
        if self.bottom != bottom:
            self.bottom = bool(bottom)
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self.hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        enabled = self.isEnabled()
        draw_card(
            painter,
            QRectF(4, 4, self._face_w, self._face_h),
            self.card,
            ddz=self.ddz,
            enabled=enabled,
            selected=self.selected,
            hovered=self.hovered,
            focused=self.hasFocus(),
            bottom=self.bottom,
        )
        painter.end()


class HandWidget(QWidget):
    """Positioned card buttons with overlap, selection lift and keyboard focus."""

    card_clicked = Signal(str)

    def __init__(
        self,
        card_w: int = 64,
        card_h: int = 90,
        *,
        gap: int = 6,
        centered: bool = True,
        ddz: bool = False,
        empty_text: str = "手牌已出完",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.card_w = card_w
        self.card_h = card_h
        self.gap = gap
        self.centered = centered
        self.ddz = ddz
        self.empty_text = empty_text
        self.buttons: list[CardButton] = []
        self._cards: list[str] = []
        self._selected: set[str] = set()
        self._bottom: set[str] = set()
        self._enabled = True
        self.setMinimumHeight(card_h + 28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_cards(
        self,
        cards: list[str],
        *,
        selected: list[str] | set[str] | tuple[str, ...] = (),
        bottom_cards: list[str] | set[str] | tuple[str, ...] = (),
        enabled: bool = True,
    ) -> None:
        cards = list(cards or [])
        selected_set = set(selected or [])
        bottom_set = set(bottom_cards or [])
        if cards != self._cards:
            for button in self.buttons:
                button.setParent(None)
                button.deleteLater()
            self.buttons = []
            for card in cards:
                button = CardButton(card, self.card_w, self.card_h, ddz=self.ddz)
                button.setParent(self)
                button.clicked.connect(lambda _checked=False, c=card: self.card_clicked.emit(c))
                button.installEventFilter(self)
                self.buttons.append(button)
                button.show()
            self._cards = cards
        for button, card in zip(self.buttons, cards):
            button.set_selected(card in selected_set)
            button.set_bottom(card in bottom_set)
            button.setEnabled(enabled)
            button.setCursor(Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor)
        self._selected = selected_set
        self._bottom = bottom_set
        self._enabled = enabled
        self._relayout()
        self.update()

    def _relayout(self) -> None:
        n = len(self.buttons)
        if not n:
            return
        outer_w = self.card_w + 8
        available = max(1, self.width() - 8)
        if n == 1:
            step = outer_w + self.gap
        else:
            step = min(outer_w + self.gap, (available - outer_w) / (n - 1))
        total = outer_w + max(0, n - 1) * step
        start = (self.width() - total) / 2.0 if self.centered else 4.0
        for index, button in enumerate(self.buttons):
            button.move(int(round(start + index * step)), 0 if button.selected else 10)
            button.raise_()
        for button in self.buttons:
            if button.selected:
                button.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.Enter, QEvent.Type.FocusIn) and isinstance(watched, CardButton):
            watched.raise_()
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.buttons:
            return
        painter = QPainter(self)
        painter.setPen(QColor(247, 240, 228, 130))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_text)
        painter.end()


class ScorePips(QWidget):
    def __init__(self, target: int = 3, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.target = max(1, target)
        self.score = 0
        self.setFixedSize(self.target * 16 + 2, 14)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_score(self, score: int, target: int | None = None) -> None:
        if target is not None and target > 0:
            self.target = target
            self.setFixedSize(self.target * 16 + 2, 14)
        self.score = int(score)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for index in range(self.target):
            rect = QRectF(3 + index * 16, 3, 9, 9)
            if index < self.score:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#e6bd73"))
                painter.drawEllipse(rect)
            else:
                painter.setPen(QPen(QColor(247, 240, 228, 95), 1.2))
                painter.setBrush(QColor(247, 240, 228, 18))
                painter.drawEllipse(rect.adjusted(0.6, 0.6, -0.6, -0.6))
        painter.end()


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ToggleSwitch")
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(46, 26)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        checked = self.isChecked()
        track = QRectF(1, 3, 44, 20)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#17614d") if checked else QColor("#c9bfad"))
        painter.drawRoundedRect(track, 10, 10)
        knob_x = 24.0 if checked else 3.0
        painter.setBrush(QColor("#fffaf1"))
        painter.setPen(QPen(QColor(0, 0, 0, 24), 1))
        painter.drawEllipse(QRectF(knob_x, 6, 16, 14))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#e6bd73"), 2))
            painter.drawRoundedRect(QRectF(0.5, 2.5, 45, 21), 10.5, 10.5)
        painter.end()


class FeltPanel(QWidget):
    """Rounded green felt table with a gold rail and subtle grain."""

    def __init__(self, *, ddz: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ddz = ddz
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._grain: list[tuple[float, float, float]] = []
        rng = random.Random(20261225)
        self._grain = [(rng.random(), rng.random(), rng.uniform(0.6, 1.7)) for _ in range(440)]

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1.5)
        if rect.width() < 10 or rect.height() < 10:
            painter.end()
            return
        radius = min(rect.height() * 0.46, 150.0) if not self.ddz else min(88.0, rect.height() * 0.36)
        # Outer dark rail with soft top light.
        rail_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        rail_grad.setColorAt(0.0, QColor("#274d40"))
        rail_grad.setColorAt(0.5, QColor("#08251f"))
        rail_grad.setColorAt(1.0, QColor("#061b17"))
        painter.setPen(QPen(QColor("#365c4b"), 1.2))
        painter.setBrush(QBrush(rail_grad))
        painter.drawRoundedRect(rect, radius, radius)
        inner = rect.adjusted(9, 9, -9, -9)
        path = QPainterPath()
        path.addRoundedRect(inner, max(8, radius - 8), max(8, radius - 8))
        felt = QRadialGradient(inner.center(), max(inner.width(), inner.height()) * 0.62)
        felt.setColorAt(0.0, QColor("#1e6e58"))
        felt.setColorAt(0.52, QColor("#155745"))
        felt.setColorAt(1.0, QColor("#0c3a2e"))
        painter.fillPath(path, QBrush(felt))
        # Sparse grain inside the felt.
        painter.save()
        painter.setClipPath(path)
        painter.setPen(Qt.PenStyle.NoPen)
        for nx, ny, alpha in self._grain:
            x = inner.left() + nx * inner.width()
            y = inner.top() + ny * inner.height()
            painter.setBrush(QColor(9, 45, 35, int(18 * alpha + 10)))
            painter.drawEllipse(QPointF(x, y), 0.9 * alpha, 0.9 * alpha)
        # Gold rail.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(216, 181, 119, 62), 1.2))
        painter.drawPath(path)
        painter.restore()
        painter.end()


class ColorBar(QWidget):
    """Tiny horizontal accent rule used sparingly on paper surfaces."""

    def __init__(self, color: str = GOLD, width: int = 44, height: int = 3, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(width, height)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), self.height() / 2, self.height() / 2)
        painter.end()
