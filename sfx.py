"""効果音（すべて数式で合成）。

  吹き出しが出る「ぽん」、心の声の「ぽよん」、ハートの「きらりん」、ジャンプの「ぼよん」、
  風の「ひゅう」、きらめきの「しゃらん」、驚きの「びくっ」など。

  セリフ（Line）の種類に合わせて自動で鳴る:
    bubble → pop / think → poyon / hearts → twinkle
  好きな場所で鳴らすなら Shot(..., sfx=[(秒, "boing"), ...])
"""
import numpy as np

SR = 44100


def _t(n):
    return np.arange(n) / SR


def pop(v=1.0):
    n = int(0.12 * SR)
    t = _t(n)
    f = 380 + 900 * np.exp(-t * 40)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35) * v * 0.5


def poyon(v=1.0):
    n = int(0.35 * SR)
    t = _t(n)
    f = 520 * (1 + 0.25 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 6))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * np.minimum(t / 0.01, 1) * v * 0.4


def twinkle(v=1.0):
    out = np.zeros(int(0.9 * SR))
    for i, m in enumerate((88, 91, 95, 100)):         # ド→ミ→ソ→ド（高音）
        f = 440 * 2 ** ((m - 69) / 12)
        n = int(0.6 * SR)
        t = _t(n)
        x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.01 * t)) * np.exp(-t * 7)
        a = int(i * 0.07 * SR)
        out[a:a + n] += x[:len(out) - a]
    return out * v * 0.22


def boing(v=1.0):
    n = int(0.45 * SR)
    t = _t(n)
    f = 110 + 260 * np.exp(-t * 7) * (1 + 0.3 * np.sin(2 * np.pi * 14 * t))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) * v * 0.55


def whoosh(v=1.0, rng=None):
    rng = rng or np.random.default_rng(1)
    n = int(0.9 * SR)
    t = _t(n)
    from scipy import signal
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    for k in range(6):   # 帯域を上下させて「ひゅう」
        lo = 300 + 1200 * np.sin(np.pi * k / 6)
        sos = signal.butter(2, [lo / (SR / 2), (lo * 1.6) / (SR / 2)], "band", output="sos")
        seg = slice(k * n // 6, (k + 1) * n // 6)
        out[seg] = signal.sosfilt(sos, noise)[seg]
    return out * np.sin(np.pi * t / t[-1]) ** 2 * v * 0.35


def sparkle(v=1.0, rng=None):
    rng = rng or np.random.default_rng(2)
    out = np.zeros(int(1.0 * SR))
    for i in range(9):
        f = rng.uniform(2500, 5200)
        n = int(0.4 * SR)
        t = _t(n)
        x = np.sin(2 * np.pi * f * t) * np.exp(-t * 14)
        a = int(rng.uniform(0, 0.55) * SR)
        out[a:a + n] += x[:len(out) - a]
    return out * v * 0.12


def shock(v=1.0):
    n = int(0.25 * SR)
    t = _t(n)
    x = np.sign(np.sin(2 * np.pi * 900 * t)) * 0.3 + np.sin(2 * np.pi * 1350 * t)
    return x * np.exp(-t * 18) * v * 0.25


def heartbeat(v=1.0):
    """ドクン…ドクン…（低いふたつ打ちを3回）"""
    out = np.zeros(int(3.0 * SR))
    for k in range(3):
        for dt, a in ((0.0, 1.0), (0.22, 0.7)):
            n = int(0.18 * SR)
            t = _t(n)
            th = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 8) + 40) / SR) * np.exp(-t * 22) * np.minimum(t / 0.005, 1)
            i = int((k * 0.95 + dt) * SR)
            out[i:i + n] += th * a
    return out * v * 0.9


SFX = dict(heartbeat=heartbeat, pop=pop, poyon=poyon, twinkle=twinkle, boing=boing, whoosh=whoosh, sparkle=sparkle, shock=shock)
AUTO = {"bubble": ("pop", 0.6), "both": ("pop", 0.6), "think": ("poyon", 0.7), "hearts": ("twinkle", 0.9)}


def events(shots, fps):
    """作品全体の効果音 [(秒, 名前, 音量)]"""
    out, start = [], 0
    for s in shots:
        t0 = start / fps
        for ln in getattr(s, "lines", []):
            if ln.style in AUTO:
                name, v = AUTO[ln.style]
                out.append((t0 + ln.start, name, v))
        for t, name, *v in getattr(s, "sfx", []) or []:
            out.append((t0 + t, name, v[0] if v else 1.0))
        start += s.frames
    return out


if __name__ == "__main__":   # python sfx.py → output/sfx_samples.wav（全効果音を順に）
    import os
    from scipy.io import wavfile
    parts = []
    for name, f in SFX.items():
        print(" ", name)
        parts += [f(), np.zeros(int(0.5 * SR))]
    os.makedirs("output", exist_ok=True)
    x = np.concatenate(parts)
    wavfile.write("output/sfx_samples.wav", SR, (x / np.abs(x).max() * 0.8 * 32767).astype(np.int16))
    print("→ output/sfx_samples.wav")
