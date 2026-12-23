"""小悪魔うさぎ「ララちゃん」の3Dモデル（すべて数式で定義）。

デザインの決まりごとは characters/LALA.md にまとめています。
あいあいちゃん（Aiai）のうさぎの体を土台に、色を変えて
小さな角・コウモリの羽・先がスペード型の悪魔しっぽ・魔女帽子（props）を足しています。
既定は pose="sit"（おすわり）。いたずらっぽい「D」型の笑い口。
"""
import math
import numpy as np

from .aiai import Aiai, layout as bunny_layout
from .renren import (ellipsoid, smin, round_cone, mirror, _len, _ss,
                     HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL, EYE, NOSE, FUR_MATS, F)

HORN, WING, HAT = 29, 30, 31
DARK = np.array((0.30, 0.20, 0.34), F)        # 羽・悪魔しっぽ（こい紫）
HORN_COL = np.array((0.34, 0.17, 0.26), F)    # 角（赤紫がかったこげ茶）
HORN_HI = np.array((0.78, 0.36, 0.46), F)     # 角の前側のツヤ（ピンクがかった赤）
HAT_COL = np.array((0.40, 0.32, 0.46), F)     # 魔女帽子（すみれ色）
HAT_BAND = np.array((0.52, 0.42, 0.70), F)


def layout(c):
    L = bunny_layout(c)
    if c.pose == "sit":
        L["wing_root"] = (0.09, 0.40, -0.2)
        L["tail_pts"] = [(0.0, 0.12, -0.22), (0.12, 0.12, -0.38), (0.2, 0.28, -0.46)]
    else:
        L["wing_root"] = (0.09, 0.50, -0.15)
        L["tail_pts"] = [(0.0, 0.25, -0.17), (0.12, 0.22, -0.34), (0.2, 0.38, -0.43)]
    return L


def wing_2d(u, v):
    """コウモリの羽の形（2D）：上向きにとがった扇形＋下のふちがぎざぎざ。"""
    # 少し上に傾けた楕円
    a = 0.45
    uu = u * math.cos(a) + v * math.sin(a)
    vv = -u * math.sin(a) + v * math.cos(a)
    d = (np.sqrt((uu - 0.15) ** 2 / 0.17 ** 2 + vv ** 2 / 0.085 ** 2) - 1) * 0.085
    # 下のふちを3か所えぐる（スカラップ）
    for cu, cv, r in ((0.07, -0.075, 0.055), (0.16, -0.035, 0.05), (0.24, 0.03, 0.045)):
        d = np.maximum(d, r - np.sqrt((u - cu) ** 2 + (v - cv) ** 2))
    return np.maximum(d, -u)  # 根元より内側は切る


class Lala(Aiai):
    """1フレーム分のララちゃん。"""

    FUR = np.array((0.96, 0.63, 0.66), F)        # ピンクの毛（4コマ漫画の色）
    SHADE = np.array((0.99, 0.80, 0.74), F)      # 口まわり
    EAR_PINK = np.array((0.93, 0.50, 0.50), F)   # 耳の内側（濃いめ）
    BLUSH = np.array((0.95, 0.44, 0.42), F)      # ほっぺ（濃いめ）
    EYE_DARK = np.array((0.14, 0.07, 0.05), F)
    EYE_LIGHT = np.array((0.40, 0.22, 0.12), F)
    NOSE_COL = np.array((0.30, 0.16, 0.12), F)
    HEAD_R = (0.32, 0.29, 0.29)
    CHEEK_C, CHEEK_R = (0.13, 0.60, 0.07), (0.18, 0.15, 0.18)
    EAR_A, EAR_B, EAR_RA, EAR_RB = (0.10, 0.86, -0.02), (0.17, 1.23, -0.04), 0.085, 0.072  # あいあいちゃんと同じくらい長い
    EYE_C, EYE_R = (0.125, 0.665, 0.245), (0.062, 0.072, 0.03)
    NOSE_C = (0.0, 0.628, 0.282)
    MUZZLE_C = (0.0, 0.59, 0.2)
    BLUSH_C = (0.2, 0.58)
    MOUTH_FLAT_TOP = True
    HEAD_SCALE = 1.18
    layout = staticmethod(layout)
    mats = FUR_MATS + (EYE, NOSE, HORN, WING, HAT)
    outline_mats = mats

    def __init__(self, c, ground_height):
        super().__init__(c, ground_height)
        self.hat = "witch_hat" in c.props
        self.bound = 1.0 * self.S

    # -- 追加パーツ
    def _horns(self, h):
        """外向きに反った小さな角（2本の円すいをつないで曲げる）。"""
        hm = mirror(h)
        d1, _ = round_cone(hm, (0.15, 0.86, 0.07), (0.19, 0.95, 0.05), 0.042, 0.026)
        d2, _ = round_cone(hm, (0.19, 0.95, 0.05), (0.235, 1.0, 0.035), 0.026, 0.007)
        return smin(d1, d2, 0.015)

    def _wings(self, q):
        rx, ry, rz = self.L["wing_root"]
        flap = 0.35 + 0.35 * self.c.tail_wag  # 羽ぱたぱた（tail_wag を流用）
        out = np.full(len(q), 1e3, F)
        for s in (1, -1):
            x = q[:, 0] * s - rx
            z = q[:, 2] - rz
            # 羽を体の後ろで外向きに開く（y軸まわりの回転）
            ca, sa = math.cos(flap), math.sin(flap)
            u = x * ca - z * sa
            w = x * sa + z * ca
            d2 = wing_2d(u, q[:, 1] - ry)
            out = np.minimum(out, np.maximum(d2, np.abs(w) - 0.012))
        return out

    def _devil_tail(self, q):
        pts = [np.array(p, F) for p in self.L["tail_pts"]]
        wag = 0.06 * self.c.tail_wag
        pts[2] = pts[2] + np.array((wag, 0, 0), F)
        d = np.full(len(q), 1e3, F)
        for a, b in zip(pts[:-1], pts[1:]):
            d = np.minimum(d, round_cone(q, a, b, 0.02, 0.016)[0])
        # 先っぽのスペード（平たいひし形）
        tip = pts[2] + (pts[2] - pts[1]) * 0.35
        t = q - tip
        diamond = (np.abs(t[:, 0]) + np.abs(t[:, 1]) * 1.1 - 0.06) * 0.7
        return np.minimum(d, np.maximum(diamond, np.abs(t[:, 2]) - 0.012))

    def _hat(self, h):
        c = (0.03, 0.86, -0.01)
        t = h - np.array(c, F)
        rr = np.sqrt(t[:, 0] ** 2 + t[:, 2] ** 2)
        droop = -0.06 * np.clip(rr / 0.38, 0, 1) ** 2  # つばのふちが少し垂れる
        brim = np.maximum(rr - 0.38, np.abs(t[:, 1] - droop) - 0.014) * 0.8
        # 円すいを2段にして、先が横に折れた帽子に
        c1, _ = round_cone(h, (0.03, 0.86, -0.01), (0.1, 1.16, -0.05), 0.22, 0.08)
        c2, _ = round_cone(h, (0.1, 1.16, -0.05), (0.3, 1.24, -0.1), 0.08, 0.015)
        cone = smin(c1, c2, 0.04)
        return smin(brim, cone, 0.03) - 0.004

    def sdf(self, p):
        q = self.local(p)
        fur, eyes, nose = self._parts(q)
        head, ear, body, arm, leg, foot, tail = fur
        tail = np.full(len(q), 1e3, F)  # うさぎの丸しっぽの代わりに悪魔しっぽ
        if self.hat:
            ear = np.full(len(q), 1e3, F)  # 帽子をかぶると耳は帽子の中
        fur = [head, ear, body, arm, leg, foot, tail]
        d = smin(head, ear, 0.035)
        d = smin(d, body, 0.06)
        d = smin(d, arm, 0.03)
        d = smin(d, leg, 0.05)
        d = smin(d, foot, 0.03)
        fur_mat = np.array(FUR_MATS)[np.argmin(np.stack(fur, 0), 0)]

        h = self.head_local(q)
        horn = self._horns(h)
        wing = np.minimum(self._wings(q), self._devil_tail(q))
        hat = self._hat(h) if self.hat else np.full(len(q), 1e3, F)
        parts, mats = [d, eyes, nose, horn, wing, hat], [fur_mat, EYE, NOSE, HORN, WING, HAT]
        for d_, m_ in self.winter(q) + self.extras(q):   # 冬の小物（ケーキ・ココアなど）
            parts.append(d_)
            mats.append(m_)
        dd = np.stack(parts, 0)
        which = dd.argmin(0)
        mat = np.choose(which, mats)
        return dd.min(0) * self.dist_scale(), mat

    def colorize(self, p, n, mat):
        col = super().colorize(p, n, mat)
        q = self.local(p)
        h = self.head_local(q)
        isHorn = mat == HORN
        col[isHorn] = HORN_COL
        # 角の前側にピンクがかった赤のツヤ
        nl = np.stack([n @ self.r, n @ self.up, n @ self.f], -1)
        hi = isHorn & (nl[:, 2] > 0.35) & (h[:, 1] < 0.99)
        col[hi] = col[hi] * 0.4 + HORN_HI * 0.6
        col[mat == WING] = DARK
        isHat = mat == HAT
        col[isHat] = HAT_COL
        band = isHat & (h[:, 1] > 0.89) & (h[:, 1] < 0.95)
        col[band] = HAT_BAND
        return col
