"""サウンドもすべてPythonで合成：風・雪を踏む足音・オルゴール風の旋律。"""
import numpy as np
from scipy import signal
from scipy.io import wavfile

import scene

SR = 44100


def _env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t / decay)


def wind(dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for ch in range(2):
        noise = rng.standard_normal(n)
        b, a = signal.butter(2, 500 / (SR / 2), "low")
        low = signal.lfilter(b, a, noise)
        gust = 0.55 + 0.45 * np.sin(t * 0.7 + ch) * np.sin(t * 0.23 + 1.0 + ch * 0.5)
        # ひゅうっと鳴る成分（ゆっくり動くバンドパス）
        sos = signal.butter(2, [700 / (SR / 2), 1300 / (SR / 2)], "band", output="sos")
        whistle = signal.sosfilt(sos, noise) * (0.5 + 0.5 * np.sin(t * 0.5 + ch * 2))
        out[:, ch] = low * gust * 0.35 + whistle * 0.04
    return out


def footstep(rng):
    n = int(0.18 * SR)
    noise = rng.standard_normal(n)
    sos = signal.butter(2, [900 / (SR / 2), 5000 / (SR / 2)], "band", output="sos")
    crunch = signal.sosfilt(sos, noise)
    # ザクッとした粒感：まばらなパルスを重ねる
    grains = (rng.random(n) < 0.02) * rng.standard_normal(n) * 3
    thud = np.sin(2 * np.pi * 90 * np.arange(n) / SR) * _env(n, 0.002, 0.03)
    return (crunch + grains) * _env(n, 0.004, 0.045) * 0.5 + thud * 0.3


def chime(freq, dur=2.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    tone = np.zeros(n)
    for k, amp in ((1, 1.0), (2.76, 0.35), (5.4, 0.15), (8.9, 0.06)):
        tone += amp * np.sin(2 * np.pi * freq * k * t) * np.exp(-t * (1.6 + k * 0.9))
    return tone * np.minimum(t / 0.003, 1)


def reverb(x, rng, seconds=2.2):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(x.shape[1]):
        ir = rng.standard_normal(n) * np.exp(-t * 3.2)
        ir[0] = 0
        out[:, ch] = signal.fftconvolve(x[:, ch], ir)[: len(x)] * 0.03
    return out


def build(path, seed=3):
    rng = np.random.default_rng(seed)
    dur = scene.total_frames() / scene.FPS + 1.0
    n = int(dur * SR)
    mix = wind(dur, rng) * 0.6

    steps = np.zeros((n, 2))
    for i, ts in enumerate(scene.footstep_times()):
        s = footstep(rng) * (0.8 + 0.3 * rng.random())
        a = int(ts * SR)
        pan = 0.5 + 0.15 * (1 if i % 2 else -1)
        end = min(a + len(s), n)
        steps[a:end, 0] += s[: end - a] * (1 - pan)
        steps[a:end, 1] += s[: end - a] * pan
    mix += steps * 0.9

    # オルゴール風の旋律（ペンタトニック）
    music = np.zeros((n, 2))
    base = 523.25
    scale = [0, 2, 4, 7, 9, 12, 14, 16]
    melody = [4, 3, 2, 3, 4, 5, 4, 2, 1, 2, 3, 2, 0, 1, 2, 4]
    cuts = scene.cut_times()
    start = cuts[1] - 0.3 if len(cuts) > 1 else 0.5
    beat = 0.42
    for i, deg in enumerate(melody):
        ts = start + i * beat
        if ts > dur - 2.5:
            break
        f = base * 2 ** (scale[deg] / 12)
        c = chime(f) * 0.12
        a = int(ts * SR)
        end = min(a + len(c), n)
        pan = 0.35 + 0.3 * (deg / 7)
        music[a:end, 0] += c[: end - a] * (1 - pan)
        music[a:end, 1] += c[: end - a] * pan
    # 最後のカットで低い和音
    last = cuts[-1] + 0.2
    for semi in (0, 7, 16):
        c = chime(base / 2 * 2 ** (semi / 12), 4.0) * 0.08
        a = int(last * SR)
        end = min(a + len(c), n)
        music[a:end] += c[: end - a, None]
    mix += music + reverb(music + steps * 0.3, rng)

    # フェードイン・アウトと正規化
    fade = np.ones(n)
    k = int(0.8 * SR)
    fade[:k] = np.linspace(0, 1, k)
    fade[-k:] = np.linspace(1, 0, k)
    mix *= fade[:, None]
    mix /= np.max(np.abs(mix)) + 1e-9
    wavfile.write(path, SR, (mix * 0.89 * 32767).astype(np.int16))
    return path
