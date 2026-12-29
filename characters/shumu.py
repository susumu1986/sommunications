"""人間の男の子「しゅむくん」の3Dモデル（すべて数式で定義）。

デザインの決まりごとは characters/SHUMU.md にまとめています。
れんれんくん（Renren）の体の仕組み（2頭身・二足歩行・手の動き・小物）を土台に、
人の顔・耳・髪型（サイドパートの流しバング）・ハイネックのジャージに差し替えています。
大きさは れんれんくんたちと同じ（立ち姿で約1.3）。既定は pose="stand"。
"""
import numpy as np

from .renren import (Renren, half_lid, blush_marks, ellipsoid, smin, round_cone, mirror, _len, _ss,
                     layout as renren_layout,
                     HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL, EYE, NOSE, FUR_MATS, F, HEART, HEART_COL)

HAIR, COLLAR = 90, 91   # 背景の箱（50〜）と重ならない番号

# ---- カラーパレット（写真から採色）
SKIN = np.array((1.00, 0.86, 0.74), F)        # はだ
SKIN_SH = np.array((0.95, 0.76, 0.64), F)     # 耳の内側・鼻の下のかげ
HAIR_COL = np.array((0.22, 0.14, 0.09), F)    # こげ茶の髪
HAIR_HI = np.array((0.58, 0.38, 0.21), F)     # 毛先の明るい茶色（ハイライト）
BROW = np.array((0.22, 0.14, 0.09), F)        # まゆ毛
BLUSH = np.array((0.98, 0.68, 0.64), F)
EYE_DARK = np.array((0.20, 0.11, 0.06), F)    # 茶色の目
EYE_LIGHT = np.array((0.55, 0.33, 0.16), F)
LINE = np.array((0.42, 0.22, 0.15), F)        # 口・閉じ目の線
MOUTH_DARK = np.array((0.58, 0.22, 0.2), F)
TONGUE = np.array((0.97, 0.56, 0.56), F)
JER_BLACK = np.array((0.11, 0.11, 0.13), F)   # ジャージ：黒・赤・白の切り替え
JER_RED = np.array((0.86, 0.12, 0.13), F)
JER_WHITE = np.array((0.97, 0.97, 0.96), F)
PIPING = np.array((0.82, 0.82, 0.84), F)
PANTS = np.array((0.17, 0.18, 0.24), F)
SHOE = np.array((0.97, 0.97, 0.97), F)
SOLE = np.array((0.45, 0.45, 0.48), F)
WHITE = np.array((1.0, 1.0, 1.0), F)

# ---- 形（頭はローカル座標。れんれんくんと同じ首の位置・頭の大きさ）
HEAD_C, HEAD_R = (0.0, 0.67, 0.0), (0.33, 0.33, 0.31)
JAW_C, JAW_R = (0.0, 0.56, 0.06), (0.24, 0.17, 0.22)   # 丸いあご
EAR_C, EAR_R = (0.322, 0.645, 0.0), (0.04, 0.068, 0.05)
EYE_C, EYE_R = (0.118, 0.655, 0.272), (0.056, 0.064, 0.03)
NOSE_C, NOSE_R = (0.0, 0.592, 0.3), (0.024, 0.018, 0.02)
MOUTH_Y = 0.525
BROW_Y = 0.75
BLUSH_C = (0.19, 0.58)


def layout(c):
    L = renren_layout(c)
    if c.pose == "stand":
        L["body"] = ((0.0, 0.37, 0.0), (0.28, 0.28, 0.23))   # 人なので少しスリム
        L["arms"] = [(a[0], a[1], 0.065, 0.062) for a in L["arms"]]
        L["legs"] = [(lg[0], lg[1], 0.075, 0.07) for lg in L["legs"]]
    return L


class Shumu(Renren):
    """1フレーム分のしゅむくん。"""

    mats = FUR_MATS + (EYE, NOSE, HAIR, COLLAR)
    outline_mats = mats
    HEAD_SCALE = 1.4

    def __init__(self, c, ground_height):
        super().__init__(c, ground_height)
        self.L = layout(c)
        self.apply_hands(c)
        self.bound = 1.1 * self.S

    # -- 距離関数
    def _parts(self, q):
        h = self.head_local(q)
        hm = mirror(h)
        head = ellipsoid(h, HEAD_C, HEAD_R)
        head = smin(head, ellipsoid(h, JAW_C, JAW_R), 0.06)
        ear = ellipsoid(hm, EAR_C, EAR_R)
        L = self.L
        body = ellipsoid(q, *L["body"])
        arm = np.minimum(*[round_cone(q, *a)[0] for a in L["arms"]])
        legs = [ellipsoid(q, lg[1], lg[2]) if lg[0] == "thigh" else round_cone(q, *lg)[0] for lg in L["legs"]]
        leg = np.minimum(*legs)
        foot = np.minimum(*[ellipsoid(q, fc, fr) for fc, fr in L["feet"]])
        far = np.full(len(q), 1e3, F)
        eyes = far.copy()
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op <= 0.12:
                continue
            ec = (EYE_C[0] * side, EYE_C[1], EYE_C[2])
            er = (EYE_R[0] * self.eye_size, EYE_R[1] * op * self.eye_size, EYE_R[2])
            eyes = np.minimum(eyes, ellipsoid(h, ec, er))
        nose = ellipsoid(h, NOSE_C, NOSE_R)
        return [head, ear, body, arm, leg, foot, far], eyes, nose

    def hair(self, h):
        """サイドパートの流しバング：左で分けて、ボリュームを右のこめかみへ流す。"""
        x, y, z = h[:, 0], h[:, 1], h[:, 2]
        shell = ellipsoid(h, (0.0, 0.69, -0.015), (0.352, 0.365, 0.335))
        # 生えぎわ：おでこを広く出す。分け目側（-x）は短く、流す側（+x）はこめかみまで
        front = 0.9 - 0.08 * _ss(0.05, 0.3, x) - 0.14 * _ss(-0.12, -0.32, x)
        hl = front + (0.5 - front) * _ss(0.1, -0.14, z)
        d = np.maximum(shell, (hl - y) * 0.6)
        # 頭頂のふんわりしたボリューム（後ろへなでつける）
        top = ellipsoid(h, (0.04, 0.92, -0.02), (0.31, 0.16, 0.3))
        # 分け目からこめかみへ流れる大きな毛束
        sw1, _ = round_cone(h, (-0.12, 0.97, 0.14), (0.12, 0.93, 0.2), 0.075, 0.07)
        sw2, _ = round_cone(h, (0.12, 0.93, 0.2), (0.29, 0.8, 0.13), 0.07, 0.035)
        d = smin(d, top, 0.06)
        d = smin(d, smin(sw1, sw2, 0.04), 0.05)
        return d

    def collar(self, q):
        """ハイネックのえり（黒）。"""
        top = 0.63 if self.c.pose == "stand" else 0.48
        t = q - np.array((0.0, top - 0.04, 0.0), F)
        r = np.sqrt(t[:, 0] ** 2 + (t[:, 2] / 0.9) ** 2)
        return np.maximum(r - 0.125, np.abs(t[:, 1]) - 0.05) - 0.01

    def extras(self, q):
        return [(self.hair(self.head_local(q)), HAIR), (self.collar(q), COLLAR)]

    # -- 色
    def colorize(self, p, n, mat):
        q = self.local(p)
        h = self.head_local(q)
        nl = np.stack([n @ self.r, n @ self.up, n @ self.f], -1)
        col = np.tile(SKIN, (len(p), 1))
        ax = np.abs(h[:, 0])

        def paint(mask, color, weight=None):
            w = mask.astype(F) if weight is None else (mask * weight).astype(F)
            col[:] = col * (1 - w[:, None]) + np.asarray(color, F) * w[:, None]

        isH = mat == HEAD
        fr = isH & (h[:, 2] > 0.12)
        # まゆ毛：まっすぐで少し太め（外側がほんの少し下がる）
        bx = ax - 0.125
        by = h[:, 1] - (BROW_Y - 0.12 * np.maximum(bx, 0) ** 1.0 * 0.5)
        paint(fr & (np.abs(bx) < 0.062) & (np.abs(by) < 0.013 - 0.05 * np.maximum(bx, 0)), BROW)
        # ほっぺ（うっすら）
        cx, cy = (ax - BLUSH_C[0]) / 0.06, (h[:, 1] - BLUSH_C[1]) / 0.04
        paint(fr, BLUSH, 0.55 * _ss(1.0, 0.5, np.sqrt(cx * cx + cy * cy)))
        blush_marks(paint, fr, h, ax, BLUSH_C, (0.06, 0.045), self.c.blush)
        # 口：ふだんはやさしいほほえみ、しゃべると口が開く
        mf = isH & (h[:, 2] > 0.18)
        mo = self.c.mouth_open
        if mo > 0.05:
            ox, oy = h[:, 0] / 0.045, (h[:, 1] - MOUTH_Y) / (0.035 * mo + 0.01)
            r = np.sqrt(ox * ox + oy * oy)
            m = mf & (h[:, 1] < MOUTH_Y + 0.004)
            paint(m, LINE, _ss(1.15, 1.0, r))
            paint(m, MOUTH_DARK, _ss(1.0, 0.9, r))
            tx, ty = h[:, 0] / 0.028, (h[:, 1] - MOUTH_Y + 0.026 * mo) / (0.016 * mo + 0.005)
            paint(m, TONGUE, _ss(1.0, 0.8, np.sqrt(tx * tx + ty * ty)) * _ss(1.0, 0.9, r))
        else:
            rr = np.sqrt(h[:, 0] ** 2 + (h[:, 1] - (MOUTH_Y + 0.05)) ** 2)
            paint(mf & (np.abs(rr - 0.05) < 0.0055) & (ax < 0.036) & (h[:, 1] < MOUTH_Y + 0.02), LINE)
        # 閉じ目（にっこり「∩」）
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op > 0.12:
                continue
            ex = EYE_C[0] * side
            rr = np.sqrt((h[:, 0] - ex) ** 2 + (h[:, 1] - (EYE_C[1] - 0.03)) ** 2)
            paint(fr & (np.abs(rr - 0.045) < 0.008) & (h[:, 1] > EYE_C[1] - 0.025), LINE)
        # 耳の内側
        paint((mat == EAR) & (nl[:, 2] > 0.2), SKIN_SH, 0.6)

        # 髪：こげ茶＋毛の流れにそったスジ＋毛先の明るい茶色
        isHair = mat == HAIR
        if isHair.any():
            col[isHair] = HAIR_COL
            # 分け目から右後ろへ流れる毛のスジ（濃い線）と明るい毛先
            flow = h[:, 1] + 0.45 * (h[:, 0] + 0.13) - 0.25 * h[:, 2]
            ln = np.abs(np.sin(flow * 48)) < 0.12
            paint(isHair & ln & (h[:, 1] > 0.78) & (h[:, 0] > -0.12), (0.17, 0.1, 0.07), 0.8)
            tips = _ss(0.0, 0.25, h[:, 0]) * _ss(0.97, 0.8, h[:, 1]) * _ss(0.0, 0.15, h[:, 2])
            paint(isHair & ~ln, HAIR_HI, 0.6 * tips)
            part = (np.abs(h[:, 0] + 0.15) < 0.008) & (h[:, 2] > -0.2) & (h[:, 1] > 0.9)
            paint(isHair & part, (0.15, 0.09, 0.06))

        # ジャージ：体の右（-x）は黒に赤の切り替え、左（+x）は白に黒の切り替え
        isB = (mat == BODY) | (mat == ARM)
        if isB.any():
            u = q[:, 0] * 0.9 + q[:, 1] * 1.1
            v = q[:, 0] * -1.0 + q[:, 1] * 0.7
            shard = (np.sin(u * 14) > 0.5) & (np.sin(v * 11 + 1.0) > -0.1)
            right = q[:, 0] < 0.05
            col[isB & right] = JER_BLACK
            col[isB & right & shard] = JER_RED
            col[isB & ~right] = JER_WHITE
            col[isB & ~right & shard] = JER_BLACK
            col[isB & ~right & (np.sin(u * 14 + 2.2) > 0.9)] = JER_RED
            # ラグラン袖の白いパイピング
            top = 0.63 if self.c.pose == "stand" else 0.48
            seam = np.abs(np.abs(q[:, 0]) - (0.12 + (top - q[:, 1]) * 0.75)) < 0.008
            col[(mat == BODY) & seam & (q[:, 1] > top - 0.2)] = PIPING
            # 手ははだの色
            for a in self.L["arms"]:
                hand = _len(q - np.array(a[1], F))
                paint(mat == ARM, SKIN, _ss(0.085, 0.07, hand))
        col[mat == COLLAR] = JER_BLACK
        isC = mat == COLLAR
        paint(isC & (np.abs(q[:, 1] - ((0.63 if self.c.pose == "stand" else 0.48) - 0.088)) < 0.008), PIPING)
        col[mat == LEG] = PANTS
        isF = mat == FOOT
        col[isF] = SHOE
        fy = np.array([f[0][1] for f in self.L["feet"]], F).min()
        col[isF & (q[:, 1] < fy - 0.025)] = SOLE
        col[isF & (np.abs(q[:, 1] - fy) < 0.009) & (nl[:, 0] ** 2 > 0.3)] = JER_RED

        # 目：茶色＋下を明るく＋ハイライト
        isEye = mat == EYE
        for side in (1, -1):
            ex, ey = EYE_C[0] * side, EYE_C[1]
            sel = isEye & (np.sign(h[:, 0]) == side)
            dx, dy = (h[:, 0] - ex) / self.eye_size, (h[:, 1] - ey) / self.eye_size
            paint(sel, EYE_DARK)
            paint(sel, EYE_LIGHT, 0.45 * _ss(0.0, -0.05, dy))
            hl = ((dx + 0.018) ** 2 + (dy - 0.022) ** 2) < 0.018 ** 2
            hl2 = ((dx - 0.02) ** 2 + (dy + 0.024) ** 2) < 0.008 ** 2
            paint(sel & (hl | hl2), WHITE)
        col[mat == NOSE] = SKIN_SH
        self.paint_props(q, h, mat, col, nl)
        isHt = mat == HEART
        if isHt.any():
            col[isHt] = HEART_COL
        self.paint_phone(q, mat, col)
        self.paint_winter(q, mat, col)
        if self.c.expression == "smug":
            half_lid(col, h, mat == EYE, EYE_C, SKIN, LINE)
        return col
