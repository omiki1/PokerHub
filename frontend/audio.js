// 背景音乐与牌桌音效。
// 音频素材是 scripts/generate_audio.py 生成的原创 WAV，不依赖外部资源。
// 浏览器不允许用户互动前自动出声：首次点击 / 触摸 / 按键后才开始播放。
(() => {
  "use strict";

  const STORAGE_KEY = "pokerhub_audio_settings_v1";
  const BGM_SRC = "/audio/ashen-hall.wav";
  const SFX_FILES = {
    click: "ui_click.wav",
    select: "card_select.wav",
    draw: "card_draw.wav",
    play: "card_play.wav",
    deal: "card_deal.wav",
    chip: "chip.wav",
    pass: "pass.wav",
    turn: "turn.wav",
    point: "point.wav",
    bomb: "bomb.wav",
    win: "win.wav",
    lose: "lose.wav",
  };
  const SFX_LEVELS = {
    click: 0.35,
    select: 0.45,
    draw: 0.72,
    play: 0.85,
    deal: 0.8,
    chip: 0.58,
    pass: 0.62,
    turn: 0.62,
    point: 0.62,
    bomb: 0.95,
    win: 0.78,
    lose: 0.74,
  };
  const DEFAULTS = { bgm: true, sfx: true, bgmVolume: 0.35, sfxVolume: 0.7 };

  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

  function loadSettings() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (!raw || typeof raw !== "object") return { ...DEFAULTS };
      return {
        bgm: typeof raw.bgm === "boolean" ? raw.bgm : DEFAULTS.bgm,
        sfx: typeof raw.sfx === "boolean" ? raw.sfx : DEFAULTS.sfx,
        bgmVolume: Number.isFinite(Number(raw.bgmVolume))
          ? clamp(Number(raw.bgmVolume), 0, 1)
          : DEFAULTS.bgmVolume,
        sfxVolume: Number.isFinite(Number(raw.sfxVolume))
          ? clamp(Number(raw.sfxVolume), 0, 1)
          : DEFAULTS.sfxVolume,
      };
    } catch (_error) {
      return { ...DEFAULTS };
    }
  }

  let settings = loadSettings();
  let bgm = null;
  let context = null;
  let sfxBus = null;
  let wasPlayingBeforeHidden = false;
  const rawBuffers = new Map();
  const buffers = new Map();
  const listeners = new Set();

  function saveSettings() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch (_error) {
      // 浏览器禁用了本地存储时，本次会话仍然可以调音量。
    }
  }

  function getSettings() {
    return { ...settings };
  }

  function getState() {
    return {
      ...settings,
      unlocked: Boolean(context && context.state === "running"),
      bgmPlaying: Boolean(bgm && !bgm.paused && !bgm.ended),
      bgmCurrentTime: bgm ? Number(bgm.currentTime.toFixed(2)) : 0,
      loadedSfx: buffers.size,
    };
  }

  function notify() {
    const state = getState();
    for (const listener of listeners) {
      try {
        listener(state);
      } catch (_error) {
        // 一个监听器出错不能影响音频播放。
      }
    }
  }

  function startBgm() {
    if (!bgm || !settings.bgm || !bgm.paused) return;
    const attempt = bgm.play();
    if (attempt && typeof attempt.then === "function") {
      attempt.then(() => notify()).catch(() => {
        // 没有用户互动时浏览器会拒绝；等首次手势监听再次调用。
        notify();
      });
    }
  }

  function ensureContext() {
    if (context) return context;
    const AudioCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtor) return null;
    try {
      context = new AudioCtor();
      sfxBus = context.createGain();
      sfxBus.gain.value = clamp(settings.sfxVolume, 0, 1);
      sfxBus.connect(context.destination);
      context.addEventListener("statechange", notify);
      for (const [name, raw] of rawBuffers) decodeOne(name, raw);
    } catch (_error) {
      context = null;
      sfxBus = null;
    }
    return context;
  }

  async function decodeOne(name, raw) {
    if (!context || buffers.has(name)) return;
    try {
      // decodeAudioData 会转移传入的 ArrayBuffer，所以先复制一份。
      const decoded = await context.decodeAudioData(raw.slice(0));
      buffers.set(name, decoded);
      notify();
    } catch (_error) {
      // 单个音效解码失败不影响其它声音。
    }
  }

  function unlock() {
    ensureContext();
    if (context && context.state === "suspended") {
      context.resume().catch(() => {});
    }
    if (settings.bgm) startBgm();
    notify();
  }

  function play(name) {
    if (!settings.sfx || !SFX_FILES[name]) return false;
    if (!context) ensureContext();
    if (!context || context.state === "closed") return false;
    if (context.state === "suspended") context.resume().catch(() => {});
    const buffer = buffers.get(name);
    if (!buffer) return false;
    try {
      const source = context.createBufferSource();
      const level = context.createGain();
      source.buffer = buffer;
      level.gain.value = SFX_LEVELS[name] ?? 0.7;
      source.connect(level);
      level.connect(sfxBus);
      source.start();
      return true;
    } catch (_error) {
      return false;
    }
  }

  function setBgmEnabled(enabled) {
    settings.bgm = Boolean(enabled);
    saveSettings();
    if (settings.bgm) {
      unlock();
    } else if (bgm) {
      bgm.pause();
    }
    notify();
  }

  function setSfxEnabled(enabled) {
    settings.sfx = Boolean(enabled);
    saveSettings();
    if (settings.sfx) ensureContext();
    notify();
  }

  function setBgmVolume(volume) {
    settings.bgmVolume = clamp(Number(volume) || 0, 0, 1);
    if (bgm) bgm.volume = settings.bgmVolume;
    saveSettings();
    notify();
  }

  function setSfxVolume(volume) {
    settings.sfxVolume = clamp(Number(volume) || 0, 0, 1);
    if (sfxBus) sfxBus.gain.value = settings.sfxVolume;
    saveSettings();
    notify();
  }

  function onVisibilityChange() {
    if (document.hidden) {
      if (bgm && !bgm.paused) {
        wasPlayingBeforeHidden = true;
        bgm.pause();
      }
    } else if (wasPlayingBeforeHidden && settings.bgm) {
      wasPlayingBeforeHidden = false;
      startBgm();
    }
  }

  function init() {
    if (bgm) return;
    bgm = new Audio(BGM_SRC);
    bgm.loop = true;
    bgm.preload = "auto";
    bgm.volume = clamp(settings.bgmVolume, 0, 1);
    bgm.addEventListener("play", notify);
    bgm.addEventListener("pause", notify);
    bgm.addEventListener("ended", notify);

    for (const [name, file] of Object.entries(SFX_FILES)) {
      fetch("/audio/" + file)
        .then((response) => {
          if (!response.ok) throw new Error("HTTP " + response.status);
          return response.arrayBuffer();
        })
        .then((raw) => {
          rawBuffers.set(name, raw);
          if (context) decodeOne(name, raw);
        })
        .catch(() => {
          // 没有音效文件时，网页其它功能照常工作。
        });
    }

    // 任何一次点击、触摸或键盘操作都可以解锁音频；监听保持存在，
    // 便于标签页切回来或浏览器暂停 AudioContext 后重新唤醒。
    window.addEventListener("pointerdown", unlock, { capture: true, passive: true });
    window.addEventListener("keydown", unlock, { capture: true });
    document.addEventListener("visibilitychange", onVisibilityChange);
  }

  function onChange(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }

  init();

  window.PokerAudio = {
    init,
    unlock,
    play,
    getSettings,
    getState,
    setBgmEnabled,
    setSfxEnabled,
    setBgmVolume,
    setSfxVolume,
    onChange,
  };
})();
