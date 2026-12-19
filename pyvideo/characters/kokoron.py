"""癒しペンギン「こころんくん」の3Dモデル（すべて数式で定義）。

デザインの決まりごとは characters/KOKORON.md にまとめています。
れんれんくん（Renren）の座標変換・頭の回転の仕組みを土台にしています。
まんまるの卵形ボディ・頭と体はほぼ一体。pose は "stand" のみ（walk_phase でよちよち歩き）。
小物 props: "mug"（ココアのマグ）, "snorkel"（シュノーケルゴーグル）
"""
import math
import numpy as np

from .renren import (Renren, ellipsoid, smin, round_cone, mirror, _len, _ss, _lerp3,
                     HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL, EYE, NOSE, FUR_MATS, F)

MUG, GOGGLE, TUBE = 32, 33, 34

# ---- カラーパレット（イラストから採色）
NAVY = np.array((0.24, 0.31, 0.50), F)       # 頭（ネイビーの帽子のような毛）
DARK = np.array((0.64, 0.68, 0.77), F)       # 体・フリッパー（ひなのふわふわ毛：青みのグレー）
FACE = np.array((0.99, 0.98, 0.96), F)       # 顔の白
BELLY = np.array((0.97, 0.96, 0.94), F)      # お腹の白
ORANGE = np.array((0.98, 0.72, 0.22), F)     # くちばし・足（明るいオレンジ）
BLUSH = np.array((0.97, 0.62, 0.60), F)
EYE_COL = np.array((0.12, 0.08, 0.07), F)
LINE = np.array((0.30, 0.20, 0.16), F)
WHITE = np.array((1.0, 1.0, 1.0), F)
MUG_COL = np.array((0.62, 0.78, 0.80), F)
COCOA = np.array((0.50, 0.32, 0.22), F)
MARSH = np.array((1.0, 0.97, 0.94), F)
GOG_YELLOW = np.array((0.98, 0.85, 0.25), F)
GOG_BLUE = np.array((0.35, 0.62, 0.92), F)
STRAP = np.array((0.15, 0.13, 0.13), F)

HEAD_C, HEAD_R = (0.0, 0.74, 0.01), (0.32, 0.29, 0.29)  # 頭は大きめでまんまる
BODY_C, BODY_R = (0.0, 0.32, 0.0), (0.31, 0.31, 0.27)
BEAK_C, BEAK_R = (0.0, 0.655, 0.295), (0.062, 0.034, 0.045)
EYE_C, EYE_R = (0.125, 0.715, 0.262), (0.036, 0.044, 0.02)
BLUSH_C = (0.19, 0.625)


def layout(c):
    L = {"head_off": 0.0, "feet": [], "arms": []}
    for s in (1, -1):
        ph = c.walk_phase + (0 if s > 0 else math.pi)
        lift = 0.03 * max(0.0, math.cos(ph))
        step = 0.04 * math.sin(ph)
        L["feet"].append(((s * 0.13, 0.03 + lift, 0.18 + step), (0.1, 0.035, 0.09)))
        # 羽（フリッパー）：付け根を体の側面の低め・内側に置き、体に沿わせる（肩が上がって見えないように）
        down = (s * 0.355, 0.17, 0.04)
        hold = (s * 0.13, 0.38, 0.30)  # マグを両手で持つ位置
        L["arms"].append(((s * 0.245, 0.42, 0.02), _lerp3(down, hold, c.arm_raise), 0.07, 0.048))
    return L


class Kokoron(Renren):
    """1フレーム分のこころんくん。"""

    mats = FUR_MATS + (EYE, NOSE, MUG, GOGGLE, TUBE)
    outline_mats = mats

    def __init__(self, c, ground_height):
        super().__init__(c, ground_height)
        self.L = layout(c)
        self.apply_hands(c)   # 羽（フリッパー）の先を動かす
        # よちよち歩き：体を左右に少し傾ける
        self.roll = c.head_tilt
        if self.lean < 0:   # あおむけにごろん：背中側を支点に後ろへ倒す
            self.lean_piv = np.array((0.0, 0.0, -0.3), F)
        self.set_center(0.55 * c.squash)
        self.bound = 0.85 * self.S
        self.mug = "mug" in c.props
        self.snorkel = "snorkel" in c.props
        if c.expression == "sleepy":
            self.eye_open = (0.0, 0.0)

    def _parts(self, q):
        h = self.head_local(q)
        head = ellipsoid(h, HEAD_C, HEAD_R)
        body = ellipsoid(q, BODY_C, BODY_R)
        arm = np.minimum(*[round_cone(q, *a)[0] for a in self.L["arms"]])
        foot = np.minimum(*[ellipsoid(q, fc, fr) for fc, fr in self.L["feet"]])
        tail = ellipsoid(q, (0.0, 0.1, -0.27), (0.08, 0.045, 0.08))
        far = np.full(len(q), 1e3, F)
        eyes = far.copy()
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op <= 0.12:
                continue
            ec = (EYE_C[0] * side, EYE_C[1], EYE_C[2])
            eyes = np.minimum(eyes, ellipsoid(h, ec, (EYE_R[0], EYE_R[1] * op, EYE_R[2])))
        beak = ellipsoid(h, BEAK_C, BEAK_R)
        return [head, far, body, arm, far, foot, tail], eyes, beak

    def _mug(self, q):
        c = np.array((0.0, 0.36, 0.36), F)
        t = q - c
        r = np.sqrt(t[:, 0] ** 2 + t[:, 2] ** 2)
        cyl = np.maximum(r - 0.105, np.abs(t[:, 1]) - 0.075)
        inner = np.maximum(r - 0.085, t[:, 1] - 0.0)  # ココアの面は縁より少し下
        return np.maximum(cyl, -np.maximum(inner, -(t[:, 1] - 0.055)))

    def _goggles(self, h):
        # 顔の丸みに沿った、両目を囲むゴーグルの枠
        x, y = h[:, 0], h[:, 1] - 0.695
        zc = 0.30 - 0.9 * x * x
        bx, by = np.abs(x) - 0.17, np.abs(y) - 0.055
        box = np.sqrt(np.maximum(bx, 0) ** 2 + np.maximum(by, 0) ** 2) + np.minimum(np.maximum(bx, by), 0) - 0.06
        ring = np.maximum(np.abs(box) - 0.018, np.abs(h[:, 2] - zc) - 0.03)
        # 頭のまわりのベルト
        t = h - np.array((0, 0.695, 0.0), F)
        rr = np.sqrt((t[:, 0] / 1.0) ** 2 + (t[:, 2] / 0.95) ** 2) - 0.3
        strap = np.maximum(np.abs(rr) - 0.012, np.abs(t[:, 1]) - 0.035)
        strap = np.where(h[:, 2] > 0.15, 1e3, strap)
        return np.minimum(ring, strap)

    def _tube(self, h):
        d1, _ = round_cone(h, (0.27, 0.62, 0.12), (0.3, 1.05, 0.06), 0.03, 0.03)
        d2, _ = round_cone(h, (0.27, 0.62, 0.12), (0.17, 0.58, 0.24), 0.03, 0.025)
        return np.minimum(d1, d2)

    def sdf(self, p):
        q = self.local(p)
        fur, eyes, beak = self._parts(q)
        head, _, body, arm, _, foot, tail = fur
        d = smin(head, body, 0.1)   # 頭と体をなめらかにつなげて、たまご形の丸いシルエットに
        d = smin(d, arm, 0.05)
        d = smin(d, tail, 0.03)
        d = np.minimum(d, foot)
        fur_mat = np.array(FUR_MATS)[np.argmin(np.stack(fur, 0), 0)]
        h = self.head_local(q)
        far = np.full(len(q), 1e3, F)
        mug = self._mug(q) if self.mug else far
        gog = self._goggles(h) if self.snorkel else far
        tube = self._tube(h) if self.snorkel else far
        dd = np.stack([d, eyes, beak, mug, gog, tube], 0)
        which = dd.argmin(0)
        mat = np.choose(which, [fur_mat, EYE, NOSE, MUG, GOGGLE, TUBE])
        return dd.min(0) * self.dist_scale(), mat

    def colorize(self, p, n, mat):
        q = self.local(p)
        h = self.head_local(q)
        nl = np.stack([n @ self.r, n @ self.up, n @ self.f], -1)
        col = np.tile(DARK, (len(p), 1))
        ax = np.abs(h[:, 0])

        def paint(mask, color, weight=None):
            w = mask.astype(F) if weight is None else (mask * weight).astype(F)
            col[:] = col * (1 - w[:, None]) + np.asarray(color, F) * w[:, None]

        isH = (mat == HEAD) | (mat == BODY)
        front = _ss(0.05, 0.14, h[:, 2])
        # 頭はネイビー（首から上）。体は青みグレーのまま
        paint(isH, NAVY, _ss(0.47, 0.52, h[:, 1]))
        # 顔の白：2つの丸がくっついた形（眉間に黒い毛が三角にのこる）
        lobe = np.sqrt((ax - 0.115) ** 2 + ((h[:, 1] - 0.69) / 1.05) ** 2)
        face = _ss(0.165, 0.15, lobe)
        face = np.maximum(face, _ss(0.635, 0.615, h[:, 1]) * _ss(0.26, 0.23, ax))
        # お腹の楕円（顔の白とつながる）
        bx, by = q[:, 0] / 0.21, (q[:, 1] - 0.28) / 0.22
        belly = _ss(1.0, 0.92, np.sqrt(bx * bx + by * by)) * _ss(0.05, 0.15, q[:, 2])
        paint(isH, BELLY, belly)
        paint(isH, FACE, face * front * _ss(0.5, 0.56, h[:, 1]))
        # ほっぺ
        cx, cy = (ax - BLUSH_C[0]) / 0.055, (h[:, 1] - BLUSH_C[1]) / 0.04
        paint(isH & (h[:, 2] > 0.1), BLUSH, 0.85 * _ss(1.0, 0.55, np.sqrt(cx * cx + cy * cy)))
        # 閉じ目：sleepy はおだやかな「‿」、happy は「∩」
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op > 0.12:
                continue
            ex, ey = EYE_C[0] * side, EYE_C[1]
            if self.c.expression == "happy":
                rr = np.sqrt((h[:, 0] - ex) ** 2 + (h[:, 1] - (ey - 0.02)) ** 2)
                arc = (np.abs(rr - 0.035) < 0.007) & (h[:, 1] > ey - 0.015)
            else:
                rr = np.sqrt((h[:, 0] - ex) ** 2 + (h[:, 1] - (ey + 0.03)) ** 2)
                arc = (np.abs(rr - 0.04) < 0.007) & (h[:, 1] < ey + 0.015)
            paint(isH & (h[:, 2] > 0.1) & arc, LINE)

        col[mat == NOSE] = ORANGE
        paint(mat == NOSE, ORANGE * 0.8, _ss(0.62, 0.6, h[:, 1]))  # くちばしの下側は少し濃く
        col[mat == FOOT] = ORANGE
        isEye = mat == EYE
        col[isEye] = EYE_COL
        for side in (1, -1):
            dx, dy = h[:, 0] - EYE_C[0] * side, h[:, 1] - EYE_C[1]
            paint(isEye & (((dx + 0.01) ** 2 + (dy - 0.014) ** 2) < 0.012 ** 2), WHITE)

        isMug = mat == MUG
        col[isMug] = MUG_COL
        mq = q - np.array((0.0, 0.36, 0.36), F)
        top = isMug & (nl[:, 1] > 0.7) & (np.sqrt(mq[:, 0] ** 2 + mq[:, 2] ** 2) < 0.087)
        col[top] = COCOA
        marsh = top & ((np.sin(mq[:, 0] * 90) * np.sin(mq[:, 2] * 80)) > 0.55)
        col[marsh] = MARSH
        isG = mat == GOGGLE
        col[isG] = GOG_YELLOW
        col[isG & (h[:, 2] < 0.15)] = STRAP
        col[isG & (h[:, 2] >= 0.15) & (nl[:, 2] < 0.3)] = GOG_BLUE
        col[mat == TUBE] = GOG_BLUE
        col[(mat == TUBE) & (h[:, 1] > 0.95)] = GOG_YELLOW
        return col
