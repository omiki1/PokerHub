"""Native audio for PokerHub: looping hall music and WebAudio-free WAV effects."""

from __future__ import annotations

import os

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QSoundEffect

from .settings import settings_store
from .theme import AUDIO_DIR

SFX_FILES = {
    "click": "ui_click.wav",
    "select": "card_select.wav",
    "draw": "card_draw.wav",
    "play": "card_play.wav",
    "deal": "card_deal.wav",
    "chip": "chip.wav",
    "pass": "pass.wav",
    "turn": "turn.wav",
    "point": "point.wav",
    "bomb": "bomb.wav",
    "win": "win.wav",
    "lose": "lose.wav",
}
SFX_LEVELS = {
    "click": 0.35,
    "select": 0.45,
    "draw": 0.72,
    "play": 0.85,
    "deal": 0.8,
    "chip": 0.58,
    "pass": 0.62,
    "turn": 0.62,
    "point": 0.62,
    "bomb": 0.95,
    "win": 0.78,
    "lose": 0.74,
}
DEFAULTS = {"bgm": True, "sfx": True, "bgm_volume": 0.35, "sfx_volume": 0.7}


class AudioManager(QObject):
    """Persistent music/SFX switches that can be shared by every page."""

    settings_changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings_store()
        self._bgm = self._read_bool("audio/bgm", DEFAULTS["bgm"])
        self._sfx = self._read_bool("audio/sfx", DEFAULTS["sfx"])
        self._bgm_volume = self._clamp(self._read_number("audio/bgm_volume", DEFAULTS["bgm_volume"]))
        self._sfx_volume = self._clamp(self._read_number("audio/sfx_volume", DEFAULTS["sfx_volume"]))
        self._unlocked = False
        self._enabled = os.environ.get("POKERHUB_DISABLE_AUDIO", "") not in {"1", "true", "yes"}
        self._player: QMediaPlayer | None = None
        self._output: QAudioOutput | None = None
        self._effects: dict[str, QSoundEffect] = {}
        if self._enabled:
            self._init_players()

    @property
    def bgm(self) -> bool:
        return self._bgm

    @property
    def sfx(self) -> bool:
        return self._sfx

    @property
    def bgm_volume(self) -> float:
        return self._bgm_volume

    @property
    def sfx_volume(self) -> float:
        return self._sfx_volume

    @staticmethod
    def _clamp(value: float) -> float:
        return max(0.0, min(1.0, value))

    def _read_bool(self, key: str, default: bool) -> bool:
        value = self._settings.value(key, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    def _read_number(self, key: str, default: float) -> float:
        value = self._settings.value(key, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _save(self) -> None:
        self._settings.setValue("audio/bgm", self._bgm)
        self._settings.setValue("audio/sfx", self._sfx)
        self._settings.setValue("audio/bgm_volume", self._bgm_volume)
        self._settings.setValue("audio/sfx_volume", self._sfx_volume)
        self._settings.sync()

    def _init_players(self) -> None:
        self._player = QMediaPlayer(self)
        self._output = QAudioOutput(self)
        self._player.setAudioOutput(self._output)
        self._output.setVolume(self._bgm_volume)
        self._player.setSource(QUrl.fromLocalFile(str(AUDIO_DIR / "ashen-hall.wav")))
        self._player.setLoops(QMediaPlayer.Loops.Infinite)

    def _ensure_effects(self) -> None:
        if not self._enabled or self._effects:
            return
        for name, filename in SFX_FILES.items():
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(str(AUDIO_DIR / filename)))
            effect.setLoopCount(1)
            self._effects[name] = effect

    def unlock(self) -> None:
        """Called after sign-in; desktop apps do not need a browser gesture."""
        self._unlocked = True
        if self._enabled and self._bgm and self._player is not None:
            self._player.play()

    def play(self, name: str) -> None:
        if not self._enabled or not self._sfx or name not in SFX_FILES:
            return
        self._ensure_effects()
        effect = self._effects.get(name)
        if effect is None:
            return
        effect.setVolume(self._clamp(SFX_LEVELS.get(name, 0.7) * self._sfx_volume))
        effect.play()

    def set_bgm_enabled(self, enabled: bool) -> None:
        self._bgm = bool(enabled)
        self._save()
        if self._player is not None:
            if self._bgm and self._unlocked:
                self._player.play()
            elif not self._bgm:
                self._player.pause()
        self.settings_changed.emit()

    def set_sfx_enabled(self, enabled: bool) -> None:
        self._sfx = bool(enabled)
        self._save()
        self.settings_changed.emit()

    def set_bgm_volume(self, percent: int) -> None:
        self._bgm_volume = self._clamp(float(percent) / 100.0)
        if self._output is not None:
            self._output.setVolume(self._bgm_volume)
        self._save()
        self.settings_changed.emit()

    def set_sfx_volume(self, percent: int) -> None:
        self._sfx_volume = self._clamp(float(percent) / 100.0)
        self._save()
        self.settings_changed.emit()

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()
        for effect in self._effects.values():
            effect.stop()
