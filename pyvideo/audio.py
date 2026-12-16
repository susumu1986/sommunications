"""サウンドもすべてPythonで合成：環境音（風・小鳥・虫）・足音・BGM（music.py で作曲）。"""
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


def soft_step(rng):
    """土や草の上のやわらかい足音"""
    n = int(0.12 * SR)
    noise = rng.standard_normal(n)
    sos = signal.butter(2, [250 / (SR / 2), 1800 / (SR / 2)], "band", output="sos")
    x = signal.sosfilt(sos, noise) * _env(n, 0.006, 0.03)
    thud = np.sin(2 * np.pi * 70 * np.arange(n) / SR) * _env(n, 0.003, 0.025)
    return x * 0.35 + thud * 0.25


def birds(dur, rng):
    """小鳥のさえずり（昼の草原）"""
    n = int(dur * SR)
    out = np.zeros((n, 2))
    t0 = 0.8
    while t0 < dur - 1:
        f0 = rng.uniform(2800, 4200)
        for k in range(rng.integers(2, 5)):
            m = int(0.07 * SR)
            tt = np.arange(m) / SR
            f = f0 * (1 + 0.25 * np.sin(np.pi * tt / 0.07)) * (1 + 0.1 * k)
            chirp = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.07) ** 2
            a = int((t0 + k * 0.11) * SR)
            pan = rng.uniform(0.2, 0.8)
            e = min(a + m, n)
            out[a:e, 0] += chirp[:e - a] * (1 - pan) * 0.06
            out[a:e, 1] += chirp[:e - a] * pan * 0.06
        t0 += rng.uniform(1.2, 3.0)
    return out


def crickets(dur, rng):
    """夕方の虫の声（リーリー）"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for ch in range(2):
        f = 4300 + 200 * ch
        trill = (np.sin(2 * np.pi * 28 * t + ch) > 0.2) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.35 * t + ch * 2) > 0.45)
        out[:, ch] = np.sin(2 * np.pi * f * t) * trill * 0.012
    return out


def rain_sound(dur, rng):
    """雨音：さーっという音＋ぽつぽつ落ちる粒"""
    n = int(dur * SR)
    out = np.zeros((n, 2))
    for ch in range(2):
        noise = rng.standard_normal(n)
        sos = signal.butter(2, [500 / (SR / 2), 7000 / (SR / 2)], "band", output="sos")
        hiss = signal.sosfilt(sos, noise) * 0.22
        drops = np.zeros(n)
        idx = rng.integers(0, n, int(dur * 60))
        drops[idx] = rng.uniform(0.3, 1.0, len(idx))
        sos2 = signal.butter(2, [1500 / (SR / 2), 5000 / (SR / 2)], "band", output="sos")
        drops = signal.sosfilt(sos2, drops) * 1.2
        out[:, ch] = hiss + drops
    return out * 0.8


def music_plan(override=None, seed=None):
    """カットごとの曲調 → [(開始秒, 終了秒, 曲調, シード)]"""
    base = scene.CURRENT[:-6] if scene.CURRENT.endswith("_voice") else scene.CURRENT
    mood, sd = override or scene.SCENE_MUSIC.get(base, ("snow", 1))
    if seed is not None:
        sd = seed
    plan, start = [], 0
    for s in scene.SHOTS:
        m = override[0] if override else (s.music or mood)
        mood = m
        t0 = start / scene.FPS
        if plan and plan[-1][2] == m:
            plan[-1][1] = t0 + s.frames / scene.FPS
        else:
            plan.append([t0, t0 + s.frames / scene.FPS, m, sd])
        start += s.frames
    return plan


def build(path, seed=3, music_override=None, music_seed=None):
    import music
    rng = np.random.default_rng(seed)
    dur = scene.total_frames() / scene.FPS + 1.0
    n = int(dur * SR)
    look = scene.SHOTS[0].look
    snowy = look.snowy and look.snow_amount > 0 and not look.flowers and not look.park

    # 環境音：カットごとに、雪なら風、雨なら雨音、草原なら小鳥、夕方の公園なら虫の声（切り替えはクロスフェード）
    beds = {}

    def bed(kind):
        if kind not in beds:
            beds[kind] = {"wind": lambda: wind(dur, rng) * 0.6,
                          "rain": lambda: rain_sound(dur, rng),
                          "evening": lambda: wind(dur, rng) * 0.15 + crickets(dur, rng),
                          "day": lambda: wind(dur, rng) * 0.15 + birds(dur, rng),
                          "quiet": lambda: wind(dur, rng) * 0.04}[kind]()
        return beds[kind]

    mix = np.zeros((n, 2))
    start = 0
    xf = int(0.6 * SR)
    for s in scene.SHOTS:
        lk = s.look
        kind = getattr(lk, "ambience", None) or ("rain" if getattr(lk, "rain", 0) > 0 else
                "wind" if lk.snowy and not lk.flowers and not lk.park else
                "evening" if lk.park else "day")
        a0 = max(0, int(start / scene.FPS * SR) - xf // 2)
        a1 = min(n, int((start + s.frames) / scene.FPS * SR) + xf // 2)
        if s is scene.SHOTS[-1]:
            a1 = n
        env = np.ones(a1 - a0)
        k = min(xf, len(env) // 2)
        if a0 > 0:
            env[:k] = np.linspace(0, 1, k)
        if a1 < n:
            env[-k:] = np.linspace(1, 0, k)
        mix[a0:a1] += bed(kind)[a0:a1] * env[:, None]
        start += s.frames
    snowy = look.snowy and look.snow_amount > 0 and not look.flowers and not look.park

    steps = np.zeros((n, 2))
    for i, ts in enumerate(scene.footstep_times()):
        s = (footstep(rng) if snowy else soft_step(rng)) * (0.8 + 0.3 * rng.random())
        a = int(ts * SR)
        pan = 0.5 + 0.15 * (1 if i % 2 else -1)
        end = min(a + len(s), n)
        steps[a:end, 0] += s[: end - a] * (1 - pan)
        steps[a:end, 1] += s[: end - a] * pan
    mix += steps * (0.9 if snowy else 0.6)

    # BGM：カットごとの曲調で作曲し、切り替わりは0.8秒でクロスフェード
    bgm = np.zeros((n, 2))
    xf = int(0.8 * SR)
    plan = music_plan((music_override, music_seed or 1) if music_override else None, music_seed)
    for k, (t0, t1, mood, sd) in enumerate(plan):
        last = k == len(plan) - 1
        seg_end = dur if last else t1 + 0.8
        delay = 0.3 if k == 0 else 0.0
        x = music.compose(mood, seg_end - t0, seed=sd, start_delay=delay)
        a = int(t0 * SR)
        e = min(a + len(x), n)
        x = x[:e - a].copy()
        if k > 0:
            x[:xf] *= np.linspace(0, 1, min(xf, len(x)))[:, None]
        if not last and len(x) > xf:
            x[-xf:] *= np.linspace(1, 0, xf)[:, None]
        bgm[a:e] += x
        print(f"  BGM {t0:5.1f}〜{t1:5.1f}秒: {music.MOODS[mood]['name']}（{mood}, seed={sd}）")
    # キャラの声（VOICEVOX が入っていれば）。声の間はBGMを少し下げる（ダッキング）
    voice_track = np.zeros(n)
    try:
        import voice
        if voice.available() and not voice.fits(scene.SHOTS):
            print(f"  （声はセリフの表示時間に収まらないので入れません。声つきは --scene {scene.CURRENT}_voice で作れます）")
        elif voice.available():
            start = 0
            for s in scene.SHOTS:
                for ln in s.lines:
                    if ln.speaker in voice.VOICES and ln.text and ln.style != "hearts":
                        x, _ = voice.synth(ln.speaker, ln.text, (getattr(ln, "voice", None) or ln.style == "think"))
                        a = int((start / scene.FPS + ln.start) * SR)
                        e = min(a + len(x), n)
                        voice_track[a:e] += x[:e - a] * (0.55 if ln.style == "think" else 1.0)
                start += s.frames
            print("  声:", "、".join(voice.credits(scene.SHOTS)))
    except Exception as ex:  # 声が作れなくても動画は作る
        print("  （声はスキップ:", ex, ")")
    if voice_track.any():
        from scipy.ndimage import uniform_filter1d
        duck = uniform_filter1d((np.abs(voice_track) > 0.02).astype(float), int(0.4 * SR))
        bgm *= (1 - 0.55 * np.clip(duck * 3, 0, 1))[:, None]
        mix *= (1 - 0.3 * np.clip(duck * 3, 0, 1))[:, None]
    mix += bgm * 0.55
    mix += voice_track[:, None] * 1.4

    # 効果音（吹き出し=ぽん、心の声=ぽよん、ハート=きらりん、Shot.sfx で好きな音）
    import sfx
    for t, name, v in sfx.events(scene.SHOTS, scene.FPS):
        x = sfx.SFX[name](v)
        a = int(t * SR)
        e = min(a + len(x), n)
        if 0 <= a < n:
            mix[a:e] += x[:e - a, None] * 0.8

    # フェードイン・アウトと正規化
    fade = np.ones(n)
    k = int(0.8 * SR)
    fade[:k] = np.linspace(0, 1, k)
    fade[-k:] = np.linspace(1, 0, k)
    mix *= fade[:, None]
    mix /= np.max(np.abs(mix)) + 1e-9
    wavfile.write(path, SR, (mix * 0.89 * 32767).astype(np.int16))
    return path
