"""Visual tokens and the application stylesheet for the desktop client."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / "frontend" / "art"
AUDIO_DIR = ROOT / "frontend" / "audio"

PAPER = "#f3ede2"
PAPER_DEEP = "#e8dece"
SURFACE = "#fbf7ef"
SURFACE_WHITE = "#fffdf8"
GREEN = "#103c33"
GREEN_DEEP = "#092820"
FELT = "#17614d"
FELT_DEEP = "#0f4538"
RED = "#c94a32"
RED_DARK = "#a63826"
GOLD = "#d8b577"
GOLD_DEEP = "#a47b43"
INK = "#1d2924"
MUTED = "#6f746e"
LINE = "#d8cebd"
DANGER = "#ad4332"
GOOD = "#1e7654"
IVORY = "#f7f0e4"


def color(hex_value: str) -> QColor:
    return QColor(hex_value)


def app_font() -> QFont:
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "Noto Sans SC", "Segoe UI", "sans-serif"])
    font.setPointSize(10)
    return font


APP_STYLESHEET = """
* {
    font-family: "Microsoft YaHei UI", "Noto Sans SC", "Segoe UI";
    color: #1d2924;
    font-size: 13px;
}
QMainWindow, QWidget#RootSurface, QWidget#PageBody, QWidget#PlainPage {
    background: #f3ede2;
}
QStackedWidget { background: transparent; }
QLabel { background: transparent; }
QToolTip {
    background: #103c33;
    color: #f7f0e4;
    border: 1px solid #376257;
    padding: 5px 8px;
    border-radius: 6px;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical {
    width: 10px;
    margin: 2px 0 2px 0;
    background: transparent;
}
QScrollBar::handle:vertical {
    min-height: 32px;
    border-radius: 4px;
    background: #cfc3ae;
}
QScrollBar::handle:vertical:hover { background: #b5a68e; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { height: 10px; background: transparent; }
QScrollBar::handle:horizontal { min-width: 32px; border-radius: 4px; background: #cfc3ae; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* Buttons */
QPushButton {
    outline: none;
}
QPushButton[kind="primary"] {
    min-height: 42px;
    padding: 0 20px;
    border: none;
    border-radius: 12px;
    background: #103c33;
    color: #fffaf1;
    font-weight: 700;
    font-size: 14px;
}
QPushButton[kind="primary"]:hover { background: #185548; }
QPushButton[kind="primary"]:pressed { background: #0a2c25; }
QPushButton[kind="primary"]:focus { border: 2px solid #d8b577; }
QPushButton[kind="primary"]:disabled { background: #a8aba3; color: #eef0e9; }
QPushButton[kind="red"] {
    min-height: 42px;
    padding: 0 20px;
    border: none;
    border-radius: 12px;
    background: #c94a32;
    color: #fffaf1;
    font-weight: 700;
    font-size: 14px;
}
QPushButton[kind="red"]:hover { background: #dc5b43; }
QPushButton[kind="red"]:pressed { background: #a63826; }
QPushButton[kind="red"]:focus { border: 2px solid #f0c985; }
QPushButton[kind="red"]:disabled { background: #c4a69f; color: #f7ecea; }
QPushButton[kind="light"] {
    min-height: 42px;
    padding: 0 20px;
    border: 1px solid rgba(255, 250, 241, 0.35);
    border-radius: 12px;
    background: #f7f0e4;
    color: #103c33;
    font-weight: 700;
    font-size: 14px;
}
QPushButton[kind="light"]:hover { background: #fffdf6; border-color: #f7f0e4; }
QPushButton[kind="light"]:pressed { background: #e3d7c5; }
QPushButton[kind="light"]:focus { border: 2px solid #d8b577; }
QPushButton[kind="light"]:disabled { background: #7e9088; border-color: transparent; color: #d3d9d4; }
QPushButton[kind="secondary"] {
    min-height: 38px;
    padding: 0 16px;
    border: 1px solid #cfc4b2;
    border-radius: 11px;
    background: transparent;
    color: #273b33;
    font-weight: 600;
}
QPushButton[kind="secondary"]:hover { background: #fffaf1; border-color: #a99980; }
QPushButton[kind="secondary"]:pressed { background: #e8dece; }
QPushButton[kind="secondary"]:focus { border: 2px solid #103c33; }
QPushButton[kind="secondary"]:disabled { color: #a4a39c; border-color: #dfd8cc; }
QPushButton[kind="darkGhost"] {
    min-height: 34px;
    padding: 0 13px;
    border: 1px solid rgba(247, 240, 228, 0.24);
    border-radius: 10px;
    background: rgba(7, 32, 27, 0.20);
    color: #f3eadc;
    font-weight: 600;
    font-size: 12px;
}
QPushButton[kind="darkGhost"]:hover { background: rgba(247, 240, 228, 0.12); border-color: rgba(247, 240, 228, 0.48); }
QPushButton[kind="darkGhost"]:pressed { background: rgba(7, 32, 27, 0.5); }
QPushButton[kind="darkGhost"]:focus { border: 2px solid #d8b577; }
QPushButton[kind="darkGhost"]:disabled { color: rgba(243, 234, 220, 0.42); border-color: rgba(243, 234, 220, 0.12); }
QPushButton[kind="link"] {
    padding: 5px 2px;
    border: none;
    background: transparent;
    color: #33594d;
    font-weight: 600;
    text-align: left;
}
QPushButton[kind="link"]:hover { color: #c94a32; }
QPushButton[kind="link"]:focus { color: #c94a32; text-decoration: underline; }
QPushButton[kind="link"]:disabled { color: #a3a59e; }
QPushButton[kind="nav"] {
    min-height: 40px;
    padding: 0 15px;
    border: none;
    border-radius: 10px;
    background: transparent;
    color: #596157;
    font-weight: 600;
    font-size: 14px;
}
QPushButton[kind="nav"]:hover { background: #ece4d7; color: #1d2924; }
QPushButton[kind="nav"]:checked { background: #103c33; color: #fffaf1; }
QPushButton[kind="nav"]:focus { border: 2px solid #c9a76a; }
QPushButton[kind="tab"] {
    padding: 9px 22px;
    border: 1px solid #d8cebd;
    border-radius: 10px;
    background: transparent;
    color: #6f746e;
    font-weight: 600;
    font-size: 14px;
}
QPushButton[kind="tab"]:hover { background: #f7f0e4; color: #1d2924; }
QPushButton[kind="tab"]:checked { background: #103c33; border-color: #103c33; color: #fffaf1; }
QPushButton[kind="tab"]:focus { border: 2px solid #c9a76a; }
QPushButton[kind="quick"] {
    min-height: 40px;
    padding: 0 12px;
    border: 1px solid #d8cebd;
    border-radius: 11px;
    background: #fffaf1;
    color: #1d2924;
    font-weight: 600;
}
QPushButton[kind="quick"]:hover { background: #f1e4cf; border-color: #c6ad84; color: #103c33; }
QPushButton[kind="quick"]:focus { border: 2px solid #103c33; }
QPushButton[kind="quickEmoji"] {
    min-height: 46px;
    border: 1px solid #d8cebd;
    border-radius: 11px;
    background: #fffaf1;
    font-family: "Segoe UI Emoji", "Microsoft YaHei UI";
    font-size: 21px;
}
QPushButton[kind="quickEmoji"]:hover { background: #f1e4cf; border-color: #c6ad84; }
QPushButton[kind="quickEmoji"]:focus { border: 2px solid #103c33; }
QPushButton[kind="icon"] {
    min-width: 38px;
    max-width: 38px;
    min-height: 38px;
    max-height: 38px;
    border: 1px solid #d8cebd;
    border-radius: 19px;
    background: #fbf7ef;
    color: #334c42;
    font-size: 20px;
    font-weight: 500;
}
QPushButton[kind="icon"]:hover { background: #ede2d0; border-color: #bfa982; color: #c94a32; }
QPushButton[kind="icon"]:focus { border: 2px solid #103c33; }

/* Shared type */
QLabel[role="kicker"] {
    color: #a47b43;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
}
QLabel[role="display"] {
    font-family: "Noto Serif SC";
    color: #1d2924;
    font-weight: 800;
}
QLabel[role="pageTitle"] {
    font-family: "Noto Serif SC";
    color: #1d2924;
    font-size: 42px;
    font-weight: 800;
}
QLabel[role="pageLead"] {
    color: #6f746e;
    font-size: 14px;
}
QLabel[role="muted"] { color: #6f746e; font-size: 12px; }
QLabel[role="tiny"] { color: #81867f; font-size: 11px; }
QLabel[role="gold"] { color: #d8b577; }
QLabel[role="ivory"] { color: #f7f0e4; }
QLabel[role="error"] { color: #a33c2d; font-size: 12px; }

/* Inputs */
QLineEdit {
    min-height: 48px;
    padding: 0 14px;
    border: 1px solid #d7cdbc;
    border-radius: 12px;
    background: #fffdf8;
    color: #1d2924;
    font-size: 14px;
    selection-background-color: #d4b577;
    selection-color: #10251f;
}
QLineEdit:hover { border-color: #bdb09b; }
QLineEdit:focus { border: 2px solid #17614d; background: #fffefa; }
QLineEdit:disabled { background: #ece6dc; color: #989b94; }
QLineEdit[invalid="true"] { border: 2px solid #c35a48; background: #fff9f5; }
QLineEdit#CodeInput {
    font-family: "Cascadia Mono", "Consolas";
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 5px;
    text-transform: uppercase;
}

/* Top shell */
QFrame#TopBar {
    background: #f8f3e9;
    border-bottom: 1px solid #d8cebd;
}
QLabel#BrandName {
    font-family: "Noto Serif SC";
    font-size: 24px;
    font-weight: 800;
    color: #16372e;
}
QLabel#BrandSub {
    color: #8a8d85;
    font-size: 11px;
    letter-spacing: 2px;
}
QLabel#Avatar {
    min-width: 36px;
    max-width: 36px;
    min-height: 36px;
    max-height: 36px;
    border-radius: 18px;
    background: #17614d;
    color: #f7f0e4;
    font-size: 15px;
    font-weight: 700;
}
QLabel#Avatar[tone="gold"] { background: #d8b577; color: #2c2b23; }
QLabel#Avatar[tone="dark"] { background: #103c33; color: #f7f0e4; }
QLabel#AccountName { font-size: 13px; font-weight: 700; }
QLabel#AccountStats { color: #7c817a; font-size: 11px; }
QPushButton#ResumeStrip {
    min-height: 38px;
    padding: 0 16px;
    border: 1px solid #dfc99f;
    border-radius: 11px;
    background: #f8ebd2;
    color: #4a3b22;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#ResumeStrip:hover { background: #f4dfb9; border-color: #c9a76a; }
QPushButton#ResumeStrip:focus { border: 2px solid #103c33; }
QLabel#Toast {
    padding: 10px 18px;
    border-radius: 12px;
    background: #163c33;
    color: #f7f0e4;
    font-size: 13px;
    font-weight: 600;
}
QLabel#Toast[bad="true"] { background: #a84332; color: #fff9f1; }
QPushButton#SoundFab {
    min-width: 46px;
    max-width: 46px;
    min-height: 46px;
    max-height: 46px;
    border: 1px solid #c8b797;
    border-radius: 23px;
    background: #fbf7ef;
    color: #103c33;
    font-family: "Segoe UI Symbol", "Microsoft YaHei UI";
    font-size: 22px;
    font-weight: 700;
}
QPushButton#SoundFab:hover { background: #103c33; color: #f7f0e4; border-color: #103c33; }
QPushButton#SoundFab:focus { border: 2px solid #c9a76a; }
QPushButton#SoundFab[silent="true"] { color: #a9a59b; }

/* Boot */
QLabel#BootSub { color: #d8b577; font-size: 12px; letter-spacing: 3px; }
QLabel#BootText { color: #f7f0e4; font-family: "Noto Serif SC"; font-size: 22px; font-weight: 600; }
QProgressBar#BootProgress {
    min-width: 182px;
    max-width: 182px;
    min-height: 3px;
    max-height: 3px;
    border: none;
    background: rgba(247, 240, 228, 0.18);
}
QProgressBar#BootProgress::chunk { background: #d8b577; border-radius: 2px; }

/* Auth */
QFrame#AuthPanel { background: #f3ede2; }
QLabel#AuthHeading {
    font-family: "Noto Serif SC";
    font-size: 36px;
    font-weight: 800;
    color: #1d2924;
}
QLabel#AuthSub { color: #6f746e; font-size: 14px; }
QLabel#AuthHeroTitle {
    font-family: "Noto Serif SC";
    font-size: 45px;
    font-weight: 800;
    color: #fff8ec;
}
QLabel#AuthHeroLead { color: rgba(247, 240, 228, 0.80); font-size: 15px; }
QLabel#AuthHeroKicker { color: #d8b577; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#AuthHeroFoot { color: rgba(247, 240, 228, 0.58); font-size: 12px; }
QLabel#AuthBrandName {
    font-family: "Noto Serif SC";
    font-size: 25px;
    font-weight: 800;
    color: #fff8ec;
}
QLabel#AuthBrandSub { color: rgba(247, 240, 228, 0.66); font-size: 11px; letter-spacing: 2px; }
QLabel#AuthHouse {
    padding: 5px 10px;
    border: 1px solid rgba(247, 240, 228, 0.20);
    border-radius: 11px;
    background: rgba(7, 28, 24, 0.25);
    color: #f7f0e4;
    font-size: 12px;
}
QLabel#AuthHouse[red="true"] { color: #f0b29e; }
QFrame#AuthInputFrame {
    border: 1px solid #d7cdbc;
    border-radius: 12px;
    background: #fffdf8;
}
QFrame#AuthInputFrame:focus-within, QFrame#AuthInputFrame[focused="true"] { border: 2px solid #17614d; background: #fffefa; }
QFrame#AuthInputFrame[invalid="true"] { border: 2px solid #c35a48; background: #fff9f5; }
QFrame#AuthInputFrame QLineEdit {
    min-height: 44px;
    padding: 0 4px;
    border: none;
    border-radius: 0;
    background: transparent;
}
QFrame#AuthInputFrame QLineEdit:focus { border: none; }
QLineEdit#AuthInput { font-size: 14px; }
QLabel#FieldLabel { font-size: 13px; font-weight: 700; color: #2c3933; }
QLabel#AuthHint { color: #858980; font-size: 11px; }
QLabel#AuthHint[error="true"] { color: #a33c2d; }
QLabel#AuthEye { color: #5d7a70; font-size: 11px; }
QPushButton[kind="eye"] {
    min-height: 28px;
    padding: 0 6px;
    border: none;
    background: transparent;
    color: #5d7a70;
    font-size: 12px;
    font-weight: 600;
}
QPushButton[kind="eye"]:hover { color: #c94a32; }
QPushButton[kind="eye"]:focus { color: #c94a32; text-decoration: underline; }
QLabel#AuthNotice {
    padding: 9px 12px;
    border-radius: 9px;
    background: #e6efe9;
    color: #205b46;
    font-size: 12px;
}
QLabel#AuthErrorBanner {
    padding: 9px 12px;
    border-radius: 9px;
    background: #f6e2dc;
    color: #8e2f21;
    font-size: 12px;
}
QPushButton#AuthSubmit {
    min-height: 50px;
    padding: 0 18px;
    border: none;
    border-radius: 12px;
    background: #103c33;
    color: #fffaf1;
    text-align: left;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#AuthSubmit:hover { background: #185548; }
QPushButton#AuthSubmit:pressed { background: #0a2c25; }
QPushButton#AuthSubmit:focus { border: 2px solid #d8b577; }
QPushButton#AuthSubmit:disabled { background: #86a097; color: #e5ede8; }
QLabel#AuthAssurance { color: #858980; font-size: 11px; }

/* Lobby */
QLabel#LobbyHeroKicker { color: #d8b577; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#LobbyHeroTitle {
    font-family: "Noto Serif SC";
    font-size: 45px;
    font-weight: 800;
    color: #fff8ec;
}
QLabel#LobbyHeroLead { color: rgba(247, 240, 228, 0.78); font-size: 14px; }
QFrame#RecordPanel {
    border: 1px solid rgba(247, 240, 228, 0.16);
    border-radius: 18px;
    background: rgba(5, 29, 24, 0.44);
}
QLabel#RecordTitle { color: #d8b577; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#RecordNumber { font-family: "Segoe UI"; font-size: 36px; font-weight: 700; color: #fff8ec; }
QLabel#RecordLabel { color: rgba(247, 240, 228, 0.56); font-size: 11px; }
QLabel#SectionTitle { font-family: "Noto Serif SC"; font-size: 24px; font-weight: 800; color: #1d2924; }
QLabel#SectionHint { color: #777c74; font-size: 12px; }
QPushButton#LaunchAction {
    min-height: 36px;
    padding: 0 15px;
    border-radius: 10px;
    border: none;
    background: #f7f0e4;
    color: #103c33;
    font-size: 13px;
    font-weight: 700;
    text-align: left;
}
QPushButton#LaunchAction:hover { background: #fffdf7; }
QPushButton#LaunchAction:pressed { background: #dfd3bf; }
QPushButton#LaunchAction:focus { border: 2px solid #d8b577; }
QFrame#LaunchCard { border-radius: 24px; border: none; }
QFrame#LaunchCard[theme="poker"] { background: #123e34; }
QFrame#LaunchCard[theme="ddz"] { background: #c54b33; }
QLabel#LaunchKicker { font-size: 11px; font-weight: 700; letter-spacing: 1px; color: #edd3a2; }
QLabel#LaunchTitle { font-family: "Noto Serif SC"; font-size: 31px; font-weight: 800; color: #fff8ec; }
QLabel#LaunchCopy { font-size: 13px; color: rgba(247, 240, 228, 0.82); }
QLabel#LaunchTags { font-size: 11px; font-weight: 600; letter-spacing: 1px; color: rgba(247, 240, 228, 0.64); }
QPushButton#ToolLink {
    min-height: 48px;
    padding: 0 14px;
    border: 1px solid transparent;
    border-radius: 12px;
    background: transparent;
    color: #33423c;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#ToolLink:hover { background: #fbf7ef; border-color: #d8cebd; }
QPushButton#ToolLink:focus { border: 2px solid #103c33; }

/* Hubs */
QLabel#HubTitle {
    font-family: "Noto Serif SC";
    font-size: 64px;
    font-weight: 800;
    color: #103c33;
}
QLabel#HubTitle[game="ddz"] { color: #8f3727; }
QLabel#HubDesc { color: #6f746e; font-size: 14px; }
QLabel#HubSuit {
    font-family: "Noto Serif SC";
    font-size: 185px;
    font-weight: 800;
    color: rgba(23, 97, 77, 0.09);
}
QLabel#HubSuit[game="ddz"] { color: rgba(201, 74, 50, 0.10); }
QLabel#ModeIcon {
    font-family: "Noto Serif SC";
    font-size: 110px;
    font-weight: 800;
    color: rgba(247, 240, 228, 0.13);
}
QLabel#ModeIcon[theme="light"] { color: rgba(16, 60, 51, 0.09); }
QLabel#ModeIcon[theme="warm"] { color: rgba(201, 74, 50, 0.12); }
QLabel#ModeEyebrow { font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QLabel#ModeTitle { font-family: "Noto Serif SC"; font-size: 28px; font-weight: 800; }
QLabel#ModeDesc { font-size: 13px; }
QLabel#ModeAction { font-size: 13px; font-weight: 700; }
QPushButton#ModeCard {
    border: 1px solid #d8cebd;
    border-radius: 22px;
    background: #fbf7ef;
    padding: 0;
    text-align: left;
}
QPushButton#ModeCard:hover { border-color: #baa889; background: #fffdf8; }
QPushButton#ModeCard:pressed { background: #f2e9dc; }
QPushButton#ModeCard:focus { border: 2px solid #103c33; }
QPushButton#ModeCard:disabled { background: #ebe4d8; border-color: #e1d8ca; }
QPushButton#ModePrimary {
    border: none;
    border-radius: 22px;
    background: #103c33;
    padding: 0;
    text-align: left;
}
QPushButton#ModePrimary:hover { background: #184f43; }
QPushButton#ModePrimary:pressed { background: #0a2c25; }
QPushButton#ModePrimary:focus { border: 2px solid #d8b577; }
QPushButton#ModePrimary:disabled { background: #7f958c; }
QPushButton#ModeWarm {
    border: 1px solid #e5c7b8;
    border-radius: 22px;
    background: #fbefe8;
    padding: 0;
    text-align: left;
}
QPushButton#ModeWarm:hover { background: #fff6ef; border-color: #d39e8b; }
QPushButton#ModeWarm:pressed { background: #f1dfd4; }
QPushButton#ModeWarm:focus { border: 2px solid #8f3727; }
QPushButton#ModeWarm:disabled { background: #ece1db; border-color: #e2d4ca; }

/* Waiting */
QFrame#WaitingPanel {
    border-radius: 24px;
    background: #103c33;
}
QFrame#WaitingPanel QLabel { color: #f7f0e4; }
QLabel#WaitingTitle { font-family: "Noto Serif SC"; font-size: 34px; font-weight: 800; color: #fff8ec; }
QLabel#WaitingCopy { color: rgba(247, 240, 228, 0.66); font-size: 13px; }
QLabel#WaitingBadge {
    padding: 5px 11px;
    border: 1px solid rgba(247, 240, 228, 0.2);
    border-radius: 12px;
    color: #d8b577;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#RoomCode {
    font-family: "Cascadia Mono", "Consolas";
    font-size: 54px;
    font-weight: 700;
    letter-spacing: 10px;
    color: #f9e7c2;
}
QFrame#WaitSeat {
    border: 1px solid rgba(247, 240, 228, 0.22);
    border-radius: 16px;
    background: rgba(5, 29, 24, 0.30);
}
QFrame#WaitSeat[filling="true"] { background: rgba(247, 240, 228, 0.10); border-color: rgba(216, 181, 119, 0.65); }
QLabel#WaitSeatAvatar {
    min-width: 44px; max-width: 44px;
    min-height: 44px; max-height: 44px;
    border-radius: 22px;
    background: #d8b577;
    color: #2b2e25;
    font-family: "Noto Serif SC";
    font-size: 18px;
    font-weight: 800;
}
QLabel#WaitSeatAvatar[filling="false"] { background: rgba(247, 240, 228, 0.09); color: rgba(247, 240, 228, 0.55); }
QLabel#WaitSeatName { color: #f7f0e4; font-size: 12px; font-weight: 600; }
QLabel#WaitSeatHint { color: rgba(247, 240, 228, 0.50); font-size: 11px; }

/* History / profile */
QFrame#HistoryRow {
    border: none;
    border-bottom: 1px solid #d8cebd;
    border-radius: 0;
    background: transparent;
}
QLabel#ResultStamp {
    min-width: 38px; max-width: 38px;
    min-height: 38px; max-height: 38px;
    border-radius: 19px;
    background: #1e7654;
    color: #fffaf1;
    font-family: "Noto Serif SC";
    font-size: 17px;
    font-weight: 800;
}
QLabel#ResultStamp[result="lose"] { background: #b04b38; }
QLabel#HistoryOpponent { font-size: 15px; font-weight: 700; }
QLabel#HistoryReason { color: #6f746e; font-size: 12px; }
QLabel#HistoryScore { font-family: "Segoe UI"; font-size: 23px; font-weight: 700; color: #103c33; }
QFrame#EmptyPanel {
    border: 1px dashed #c9bca7;
    border-radius: 18px;
    background: rgba(251, 247, 239, 0.55);
}
QLabel#EmptyGlyph { font-family: "Noto Serif SC"; color: #cbbca5; font-size: 58px; }
QLabel#EmptyTitle { color: #4c5851; font-family: "Noto Serif SC"; font-size: 22px; font-weight: 700; }
QFrame#ProfileCard {
    border: 1px solid #d8cebd;
    border-radius: 22px;
    background: #fbf7ef;
}
QLabel#ProfileAvatar {
    min-width: 70px; max-width: 70px;
    min-height: 70px; max-height: 70px;
    border-radius: 35px;
    background: #103c33;
    color: #f7f0e4;
    font-family: "Noto Serif SC";
    font-size: 29px;
    font-weight: 800;
}
QLabel#StatValue { font-family: "Segoe UI"; font-size: 34px; font-weight: 700; color: #103c33; }
QLabel#StatName { color: #7b8079; font-size: 12px; }
QFrame#StatBlock { background: transparent; border: none; border-left: 1px solid #d8cebd; }
QLabel#ProfileLabel { color: #6f746e; font-size: 12px; }

/* Game shell */
QFrame#GameShell {
    border-radius: 24px;
    background: #0c2c26;
}
QFrame#GameShell QLabel { color: #f4eddf; }
QLabel#GameTitle { font-family: "Noto Serif SC"; font-size: 22px; font-weight: 800; color: #fff8ec; }
QLabel#GameMode { color: rgba(247, 240, 228, 0.55); font-size: 11px; }
QLabel#GameSectionTitle { color: #d8b577; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QFrame#LogPanel {
    border: 1px solid rgba(247, 240, 228, 0.11);
    border-radius: 18px;
    background: rgba(4, 24, 20, 0.38);
}
QLabel#LogTitle { color: #fff8ec; font-size: 16px; font-weight: 700; }
QTextBrowser#LogBrowser {
    border: none;
    padding: 0;
    background: transparent;
    color: #ded8cc;
    font-size: 12px;
    selection-background-color: #d8b577;
    selection-color: #103c33;
}
QTextBrowser#RulesBrowser {
    border: none;
    background: transparent;
    color: #354239;
    font-size: 14px;
    selection-background-color: #d8b577;
    selection-color: #103c33;
}
QFrame#ScorePanel {
    border: 1px solid rgba(247, 240, 228, 0.10);
    border-radius: 16px;
    background: rgba(4, 24, 20, 0.24);
}
QLabel#PlayerName { color: #fff8ec; font-size: 15px; font-weight: 700; }
QLabel#PlayerMeta { color: rgba(247, 240, 228, 0.56); font-size: 11px; }
QLabel#RoundMeta { color: #d8b577; font-size: 12px; font-weight: 600; }
QLabel#TurnLabel { font-size: 13px; font-weight: 600; color: #e9dfce; }
QLabel#TurnLabel[live="true"] { color: #f2d39a; }
QLabel#FeltCaption { color: #d4e2d6; font-size: 12px; font-weight: 600; }
QLabel#PlayedName { color: #d8b577; font-size: 11px; font-weight: 600; }
QLabel#ResultTitle { font-family: "Noto Serif SC"; font-size: 24px; font-weight: 800; color: #103c33; }
QLabel#ResultTitle[lose="true"] { color: #8f3727; }
QLabel#ResultReason { color: #56635a; font-size: 12px; }
QFrame#ResultBar {
    border: 1px solid #dec9a7;
    border-radius: 16px;
    background: #f6eddf;
}
QFrame#ResultBar QLabel { color: #1d2924; }
QFrame#ResultBar QFrame#ScorePanel { background: #fffaf1; border-color: #e1d4c0; }
QFrame#QuickFeed { background: transparent; }
QLabel#QuickBubble {
    padding: 4px 11px;
    border: 1px solid rgba(247, 240, 228, 0.16);
    border-radius: 13px;
    background: rgba(5, 29, 24, 0.50);
    color: #f4eddf;
    font-size: 12px;
}
QLabel#QuickBubble[mine="true"] { background: #c94a32; border-color: #e1816e; color: #fff8ec; }
QFrame#SelectedInfo {
    border: none;
    border-radius: 10px;
    background: rgba(4, 24, 20, 0.30);
}
QLabel#ControlTitle { color: #f7f0e4; font-size: 14px; font-weight: 700; }
QLabel#ControlText { color: rgba(247, 240, 228, 0.65); font-size: 12px; }
QLabel#SelectionLabel { color: #f4eddf; font-size: 12px; font-weight: 600; }
QLabel#SelectionLabel[state="good"] { color: #a9e3c4; }
QLabel#SelectionLabel[state="bad"] { color: #f1b0a0; }
QLabel#SelectionLabel[state="hint"] { color: rgba(247, 240, 228, 0.55); font-weight: 400; }
QFrame#SelfBox {
    border: 1px solid rgba(247, 240, 228, 0.12);
    border-radius: 18px;
    background: rgba(4, 24, 20, 0.30);
}
QFrame#SelfBox[active="true"] { border-color: rgba(216, 181, 119, 0.55); background: rgba(17, 65, 54, 0.42); }
QFrame#SeatBox {
    border: 1px solid rgba(247, 240, 228, 0.10);
    border-radius: 16px;
    background: rgba(4, 24, 20, 0.34);
}
QFrame#SeatBox[active="true"] { border-color: rgba(216, 181, 119, 0.60); background: rgba(4, 24, 20, 0.48); }
QLabel#RoleBadge {
    padding: 2px 7px;
    border-radius: 7px;
    background: rgba(247, 240, 228, 0.12);
    color: #e7dccb;
    font-size: 10px;
    font-weight: 700;
}
QLabel#RoleBadge[role="landlord"] { background: #d8b577; color: #302c20; }
QLabel#RoleBadge[role="farmer"] { background: #1c6c58; color: #f0f8f4; }
QLabel#RoleBadge[role="ally"] { background: #276c60; color: #e8f7f1; }
QLabel#RoleBadge[role="rival"] { background: #8e3b2f; color: #fff0e9; }
QLabel#RoleBadge[role="pending"] { background: rgba(247, 240, 228, 0.10); color: #cdc6b8; }
QLabel#SideTag { color: rgba(247, 240, 228, 0.50); font-size: 10px; }
QLabel#SeatCount { color: #d8b577; font-size: 12px; font-weight: 700; }
QLabel#IdleText { color: rgba(247, 240, 228, 0.42); font-size: 11px; }
QLabel#BidTag {
    padding: 3px 8px;
    border-radius: 8px;
    background: rgba(216, 181, 119, 0.16);
    color: #f0d8aa;
    font-size: 11px;
    font-weight: 600;
}
QLabel#BidTag[passed="true"] { background: rgba(247, 240, 228, 0.08); color: rgba(247, 240, 228, 0.55); }
QLabel#PassMark {
    padding: 4px 14px;
    border: 1px solid rgba(247, 240, 228, 0.24);
    border-radius: 10px;
    color: rgba(247, 240, 228, 0.64);
    font-family: "Noto Serif SC";
    font-size: 15px;
    font-weight: 700;
}
QLabel#TurnPill {
    padding: 7px 14px;
    border: 1px solid rgba(247, 240, 228, 0.18);
    border-radius: 15px;
    background: rgba(7, 36, 29, 0.44);
    color: #e6dfd1;
    font-size: 12px;
    font-weight: 600;
}
QLabel#TurnPill[mine="true"] { border-color: #d8b577; background: rgba(216, 181, 119, 0.14); color: #ffe5b8; }
QLabel#BidBoardTitle { color: #f7f0e4; font-size: 18px; font-weight: 700; }
QLabel#BidBoardHint { color: rgba(247, 240, 228, 0.55); font-size: 11px; }
QLabel#TopLabel { color: #f7f0e4; font-size: 13px; font-weight: 600; }
QLabel#TopLabelGame { color: #d8b577; font-size: 11px; }
QLabel#FreeText { color: rgba(247, 240, 228, 0.60); font-size: 12px; }
QFrame#InfoStrip {
    border: 1px solid rgba(247, 240, 228, 0.10);
    border-radius: 16px;
    background: rgba(4, 24, 20, 0.26);
}
QLabel#InfoTitle { color: #d8b577; font-size: 11px; font-weight: 700; }
QLabel#CounterRank { color: rgba(247, 240, 228, 0.76); font-size: 10px; font-weight: 600; }
QLabel#CounterLeft { color: #f6e9cc; font-family: "Segoe UI"; font-size: 13px; font-weight: 700; }
QFrame#CounterCell {
    border: 1px solid rgba(247, 240, 228, 0.10);
    border-radius: 7px;
    background: rgba(247, 240, 228, 0.04);
}
QFrame#CounterCell[state="warn"] { border-color: rgba(224, 144, 117, 0.60); }
QFrame#CounterCell[state="gone"] { background: transparent; }
QFrame#CounterCell[state="gone"] QLabel { color: rgba(247, 240, 228, 0.24); }
QFrame#MetricBox {
    border: 1px solid rgba(247, 240, 228, 0.12);
    border-radius: 10px;
    background: rgba(4, 24, 20, 0.24);
}
QFrame#MetricBox[accent="true"] { border-color: rgba(216, 181, 119, 0.50); background: rgba(216, 181, 119, 0.10); }
QLabel#MetricName { color: rgba(247, 240, 228, 0.50); font-size: 10px; }
QLabel#MetricValue { color: #fff8ec; font-family: "Segoe UI"; font-size: 18px; font-weight: 700; }
QLabel#MetricValue[accent="true"] { color: #f0d39b; }
QLabel#MetricOp { color: rgba(247, 240, 228, 0.35); font-size: 14px; }
QLabel#BombPill {
    padding: 4px 10px;
    border: 1px solid rgba(247, 240, 228, 0.15);
    border-radius: 12px;
    color: rgba(247, 240, 228, 0.65);
    font-size: 11px;
}
QLabel#BombPill[on="true"] { border-color: #e09a77; background: rgba(201, 74, 50, 0.35); color: #ffe0d3; }
QLabel#BoomBanner {
    padding: 10px 22px;
    border: 1px solid #f1cb8c;
    border-radius: 14px;
    background: #8e3628;
    color: #fff3dc;
    font-family: "Noto Serif SC";
    font-size: 22px;
    font-weight: 800;
}
QLabel#DdzResultScore { font-family: "Segoe UI"; font-size: 36px; font-weight: 700; color: #103c33; }
QLabel#DdzResultScore[lose="true"] { color: #a63826; }
QLabel#DdzResultFormula { color: #556158; font-size: 12px; }
QLabel#DdzResultTag {
    padding: 3px 8px;
    border-radius: 8px;
    background: #ead8bb;
    color: #57452e;
    font-size: 11px;
    font-weight: 600;
}

/* Dialogs */
QDialog { background: #f5efe4; }
QDialog QLabel[role="dialogTitle"] {
    font-family: "Noto Serif SC";
    font-size: 28px;
    font-weight: 800;
    color: #1d2924;
}
QDialog QLabel[role="dialogLead"] { color: #6f746e; font-size: 13px; }
QLabel#DialogBlockLabel { color: #a47b43; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QLabel#DialogBlockTitle { font-family: "Noto Serif SC"; font-size: 21px; font-weight: 800; color: #1d2924; }
QLabel#DialogBlockCopy { color: #687068; font-size: 12px; }
QFrame#DialogDivider { background: #d8cebd; max-width: 1px; min-width: 1px; }
QLabel#RuleIntro { color: #354239; font-size: 14px; }
QLabel#BoomDialogTitle { font-family: "Noto Serif SC"; font-size: 22px; font-weight: 800; color: #103c33; }

/* Sound dialog */
QLabel#SoundName { font-size: 14px; font-weight: 700; color: #1d2924; }
QLabel#SoundSub { color: #6f746e; font-size: 12px; }
QFrame#SoundDivider { background: #d8cebd; min-height: 1px; max-height: 1px; }
QSlider::groove:horizontal {
    height: 5px;
    border-radius: 2px;
    background: #d7cdbc;
}
QSlider::sub-page:horizontal { border-radius: 2px; background: #17614d; }
QSlider::handle:horizontal {
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
    background: #fbf7ef;
    border: 2px solid #17614d;
}
QSlider::handle:horizontal:hover { border-color: #c94a32; }
QSlider::groove:horizontal:disabled { background: #e6dfd3; }
QSlider::sub-page:horizontal:disabled { background: #c3c6bf; }
QSlider::handle:horizontal:disabled { border-color: #aeb4aa; background: #e8e4dc; }
QPushButton#ToggleSwitch { background: transparent; border: none; padding: 0; }
QPushButton#SwitchPreview {
    padding: 2px 4px;
    border: none;
    background: transparent;
    color: #17614d;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#SwitchPreview:hover { color: #c94a32; text-decoration: underline; }
QPushButton#SwitchPreview:disabled { color: #a3a79f; }
QPushButton#SwitchPreview:focus { color: #c94a32; text-decoration: underline; }
"""


def apply_appearance(app) -> None:
    app.setStyle("Fusion")
    app.setFont(app_font())
    app.setStyleSheet(APP_STYLESHEET)
