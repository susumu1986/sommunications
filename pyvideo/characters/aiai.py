"""白うさぎ「あいあいちゃん」の3Dモデル（すべて数式で定義）。

デザインの決まりごとは characters/AIAI.md にまとめています。
れんれんくんと同じ仕組み（Renrenクラス）を土台に、形と色を差し替えています。
pose="stand"（二足で立つ・歩く。既定）/ pose="sit"（おすわり）。
"""
import math
import numpy as np

from .renren import (Renren, half_lid, blush_marks, ellipsoid, smin, round_cone, mirror, _len, _ss, _lerp3,
                     HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL, EYE, NOSE, F, HEART, HEART_COL)

# ---- カラーパレット（4コマ漫画から採色）
FUR = np.array((0.98, 0.97, 0.95), F)       # 白い毛
SHADE = np.array((0.93, 0.90, 0.88), F)     # 口まわりのほんのりクリーム
EAR_PINK = np.array((0.97, 0.68, 0.70), F)  # 耳の内側
BLUSH = np.array((0.98, 0.62, 0.64), F)     # ほっぺ
EYE_DARK = np.array((0.24, 0.12, 0.06), F)  # 目（茶色）
EYE_LIGHT = np.array((0.55, 0.32, 0.14), F)
NOSE_COL = np.array((0.42, 0.24, 0.20), F)
LINE = np.array((0.40, 0.22, 0.12), F)
MOUTH_IN = np.array((0.75, 0.30, 0.30), F)   # 開いた口の中
TONGUE = np.array((0.98, 0.58, 0.60), F)
PAD = np.array((0.97, 0.66, 0.68), F)
WHITE = np.array((1.0, 1.0, 1.0), F)

# ---- 形（ローカル座標。立ち姿で耳の先まで約1.45）
HEAD_C, HEAD_R = (0.0, 0.66, 0.0), (0.315, 0.27, 0.27)
CHEEK_C, CHEEK_R = (0.12, 0.60, 0.06), (0.17, 0.14, 0.17)
MUZZLE_C, MUZZLE_R = (0.0, 0.59, 0.19), (0.10, 0.07, 0.08)
EAR_A, EAR_B, EAR_RA, EAR_RB = (0.12, 0.86, -0.03), (0.2, 1.13, -0.06), 0.1, 0.088
EYE_C, EYE_R = (0.12, 0.665, 0.225), (0.064, 0.068, 0.03)
NOSE_C, NOSE_R = (0.0, 0.628, 0.268), (0.028, 0.019, 0.02)
BLUSH_C = (0.18, 0.585)
HEAD_PIVOT = (0.0, 0.46, 0.0)
SANTA, TRIM, MUFFLER = 37, 38, 39      # 小物：サンタ帽（props "santa_hat"）・マフラー（props "scarf"）
SANTA_COL = np.array((0.82, 0.08, 0.14), F)
MUFFLER_COL = np.array((0.95, 0.45, 0.6), F)
APRON = 92                              # エプロン（props "apron"）
APRON_COL = np.array((1.0, 0.82, 0.86), F)
POM_R = 0.085


def layout(c):
    L = {"arms": [], "legs": [], "feet": []}
    w = c.tail_wag
    if c.pose == "sit":
        L["head_off"] = -0.02
        L["body"] = ((0.0, 0.25, -0.02), (0.33, 0.27, 0.28))
        for s in (1, -1):
            L["legs"].append(("thigh", (s * 0.19, 0.12, 0.04), (0.13, 0.11, 0.16)))
            L["feet"].append(((s * 0.2, 0.055, 0.2), (0.085, 0.06, 0.09)))
            down, up = (s * 0.09, 0.12, 0.18), (s * 0.10, 0.44, 0.24)
            L["arms"].append(((s * 0.11, 0.34, 0.11), _lerp3(down, up, c.arm_raise), 0.062, 0.058))
        L["tail"] = (0.03 * w, 0.12, -0.24)
    else:
        L["head_off"] = 0.15
        L["body"] = ((0.0, 0.36, 0.0), (0.25, 0.26, 0.23))
        for s in (1, -1):
            ph = c.walk_phase + (0 if s > 0 else math.pi)
            step = 0.075 * math.sin(ph)
            lift = 0.035 * max(0.0, math.cos(ph))
            swing = -0.08 * math.sin(ph)
            L["legs"].append(((s * 0.085, 0.2, 0.0), (s * 0.095, 0.07 + lift, step), 0.072, 0.062))
            L["feet"].append(((s * 0.095, 0.04 + lift, 0.06 + step), (0.065, 0.045, 0.115)))
            down = (s * 0.23, 0.30, 0.05 + swing)
            # arm_raise=1：片手を前に差し出す（「あのね」と声をかける・飴を渡す）
            reach = (s * 0.2, 0.42, 0.28) if s < 0 else (s * 0.13, 0.5, 0.17)
            end = _lerp3(down, reach, c.arm_raise)
            if c.hold and s == c.hold[0]:
                end = tuple(c.hold[1:])   # 手をつなぐ
            L["arms"].append(((s * 0.16, 0.49, 0.02), end, 0.058, 0.056))
        L["tail"] = (0.03 * w, 0.26, -0.2)
    return L


class Aiai(Renren):
    """1フレーム分のあいあいちゃん。色・形はクラス属性なので、継承して別のうさぎも作れる。"""

    FUR = FUR
    SHADE = SHADE
    EAR_PINK = EAR_PINK
    BLUSH_C = BLUSH_C
    BLUSH = BLUSH
    EYE_DARK = EYE_DARK
    EYE_LIGHT = EYE_LIGHT
    NOSE_COL = NOSE_COL
    LINE = LINE
    MOUTH_IN = MOUTH_IN
    TONGUE = TONGUE
    PAD = PAD
    HEAD_C = HEAD_C
    HEAD_R = HEAD_R
    CHEEK_C = CHEEK_C
    CHEEK_R = CHEEK_R
    MUZZLE_C = MUZZLE_C
    MUZZLE_R = MUZZLE_R
    EAR_A = EAR_A
    EAR_B = EAR_B
    EAR_RA = EAR_RA
    EAR_RB = EAR_RB
    EYE_C = EYE_C
    EYE_R = EYE_R
    NOSE_C = NOSE_C
    NOSE_R = NOSE_R
    HEAD_PIVOT = HEAD_PIVOT
    POM_R = POM_R
    WHITE = WHITE
    MOUTH_FLAT_TOP = False
    HEAD_SCALE = 1.33
    layout = staticmethod(layout)


    def __init__(self, c, ground_height):
        super().__init__(c, ground_height)
        self.L = self.layout(c)
        self.apply_hands(c)
        self.set_center((0.6 + 0.1 * (c.pose == "stand")) * c.squash)
        self.bound = 0.9 * self.S * max(1.0, self.HEAD_SCALE)
        extra = ()
        if "santa_hat" in c.props:
            extra += (SANTA, TRIM)
        if "scarf" in c.props:
            extra += (MUFFLER,)
        if "apron" in c.props:
            extra += (APRON,)
        if extra:
            self.mats = self.outline_mats = tuple(self.mats) + extra

    def extras(self, q):
        out = []
        if "santa_hat" in self.c.props:   # 頭の上、耳のあいだに小さなサンタ帽
            h = self.head_local(q)
            cone, _ = round_cone(h, (-0.02, 0.9, -0.01), (-0.17, 1.12, -0.05), 0.13, 0.03)
            brim = ellipsoid(h, (-0.02, 0.9, -0.01), (0.15, 0.045, 0.14))
            pom = _len(h - np.array((-0.19, 1.14, -0.055), F)) - 0.045
            out += [(cone, SANTA), (np.minimum(brim, pom), TRIM)]
        if "scarf" in self.c.props:       # 首にマフラー（前に端がたれる）
            v = q - np.array((0.0, self.L["head_off"] + 0.45, 0.0), F)
            ring = np.sqrt((np.sqrt(v[:, 0] ** 2 + (v[:, 2] * 1.05) ** 2) - 0.19) ** 2 + (v[:, 1] * 1.3) ** 2) - 0.055
            tail, _ = round_cone(q, (0.1, self.L["head_off"] + 0.43, 0.16), (0.15, self.L["head_off"] + 0.25, 0.2), 0.045, 0.04)
            out.append((smin(ring, tail, 0.03), MUFFLER))
        if "apron" in self.c.props:       # 体の前をおおうエプロン（胸あて＋すそ）
            bc, br = self.L["body"]
            bc = np.array(bc, F)
            d = ellipsoid(q, tuple(bc), (br[0] + 0.018, br[1] + 0.02, br[2] + 0.018))
            d = np.maximum(d, (bc[2] + 0.04) - q[:, 2])                    # 前側だけ
            d = np.maximum(d, q[:, 1] - (bc[1] + 0.6 * br[1]))              # 胸の高さまで
            out.append((d, APRON))
        return out

    def head_local(self, q):
        piv = np.array(self.HEAD_PIVOT, F)
        v = q - piv - np.array((0, self.L["head_off"], 0), F)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        y = v[:, 1] * cp - v[:, 2] * sp
        z = v[:, 1] * sp + v[:, 2] * cp
        cr, sr = math.cos(self.roll), math.sin(self.roll)
        x = v[:, 0] * cr - y * sr
        y2 = v[:, 0] * sr + y * cr
        if self.yaw_h:
            cy_, sy_ = math.cos(self.yaw_h), math.sin(self.yaw_h)
            x, z = x * cy_ - z * sy_, x * sy_ + z * cy_
        k = self.HEAD_SCALE   # 頭を大きく（首の付け根を中心に拡大。ちびキャラの頭身）
        if k != 1.0:
            return np.stack([x, y2, z], -1) / k + piv
        return np.stack([x, y2, z], -1) + piv

    def _ears(self, h):
        """長い耳。tail_wag で少しぴょこぴょこ揺れる。"""
        ears = []
        for s in (1, -1):
            wob = 0.03 * self.c.tail_wag * s
            a = (s * self.EAR_A[0], self.EAR_A[1], self.EAR_A[2])
            b = (s * self.EAR_B[0] + wob, self.EAR_B[1], self.EAR_B[2])
            dr = getattr(self.c, "ear_droop", 0.0) * 1.5   # 耳をたらす：付け根を中心に外・下へ
            if dr:
                vx, vy = b[0] - a[0], b[1] - a[1]
                cd, sd = math.cos(dr), math.sin(dr)
                b = (a[0] + vx * cd + s * vy * sd, a[1] - abs(vx) * sd * 0 + vy * cd, b[2] - 0.05 * dr)
            d, hh = round_cone(h, a, b, self.EAR_RA, self.EAR_RB, zscale=2.0)
            ears.append((d, hh))
        return ears

    def _parts(self, q):
        h = self.head_local(q)
        hm = mirror(h)
        head = ellipsoid(h, self.HEAD_C, self.HEAD_R)
        head = smin(head, ellipsoid(hm, self.CHEEK_C, self.CHEEK_R), 0.06)
        head = smin(head, ellipsoid(h, self.MUZZLE_C, self.MUZZLE_R), 0.04)
        (e1, _), (e2, _) = self._ears(h)
        ear = np.minimum(e1, e2)

        L = self.L
        body = ellipsoid(q, *L["body"])
        arm = np.minimum(*[round_cone(q, *a)[0] for a in L["arms"]])
        legs = [ellipsoid(q, lg[1], lg[2]) if lg[0] == "thigh" else round_cone(q, *lg)[0]
                for lg in L["legs"]]
        leg = np.minimum(*legs)
        foot = np.minimum(*[ellipsoid(q, fc, fr) for fc, fr in L["feet"]])
        tail = _len(q - np.array(L["tail"], F)) - self.POM_R  # まんまるのしっぽ

        eyes = np.full(len(q), 1e3, F)
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op <= 0.12:
                continue
            ec = (self.EYE_C[0] * side, self.EYE_C[1], self.EYE_C[2])
            k = self.eye_size
            eyes = np.minimum(eyes, ellipsoid(h, ec, (self.EYE_R[0] * k, self.EYE_R[1] * op * k, self.EYE_R[2])))
        nose = ellipsoid(h, self.NOSE_C, self.NOSE_R)
        return [head, ear, body, arm, leg, foot, tail], eyes, nose

    def colorize(self, p, n, mat):
        q = self.local(p)
        h = self.head_local(q)
        nl = np.stack([n @ self.r, n @ self.up, n @ self.f], -1)
        col = np.tile(self.FUR, (len(p), 1))
        ax = np.abs(h[:, 0])

        def paint(mask, color, weight=None):
            w = mask.astype(F) if weight is None else (mask * weight).astype(F)
            col[:] = col * (1 - w[:, None]) + np.asarray(color, F) * w[:, None]

        isH = mat == HEAD
        # 口まわりはほんのりクリーム
        paint(isH, self.SHADE, 0.6 * _ss(0.03, 0.0, ellipsoid(h, self.MUZZLE_C, self.MUZZLE_R)))
        # ほっぺ
        cx, cy = (ax - self.BLUSH_C[0]) / 0.06, (h[:, 1] - self.BLUSH_C[1]) / 0.045
        paint(isH & (h[:, 2] > 0.05), self.BLUSH, 0.85 * _ss(1.0, 0.55, np.sqrt(cx * cx + cy * cy)))
        blush_marks(paint, isH & (h[:, 2] > 0.05), h, ax, self.BLUSH_C, (0.06, 0.045), self.c.blush)
        # 口
        mf = isH & (h[:, 2] > 0.17)
        mo = max(self.c.mouth_open, 1.0 if self.c.expression == "talk" else 0.0)
        if mo > 0.05:
            # 開いた口（「あのね！」「えっ!?」）
            wide = 0.048 if self.c.expression == "happy" else 0.038
            ox, oy = h[:, 0] / wide, (h[:, 1] - 0.572) / (0.034 * mo + 0.008)
            r = np.sqrt(ox * ox + oy * oy)
            if self.MOUTH_FLAT_TOP or self.c.expression == "happy":  # 上が平らな「D」型の笑い口
                mf = mf & (h[:, 1] < 0.572)
            paint(mf, self.LINE, _ss(1.15, 1.0, r))
            paint(mf, self.MOUTH_IN, _ss(1.0, 0.9, r))
            tx, ty = h[:, 0] / 0.026, (h[:, 1] - 0.565 + 0.016 * mo) / (0.014 * mo + 0.004)
            paint(mf & (h[:, 1] < 0.565), self.TONGUE, _ss(1.0, 0.8, np.sqrt(tx * tx + ty * ty)))
            paint(mf & (np.abs(h[:, 0]) < 0.005) & (h[:, 1] > 0.585) & (h[:, 1] < 0.61), self.LINE)
        else:
            line = (np.abs(h[:, 0]) < 0.0055) & (h[:, 1] < 0.61) & (h[:, 1] > 0.585)
            arc_r = np.sqrt((ax - 0.027) ** 2 + (h[:, 1] - 0.588) ** 2)
            arc = (np.abs(arc_r - 0.027) < 0.0058) & (h[:, 1] < 0.59)
            paint(mf & (line | arc), self.LINE)
        # 目：閉じ目 or まつげ
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            ex, ey = self.EYE_C[0] * side, self.EYE_C[1]
            if op <= 0.12:
                rr = np.sqrt((h[:, 0] - ex) ** 2 + (h[:, 1] - (ey - 0.03)) ** 2)
                closed = (np.abs(rr - 0.045) < 0.0085) & (h[:, 1] > ey - 0.025)
                paint(isH & (h[:, 2] > 0) & closed, self.LINE)
                continue
            # 外側にぴょんと はねたまつげ（女の子らしさ）
            lx = (h[:, 0] - ex) * side
            ly = h[:, 1] - ey
            # 目のふち（外側上）から短く外へ。長いと眉毛に見えて怒り顔になるので注意
            lash = (lx > 0.04) & (lx < 0.066) & (np.abs(ly - (0.043 + 0.45 * (lx - 0.04))) < 0.0055 * op)
            # 4コマの絵に合わせて、まつげは描かない（丸い黒目だけ）


        # 耳の内側ピンク
        isE = mat == EAR
        for s, (d, eh) in zip((1, -1), self._ears(h)):
            axis_x = s * (self.EAR_A[0] + (self.EAR_B[0] - self.EAR_A[0]) * eh)
            rad = self.EAR_RA + (self.EAR_RB - self.EAR_RA) * eh
            inner = (np.abs(h[:, 0] - axis_x) < 0.55 * rad) & (eh > 0.08) & (eh < 0.93)
            paint(isE & inner & (nl[:, 2] > 0.25) & (np.sign(h[:, 0]) == s), self.EAR_PINK)

        # 足の裏の肉球（おすわりの時だけ見える）
        isF = mat == FOOT
        if self.c.pose == "sit":
            fc = np.array(self.L["feet"][0][0], F)
            fq = mirror(q) - fc
            pad = ((fq[:, 0] / 0.033) ** 2 + ((fq[:, 1] + 0.005) / 0.026) ** 2) < 1
            paint(isF & (nl[:, 2] > 0.45) & pad, self.PAD)

        # 目
        isEye = mat == EYE
        for side in (1, -1):
            ex, ey = self.EYE_C[0] * side, self.EYE_C[1]
            sel = isEye & (np.sign(h[:, 0]) == side)
            dx, dy = (h[:, 0] - ex) / self.eye_size, (h[:, 1] - ey) / self.eye_size
            paint(sel, self.EYE_DARK)
            paint(sel, self.EYE_LIGHT, 0.2 * _ss(0.0, -0.055, dy))
            hl = ((dx + 0.018) ** 2 + (dy - 0.022) ** 2) < 0.019 ** 2
            hl2 = ((dx - 0.02) ** 2 + (dy + 0.024) ** 2) < 0.008 ** 2
            paint(sel & (hl | hl2), self.WHITE)
        col[mat == NOSE] = self.NOSE_COL
        if self.c.expression == "smug":
            half_lid(col, h, isEye, self.EYE_C, self.FUR, self.LINE)
        col[mat == SANTA] = SANTA_COL
        col[mat == TRIM] = self.WHITE
        col[mat == MUFFLER] = MUFFLER_COL
        if "apron" in self.c.props:
            isA = mat == APRON
            col[isA] = APRON_COL
            bc, br = self.L["body"]
            hem = q[:, 1] < bc[1] - 0.62 * br[1]                             # すその白いフリル
            dots = (np.sin(q[:, 0] * 70) * np.sin(q[:, 1] * 70)) > 0.75        # 白い水玉
            col[isA & (hem | dots)] = self.WHITE
        col[mat == HEART] = HEART_COL
        self.paint_phone(q, mat, col)
        self.paint_winter(q, mat, col)
        return col
