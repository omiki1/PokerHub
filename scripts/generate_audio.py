"""生成 PokerHub 自带的原创音频（背景音乐 + 音效）。

不再依赖外部素材包，也不引入第三方音频库。直接运行：

    .venv\\Scripts\\python.exe scripts/generate_audio.py

输出在 frontend/audio/。重新生成会覆盖同名文件。
"""

from __future__ import annotations

import math
import random
import wave
from array import array
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "audio"
TAU = math.tau

BGM_RATE = 22050
BGM_SECONDS = 48.0
SFX_RATE = 44100


def write_wav(name: str, samples: list[float], rate: int, peak: float) -> None:
    """归一化峰值并写出 16 位单声道 WAV。"""
    OUT.mkdir(parents=True, exist_ok=True)
    actual_peak = max(1e-9, max(abs(value) for value in samples))
    scale = peak / actual_peak
    data = array("h")
    for value in samples:
        value = max(-1.0, min(1.0, value * scale))
        data.append(int(value * 32767))
    if array("h").itemsize != 2:
        raise RuntimeError("需要 16 位 short 类型的 array")
    target = OUT / name
    with wave.open(str(target), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(data.tobytes())
    print(f"{target.relative_to(ROOT)}  {len(samples) / rate:.1f}s  peak={peak:.2f}")


def fade_edges(samples: list[float], rate: int, fade_in: float = 0.0, fade_out: float = 0.06) -> None:
    if fade_in > 0:
        count = min(len(samples), int(fade_in * rate))
        for i in range(count):
            samples[i] *= 0.5 - 0.5 * math.cos(math.pi * i / count)
    if fade_out > 0:
        count = min(len(samples), int(fade_out * rate))
        start = len(samples) - count
        for i in range(count):
            samples[start + i] *= 0.5 + 0.5 * math.cos(math.pi * i / count)


# ---------------------------------------------------------------------------
# 背景音乐：D 小调的缓慢 pad 与钟琴，配合很轻的风声；48 秒循环。
# ---------------------------------------------------------------------------


def add_pad(
    buf: list[float],
    start: float,
    duration: float,
    freq: float,
    amp: float,
    rate: int = BGM_RATE,
) -> None:
    begin = int(start * rate)
    count = min(int(duration * rate), len(buf) - begin)
    attack = 1.3
    release = 1.9
    for i in range(count):
        t = i / rate
        env = 1.0
        if t < attack:
            env *= 0.5 - 0.5 * math.cos(math.pi * t / attack)
        if t > duration - release:
            env *= 0.5 - 0.5 * math.cos(math.pi * (duration - t) / release)
        lfo = 0.82 + 0.18 * math.sin(TAU * 0.11 * t + freq * 0.013)
        w = TAU * freq * t
        tone = (
            math.sin(w + 0.3 * math.sin(TAU * 0.17 * t))
            + 0.58 * math.sin(TAU * freq * 1.0035 * t + 0.7)
            + 0.15 * math.sin(2 * w + 0.4)
        )
        buf[begin + i] += amp * env * lfo * tone


def add_bell(
    buf: list[float],
    start: float,
    freq: float,
    amp: float,
    decay: float = 1.6,
    duration: float = 3.2,
    rate: int = BGM_RATE,
    sparkle: float = 1.0,
) -> None:
    begin = int(start * rate)
    count = min(int(duration * rate), len(buf) - begin)
    for i in range(count):
        t = i / rate
        env = (1 - math.exp(-t * 95)) * math.exp(-t / decay)
        w = TAU * freq * t
        tone = (
            math.sin(w)
            + 0.34 * sparkle * math.sin(2.003 * w) * math.exp(-t / (decay * 0.55))
            + 0.12 * sparkle * math.sin(3.997 * w) * math.exp(-t / (decay * 0.28))
        )
        buf[begin + i] += amp * env * tone


def add_sub(buf: list[float], start: float, duration: float, freq: float, amp: float) -> None:
    begin = int(start * BGM_RATE)
    count = min(int(duration * BGM_RATE), len(buf) - begin)
    attack = 0.8
    release = 1.0
    for i in range(count):
        t = i / BGM_RATE
        env = 1.0
        if t < attack:
            env *= 0.5 - 0.5 * math.cos(math.pi * t / attack)
        if t > duration - release:
            env *= 0.5 - 0.5 * math.cos(math.pi * (duration - t) / release)
        w = TAU * freq * t
        buf[begin + i] += amp * env * (math.sin(w) + 0.22 * math.sin(2 * w + 0.2))


def build_bgm() -> list[float]:
    rate = BGM_RATE
    count = int(BGM_SECONDS * rate)
    buf = [0.0] * count
    # (和弦名, pad 频率, 低音根音, 旋律音符 [(相对秒数, 频率)])
    chords = [
        ("Dm", [146.83, 174.61, 220.00, 293.66], 73.42, [(0.8, 587.33), (2.5, 440.00), (4.0, 698.46), (5.8, 587.33)]),
        ("Bb", [116.54, 146.83, 174.61, 233.08], 58.27, [(0.9, 698.46), (2.6, 587.33), (4.1, 466.16), (5.9, 440.00)]),
        ("F", [174.61, 220.00, 261.63, 349.23], 87.31, [(1.0, 523.25), (2.6, 440.00), (4.2, 698.46), (5.8, 523.25)]),
        ("C", [130.81, 164.81, 196.00, 261.63], 65.41, [(0.9, 392.00), (2.7, 659.25), (4.3, 523.25), (5.9, 783.99)]),
        ("Gm", [98.00, 116.54, 146.83, 196.00], 49.00, [(0.8, 587.33), (2.4, 466.16), (4.0, 783.99), (5.7, 587.33)]),
        ("A", [110.00, 138.59, 164.81, 220.00], 55.00, [(0.9, 659.25), (2.6, 554.37), (4.2, 440.00), (5.9, 659.25)]),
    ]
    chord_length = BGM_SECONDS / len(chords)
    for index, (_name, tones, root, melody) in enumerate(chords):
        start = index * chord_length
        for tone in tones:
            add_pad(buf, start, chord_length, tone, 0.046)
        add_sub(buf, start, chord_length, root, 0.048)
        for offset, freq in melody:
            t = start + offset
            if t + 2.5 > BGM_SECONDS:
                continue
            add_bell(buf, t, freq, 0.060, decay=1.5, duration=2.8)
            # 很轻的延迟回声，让旋律在空旷的大厅里散开。
            add_bell(buf, t + 0.42, freq, 0.016, decay=1.8, duration=2.6, sparkle=0.5)

    # 低通过的风声，像大厅外面吹进来的夜风。
    rng = random.Random(4117)
    low = 0.0
    low2 = 0.0
    for i in range(count):
        noise = rng.uniform(-1.0, 1.0)
        low += (noise - low) * 0.022
        low2 += (low - low2) * 0.055
        t = i / rate
        gust = 0.55 + 0.25 * math.sin(TAU * 0.031 * t + 1.1) + 0.12 * math.sin(TAU * 0.093 * t)
        buf[i] += low2 * gust * 2.4

    fade_edges(buf, rate, fade_in=1.5, fade_out=2.4)
    return buf


# ---------------------------------------------------------------------------
# 音效：每一段都是短促的原创合成，不采样外部声音。
# ---------------------------------------------------------------------------


def new_sfx(duration: float) -> list[float]:
    return [0.0] * int(duration * SFX_RATE)


def add_sine(
    buf: list[float],
    start: float,
    duration: float,
    freq: float,
    amp: float,
    decay: float,
    attack: float = 0.003,
    rate: int = SFX_RATE,
) -> None:
    begin = int(start * rate)
    count = min(int(duration * rate), len(buf) - begin)
    for i in range(max(0, count)):
        t = i / rate
        env = (1 - math.exp(-t / attack)) * math.exp(-t / decay)
        buf[begin + i] += amp * env * math.sin(TAU * freq * t)


def add_bell_sfx(buf: list[float], start: float, freq: float, amp: float, decay: float, duration: float) -> None:
    begin = int(start * SFX_RATE)
    count = min(int(duration * SFX_RATE), len(buf) - begin)
    for i in range(max(0, count)):
        t = i / SFX_RATE
        env = (1 - math.exp(-t * 160)) * math.exp(-t / decay)
        w = TAU * freq * t
        tone = (
            math.sin(w)
            + 0.3 * math.sin(2.01 * w) * math.exp(-t / (decay * 0.5))
            + 0.1 * math.sin(4.01 * w) * math.exp(-t / (decay * 0.25))
        )
        buf[begin + i] += amp * env * tone


def add_flick(buf: list[float], start: float, amp: float, seed: int) -> None:
    """一张牌滑过桌面的短噪声。"""
    rng = random.Random(seed)
    begin = int(start * SFX_RATE)
    count = int(0.15 * SFX_RATE)
    low = 0.0
    low2 = 0.0
    for i in range(count):
        idx = begin + i
        if idx < 0 or idx >= len(buf):
            continue
        t = i / SFX_RATE
        progress = t / 0.15
        cutoff = 0.055 + 0.34 * progress
        noise = rng.uniform(-1, 1)
        low += (noise - low) * cutoff
        low2 += (low - low2) * 0.035
        env = math.sin(math.pi * min(1.0, progress)) ** 1.25
        buf[idx] += amp * env * (low - low2) * 1.15
        buf[idx] += amp * 0.18 * env * math.sin(TAU * (360 + 520 * progress) * t)


def make_ui_click() -> list[float]:
    buf = new_sfx(0.075)
    for i in range(len(buf)):
        t = i / SFX_RATE
        buf[i] = (
            math.sin(TAU * 1350 * t) * math.exp(-t / 0.011) * 0.5
            + math.sin(TAU * 2050 * t) * math.exp(-t / 0.006) * 0.16
        )
    fade_edges(buf, SFX_RATE, fade_out=0.01)
    return buf


def make_card_select() -> list[float]:
    rng = random.Random(12)
    buf = new_sfx(0.09)
    for i in range(len(buf)):
        t = i / SFX_RATE
        buf[i] = (
            math.sin(TAU * 1750 * t) * math.exp(-t / 0.011) * 0.42
            + math.sin(TAU * 2700 * t) * math.exp(-t / 0.005) * 0.18
            + rng.uniform(-1, 1) * math.exp(-t / 0.004) * 0.12
        )
    fade_edges(buf, SFX_RATE, fade_out=0.012)
    return buf


def make_card_draw() -> list[float]:
    rng = random.Random(23)
    buf = new_sfx(0.27)
    low = 0.0
    high = 0.0
    for i in range(len(buf)):
        t = i / SFX_RATE
        progress = t / 0.27
        cutoff = 0.045 + 0.29 * progress
        noise = rng.uniform(-1, 1)
        low += (noise - low) * cutoff
        high += (low - high) * 0.02
        env = math.sin(math.pi * progress) ** 1.25
        band = low - high
        buf[i] = (
            band * env * 1.25
            + math.sin(TAU * (640 + 740 * progress) * t) * env * 0.045
        )
    fade_edges(buf, SFX_RATE, fade_out=0.025)
    return buf


def make_card_play() -> list[float]:
    rng = random.Random(37)
    buf = new_sfx(0.22)
    low = 0.0
    for i in range(len(buf)):
        t = i / SFX_RATE
        noise = rng.uniform(-1, 1)
        low += (noise - low) * 0.16
        snap = (noise - low) * math.exp(-t / 0.013) * 0.8
        fwip_env = math.sin(math.pi * min(1.0, t / 0.1)) if t < 0.1 else 0.0
        fwip = math.sin(TAU * (1100 - 650 * min(1.0, t / 0.1)) * t) * fwip_env * 0.13
        sweep = 76 + 58 * math.exp(-t / 0.035)
        thump = math.sin(TAU * sweep * t) * math.exp(-t / 0.065) * 0.62
        buf[i] = snap + fwip + thump
    fade_edges(buf, SFX_RATE, fade_out=0.03)
    return buf


def make_card_deal() -> list[float]:
    buf = new_sfx(0.62)
    for index, (start, amp) in enumerate(((0.0, 0.95), (0.11, 0.84), (0.225, 0.78), (0.345, 0.68))):
        add_flick(buf, start, amp, 50 + index)
        add_sine(buf, start + 0.025, 0.09, 88 + index * 5, 0.22 * amp, 0.035)
    fade_edges(buf, SFX_RATE, fade_out=0.05)
    return buf


def make_chip() -> list[float]:
    buf = new_sfx(0.18)
    for start, amp in ((0.0, 1.0), (0.048, 0.72)):
        add_sine(buf, start, 0.14, 2520, 0.45 * amp, 0.018, attack=0.001)
        add_sine(buf, start, 0.14, 3870, 0.25 * amp, 0.012, attack=0.001)
        add_sine(buf, start, 0.14, 1330, 0.22 * amp, 0.032, attack=0.002)
    fade_edges(buf, SFX_RATE, fade_out=0.02)
    return buf


def make_pass() -> list[float]:
    rng = random.Random(43)
    buf = new_sfx(0.22)
    low = 0.0
    for i in range(len(buf)):
        t = i / SFX_RATE
        noise = rng.uniform(-1, 1)
        low += (noise - low) * 0.05
        sweep = 150 + 55 * math.exp(-t / 0.03)
        buf[i] = (
            math.sin(TAU * sweep * t) * math.exp(-t / 0.06) * 0.68
            + low * math.exp(-t / 0.032) * 0.9
        )
    fade_edges(buf, SFX_RATE, fade_out=0.025)
    return buf


def make_turn() -> list[float]:
    buf = new_sfx(0.62)
    add_bell_sfx(buf, 0.0, 880.0, 0.42, 0.2, 0.42)
    add_bell_sfx(buf, 0.15, 1174.66, 0.46, 0.28, 0.46)
    fade_edges(buf, SFX_RATE, fade_out=0.12)
    return buf


def make_point() -> list[float]:
    buf = new_sfx(0.42)
    add_bell_sfx(buf, 0.0, 1174.66, 0.45, 0.17, 0.4)
    add_bell_sfx(buf, 0.03, 1760.0, 0.16, 0.12, 0.32)
    fade_edges(buf, SFX_RATE, fade_out=0.1)
    return buf


def make_bomb() -> list[float]:
    rng = random.Random(71)
    buf = new_sfx(1.0)
    phase = 0.0
    low = 0.0
    low2 = 0.0
    for i in range(len(buf)):
        t = i / SFX_RATE
        freq = 36 + 92 * math.exp(-t / 0.16)
        phase += TAU * freq / SFX_RATE
        boom = math.sin(phase) * math.exp(-t / 0.34) * 0.9
        noise = rng.uniform(-1, 1)
        low += (noise - low) * 0.10
        low2 += (low - low2) * 0.03
        rumble = low2 * math.exp(-t / 0.24) * 3.2
        crackle = 0.0
        if t < 0.2:
            crackle = (noise - low) * math.exp(-t / 0.025) * 0.35 * (0.5 + 0.5 * math.sin(TAU * 31 * t) ** 2)
        buf[i] = math.tanh((boom + rumble + crackle) * 1.1)
    fade_edges(buf, SFX_RATE, fade_out=0.12)
    return buf


def make_win() -> list[float]:
    buf = new_sfx(1.65)
    for start, freq, amp, decay in (
        (0.0, 587.33, 0.42, 0.48),
        (0.16, 739.99, 0.42, 0.52),
        (0.32, 880.0, 0.44, 0.58),
        (0.48, 1174.66, 0.48, 0.80),
    ):
        add_bell_sfx(buf, start, freq, amp, decay, 1.5)
    add_sine(buf, 0.0, 1.5, 293.66, 0.12, 0.7, attack=0.05)
    fade_edges(buf, SFX_RATE, fade_out=0.22)
    return buf


def make_lose() -> list[float]:
    buf = new_sfx(1.55)
    for start, freq, amp, decay in (
        (0.0, 587.33, 0.38, 0.45),
        (0.2, 523.25, 0.38, 0.48),
        (0.42, 466.16, 0.40, 0.52),
        (0.66, 440.0, 0.44, 0.72),
    ):
        add_bell_sfx(buf, start, freq, amp, decay, 1.4)
    add_sine(buf, 0.0, 1.4, 110.0, 0.15, 0.75, attack=0.04)
    fade_edges(buf, SFX_RATE, fade_out=0.22)
    return buf


def main() -> None:
    write_wav("ashen-hall.wav", build_bgm(), BGM_RATE, peak=0.78)
    sfx = {
        "ui_click.wav": (make_ui_click(), 0.58),
        "card_select.wav": (make_card_select(), 0.55),
        "card_draw.wav": (make_card_draw(), 0.60),
        "card_play.wav": (make_card_play(), 0.74),
        "card_deal.wav": (make_card_deal(), 0.74),
        "chip.wav": (make_chip(), 0.62),
        "pass.wav": (make_pass(), 0.58),
        "turn.wav": (make_turn(), 0.60),
        "point.wav": (make_point(), 0.60),
        "bomb.wav": (make_bomb(), 0.92),
        "win.wav": (make_win(), 0.68),
        "lose.wav": (make_lose(), 0.64),
    }
    for name, (samples, peak) in sfx.items():
        write_wav(name, samples, SFX_RATE, peak=peak)


if __name__ == "__main__":
    main()
