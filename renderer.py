"""NumPyだけで動く3Dレンダラー（SDFレイマーチング）。

形はすべて数式（符号付き距離関数）で表現しているので、
モデリングデータも外部テクスチャも不要です。
"""
import math
import numpy as np

from scene import Character, Look
from characters import make_character
import nature

F = np.float32

# マテリアルID
GROUND, BODY, EYE, SCARF, TREE, TRUNK, CHEEK = 1, 2, 3, 4, 5, 6, 7
LAMP_POST, LAMP_GLOW, BENCH = 8, 9, 10
BOX0 = 50   # Look.boxes の i 番目は BOX0 + i
ALBEDO = {
    GROUND: (0.92, 0.94, 0.98),
    BODY: (0.97, 0.93, 0.86),
    EYE: (0.03, 0.03, 0.05),
    SCARF: (0.78, 0.12, 0.12),
    TREE: (0.09, 0.24, 0.17),
    TRUNK: (0.25, 0.16, 0.1),
    CHEEK: (0.98, 0.55, 0.55),
    LAMP_POST: (0.16, 0.17, 0.2),
    LAMP_GLOW: (1.0, 0.9, 0.7),
    BENCH: (0.55, 0.33, 0.18),
}


def norm(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def length(v):
    return np.sqrt(np.sum(v * v, axis=-1))


def hash2(ix, iz, seed):
    v = np.sin(ix * 127.1 + iz * 311.7 + seed * 74.7) * 43758.5453
    return v - np.floor(v)


# ---------------------------------------------------------------- 地形・木

GROUND_AMP = [1.0]  # Look.ground_amp をフレームごとに設定


def ground_height(x, z):
    if GROUND_AMP[0] == 0:
        return np.zeros_like(x) if np.ndim(x) else np.float32(0)
    h = 0.15 * np.sin(0.35 * x + 0.2) * np.cos(0.3 * z)
    h += 0.06 * np.sin(0.9 * x + 1.3 * z)
    h -= 0.12 * np.exp(-x * x / 3.0)  # 小道のくぼみ
    return h * GROUND_AMP[0]


def sd_cone(px, py, pz, base, h, r):
    q = np.sqrt(px * px + pz * pz)
    yy = py - base
    side = (q - r * (1.0 - yy / h)) / np.sqrt(1 + (r / h) ** 2)
    return np.maximum(side, np.maximum(-yy, yy - h))


def sd_trees(p):
    cell = 5.0
    ix = np.floor(p[:, 0] / cell)
    iz = np.floor(p[:, 2] / cell)
    cx = (ix + 0.5) * cell + (hash2(ix, iz, 1) - 0.5) * 2.0
    cz = (iz + 0.5) * cell + (hash2(ix, iz, 2) - 0.5) * 2.0
    lx, lz = p[:, 0] - cx, p[:, 2] - cz
    y = p[:, 1]
    size = 0.8 + 0.6 * hash2(ix, iz, 3)
    d1 = sd_cone(lx, y, lz, 0.5 * size, 2.4 * size, 1.25 * size)
    d2 = sd_cone(lx, y, lz, 1.6 * size, 2.0 * size, 0.95 * size)
    d3 = sd_cone(lx, y, lz, 2.6 * size, 1.6 * size, 0.65 * size)
    leaves = np.minimum(np.minimum(d1, d2), d3)
    trunk = np.maximum(np.sqrt(lx * lx + lz * lz) - 0.16 * size, y - 0.8 * size)
    # 小道の近くと一部のセルには木を置かない
    empty = (np.abs(cx) < 2.8) | (hash2(ix, iz, 4) < 0.15)
    leaves = np.where(empty, 1e3, leaves)
    trunk = np.where(empty, 1e3, trunk)
    # セルをまたぐ取りこぼし防止に、セル境界までの距離で上限を付ける
    edge = 0.5 * cell - np.maximum(np.abs(p[:, 0] - (ix + 0.5) * cell),
                                   np.abs(p[:, 2] - (iz + 0.5) * cell)) + 0.6
    leaves = np.minimum(leaves, np.maximum(edge, 0.25))
    return leaves, trunk


def sd_box(px, py, pz, b):
    qx, qy, qz = np.abs(px) - b[0], np.abs(py) - b[1], np.abs(pz) - b[2]
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0)


PATH_W = 0.95   # 公園の小道の半幅


def sd_park_trees(p):
    """公園の木：こんもり丸い葉っぱ＋幹。小道のまわりは空ける。"""
    cell = 4.5
    ix = np.floor(p[:, 0] / cell)
    iz = np.floor(p[:, 2] / cell)
    cx = (ix + 0.5) * cell + (hash2(ix, iz, 1) - 0.5) * 1.6
    cz = (iz + 0.5) * cell + (hash2(ix, iz, 2) - 0.5) * 1.6
    lx, lz = p[:, 0] - cx, p[:, 2] - cz
    y = p[:, 1]
    size = 0.85 + 0.5 * hash2(ix, iz, 3)
    crown = np.sqrt(lx * lx + (y - 2.3 * size) ** 2 * 1.25 + lz * lz) - 1.25 * size
    c2 = np.sqrt((lx - 0.55 * size) ** 2 + (y - 1.85 * size) ** 2 + (lz + 0.3 * size) ** 2) - 0.85 * size
    c3 = np.sqrt((lx + 0.5 * size) ** 2 + (y - 1.95 * size) ** 2 + (lz - 0.35 * size) ** 2) - 0.8 * size
    leaves = np.minimum(np.minimum(crown, c2), c3)
    trunk = np.maximum(np.sqrt(lx * lx + lz * lz) - 0.15 * size, y - 1.6 * size)
    empty = (np.abs(cx) < 3.0) | (hash2(ix, iz, 4) < 0.2)
    leaves = np.where(empty, 1e3, leaves)
    trunk = np.where(empty, 1e3, trunk)
    edge = 0.5 * cell - np.maximum(np.abs(p[:, 0] - (ix + 0.5) * cell),
                                   np.abs(p[:, 2] - (iz + 0.5) * cell)) + 0.6
    leaves = np.minimum(leaves, np.maximum(edge, 0.25))
    return leaves, trunk


def sd_park_props(p):
    """小道沿いの街灯とベンチ。(街灯の柱, 灯り, ベンチ)"""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    # 街灯：小道の両側、7mおき（左右で半周期ずらす）
    side = np.sign(x) + (x == 0)
    lz = z - 3.5 * (side < 0) - 7.0 * np.round((z - 3.5 * (side < 0)) / 7.0)
    lx = np.abs(x) - 2.1
    post = np.maximum(np.sqrt(lx * lx + lz * lz) - 0.045, np.abs(y - 1.2) - 1.2)
    post = np.minimum(post, np.maximum(np.sqrt(lx * lx + lz * lz) - 0.09, np.abs(y - 0.12) - 0.12))
    cap = sd_box(lx, y - 2.62, lz, (0.13, 0.025, 0.13)) - 0.01
    post = np.minimum(post, cap)
    glow = np.sqrt(lx * lx + ((y - 2.48) * 1.15) ** 2 + lz * lz) - 0.13
    # ベンチ：右側、14mおき。小道のほうを向く
    bz = z - 2.0 - 14.0 * np.round((z - 2.0) / 14.0)
    bx = x - 2.4
    seat = sd_box(bx, y - 0.42, bz, (0.2, 0.03, 0.62)) - 0.01
    back = sd_box(bx - 0.19, y - 0.68, bz, (0.025, 0.14, 0.62)) - 0.01
    legs = sd_box(bx, y - 0.2, np.abs(bz) - 0.52, (0.17, 0.2, 0.03))
    bench = np.minimum(np.minimum(seat, back), legs)
    return post, glow, bench


def paint_path(p, alb):
    """公園の小道（土の色）"""
    edge = PATH_W + 0.06 * np.sin(p[:, 2] * 1.3) + 0.04 * np.sin(p[:, 2] * 3.7)
    k = np.clip((edge - np.abs(p[:, 0])) / 0.12, 0, 1)[:, None]
    grain = 0.92 + 0.08 * np.sin(p[:, 0] * 23.0) * np.sin(p[:, 2] * 19.0)
    path = np.array((0.80, 0.66, 0.48), F) * grain[:, None]
    alb[:] = alb * (1 - k) + path * k


# ---------------------------------------------------------------- キャラクター

class CharGeo:
    """フレームごとのキャラクター形状パラメータを前計算する。"""

    def __init__(self, c: Character):
        self.c = c
        r = c.radius
        sy = c.squash
        sxz = 1.0 / math.sqrt(sy)
        gy = float(ground_height(np.array(c.x), np.array(c.z)))
        self.r, self.sy, self.sxz = r, sy, sxz
        self.center = np.array([c.x, gy + r * sy + c.bob - 0.04, c.z], F)
        f = np.array([math.sin(c.yaw), 0, math.cos(c.yaw)], F)
        right = np.array([f[2], 0, -f[0]], F)
        up = np.array([0, 1, 0], F)
        self.f, self.right = f, right

        def surf(dirv, k=1.0):
            d = dirv / np.linalg.norm(dirv)
            return self.center + np.array([d[0] * r * sxz, d[1] * r * sy, d[2] * r * sxz], F) * k

        lu = 0.18 + 0.25 * c.look_up
        self.eyes = [surf(f * 0.92 + right * s * 0.33 + up * lu, 0.985) for s in (-1, 1)]
        self.cheeks = [surf(f * 0.85 + right * s * 0.55 + up * (lu - 0.28), 0.95) for s in (-1, 1)]
        self.blink = max(c.blink, 0.08)
        self.scarf_y = self.center[1] - 0.3 * r * sy
        self.scarf_R = r * sxz * math.sqrt(1 - 0.3 ** 2) + 0.01
        # 頭の上の小さな芽（キャラのアクセント）
        self.sprout = self.center + np.array([0, r * sy + 0.04, 0], F)

    mats = (BODY, EYE, CHEEK, SCARF, TREE)
    outline_mats = (BODY, EYE, CHEEK, SCARF)
    colorize = None

    @property
    def bound(self):
        return self.r * 2.2

    def sdf(self, p):
        parts = np.stack(self._sdf(p), 0)
        return parts.min(0), np.array(self.mats)[parts.argmin(0)]

    def _sdf(self, p):
        q = p - self.center
        e = np.stack([q[:, 0] / self.sxz, q[:, 1] / self.sy, q[:, 2] / self.sxz], -1)
        body = (length(e) - self.r) * min(self.sy, self.sxz)

        eye = np.full(len(p), 1e3, F)
        for ec in self.eyes:
            d = p - ec
            d = np.stack([d[:, 0], d[:, 1] / self.blink, d[:, 2]], -1)
            eye = np.minimum(eye, (length(d) - 0.068) * self.blink)

        cheek = np.full(len(p), 1e3, F)
        for cc in self.cheeks:
            d = p - cc
            d = np.stack([d[:, 0], d[:, 1] * 1.6, d[:, 2]], -1)
            cheek = np.minimum(cheek, (length(d) - 0.075) / 1.6)

        tx = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - self.scarf_R
        ty = p[:, 1] - self.scarf_y
        scarf = np.sqrt(tx * tx + ty * ty * 2.5) / 1.6 - 0.045

        s = p - self.sprout
        stem = np.maximum(np.sqrt(s[:, 0] ** 2 + s[:, 2] ** 2) - 0.025, np.abs(s[:, 1] - 0.06) - 0.08)
        leaf_c = self.sprout + np.array([0.07, 0.15, 0], F)
        l = p - leaf_c
        leaf = length(np.stack([l[:, 0] * 0.7, l[:, 1] * 1.8, l[:, 2] * 1.4], -1)) * 0.55 - 0.035
        sprout = np.minimum(stem, leaf)

        return body, eye, cheek, scarf, sprout


# ---------------------------------------------------------------- シーン合成

class World:
    def __init__(self, ch: Character, look: Look):
        GROUND_AMP[0] = look.ground_amp
        self.trees = look.trees
        self.park = look.park
        self.look = look
        self.time = 0.0
        # 1人でも複数人（リスト）でもOK
        chars = ch if isinstance(ch, (list, tuple)) else [ch]
        self.chars = [CharGeo(c) if c.kind == "mochi" else make_character(c, ground_height)
                      for c in chars if c.visible]
        self.char = self.chars[0] if self.chars else None
        self.char_mats = sorted({m for c in self.chars for m in c.mats})
        self.box_mats = [BOX0 + i for i in range(len(look.boxes))]
        self.outline_mats = sorted({m for c in self.chars for m in c.outline_mats} | set(self.box_mats))

    def char_sdf(self, c, p):
        cdist = length(p - c.center) - c.bound
        near = cdist < 0.3
        cd = cdist + 0.3
        cm = np.full(len(p), GROUND)
        if near.any():
            dn, mn = c.sdf(p[near])
            cd[near], cm[near] = dn, mn
        return cd, cm

    def colorize_chars(self, p, n, mat, alb):
        """キャラの表面に模様を塗る。複数キャラのときは一番近いキャラを選ぶ。"""
        sel = np.nonzero(np.isin(mat, self.char_mats))[0]
        if sel.size == 0:
            return
        ds = np.stack([self.char_sdf(c, p[sel])[0] for c in self.chars], 0)
        owner = ds.argmin(0)
        for k, c in enumerate(self.chars):
            if c.colorize is None:
                continue
            s = sel[owner == k]
            if s.size:
                alb[s] = c.colorize(p[s], n[s], mat[s])

    def map(self, p, want_mat=False):
        g = (p[:, 1] - ground_height(p[:, 0], p[:, 2])) * 0.8
        d = g
        mat = np.full(len(p), GROUND)
        if self.trees:
            if self.look.tree_kind in nature.NATURE_KINDS:
                leaves, trunk = nature.sd_nature_trees(p, self.look, self.time)
            else:
                leaves, trunk = sd_park_trees(p) if self.park else sd_trees(p)
            mat = np.where(leaves < d, TREE, mat)
            d = np.minimum(d, leaves)
            mat = np.where(trunk < d, TRUNK, mat)
            d = np.minimum(d, trunk)
        if self.park:
            post, glow, bench = sd_park_props(p)
            for dd, mm in ((post, LAMP_POST), (glow, LAMP_GLOW), (bench, BENCH)):
                mat = np.where(dd < d, mm, mat)
                d = np.minimum(d, dd)
        for i, b in enumerate(self.look.boxes):   # 家具（ベッド・壁・窓）
            (cx, cy, cz), half, _, rr = b[:4]
            shape = b[5] if len(b) > 5 else "box"
            if shape == "cyl":     # 縦の円柱（スツールの座面・脚、マイクスタンド）
                dx = np.sqrt((p[:, 0] - cx) ** 2 + (p[:, 2] - cz) ** 2) - (half[0] - rr)
                dy = np.abs(p[:, 1] - cy) - (half[1] - rr)
                dd = (np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) + np.minimum(np.maximum(dx, dy), 0) - rr)
            elif shape == "cone":  # 縦の円すい（クリスマスツリー）：半幅x=底の半径, 半幅y=高さの半分
                R, hh = half[0], half[1]
                yl = p[:, 1] - cy
                rad = np.sqrt((p[:, 0] - cx) ** 2 + (p[:, 2] - cz) ** 2)
                k = 2 * hh / math.sqrt(4 * hh * hh + R * R)
                dd = np.maximum((rad - R * (hh - yl) / (2 * hh)) * k, np.abs(yl) - hh) - rr
            elif shape == "ball":
                dd = np.sqrt((p[:, 0] - cx) ** 2 + ((p[:, 1] - cy) * half[0] / half[1]) ** 2
                             + ((p[:, 2] - cz) * half[0] / half[2]) ** 2) - half[0]
            else:
                dd = sd_box(p[:, 0] - cx, p[:, 1] - cy, p[:, 2] - cz, [hh - rr for hh in half]) - rr
            mat = np.where(dd < d, BOX0 + i, mat)
            d = np.minimum(d, dd)
        for c in self.chars:
            # 遠くの点はバウンディング球の距離で済ませる（高速化）
            cd, cm = self.char_sdf(c, p)
            mat = np.where(cd < d, cm, mat)
            d = np.minimum(d, cd)
        if not want_mat:
            return d
        return d, mat


def normal(world, p, eps=0.002):
    ex = np.array([eps, 0, 0], F)
    ey = np.array([0, eps, 0], F)
    ez = np.array([0, 0, eps], F)
    n = np.stack([
        world.map(p + ex) - world.map(p - ex),
        world.map(p + ey) - world.map(p - ey),
        world.map(p + ez) - world.map(p - ez),
    ], -1)
    return norm(n + 1e-9)


def soft_shadow(world, p, l, steps=22, k=10.0):
    res = np.ones(len(p), F)
    t = np.full(len(p), 0.03, F)
    idx = np.arange(len(p))
    for _ in range(steps):
        d = world.map(p[idx] + l * t[idx, None])
        res[idx] = np.minimum(res[idx], k * d / t[idx])
        t[idx] += np.clip(d, 0.03, 0.6)
        keep = (res[idx] > 0.01) & (t[idx] < 12)
        idx = idx[keep]
        if idx.size == 0:
            break
    return np.clip(res, 0, 1)


def ambient_occlusion(world, p, n):
    occ = np.zeros(len(p), F)
    w = 1.0
    for i in range(1, 5):
        h = 0.06 * i
        occ += (h - world.map(p + n * h)) * w
        w *= 0.6
    return np.clip(1 - 2.5 * occ, 0, 1)


# ---------------------------------------------------------------- 描画本体

FLOWER_COLS = np.array([(1.0, 0.62, 0.75), (1.0, 1.0, 1.0), (1.0, 0.86, 0.3),
                        (0.78, 0.6, 0.95), (1.0, 0.5, 0.55)], F)


def paint_flowers(p, alb):
    """地面に小さな花を散らす（セルごとに乱数で配置）。"""
    cell = 0.32
    ix, iz = np.floor(p[:, 0] / cell), np.floor(p[:, 2] / cell)
    has = hash2(ix, iz, 11) < 0.45
    cx = (ix + 0.25 + 0.5 * hash2(ix, iz, 12)) * cell
    cz = (iz + 0.25 + 0.5 * hash2(ix, iz, 13)) * cell
    r = np.sqrt((p[:, 0] - cx) ** 2 + (p[:, 2] - cz) ** 2)
    size = 0.035 + 0.03 * hash2(ix, iz, 14)
    kind = (hash2(ix, iz, 15) * len(FLOWER_COLS)).astype(int) % len(FLOWER_COLS)
    petal = has & (r < size)
    alb[petal] = FLOWER_COLS[kind[petal]]
    alb[has & (r < size * 0.35)] = (1.0, 0.8, 0.25)
    # 草のむら
    g = 0.88 + 0.12 * np.sin(p[:, 0] * 3.1 + np.sin(p[:, 2] * 2.3)) * np.sin(p[:, 2] * 2.7)
    alb[~petal] *= g[~petal, None]


def camera_rays(cam, w, h):
    ro = np.array(cam.pos, F)
    fwd = norm(np.array(cam.target, F) - ro)
    right = norm(np.cross(fwd, np.array([0, 1, 0], F)))
    up = np.cross(right, fwd)
    th = math.tan(math.radians(cam.fov) / 2)
    xs = (np.arange(w, dtype=F) + 0.5) / w * 2 - 1
    ys = 1 - (np.arange(h, dtype=F) + 0.5) / h * 2
    X, Y = np.meshgrid(xs * th * w / h, ys * th)
    rd = fwd + X[..., None] * right + Y[..., None] * up
    return ro, norm(rd.reshape(-1, 3)).astype(F), (fwd, right, up, th)


def sky(rd, look: Look, sun):
    t = np.clip(rd[:, 1], 0, 1)[:, None] ** 0.6
    col = np.array(look.sky_horizon, F) * (1 - t) + np.array(look.sky_top, F) * t
    s = np.clip(rd @ sun, 0, 1)[:, None]
    col += np.array(look.sun_col, F) * (0.35 * s ** 8 + 0.8 * s ** 200)
    if look.stars > 0:   # 夜空の星：方向を細かい格子に分けて、ところどころ光らせる
        g = np.floor(rd * 220).astype(np.int64)
        hsh = (g[:, 0] * 73856093 ^ g[:, 1] * 19349663 ^ g[:, 2] * 83492791) % 1000
        star = (hsh < 4) & (rd[:, 1] > 0.06)
        tw = 0.6 + 0.4 * ((hsh % 7) / 6.0)
        col[star] += (look.stars * tw[star])[:, None] * np.array((1.0, 0.97, 0.9), F)
    return col


def snow_particles(time_s, ro, look: Look, seed=7):
    rng = np.random.default_rng(seed)
    n = look.snow_amount
    box = np.array([24, 12, 24], F)
    base = rng.random((n, 3), dtype=F) * box
    speed = (0.5 + rng.random(n, dtype=F) * 0.6)
    phase = rng.random(n, dtype=F) * 6.28
    pos = base.copy()
    pos[:, 1] -= speed * time_s
    pos[:, 0] += 0.3 * np.sin(time_s * 1.1 + phase) + 0.25 * time_s
    pos[:, 2] += 0.3 * np.cos(time_s * 0.8 + phase)
    # カメラを中心とした箱の中で循環させる
    origin = ro - box / 2
    pos = np.mod(pos - origin, box) + origin
    size = 0.012 + 0.02 * rng.random(n, dtype=F) ** 3
    return pos, size


def splat_snow(img, tmap, pos, size, ro, basis, w, h, look):
    fwd, right, up, th = basis
    v = pos - ro
    z = v @ fwd
    ok = z > 0.15
    v, z, size = v[ok], z[ok], size[ok]
    sx = (v @ right) / (z * th * w / h)
    sy = (v @ up) / (z * th)
    px = (sx + 1) * 0.5 * w
    py = (1 - sy) * 0.5 * h
    rpx = np.clip(size / (z * th) * 0.5 * h, 0.6, 6)
    inside = (px > -8) & (px < w + 8) & (py > -8) & (py < h + 8)
    px, py, rpx, dist = px[inside], py[inside], rpx[inside], length(v[inside])
    fog = np.exp(-dist * look.fog_density * 1.2)
    acc = np.zeros(w * h, F)
    rmax = int(math.ceil(rpx.max())) + 1 if len(rpx) else 1
    cx, cy = np.floor(px).astype(int), np.floor(py).astype(int)
    for oy in range(-rmax, rmax + 1):
        for ox in range(-rmax, rmax + 1):
            X, Y = cx + ox, cy + oy
            good = (X >= 0) & (X < w) & (Y >= 0) & (Y < h)
            if not good.any():
                continue
            Xg, Yg = X[good], Y[good]
            lin = Yg * w + Xg
            dx = Xg + 0.5 - px[good]
            dy = Yg + 0.5 - py[good]
            r = rpx[good]
            wgt = np.exp(-(dx * dx + dy * dy) / (r * r)) * fog[good] * 0.9
            wgt *= dist[good] < tmap[lin]  # 物体の後ろの雪は描かない
            np.add.at(acc, lin, wgt)
    acc = np.clip(acc, 0, 1)[:, None]
    return img * (1 - acc) + np.array(look.particle_col, F) * acc


def draw_outline(col, t, hit, hi, mat, cmats, w, h):
    mbuf = np.zeros(w * h, np.int32)
    mbuf[hi] = mat
    mbuf = mbuf.reshape(h, w)
    tb = t.reshape(h, w)
    ischar = np.isin(mbuf, cmats)
    # 毛のパーツ同士（頭と耳など）はつながっているので同じグループ扱い
    grp = np.where(ischar, mbuf, 0)
    # 4コマの絵のように、頭・耳・体・腕・脚・足・しっぽの境目にも線を引く
    edge = np.zeros((h, w), bool)
    thick = max(2, round(h / 105))   # 4コマのイラストに合わせて太めの輪郭線
    for dy, dx in [(0, k) for k in range(1, thick + 1)] + [(k, 0) for k in range(1, thick + 1)]:
        a_g, b_g = grp[: h - dy, : w - dx], grp[dy:, dx:]
        a_t, b_t = tb[: h - dy, : w - dx], tb[dy:, dx:]
        a_c, b_c = ischar[: h - dy, : w - dx], ischar[dy:, dx:]
        jump = np.abs(a_t - b_t) / np.minimum(a_t, b_t) > 0.035
        e = (a_c | b_c) & ((a_g != b_g) | jump)
        edge[: h - dy, : w - dx] |= e & (a_t <= b_t)
        edge[dy:, dx:] |= e & (b_t < a_t)
    out = col.reshape(h, w, 3)
    out[edge] = np.array((0.3, 0.16, 0.08), F)
    return out.reshape(-1, 3)


def wet_reflection(world, look, sun, p, n, rd, c):
    """雨の日の地面：うっすら空が映り、水たまりは鏡のように周りが映る（反射のレイを飛ばす）。"""
    pm = nature.puddle_mask(p)
    cosi = np.abs((rd * n).sum(-1))
    fres = 0.03 + 0.97 * (1 - cosi) ** 5
    R = norm(rd - 2 * (rd * n).sum(-1, keepdims=True) * n)
    refl = sky(R, look, sun)
    sel = np.nonzero(pm > 0.2)[0]
    if sel.size:
        ro = p[sel] + n[sel] * 0.02
        rr = R[sel]
        t = np.full(len(sel), 0.02, F)
        hit = np.zeros(len(sel), bool)
        idx = np.arange(len(sel))
        for _ in range(48):
            d = world.map(ro[idx] + rr[idx] * t[idx, None])
            t[idx] += d * 0.9
            done = d < 0.002 * t[idx] + 0.001
            hit[idx[done]] = True
            idx = idx[~done & (t[idx] < 25)]
            if idx.size == 0:
                break
        hs = np.nonzero(hit)[0]
        if hs.size:
            q = ro[hs] + rr[hs] * t[hs, None]
            _, m = world.map(q, want_mat=True)
            nq = normal(world, q)
            a = np.zeros((len(q), 3), F)
            for k, v in ALBEDO.items():
                a[m == k] = v
            a[m == GROUND] = np.array(look.ground_col, F) * 0.6
            a[m == TREE] = look.tree_col
            if look.tree_kind in nature.NATURE_KINDS:
                ts = (m == TREE) | (m == TRUNK)
                a[ts] = nature.tree_albedo(q[ts], nq[ts], m[ts] == TREE, look, world.time)
            if world.chars:
                world.colorize_chars(q, nq, m, a)
            lit = (np.clip(nq @ sun, 0, 1)[:, None] * np.array(look.sun_col, F)
                   + (0.55 + 0.45 * nq[:, 1:2]) * np.array(look.sky_top, F) * 0.8)
            col = a * lit
            fogd = 1 - np.exp(-t[hs] * look.fog_density * 1.5)
            col = col * (1 - fogd[:, None]) + np.array(look.fog_col, F) * fogd[:, None]
            refl[sel[hs]] = col
    k = (fres * 0.45 + 0.04) * look.rain
    k = k + (0.8 - k) * pm * look.rain        # 水たまりは鏡に近い
    return c * (1 - k[:, None] * 0.85) + refl * k[:, None]


def render_frame(shot, u, time_s, w, h, max_steps=110):
    cam = shot.camera(u)
    import scene as _scene
    ch = _scene.characters_at(shot, u) if hasattr(_scene, "characters_at") else shot.character(u)
    look = shot.look
    if getattr(shot, "extra", None):   # コマごとに動く小物（杵・お盆など）
        import dataclasses as _dc
        look = _dc.replace(look, boxes=tuple(look.boxes) + tuple(shot.extra(u)))
    world = World(ch, look)
    world.time = time_s
    sun = norm(np.array(look.sun_dir, F))

    ro, rd, basis = camera_rays(cam, w, h)
    n_rays = len(rd)
    far = 60.0
    t = np.full(n_rays, 0.05, F)
    hit = np.zeros(n_rays, bool)
    idx = np.arange(n_rays)
    dlast = np.zeros(n_rays, F)
    if look.tree_kind in nature.NATURE_KINDS:
        max_steps = max(max_steps, 160)   # 葉のデコボコは細かいので歩数を増やす
    for _ in range(max_steps):
        p = ro + rd[idx] * t[idx, None]
        d = world.map(p)
        dlast[idx] = d
        t[idx] += d * 0.85
        done = d < 0.0008 * t[idx] + 0.0006
        hit[idx[done]] = True
        gone = t[idx] > far
        idx = idx[~(done | gone)]
        if idx.size == 0:
            break
    # ステップ上限まで収束しなかったレイも、遠方でなければ当たり扱い（縞模様対策）
    # ただし物のふちをかすめただけのレイ（まだ遠い）は空のまま（木のふちがギザギザにならないように）
    hit[idx[(t[idx] < far * 0.9) & (dlast[idx] < 0.02 + 0.004 * t[idx])]] = True
    t[~hit] = far

    col = sky(rd, look, sun)
    hi = np.nonzero(hit)[0]
    if hi.size:
        p = ro + rd[hi] * t[hi, None]
        _, mat = world.map(p, want_mat=True)
        n = normal(world, p)
        alb = np.zeros((len(hi), 3), F)
        for m, c in ALBEDO.items():
            alb[mat == m] = c
        alb[mat == GROUND] = look.ground_col
        alb[mat == TREE] = look.tree_col
        for i, b in enumerate(look.boxes):
            alb[mat == BOX0 + i] = b[2]
        gsel = mat == GROUND
        sub = alb[gsel]
        glint = nature.paint_ground(p[gsel], sub, look, time_s, cam=ro)   # 草のムラ・風の波・落ち葉・濡れ
        alb[gsel] = sub
        natural = look.tree_kind in nature.NATURE_KINDS
        if natural:
            tsel = (mat == TREE) | (mat == TRUNK)
            alb[tsel] = nature.tree_albedo(p[tsel], n[tsel], mat[tsel] == TREE, look, time_s)
        if look.flowers:
            gsel = mat == GROUND
            sub = alb[gsel]
            paint_flowers(p[gsel], sub)
            alb[gsel] = sub
        if look.park and not natural:
            gsel = mat == GROUND
            sub = alb[gsel]
            paint_path(p[gsel], sub)
            alb[gsel] = sub
            # 葉っぱのムラ
            tsel = mat == TREE
            alb[tsel] *= (0.85 + 0.15 * np.sin(p[tsel, 0] * 7.0) * np.sin(p[tsel, 1] * 6.0 + p[tsel, 2] * 5.0))[:, None]
        is_char = np.zeros(len(hi), bool)
        if world.chars:
            is_char = np.isin(mat, world.char_mats)
            world.colorize_chars(p, n, mat, alb)
        # 木の上向きの面には雪が積もる
        patch = (np.sin(p[:, 0] * 6.1) * np.sin(p[:, 1] * 8.3 + 1.0) * np.sin(p[:, 2] * 5.7)
                 + 0.5 * np.sin(p[:, 0] * 17.0 + p[:, 2] * 13.0))
        snowy = look.snowy & (not natural) & (mat == TREE) & (n[:, 1] > 0.3) & (patch > 0.05 - 0.6 * (n[:, 1] - 0.45))
        alb[snowy] = (0.9, 0.93, 0.97)
        if look.rain > 0:   # 水たまりに雨の波紋
            n[gsel] = nature.rain_ripples(p[gsel], n[gsel], time_s, look)
        shadow = soft_shadow(world, p + n * 0.01, sun)
        ao = ambient_occlusion(world, p, n)
        dif = np.clip(n @ sun, 0, 1) * shadow
        skyl = (0.55 + 0.45 * n[:, 1]) * ao
        bounce = np.clip(-n[:, 1], 0, 1) * 0.25 * ao  # 雪からの照り返し
        light = (dif[:, None] * np.array(look.sun_col, F) * 1.25
                 + skyl[:, None] * np.array(look.sky_top, F) * 0.9
                 + bounce[:, None] * np.array([0.9, 0.92, 1.0], F))
        if look.toon > 0:
            # イラスト風（4コマの塗り）：キャラはベタ塗り＋やわらかい影1段
            facing = np.clip(-(rd[hi] * n).sum(-1), 0, 1)   # 正面を向いた面は明るく（イラストの塗り方）
            lit = np.clip((np.maximum(dif, 0.0) * 0.6 + facing * 0.7 - 0.28) / 0.2, 0, 1)
            lit = lit * lit * (3 - 2 * lit)
            flat = np.array(look.sun_col, F) * 0.25 + 0.8
            shade = np.array((0.9, 0.83, 0.85), F)      # 影は少し赤みのある色に
            tl = flat * (shade + (1.0 - shade) * lit[:, None]) * (0.94 + 0.06 * ao[:, None])
            light = np.where(is_char[:, None], light * (1 - look.toon) + tl * look.toon, light)
        if look.tree_kind in nature.NATURE_KINDS:
            # 葉は光を少し透かす（影になっても色がくすまない）
            leaf = mat == TREE
            light[leaf] += np.array(look.sun_col, F) * (0.25 + 0.2 * shadow[leaf])[:, None]
        c = alb * light
        # 街灯の灯りは自分で光る
        c[mat == LAMP_GLOW] = np.array((2.2, 1.6, 0.85), F)
        for i, b in enumerate(look.boxes):   # 光る箱（窓の月明かりなど）
            if len(b) > 4 and b[4]:
                c[mat == BOX0 + i] = np.array(b[2], F) * 1.4
        if glint is not None:   # 雪のきらめき
            gi = np.nonzero(gsel)[0]
            c[gi] += (glint * shadow[gi])[:, None] * np.array(look.sun_col, F)
        if look.rain > 0:       # 濡れた地面と水たまりに、空や木が映る
            gi = np.nonzero(gsel)[0]
            c[gi] = wet_reflection(world, look, sun, p[gi], n[gi], rd[hi][gi], c[gi])
        # 目はツヤ（ハイライト）
        refl = rd[hi] - 2 * (rd[hi] * n).sum(-1, keepdims=True) * n
        spec = np.clip(refl @ sun, 0, 1) ** 60
        gloss = np.where(mat == EYE, 1.5, np.where(mat == BODY, 0.12, 0.05))
        gloss = np.where(is_char & (mat != EYE) & (mat != BODY), 0.0, gloss)
        c += (spec * gloss * shadow)[:, None]
        # 体のふち（リムライト）
        rim = np.clip(1 + (rd[hi] * n).sum(-1), 0, 1) ** 3 * ((mat == BODY) * 0.25 + is_char * 0.1 * (1 - look.toon))
        c += rim[:, None]
        col[hi] = c

    # 霧（距離＋高さ）
    pos_y = ro[1] + rd[:, 1] * t
    dens = look.fog_density * (1 + 1.5 * np.exp(-np.clip(pos_y, 0, None) * 0.8))
    fog = 1 - np.exp(-t * dens)
    fog[~hit] = 0.2  # 空にも薄く霧をかける
    fogc = np.array(look.fog_col, F) + np.array(look.sun_col, F) * 0.15 * np.clip(rd @ sun, 0, 1)[:, None] ** 4
    col = col * (1 - fog[:, None]) + fogc * fog[:, None]

    # 輪郭線（キャラの外形・パーツの境目に茶色の線）
    if look.outline and world.char is not None and hi.size:
        col = draw_outline(col, t, hit, hi, mat, world.outline_mats, w, h)

    # 雪・花びら
    col = nature.splat(col, t, ro, basis, w, h, look, nature.particles(time_s, ro, look))

    # トーンマップ・ガンマ・ビネット・粒子
    img = col.reshape(h, w, 3)
    img = img / (1 + 0.25 * img)
    img = np.clip(img, 0, 1) ** (1 / 1.15)
    yy, xx = np.mgrid[0:h, 0:w]
    vig = 1 - 0.28 * (((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2.2)
    img *= vig[..., None].astype(F)
    if look.outline:   # 4コマの紙の質感：やわらかいムラと細かい紙目、暖かい色味
        g = np.random.default_rng(11)
        lo = g.random((h // 24 + 2, w // 24 + 2)).astype(F)
        lo = np.kron(lo, np.ones((24, 24), F))[:h, :w]
        k = np.ones(25, F) / 25
        lo = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, lo)
        lo = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 0, lo)
        fine = g.random((h, w)).astype(F)
        paper = 0.975 + 0.035 * (lo - 0.5) + 0.025 * (fine - 0.5)
        img = img * paper[..., None]
        img = img * np.array((1.02, 1.0, 0.95), F) + np.array((0.015, 0.01, 0.0), F)
        gray = img.mean(-1, keepdims=True)
        img = gray + (img - gray) * 1.18   # 色を少しあざやかに（色鉛筆・水彩の明るい発色）
    rng = np.random.default_rng(int(time_s * 1000))
    img += (rng.random((h, w, 1), dtype=F) - 0.5) * 0.02
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
