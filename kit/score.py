"""Reproducible, sample-aligned stereo synthesis with no sample packs."""

import wave
from math import ceil, pi

import numpy as np
from media import check
from rings import number

RATE = 48000
TEMPOS = {"pulse": 120, "velvet": 86, "air": 68}


def options(raw):
    check(
        isinstance(raw, dict) and not raw.keys() - {"style", "bpm", "seed", "volume"},
        "核对配乐参数",
    )
    style = raw.get("style", "pulse")
    check(style in TEMPOS, "配乐风格需为 pulse、velvet 或 air")
    seed = raw.get("seed", 0)
    check(type(seed) is int and 0 <= seed <= 2147483647, "配乐种子需为非负整数")
    return {
        "style": style,
        "bpm": number(raw.get("bpm", TEMPOS[style]), 50, 190, "速度"),
        "seed": seed,
        "volume": number(raw.get("volume", 0.81), 0, 1, "配乐音量"),
    }


def sine(x):
    return np.sin(2 * pi * x)


def synthesize(path, settings, frames, cuts):
    check(1 <= frames <= 3600, "自动作曲一次最多 120 秒")
    style = settings["style"]
    rng = np.random.default_rng(settings["seed"])
    audio = np.zeros((frames * 1600, 2), dtype="f")
    beat = 60 / settings["bpm"]
    duration = frames / 30

    def voice(at, length, db, pan, osc):
        start = round(at * RATE)
        end = min(len(audio), start + round(length * RATE))
        if start >= end:
            return
        t = np.arange(end - start) / RATE
        gain = 10 ** (db / 20) * np.sqrt([1 - pan, 1 + pan])
        envelope = np.clip(t / 0.002, 0, 1) * np.clip((length - t) / 0.025, 0, 1)
        audio[start:end] += (osc(t) * envelope)[:, None] * gain

    def note(at, midi, length, db, pan, kind):
        freq = 440 * 2 ** ((midi - 69) / 12)

        def shape(t):
            x = t * freq
            if kind == "bass":
                return np.tanh(1.2 * (sine(x) + 0.38 * sine(2 * x) + 0.14 * sine(3 * x))) * np.exp(
                    -2 * t / length
                )
            if kind == "keys":
                return (
                    sine(x)
                    + 0.41 * sine(2.001 * x) * np.exp(-4 * t)
                    + 0.21 * sine(3.01 * x) * np.exp(-6 * t)
                ) * np.exp(-3 * t / length)
            if kind == "pad":
                return (sine(x) + 0.53 * sine(1.004 * x) + 0.27 * sine(2 * x)) * np.sin(
                    pi * t / length
                ) ** 2
            if kind == "pluck":
                return sine(x + 0.177 * sine(2 * x) * np.exp(-30 * t)) * np.exp(-5 * t / length)
            return (
                sine(x)
                + 0.42 * sine(2.008 * x) * np.exp(-4 * t)
                + 0.24 * sine(3.94 * x) * np.exp(-7 * t)
            ) * np.exp(-3.2 * t / length)

        voice(at, length, db, pan, shape)

    def drums(at, k, gain):
        voice(
            at,
            0.36,
            gain,
            0,
            lambda t: sine(51 * t + 2.35 * (1 - np.exp(-t * 50))) * np.exp(-11 * t),
        )
        if k % 2:
            for echo in [0, 0.014, 0.022]:
                voice(
                    at + echo,
                    0.158,
                    gain - 14,
                    0.06,
                    lambda t: (
                        np.convolve(rng.normal(size=len(t)), np.ones(5) * 0.41, "full")[: len(t)]
                        * np.exp(-36 * t)
                    ),
                )
        voice(
            at + 0.5 * beat,
            0.104,
            gain - 20,
            0.34,
            lambda t: np.diff(rng.normal(size=len(t) + 1)) * np.exp(-50 * t),
        )

    roots = [41, 38, 34, 36]
    transpose = int(rng.integers(-3, 4))
    for k in range(ceil(duration / beat)):
        at = k * beat
        if k and at >= duration - 0.31 * beat:
            break
        chord = (k // 4) % 4
        root = roots[chord] + transpose
        third = 3 if chord == 1 else 4
        if not k % 4:
            for i, step in enumerate([0, 7, 12 + third, 19, 26]):
                note(
                    at + i * 0.022,
                    root + step,
                    4.65 * beat,
                    -21 - i * 0.95,
                    0.35 * (-1) ** i,
                    "pad" if style != "velvet" else "keys",
                )
        if style == "pulse":
            drums(at, k, -7)
            note(at, root, 0.74 * beat, -12, 0, "bass")
            note(
                at + beat * 0.58,
                root + (12 if k % 2 else 7),
                0.34 * beat,
                -16,
                0,
                "bass",
            )
            for j, p in enumerate([12, 12 + third, 19]):
                note(
                    at + 0.5 * beat + j * 0.006,
                    root + p,
                    beat * 0.69,
                    -22,
                    (j - 1) * 0.4,
                    "pluck",
                )
        if style == "velvet":
            drums(at, k, -22)
            if k % 2 == 0:
                note(at, root, beat * 1.9, -18, 0, "bass")
        if style != "air" or k % 2 == 0:
            shifts = (0, third, 7)
            tone = root + 24 + shifts[int(rng.integers(3))]
            voice_type = "keys" if style == "velvet" else "bell"
            note(
                at,
                tone,
                beat * (3.3 if style != "pulse" else 1.32),
                -19,
                0.21 * (-1) ** k,
                voice_type,
            )
            note(at + beat * 0.74, tone, beat * 1.6, -30, -0.38 * (-1) ** k, voice_type)
    # Accent actual cut positions, including cuts that do not land on a beat.
    for cut in cuts:
        at = cut / 30
        note(at, 81 + transpose, 0.55, -25, 0.05, "bell")
        voice(
            max(0, at - 0.18),
            0.29,
            -36,
            -0.18,
            lambda t: (
                np.convolve(rng.normal(size=len(t)), np.ones(19) * 0.22, "full")[: len(t)]
                * np.sin(pi * t / 0.29) ** 2
            ),
        )
    for delay, level in [(0.071, 0.11), (0.153, 0.088), (0.263, 0.046)]:
        n = round(delay * RATE)
        audio[n:] += audio[:-n, ::-1] * level
    audio = np.tanh(audio * (0.175 / max(0.001, np.mean(audio * audio) ** 0.5))) * 0.85
    n = min(len(audio) // 2, round(0.018 * RATE))
    audio[:n] *= np.linspace(0, 1, n)[:, None]
    n = min(len(audio) // 3, round(0.65 * RATE))
    audio[-n:] *= np.linspace(1, 0, n)[:, None]
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, len(audio), "NONE", "NONE"))
        out.writeframes(np.rint(32767 * audio).astype("<i2").tobytes())
