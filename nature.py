"""自然の描写：木（幹・枝・葉のかたまり）、紅葉、桜、冬の枯れ木と枝の雪、雨（雨すじ・しぶき・水たまり）、風。

Look の設定で使い分ける:
  tree_kind     "broadleaf"(広葉樹) / "momiji"(紅葉) / "sakura"(桜) / "bare"(冬の枯れ木)
                ※ None のときは従来の木（針葉樹 or 公園の丸い木）
  particle_kind "snow"(雪) / "petal"(桜の花びら) / "leaf"(落ち葉) / "rain"(雨) / "none"
  wind          風の強さ 0〜1（木が揺れる・草が波打つ・舞うものが流される）
  wind_dir      風の向き (x, z)
  rain          雨の強さ 0〜1（地面が濡れる・水たまり・波紋・しぶき）
  litter        地面に積もるもの "momiji" / "sakura" / None
"""
import math

import numpy as np

F = np.float32


def hash2(ix, iz, seed):
    v = np.sin(ix * 127.1 + iz * 311.7 + seed * 74.7) * 43758.5453
    return v - np.floor(v)


def _ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def capsule(q, a, b, ra, rb):
    """a→b の、太さが ra→rb に細くなる枝（a, b, ra, rb は点ごとの配列でもよい）"""
    pa = q - a
    ba = b - a
    h = np.clip((pa * ba).sum(-1) / np.maximum((ba * ba).sum(-1), 1e-9), 0, 1)
    return np.linalg.norm(pa - ba * h[:, None], axis=-1) - (ra + (rb - ra) * h)


def wind_vec(look):
    wx, wz = getattr(look, "wind_dir", (1.0, 0.3))
    n = math.hypot(wx, wz) or 1.0
    return wx / n, wz / n


NATURE_KINDS = ("broadleaf", "momiji", "sakura", "bare")


# ---------------------------------------------------------------- 木

def _cells(p, look):
    cell = 4.5 if look.park else 5.0
    clear = 3.0 if look.park else 2.8
    ix = np.floor(p[:, 0] / cell)
    iz = np.floor(p[:, 2] / cell)
    cx = (ix + 0.5) * cell + (hash2(ix, iz, 1) - 0.5) * cell * 0.36
    cz = (iz + 0.5) * cell + (hash2(ix, iz, 2) - 0.5) * cell * 0.36
    size = 0.85 + 0.45 * hash2(ix, iz, 3)
    empty = (np.abs(cx) < clear) | (hash2(ix, iz, 4) < 0.18)
    edge = 0.5 * cell - np.maximum(np.abs(p[:, 0] - (ix + 0.5) * cell), np.abs(p[:, 2] - (iz + 0.5) * cell)) + 0.6
    return ix, iz, cx, cz, size, empty, edge


def _sway(look, t, ix, iz, s, y):
    """風で木がしなる量（高いところほど大きく）"""
    w = getattr(look, "wind", 0.0)
    ph = hash2(ix, iz, 5) * 6.28
    amt = w * s * (0.07 + 0.05 * np.sin(t * 1.3 + ph) + 0.025 * np.sin(t * 3.7 + ph * 2))
    k = np.clip(y / (2.4 * s), 0, 1.3) ** 2
    return amt * k


def _branches(kind, ix, iz, s):
    """枝の線分リスト [(a, b, ra, rb)]（a, b は (N,3)）。木ごとに乱数で形を変える。"""
    n = len(s)
    z0 = np.zeros(n, F)
    segs = []
    spread = {"sakura": 1.15, "bare": 1.0}.get(kind, 0.95)
    top = {"sakura": 1.7, "bare": 2.05}.get(kind, 1.85)
    trunk_h = {"sakura": 1.1, "bare": 1.45}.get(kind, 1.35)
    lean = (hash2(ix, iz, 6) - 0.5) * 0.25 * s
    trunk_top = np.stack([lean, trunk_h * s, z0], -1)
    segs.append((np.stack([z0, z0, z0], -1), trunk_top, 0.17 * s, 0.10 * s))
    base = hash2(ix, iz, 7) * 6.28
    ends = []
    for k in range(4):
        az = base + k * math.pi / 2 + (hash2(ix, iz, 20 + k) - 0.5) * 0.7
        hk = hash2(ix, iz, 30 + k)
        a = np.stack([lean * (0.7 + 0.08 * k), (trunk_h - 0.35 + 0.1 * k) * s, z0], -1)
        b = np.stack([np.cos(az) * spread * s * (0.8 + 0.3 * hk), (top + 0.3 * hk) * s, np.sin(az) * spread * s * (0.8 + 0.3 * hk)], -1)
        segs.append((a, b, 0.075 * s, 0.032 * s))
        ends.append(b)
        # 小枝：枝の途中から外側上向きへ
        mid = a + (b - a) * 0.55
        az2 = az + 0.9 * (1 if k % 2 else -1)
        c = mid + np.stack([np.cos(az2) * 0.5 * s, 0.38 * s, np.sin(az2) * 0.5 * s], -1)
        segs.append((mid, c, 0.04 * s, 0.016 * s))
        ends.append(c)
        if kind == "bare":   # 冬の木は細い枝先まで見える
            for j, (da, up) in enumerate(((0.5, 0.3), (-0.6, 0.38))):
                tw = b + np.stack([np.cos(az + da) * 0.38 * s, up * s, np.sin(az + da) * 0.38 * s], -1)
                segs.append((b - (b - a) * 0.1, tw, 0.022 * s, 0.008 * s))
            tw = c + np.stack([np.cos(az2 + 0.4) * 0.28 * s, 0.25 * s, np.sin(az2 + 0.4) * 0.28 * s], -1)
            segs.append((c - (c - mid) * 0.1, tw, 0.014 * s, 0.006 * s))
    leader = np.stack([lean * 0.6, (top + 0.45) * s, z0 + 0.05 * s], -1)
    segs.append((trunk_top - np.stack([z0, 0.2 * s, z0], -1), leader, 0.08 * s, 0.03 * s))
    ends.append(leader)
    return segs, ends


def sd_nature_trees(p, look, t):
    """(葉, 幹と枝) の距離"""
    kind = look.tree_kind
    ix, iz, cx, cz, size, empty, edge = _cells(p, look)
    y = p[:, 1]
    lx, lz = p[:, 0] - cx, p[:, 2] - cz
    sw = _sway(look, t, ix, iz, size, y)
    wx, wz = wind_vec(look)
    lx = lx - wx * sw
    lz = lz - wz * sw
    bound = np.sqrt(lx * lx + (y - 1.5 * size) ** 2 + lz * lz) - 2.45 * size
    leaves = np.where(empty, 1e3, np.maximum(bound, 0.05)).astype(F)
    trunk = np.full(len(p), 1e3, F)
    near = (~empty) & (bound < 0.5)
    if near.any():
        q = np.stack([lx[near], y[near], lz[near]], -1).astype(F)
        s = size[near]
        segs, ends = _branches(kind, ix[near], iz[near], s)
        d = np.full(len(q), 1e3, F)
        for a, b, ra, rb in segs:
            d = np.minimum(d, capsule(q, a, b, ra, rb))
        trunk[near] = d
        if kind != "bare":
            fl = 0.85 if kind == "sakura" else 1.0
            ph = hash2(ix[near], iz[near], 8) * 6.28
            spheres = [(np.stack([0 * s, 1.95 * s, 0 * s], -1), 0.85 * s)] + \
                      [(e + np.stack([0 * s, 0.12 * s, 0 * s], -1), (0.62 if j < 8 else 0.7) * s * (0.85 + 0.3 * hash2(ix[near], iz[near], 40 + j)))
                       for j, e in enumerate(ends)]
            dl = None
            for c, r in spheres:
                v = (q - c) * np.array((1, 1 / fl, 1), F)
                dd = np.linalg.norm(v, axis=-1) - r
                dl = dd if dl is None else smin(dl, dd, 0.3 * s)
            # 葉のかたまりのデコボコ（2段階）。風で葉がざわめく
            wv = getattr(look, "wind", 0.0)
            amp = 0.1 if kind == "sakura" else 0.075
            X, Y, Z = q[:, 0] / s, q[:, 1] / s, q[:, 2] / s
            bump = s * (amp * (np.sin(X * 7 + Y * 4 + ph) + np.sin(Y * 8 - Z * 5 + ph * 1.3) + np.sin(Z * 7 + X * 3 - Y * 2)) / 3
                        + 0.03 * (np.sin(X * 19 + Y * 11 + t * 3 * wv) + np.sin(Y * 21 - Z * 13) + np.sin(Z * 17 + X * 9 + t * 2 * wv)) / 3)
            leaves[near] = (dl + bump) * 0.7
        else:
            leaves[near] = 1e3
    leaves = np.minimum(leaves, np.maximum(edge, 0.25))
    trunk = np.where(empty, 1e3, trunk)
    trunk = np.minimum(trunk, np.maximum(edge, 0.25))
    return leaves, trunk


MOMIJI = np.array([(0.80, 0.12, 0.06), (0.64, 0.07, 0.07), (0.93, 0.42, 0.08), (0.96, 0.74, 0.18)], F)


def tree_albedo(p, n, is_leaf, look, t):
    """木の色。葉は木ごと・場所ごとに色を変え、葉と葉のすき間を少し暗くする。"""
    kind = look.tree_kind
    ix, iz, cx, cz, size, _, _ = _cells(p, look)
    hv = hash2(ix, iz, 9)
    y = p[:, 1]
    col = np.zeros((len(p), 3), F)
    lo = 0.5 + 0.5 * np.sin(p[:, 0] * 2.1 + y * 1.7) * np.sin(p[:, 2] * 1.9 + hv * 6)   # 大きなムラ
    if kind == "broadleaf":
        a = np.array((0.16, 0.40, 0.12), F)
        b = np.array((0.38, 0.58, 0.16), F)
        leaf = a + (b - a) * (0.35 * hv + 0.65 * lo)[:, None]
    elif kind == "momiji":
        # 木ごとに「真っ赤」〜「黄色っぽい」を決め、外側・上ほど赤く
        r = (y - 1.3 * size) / (1.2 * size) + 0.5 * (hv - 0.5) + 0.4 * (lo - 0.5)
        r = np.clip(r, 0, 1)
        k = np.clip(3 - r * 3.2, 0, 2.999)
        i0 = np.floor(k).astype(int)
        fr = (k - i0)[:, None]
        pal = MOMIJI[[0, 2, 3, 3]]
        leaf = pal[i0] * (1 - fr) + pal[np.minimum(i0 + 1, 3)] * fr
        leaf = np.where((hv > 0.8)[:, None], MOMIJI[1] * 0.9 + leaf * 0.1, leaf)
    elif kind == "sakura":
        a = np.array((1.0, 0.84, 0.86), F)
        b = np.array((0.97, 0.56, 0.66), F)
        leaf = a + (b - a) * lo[:, None] * 0.7
        dots = (np.sin(p[:, 0] * 31 + y * 17) + np.sin(y * 29 - p[:, 2] * 19) + np.sin(p[:, 2] * 33 + p[:, 0] * 13)) / 3
        leaf = np.where((dots > 0.55)[:, None], np.array((1.0, 0.95, 0.95), F), leaf)   # 白っぽい花
    else:
        leaf = np.tile(np.array(look.tree_col, F), (len(p), 1))
    # 葉と葉のすき間の影・上向きの面は明るく
    gap = (np.sin(p[:, 0] * 23 + y * 13) + np.sin(y * 21 - p[:, 2] * 15) + np.sin(p[:, 2] * 25 + p[:, 0] * 11)) / 3
    leaf = leaf * (0.8 + 0.2 * _ss(-0.5, 0.5, gap))[:, None] * (0.88 + 0.18 * np.clip(n[:, 1], 0, 1))[:, None]
    # 幹・枝：樹皮のすじ
    ang = np.arctan2(p[:, 2] - cz, p[:, 0] - cx)
    if kind == "sakura":
        bark = np.array((0.30, 0.21, 0.21), F) * (0.85 + 0.15 * np.sign(np.sin(y * 55)))[:, None]   # 横じま
    else:
        stripe = np.sin(ang * 14 + y * 2.5 + np.sin(y * 7) * 0.8)
        bark = np.array((0.33, 0.24, 0.17), F) * (0.8 + 0.2 * stripe)[:, None]
    col[:] = np.where(is_leaf[:, None], leaf, bark)
    if look.snowy:   # 枝や葉の上に雪が積もる
        cover = n[:, 1] - 0.35 - 0.2 * np.sin(p[:, 0] * 13 + y * 11) * np.sin(p[:, 2] * 12)
        col = np.where((cover > 0)[:, None], np.array((0.92, 0.94, 0.98), F), col)
    return col


# ---------------------------------------------------------------- 地面

def puddle_mask(p):
    v = np.sin(p[:, 0] * 0.9 + 1.3) * np.sin(p[:, 2] * 0.7 + 0.4) + 0.5 * np.sin(p[:, 0] * 2.3 + p[:, 2] * 1.7)
    return _ss(0.85, 1.05, v)


LITTER = {
    "momiji": (np.array([(0.82, 0.14, 0.06), (0.93, 0.44, 0.08), (0.96, 0.74, 0.2), (0.6, 0.1, 0.07), (0.7, 0.42, 0.18)], F), 0.22, 0.5, 0.07),
    "sakura": (np.array([(1.0, 0.82, 0.88), (1.0, 0.92, 0.95), (0.96, 0.7, 0.8)], F), 0.12, 0.55, 0.028),
}


def paint_ground(p, alb, look, t, cam=None):
    """草の細かいムラ・風で草が波打つ明るさの帯・落ち葉や花びら・雨で濡れた暗さ。きらめき（雪）を返す。"""
    glint = None
    if look.snowy and not getattr(look, "rain", 0):
        # 雪の表面のきらめき
        g = hash2(np.floor(p[:, 0] * 60), np.floor(p[:, 2] * 60), 3)
        glint = (g > 0.9975).astype(F) * 1.5
        alb *= (0.96 + 0.04 * np.sin(p[:, 0] * 5.0 + np.sin(p[:, 2] * 3.0)))[:, None]
        return glint
    x, z = p[:, 0], p[:, 2]
    fade = np.exp(-np.linalg.norm(p - np.asarray(cam, F), axis=-1) / 4.0) if cam is not None else 1.0
    fine = (np.sin(x * 37 + z * 11) + np.sin(z * 41 - x * 13)) * 0.03 + 0.025 * np.sin(x * 113 + z * 97)
    grass = 0.92 + fine * fade + 0.05 * np.sin(x * 3.1 + z * 0.7) * np.sin(z * 2.7 - x * 0.9)
    alb *= grass[:, None]
    w = getattr(look, "wind", 0.0)
    if w > 0:
        wx, wz = wind_vec(look)
        wave = np.sin((x * wx + z * wz) * 1.2 - t * (1.5 + 3.0 * w)) * np.sin((x * wz - z * wx) * 0.35 + 0.5)
        alb *= (1 + 0.09 * w * wave)[:, None]
    lit = getattr(look, "litter", None)
    if lit in LITTER:
        pal, cell, prob, r = LITTER[lit]
        ix, iz = np.floor(x / cell), np.floor(z / cell)
        has = hash2(ix, iz, 11) < prob
        cx = (ix + 0.2 + 0.6 * hash2(ix, iz, 12)) * cell
        cz = (iz + 0.2 + 0.6 * hash2(ix, iz, 13)) * cell
        ang = hash2(ix, iz, 14) * 6.28
        dx, dz = x - cx, z - cz
        u = dx * np.cos(ang) + dz * np.sin(ang)
        v = -dx * np.sin(ang) + dz * np.cos(ang)
        if lit == "momiji":   # もみじの手のひら形（5つの切れこみ）
            a = np.arctan2(v, u)
            rr = r * (0.6 + 0.4 * np.abs(np.cos(a * 2.5)))
            inside = np.sqrt(u * u + v * v) < rr
        else:                 # 花びら（細長いだ円）
            inside = (u / r) ** 2 + (v / (r * 0.6)) ** 2 < 1
        m = has & inside
        ci = (hash2(ix, iz, 15) * len(pal)).astype(int) % len(pal)
        alb[m] = pal[ci[m]] * (0.9 + 0.1 * hash2(ix[m], iz[m], 16))[:, None]
    rain = getattr(look, "rain", 0.0)
    if rain > 0:
        alb *= (1 - 0.35 * rain)
    return glint


def rain_ripples(p, n, t, look):
    """水たまりの波紋（雨つぶが落ちた輪が広がる）で法線をゆらす"""
    rain = getattr(look, "rain", 0.0)
    if rain <= 0 or len(p) == 0:
        return n
    cell = 0.45
    out = n.copy()
    for k in range(3):    # 3つずらした格子で波紋を重ねる
        ox = k * 0.17
        ix = np.floor((p[:, 0] + ox) / cell)
        iz = np.floor((p[:, 2] + ox * 1.3) / cell)
        cx = (ix + 0.2 + 0.6 * hash2(ix, iz, 50 + k)) * cell - ox
        cz = (iz + 0.2 + 0.6 * hash2(ix, iz, 60 + k)) * cell - ox * 1.3
        per = 0.7 + 0.5 * hash2(ix, iz, 70 + k)
        age = np.mod(t + hash2(ix, iz, 80 + k) * per, per)
        rad = age * 0.35
        dx, dz = p[:, 0] - cx, p[:, 2] - cz
        d = np.sqrt(dx * dx + dz * dz) + 1e-6
        ring = np.sin((d - rad) * 70) * np.exp(-((d - rad) / 0.025) ** 2) * np.exp(-age * 3.5) * rain
        out[:, 0] += ring * dx / d * 0.35
        out[:, 2] += ring * dz / d * 0.35
    return out / np.linalg.norm(out, axis=-1, keepdims=True)


# ---------------------------------------------------------------- 舞うもの（雪・花びら・落ち葉・雨）

def particles(time_s, ro, look, seed=7):
    """種類ごとのスプライト: dict(pos, size, col, alpha, aspect, angle, streak)"""
    kind = getattr(look, "particle_kind", "snow")
    n = look.snow_amount
    if kind == "none" or n <= 0:
        return []
    rng = np.random.default_rng(seed)
    w = getattr(look, "wind", 0.2)
    wx, wz = wind_vec(look)
    out = []
    if kind == "rain":
        box = np.array([14, 9, 14], F)
        base = rng.random((n, 3), dtype=F) * box
        sp = 7.5 + 2.0 * rng.random(n, dtype=F)
        vel = np.stack([np.full(n, wx * w * 3.0, F), -sp, np.full(n, wz * w * 3.0, F)], -1)
        pos = base + vel * time_s
        origin = ro - box / 2 + np.array([0, 2.5, 0], F)
        pos = np.mod(pos - origin, box) + origin
        lightc = np.clip(np.array(look.sky_top, F) * 0.6 + np.array(look.sun_col, F) * 0.4, 0, 1)
        out.append(dict(pos=pos, size=np.full(n, 0.006, F), col=np.tile(np.clip(lightc * 1.4 + 0.15, 0, 1), (n, 1)),
                        alpha=np.full(n, 0.85, F), streak=vel * (1 / 24)))
        # しぶき：地面で小さく跳ねる
        m = n // 12
        sp_pos = ro + np.stack([(rng.random(m, dtype=F) - 0.5) * 12, np.zeros(m, F), (rng.random(m, dtype=F) - 0.5) * 12], -1)
        sp_pos[:, 1] = 0.01
        per = 0.35 + 0.3 * rng.random(m, dtype=F)
        age = np.mod(time_s + rng.random(m, dtype=F) * per, per)
        live = age < 0.12
        k = age[live] / 0.12
        out.append(dict(pos=sp_pos[live] + np.stack([0 * k, 0.02 * np.sin(k * 3.1), 0 * k], -1),
                        size=(0.012 + 0.03 * k).astype(F), col=np.tile(np.clip(lightc * 1.3, 0, 1), (int(live.sum()), 1)),
                        alpha=(0.55 * (1 - k)).astype(F), aspect=np.full(int(live.sum()), 0.35, F),
                        angle=np.zeros(int(live.sum()), F)))
        return out
    box = np.array([24, 12, 24], F)
    base = rng.random((n, 3), dtype=F) * box
    phase = rng.random(n, dtype=F) * 6.28
    if kind == "snow":
        fall = 0.5 + rng.random(n, dtype=F) * 0.6
        drift = 0.25 + 1.2 * w
        size = 0.01 + 0.026 * rng.random(n, dtype=F) ** 3
        col = np.tile(np.array(look.particle_col, F), (n, 1))
        aspect = np.ones(n, F)
        ang = np.zeros(n, F)
        alpha = np.full(n, 0.9, F)
        sway_amp = 0.3
    else:
        fall = (0.3 + 0.3 * rng.random(n, dtype=F)) if kind == "petal" else (0.45 + 0.35 * rng.random(n, dtype=F))
        drift = (0.4 + 2.2 * w) if kind == "petal" else (0.3 + 1.6 * w)
        sway_amp = 0.35 if kind == "petal" else 0.5
        size = (0.03 + 0.015 * rng.random(n, dtype=F)) if kind == "petal" else (0.045 + 0.025 * rng.random(n, dtype=F))
        spin = (2.0 + 3.0 * rng.random(n, dtype=F)) * np.where(rng.random(n) < 0.5, -1, 1).astype(F)
        aspect = (0.25 + 0.6 * np.abs(np.sin(time_s * spin * 0.8 + phase))).astype(F)   # くるくる回ってひらめく
        ang = (phase + time_s * spin).astype(F)
        if kind == "petal":
            pal = np.array([(1.0, 0.80, 0.87), (1.0, 0.90, 0.94), (0.98, 0.70, 0.80)], F)
        else:
            pal = MOMIJI
        lightc = np.clip(np.array(look.sun_col, F) * 0.75 + np.array(look.sky_top, F) * 0.35, 0, 1.15)
        col = pal[(rng.random(n) * len(pal)).astype(int)] * lightc
        alpha = np.full(n, 0.95, F)
    pos = base.copy()
    pos[:, 1] -= fall * time_s
    pos[:, 0] += sway_amp * np.sin(time_s * 1.1 + phase) + wx * drift * time_s
    pos[:, 2] += sway_amp * np.cos(time_s * 0.8 + phase) + wz * drift * time_s
    if kind != "snow":
        pos[:, 1] += 0.12 * np.sin(time_s * 2.3 + phase * 2)     # ひらひら上下
    origin = ro - box / 2
    pos = np.mod(pos - origin, box) + origin
    out.append(dict(pos=pos, size=size.astype(F), col=col.astype(F), alpha=alpha, aspect=aspect, angle=ang))
    return out


def splat(img, tmap, ro, basis, w, h, look, sprites):
    """スプライトを画面に描く（だ円・回転・雨すじ）。物体の後ろにあるものは描かない。"""
    fwd, right, up, th = basis
    acc_w = np.zeros(w * h, F)
    acc_c = np.zeros((w * h, 3), F)
    for sp in sprites:
        pos = sp["pos"]
        if len(pos) == 0:
            continue
        samples = [(pos, 1.0)]
        if "streak" in sp:   # 雨：動いた分だけ線を引く
            K = 10
            samples = [(pos - sp["streak"] * (k / (K - 1)), 1.0 / K * 3.0) for k in range(K)]
        for P, aw in samples:
            v = P - ro
            z = v @ fwd
            ok = z > 0.15
            if not ok.any():
                continue
            vv, zz = v[ok], z[ok]
            sx = (vv @ right) / (zz * th * w / h)
            sy = (vv @ up) / (zz * th)
            px = (sx + 1) * 0.5 * w
            py = (1 - sy) * 0.5 * h
            size = sp["size"][ok]
            r = size / (zz * th) * 0.5 * h
            near_blur = np.clip(0.8 / zz, 1, 3)               # 手前のものはぼける
            rx = np.clip(r * near_blur, 0.55, 7)
            asp = sp.get("aspect")
            ry = np.clip(rx * (asp[ok] if asp is not None else 1.0), 0.45, 7)
            ang = sp.get("angle")
            ang = ang[ok] if ang is not None else np.zeros(len(px), F)
            dist = np.sqrt((vv * vv).sum(-1))
            fog = np.exp(-dist * look.fog_density * 1.2)
            alpha = sp["alpha"][ok] * aw * fog / near_blur ** 1.2
            col = sp["col"][ok]
            inside = (px > -8) & (px < w + 8) & (py > -8) & (py < h + 8)
            px, py, rx, ry, ang, dist, alpha, col = (a[inside] for a in (px, py, rx, ry, ang, dist, alpha, col))
            if len(px) == 0:
                continue
            ca, sa = np.cos(ang), np.sin(ang)
            rmax = int(math.ceil(max(rx.max(), ry.max()))) + 1
            cx, cy = np.floor(px).astype(int), np.floor(py).astype(int)
            for oy in range(-rmax, rmax + 1):
                for ox in range(-rmax, rmax + 1):
                    X, Y = cx + ox, cy + oy
                    good = (X >= 0) & (X < w) & (Y >= 0) & (Y < h)
                    if not good.any():
                        continue
                    lin = Y[good] * w + X[good]
                    dx = X[good] + 0.5 - px[good]
                    dy = Y[good] + 0.5 - py[good]
                    u = dx * ca[good] + dy * sa[good]
                    q = -dx * sa[good] + dy * ca[good]
                    wgt = np.exp(-(u * u) / rx[good] ** 2 - (q * q) / ry[good] ** 2) * alpha[good]
                    wgt *= dist[good] < tmap[lin]
                    np.add.at(acc_w, lin, wgt)
                    for c in range(3):
                        np.add.at(acc_c[:, c], lin, wgt * col[good, c])
    a = np.clip(acc_w, 0, 1)[:, None]
    mean = acc_c / np.maximum(acc_w, 1e-6)[:, None]
    return img * (1 - a) + mean * a
