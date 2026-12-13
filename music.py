"""Pythonだけで作曲・演奏する小さなBGMエンジン。

  曲調（MOODS）× シード番号 で、毎回ちがうメロディの曲ができる。
  楽器もすべて数式で合成（ピアノ・オルゴール・マリンバ・ウクレレ・弦楽器・フルートなど）。

  import music
  stereo = music.compose("romance", seconds=20, seed=1)   # (サンプル数, 2) の配列
  python music.py demo         # 全曲調のサンプルを output/music/ に書き出す
"""
import math
import os
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100


# ---------------------------------------------------------------- 音の部品

def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _t(n):
    return np.arange(n) / SR


def _adsr(n, a, d, s, r, hold):
    """attack, decay, sustain(レベル), release, hold(鳴らす長さ秒)"""
    t = _t(n)
    env = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip(1 - (t - hold) / max(r, 1e-4), 0, 1)
    return env * np.where(t > hold, rel, 1.0)


def _partials(f, n, parts, decays=None, inharm=0.0):
    t = _t(n)
    out = np.zeros(n)
    for i, (k, amp) in enumerate(parts):
        fk = f * k * math.sqrt(1 + inharm * k * k)
        if fk > SR * 0.45:
            continue
        ph = np.random.default_rng(int(f * 10 + k * 7)).random() * 2 * np.pi
        w = amp * np.sin(2 * np.pi * fk * t + ph)
        if decays is not None:
            w *= np.exp(-t * decays[i])
        out += w
    return out


def piano(f, dur, vel=1.0):
    n = int((dur + 1.2) * SR)
    base_dec = 0.9 + f / 600
    parts = [(k, 1.0 / k ** 1.25) for k in range(1, 9)]
    decs = [base_dec * (0.7 + 0.45 * k) for k in range(1, 9)]
    x = _partials(f, n, parts, decs, inharm=0.0004)
    t = _t(n)
    x *= np.minimum(t / 0.004, 1)
    x *= np.where(t > dur, np.exp(-(t - dur) * 9), 1.0)    # 鍵盤を離したら消える
    ham = np.random.default_rng(int(f)).standard_normal(n) * np.exp(-t * 90) * 0.05
    return (x + ham) * vel * 0.45


def music_box(f, dur, vel=1.0):
    n = int(2.6 * SR)
    t = _t(n)
    x = np.zeros(n)
    for k, amp in ((1, 1.0), (2.76, 0.35), (5.4, 0.15), (8.9, 0.06)):
        if f * k < SR * 0.45:
            x += amp * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.6 + k * 0.9))
    return x * np.minimum(t / 0.003, 1) * vel * 0.5


def glock(f, dur, vel=1.0):
    n = int(1.8 * SR)
    t = _t(n)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.2) + 0.25 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 6)
    x += 0.12 * np.sin(2 * np.pi * f * 5.93 * t) * np.exp(-t * 14)
    return x * np.minimum(t / 0.002, 1) * vel * 0.4


def celesta(f, dur, vel=1.0):
    n = int(1.4 * SR)
    t = _t(n)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 3.0) + 0.3 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 9)
    return x * np.minimum(t / 0.002, 1) * vel * 0.35


def marimba(f, dur, vel=1.0):
    n = int(1.0 * SR)
    t = _t(n)
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t * (4 + f / 400))
         + 0.35 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 18)
         + 0.08 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 40))
    click = np.random.default_rng(int(f)).standard_normal(n) * np.exp(-t * 300) * 0.08
    return (x * np.minimum(t / 0.0015, 1) + click) * vel * 0.55


def karplus(f, dur, vel=1.0, bright=0.5, decay=0.996, length=None):
    """弦をはじく音（ウクレレ・ハープ・ピチカート）"""
    n = int((length or (dur + 0.8)) * SR)
    N = max(2, int(SR / f))
    rng = np.random.default_rng(int(f * 13))
    y = np.zeros(n + N + 1)
    burst = rng.uniform(-1, 1, N)
    # 明るさ：はじく位置の違いをローパスで表現
    b, a = signal.butter(1, min(0.99, 0.05 + bright * 0.9))
    y[:N] = signal.lfilter(b, a, burst)
    i = N
    while i < n:
        j = min(i + N, n)
        y[i:j] = decay * 0.5 * (y[i - N:j - N] + y[i - N - 1:j - N - 1] if i > N else
                                y[i - N:j - N] + np.concatenate(([0], y[i - N:j - N - 1])))
        i = j
    out = y[:n]
    t = _t(n)
    out *= np.where(t > dur + 0.05, np.exp(-(t - dur - 0.05) * 12), 1.0)
    return out * vel * 0.6


def uke(f, dur, vel=1.0):
    return karplus(f, dur, vel, bright=0.55, decay=0.994)


def harp(f, dur, vel=1.0):
    return karplus(f, max(dur, 1.2), vel, bright=0.4, decay=0.998)


def pizz(f, dur, vel=1.0):
    return karplus(f, 0.15, vel, bright=0.3, decay=0.985, length=0.45) * 1.3


def strings(f, dur, vel=1.0):
    """弦楽器のパッド：少しずつ音程をずらしたノコギリ波を重ね、ゆっくり立ち上がる"""
    rel = 0.6
    n = int((dur + rel) * SR)
    t = _t(n)
    x = np.zeros(n)
    vib = 1 + 0.003 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(t / 0.6, 1)
    for det in (-0.006, 0.0, 0.007):
        ph = 2 * np.pi * f * (1 + det) * np.cumsum(vib) / SR
        for k in range(1, 10):
            if f * k > 9000:
                break
            x += np.sin(k * ph) / k * (0.85 ** k)
    env = _adsr(n, min(0.35, dur * 0.4), 0.5, 0.85, rel, dur)
    return x * env * vel * 0.12


def pad(f, dur, vel=1.0):
    """やわらかいパッド（ほっこり系の伴奏）"""
    rel = 0.9
    n = int((dur + rel) * SR)
    t = _t(n)
    x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.003 * t)
         + 0.15 * np.sin(2 * np.pi * f * 3.01 * t) + 0.5 * np.sin(2 * np.pi * f * 0.998 * t))
    return x * _adsr(n, min(0.6, dur * 0.5), 0.8, 0.8, rel, dur) * vel * 0.16


def flute(f, dur, vel=1.0):
    rel = 0.12
    n = int((dur + rel) * SR)
    t = _t(n)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.0 * t) * np.clip((t - 0.25) / 0.3, 0, 1)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    x = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    noise = np.random.default_rng(int(f)).standard_normal(n)
    sos = signal.butter(2, [f * 0.8 / (SR / 2), min(0.95, f * 3 / (SR / 2))], "band", output="sos")
    breath = signal.sosfilt(sos, noise) * 0.12
    return (x + breath) * _adsr(n, 0.07, 0.3, 0.85, rel, dur) * vel * 0.32


def clarinet(f, dur, vel=1.0):
    rel = 0.08
    n = int((dur + rel) * SR)
    t = _t(n)
    x = _partials(f, n, [(1, 1.0), (3, 0.45), (5, 0.25), (7, 0.12), (9, 0.06), (2, 0.06)])
    return x * _adsr(n, 0.04, 0.2, 0.8, rel, dur) * vel * 0.28


def bassoon(f, dur, vel=1.0):
    """とぼけた低音のスタッカート（あたふた・コミカル用）"""
    d = min(dur, 0.22)
    n = int((d + 0.06) * SR)
    x = _partials(f, n, [(1, 1.0), (2, 0.7), (3, 0.5), (4, 0.3), (5, 0.2), (6, 0.1)])
    return x * _adsr(n, 0.015, 0.1, 0.6, 0.05, d) * vel * 0.3


def bass(f, dur, vel=1.0):
    n = int((dur + 0.15) * SR)
    t = _t(n)
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    return x * _adsr(n, 0.01, 0.4, 0.5, 0.12, dur) * vel * 0.5


INSTRUMENTS = dict(piano=piano, music_box=music_box, glock=glock, celesta=celesta, marimba=marimba,
                   uke=uke, harp=harp, pizz=pizz, strings=strings, pad=pad, flute=flute,
                   clarinet=clarinet, bassoon=bassoon, bass=bass)


# ---- 打楽器
def kick(vel=1.0):
    n = int(0.35 * SR)
    t = _t(n)
    f = 45 + 80 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * vel * 0.7


def _noise_hit(n, lo, hi, dec, seed):
    noise = np.random.default_rng(seed).standard_normal(n)
    sos = signal.butter(2, [lo / (SR / 2), min(0.98, hi / (SR / 2))], "band", output="sos")
    return signal.sosfilt(sos, noise) * np.exp(-_t(n) * dec)


def shaker(vel=1.0):
    n = int(0.09 * SR)
    t = _t(n)
    return _noise_hit(n, 5000, 14000, 45, 1) * np.minimum(t / 0.01, 1) * vel * 0.35


def clap(vel=1.0):
    n = int(0.25 * SR)
    x = _noise_hit(n, 900, 4000, 22, 2)
    t = _t(n)
    x *= 1 + 0.8 * (np.sin(2 * np.pi * 90 * t) > 0.6) * np.exp(-t * 60)
    return x * vel * 0.5


def snare(vel=1.0):
    n = int(0.22 * SR)
    t = _t(n)
    return (_noise_hit(n, 1500, 8000, 24, 3) * 0.8 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.5) * vel * 0.45


def woodblock(vel=1.0, f=880):
    n = int(0.12 * SR)
    t = _t(n)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.7 * t)) * np.exp(-t * 55) * vel * 0.35


def snap(vel=1.0):
    n = int(0.08 * SR)
    return _noise_hit(n, 2000, 7000, 70, 4) * vel * 0.6


DRUMS = dict(kick=kick, shaker=shaker, clap=clap, snare=snare, wood=woodblock, snap=snap)


# ---------------------------------------------------------------- 音楽理論

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}
PENTA = {"major": [0, 1, 2, 4, 5], "minor": [0, 2, 3, 4, 6]}   # 音階の何番目を使うか


def chord_notes(tonic, scale, degree, seventh=False, harmonic=False):
    """degree は 1〜7（I〜VII）。音階の上に3度ずつ積んだ和音（MIDI番号）"""
    sc = SCALES[scale]
    idx = [degree - 1, degree + 1, degree + 3] + ([degree + 5] if seventh else [])
    out = []
    for i in idx:
        o, k = divmod(i, 7)
        semi = sc[k] + 12 * o
        if harmonic and scale == "minor" and k == 6:
            semi += 1          # 和声的短音階：Vの和音を明るく（導音）
        out.append(tonic + semi)
    return out


def scale_notes(tonic, scale, lo, hi, penta=False):
    sc = SCALES[scale]
    use = [sc[i] for i in PENTA["major" if scale in ("major", "lydian") else "minor"]] if penta else sc
    out = []
    for o in range(-3, 4):
        for s in use:
            m = tonic + 12 * o + s
            if lo <= m <= hi:
                out.append(m)
    return sorted(out)


# ---------------------------------------------------------------- 曲調（プリセット）

MOODS = {
    "snow": dict(
        name="雪のオルゴール", desc="しんしんと雪が降る夜。オルゴールだけの静かな曲",
        bpm=66, meter=3, tonic=72, scale="major", prog=[1, 6, 4, 5, 1, 4, 5, 1], penta=True,
        melody=("music_box", "waltz", 0, 0.9, 0.6), reverb=0.9,
        parts=[("music_box", "arp3", -12, 0.35, 0.35), ("pad", "hold", -24, 0.25, 0.5)], drums=None),
    "romance": dict(
        name="夕焼けロマンス", desc="ピアノの分散和音と弦楽器、フルートの旋律。デートや告白に",
        bpm=72, meter=4, tonic=65, scale="major", prog=[1, 5, 6, 3, 4, 1, 4, 5], seventh=True,
        melody=("flute", "long", 12, 0.8, 0.55), reverb=0.7,
        parts=[("piano", "arp8", -12, 0.5, 0.4), ("strings", "hold", -12, 0.55, 0.6), ("bass", "root", -24, 0.5, 0.5)],
        drums=None),
    "sunny": dict(
        name="ぽかぽか晴れの日", desc="ウクレレと鉄琴の明るい曲。れんれんくんのテーマに",
        bpm=116, meter=4, tonic=67, scale="major", prog=[1, 4, 5, 1, 6, 4, 5, 1],
        melody=("glock", "mid", 12, 0.8, 0.6), reverb=0.35,
        parts=[("uke", "strum", -12, 0.55, 0.4), ("bass", "root5", -24, 0.6, 0.5)],
        drums=dict(kick=[0, 2], clap=[1, 3], shaker="8th")),
    "kitchen": dict(
        name="あいあいちゃんのキッチン", desc="マリンバとチェレスタのかわいい曲。料理や家事のシーンに",
        bpm=104, meter=4, tonic=62, scale="major", prog=[1, 6, 2, 5, 1, 6, 4, 5], seventh=True,
        melody=("marimba", "mid", 12, 0.9, 0.55), reverb=0.4,
        parts=[("celesta", "arp8", 0, 0.35, 0.35), ("pizz", "root5", -24, 0.8, 0.5)],
        drums=dict(wood=[0.5, 2.5], shaker="8th")),
    "mischief": dict(
        name="ララちゃんのいたずら", desc="ピチカートとクラリネット、指パッチン。ちょっと悪だくみ",
        bpm=96, meter=4, tonic=62, scale="minor", prog=[1, 4, 5, 1, 6, 4, 5, 1], harmonic=True, swing=0.62,
        melody=("clarinet", "mid", 0, 0.85, 0.6), reverb=0.4,
        parts=[("pizz", "oompah", -12, 0.7, 0.4), ("bass", "root", -24, 0.6, 0.5)],
        drums=dict(snap=[1, 3])),
    "healing": dict(
        name="こころんくんのひなたぼっこ", desc="やわらかいパッドとピアノのゆったりした曲。癒しのシーンに",
        bpm=60, meter=4, tonic=63, scale="lydian", prog=[1, 2, 1, 2, 6, 4, 1, 5], seventh=True,
        melody=("piano", "sparse", 12, 0.7, 0.55), reverb=0.85,
        parts=[("pad", "hold", -12, 0.7, 0.5), ("music_box", "sparkle", 12, 0.2, 0.7)], drums=None),
    "flustered": dict(
        name="あたふた大さわぎ", desc="ファゴットのスタッカートと木魚。あわてる・照れるシーンに",
        bpm=140, meter=4, tonic=60, scale="major", prog=[1, 5, 1, 5, 4, 1, 5, 1],
        melody=("bassoon", "busy", 0, 0.9, 0.5), reverb=0.25,
        parts=[("pizz", "oompah", -12, 0.6, 0.45), ("bass", "root5", -24, 0.6, 0.5)],
        drums=dict(kick=[0, 2], wood=[1, 3, 3.5])),
    "lullaby": dict(
        name="おやすみの子守唄", desc="3拍子のゆったりした子守唄。お昼寝・夜のシーンに",
        bpm=63, meter=3, tonic=69, scale="major", prog=[1, 4, 1, 5, 6, 4, 5, 1],
        melody=("music_box", "waltz", 0, 0.8, 0.55), reverb=0.85,
        parts=[("harp", "waltz", -12, 0.45, 0.4), ("pad", "hold", -24, 0.35, 0.5)], drums=None),
    "march": dict(
        name="わくわくおでかけ", desc="鉄琴とフルートのマーチ。おでかけ・冒険のはじまりに",
        bpm=120, meter=4, tonic=70, scale="major", prog=[1, 4, 1, 5, 1, 4, 5, 1],
        melody=("flute", "mid", 0, 0.8, 0.55), reverb=0.35,
        parts=[("glock", "melody_oct", 12, 0.35, 0.65), ("piano", "oompah", -12, 0.5, 0.4),
               ("bass", "root5", -24, 0.6, 0.5)],
        drums=dict(kick=[0, 2], snare=[1, 3], shaker="8th")),
    "rain": dict(
        name="雨の日のさみしさ", desc="短調のピアノ。けんか・さみしい・切ないシーンに",
        bpm=64, meter=4, tonic=69, scale="minor", prog=[1, 6, 3, 7, 1, 4, 5, 1], harmonic=True,
        melody=("piano", "long", 12, 0.8, 0.55), reverb=0.8,
        parts=[("piano", "arp8", -12, 0.4, 0.4), ("strings", "hold", -24, 0.35, 0.55)], drums=None),
}

RHYTHMS = {
    "long": [[2, 2], [3, 1], [4], [1, 1, 2], [2, 1, 1]],
    "mid": [[1, 1, 1, 1], [1.5, 0.5, 1, 1], [2, 1, 1], [1, 1, 2], [0.5, 0.5, 1, 2]],
    "busy": [[0.5] * 8, [1, 0.5, 0.5, 1, 1], [0.5, 0.5, 1, 0.5, 0.5, 1], [0.5, 0.5, 0.5, 0.5, 2]],
    "sparse": [[4], [2, 2], [3, 1], [-1, 1, 2]],
    "waltz": [[2, 1], [1, 1, 1], [3], [1.5, 0.5, 1]],
}


# ---------------------------------------------------------------- 作曲

def _melody(m, rng, bars):
    """8小節の旋律：前半2小節の動機をくり返し・変形して、最後は主音で終わる。"""
    tonic, scale, meter = m["tonic"], m["scale"], m["meter"]
    inst, style, octv, vel, pan = m["melody"]
    center = tonic + octv
    pool = scale_notes(tonic, scale, center - 5, center + 14, m.get("penta", False))
    pats = [p for p in RHYTHMS[style] if abs(sum(abs(x) for x in p) - meter) < 1e-6] or [[meter]]

    def chord_pcs(bar):
        return {n % 12 for n in chord_notes(tonic, scale, m["prog"][bar % len(m["prog"])],
                                            m.get("seventh", False), m.get("harmonic", False))}

    ARC = [1, 2, 3, 4, 3, 2, 1, 0]       # 旋律の山：前半で上がって、最後は主音へ下りる
    home = min(range(len(pool)), key=lambda i: abs(pool[i] - center))

    def gen_bar(bar, prev, contour=None, rhythm=None):
        rhythm = rhythm or pats[rng.integers(len(pats))]
        notes, beat, k = [], 0.0, 0
        pcs = chord_pcs(bar)
        target = home + ARC[bar % 8]
        same = 0
        for d in rhythm:
            if d < 0:
                beat += -d
                continue
            strong = beat == 0 or d >= 1.5 or (meter == 4 and beat == 2)
            pi = pool.index(prev) if prev in pool else home
            if contour is not None and k < len(contour) and k > 0:
                ci = pi + contour[k]                      # 動機の形をなぞる
            else:
                up = 1 if target > pi else -1 if target < pi else rng.choice([-1, 1])
                direction = up if rng.random() < 0.7 else -up
                ci = pi + direction * int(rng.choice([1, 1, 1, 2, 2, 3]))
            ci = int(np.clip(ci, 0, len(pool) - 1))
            if strong:   # 強拍は近くの和音の音へ（同じ音の連続は避ける）
                cands = [i for i in range(len(pool)) if pool[i] % 12 in pcs and abs(i - ci) <= 2]
                if cands:
                    fresh = [i for i in cands if i != pi] or cands
                    ci = min(fresh, key=lambda i: abs(i - ci) + 0.3 * rng.random())
            if ci == pi:
                same += 1
                if same >= 2:      # 3回以上同じ音が続かないように
                    ci = int(np.clip(pi + (1 if target >= pi else -1), 0, len(pool) - 1))
                    same = 0
            else:
                same = 0
            notes.append((bar * meter + beat, d, pool[ci]))
            prev = pool[ci]
            beat += d
            k += 1
        return notes, prev, rhythm

    out = []
    prev = min(pool, key=lambda n: abs(n - center))
    # 動機A（2小節）
    a1, prev, r1 = gen_bar(0, prev)
    a2, prev, r2 = gen_bar(1, prev)
    motif = [a1, a2]
    out += a1 + a2
    contours = []
    for bar_notes in motif:
        idxs = [pool.index(n[2]) for n in bar_notes]
        contours.append([0] + [b - a for a, b in zip(idxs, idxs[1:])])
    for b in range(2, bars):
        pos = b % 8
        if pos in (2, 3, 4, 5):  # 動機を別の和音の上でくり返す
            src = (pos - 2) % 2
            r = [n[1] for n in motif[src]]
            notes, prev, _ = gen_bar(b, prev, contour=contours[src], rhythm=r)
        elif pos == 7:           # 終わりは主音をのばす
            tn = min([n for n in pool if n % 12 == tonic % 12], key=lambda n: abs(n - prev))
            half = meter - (2 if meter == 4 else 1)
            notes = [(b * meter, half, prev), (b * meter + half, meter - half, tn)] if half > 0 else [(b * meter, meter, tn)]
            prev = tn
        else:
            notes, prev, _ = gen_bar(b, prev)
        out += notes
    return [(s, d, n, inst, vel, pan) for s, d, n in out]


def _accomp(m, rng, bars):
    tonic, scale, meter = m["tonic"], m["scale"], m["meter"]
    events = []
    for inst, pat, octv, vel, pan in m["parts"]:
        for b in range(bars):
            deg = m["prog"][b % len(m["prog"])]
            ch = chord_notes(tonic + octv, scale, deg, m.get("seventh", False), m.get("harmonic", False))
            root = ch[0]
            t0 = b * meter
            if pat == "hold":
                for n in ch[:3]:
                    events.append((t0, meter, n, inst, vel, pan))
            elif pat in ("arp8", "arp3"):
                seq = ch + [ch[1] + 12, ch[0] + 12] if pat == "arp8" else ch
                step = 0.5 if pat == "arp8" else 1.0
                k, beat = 0, 0.0
                order = list(range(len(seq))) + list(range(len(seq) - 2, 0, -1))
                while beat < meter - 1e-6:
                    n = seq[order[k % len(order)]]
                    events.append((t0 + beat, step * 1.8, n, inst, vel * (1.0 if beat == 0 else 0.8), pan))
                    beat += step
                    k += 1
            elif pat == "strum":
                for beat, v, down in ((0, 1.0, 1), (1, 0.7, 1), (1.5, 0.6, 0), (2.5, 0.6, 0), (3, 0.8, 1), (3.5, 0.6, 0)):
                    if beat >= meter:
                        continue
                    notes = ch[:3] + [ch[0] + 12]
                    notes = notes if down else notes[::-1]
                    for j, n in enumerate(notes):
                        events.append((t0 + beat + j * 0.03, 0.45, n, inst, vel * v * 0.8, pan + 0.05 * (j - 1.5)))
            elif pat == "root":
                events.append((t0, meter * 0.95, root, inst, vel, pan))
            elif pat == "root5":
                events.append((t0, meter / 2 * 0.9, root, inst, vel, pan))
                events.append((t0 + meter / 2, meter / 2 * 0.9, ch[2] - 12 if ch[2] - 12 > root else ch[2], inst, vel * 0.85, pan))
            elif pat == "oompah":
                for beat in range(meter):
                    if beat % 2 == 0:
                        events.append((t0 + beat, 0.4, root - 12 if beat == 0 else ch[2] - 12, inst, vel, pan))
                    else:
                        for n in ch[1:3]:
                            events.append((t0 + beat, 0.3, n, inst, vel * 0.7, pan))
            elif pat == "waltz":
                events.append((t0, 0.9, root - 12, inst, vel, pan))
                for beat in (1, 2):
                    for n in ch[1:3]:
                        events.append((t0 + beat, 0.8, n, inst, vel * 0.6, pan))
            elif pat == "sparkle":
                if b % 2 == 1:
                    for j, n in enumerate((ch[2], ch[0] + 12, ch[1] + 12)):
                        events.append((t0 + meter - 1 + j * 0.33, 0.5, n, inst, vel, pan))
            elif pat == "melody_oct":
                pass   # 旋律をオクターブ上で重ねる（compose で処理）
    return events


def _drums(m, bars):
    ev = []
    d = m.get("drums")
    if not d:
        return ev
    meter = m["meter"]
    for b in range(bars):
        for name, beats in d.items():
            if beats == "8th":
                beats = [i * 0.5 for i in range(meter * 2)]
            for bt in beats:
                if bt < meter:
                    v = 1.0 if bt == int(bt) else 0.6
                    ev.append((b * meter + bt, name, v))
    return ev


def _reverb(x, amount, seed=5):
    if amount <= 0:
        return x
    n = int((1.0 + 2.0 * amount) * SR)
    t = _t(n)
    rng = np.random.default_rng(seed)
    out = np.zeros_like(x)
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t * (4.5 - 2.0 * amount))
        ir[:int(0.012 * SR)] = 0
        out[:, ch] = signal.fftconvolve(x[:, ch], ir)[:len(x)]
    out *= 0.035 * amount
    return x + out


def compose(mood, seconds, seed=0, start_delay=0.0):
    """mood の曲を seconds 秒ぶん作曲・演奏する。seed を変えると別の旋律になる。"""
    m = MOODS[mood]
    rng = np.random.default_rng(seed * 7919 + sum(map(ord, mood)))
    spb = 60.0 / m["bpm"]
    bar_s = spb * m["meter"]
    play = max(seconds - start_delay - 1.5, bar_s)
    bars = max(2, int(play / bar_s))
    bars8 = max(8, int(math.ceil(bars / 8)) * 8)
    mel = _melody(m, rng, bars8)
    # 2周目以降は旋律を作り直して変化をつける（伴奏は同じ進行）
    if bars > 8:
        for loop in range(1, bars8 // 8):
            extra = _melody(m, np.random.default_rng(seed * 31 + loop), 8)
            mel = [e for e in mel if e[0] < loop * 8 * m["meter"]] + \
                  [(s + loop * 8 * m["meter"], *rest) for s, *rest in extra] + \
                  [e for e in mel if e[0] >= (loop + 1) * 8 * m["meter"]]
    acc = _accomp(m, rng, bars8)
    if any(p[1] == "melody_oct" for p in m["parts"]):
        inst, _, octv, vel, pan = next(p for p in m["parts"] if p[1] == "melody_oct")
        acc += [(s, d, n + octv, inst, vel, pan) for s, d, n, *_ in mel]
    drums = _drums(m, bars8)

    n = int(seconds * SR)
    out = np.zeros((n + 4 * SR, 2))
    swing = m.get("swing", 0.5)

    def when(beat):
        b, frac = divmod(beat, 1.0)
        if abs(frac - 0.5) < 1e-6:
            frac = swing          # スウィング（裏拍を少し遅らせる）
        return start_delay + (b + frac) * spb

    end_beat = bars * m["meter"]

    def put(x, t, pan):
        a = max(0, int(t * SR))
        if a >= len(out):
            return
        e = min(a + len(x), len(out))
        out[a:e, 0] += x[:e - a] * math.cos(pan * math.pi / 2)
        out[a:e, 1] += x[:e - a] * math.sin(pan * math.pi / 2)

    hum = np.random.default_rng(seed + 99)
    for s, d, note, inst, vel, pan in mel + acc:
        if s >= end_beat:
            continue
        v = vel * (0.9 + 0.2 * hum.random())        # 人が弾いたような強弱のゆらぎ
        x = INSTRUMENTS[inst](midi_hz(note), d * spb, v)
        put(x, when(s) + hum.normal(0, 0.004), pan)
    for s, name, v in drums:
        if s >= end_beat:
            continue
        put(DRUMS[name](v * (0.9 + 0.2 * hum.random())), when(s), 0.5 + 0.15 * (sum(map(ord, name)) % 3 - 1))
    # 最後に主和音をひとつ
    last = chord_notes(m["tonic"] - 12, m["scale"], 1)
    inst = m["melody"][0] if m["melody"][0] not in ("bassoon",) else "pizz"
    for note in last + [last[0] + 12]:
        put(INSTRUMENTS[inst](midi_hz(note), bar_s, 0.6), when(end_beat), 0.5)
    out = _reverb(out, m["reverb"])
    out = out[:n]
    k = int(0.05 * SR)
    out[:k] *= np.linspace(0, 1, k)[:, None]
    out[-int(1.0 * SR):] *= np.linspace(1, 0, int(1.0 * SR))[:, None]
    return out / (np.max(np.abs(out)) + 1e-9) * 0.8


def demo(dirpath, seconds=14.0):
    os.makedirs(dirpath, exist_ok=True)
    paths = []
    for i, mood in enumerate(MOODS):
        x = compose(mood, seconds, seed=1)
        p = os.path.join(dirpath, f"{i + 1:02d}_{mood}.wav")
        wavfile.write(p, SR, (x * 32767).astype(np.int16))
        paths.append(p)
        print(f"  {p}  {MOODS[mood]['name']}：{MOODS[mood]['desc']}")
    return paths


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        demo(os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "music"))
    else:
        print(__doc__)
        for k, v in MOODS.items():
            print(f"  {k:10s} {v['name']}：{v['desc']}")
