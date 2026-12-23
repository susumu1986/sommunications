"""柴犬「れんれんくん」の3Dモデル（すべて数式で定義）。

デザインの決まりごとは characters/RENREN.md にまとめています。
座標はキャラ基準のローカル座標（足元が原点、y=上、z=正面、x=キャラの左右）。
座った高さ約1.1・立った高さ約1.25（2頭身・頭が大きく丸いちびキャラ）。
pose="sit"（おすわり）と pose="stand"（二足歩行。walk_phase で歩く）の2姿勢。
"""
import math
import numpy as np

F = np.float32

# マテリアルID（renderer側のIDと重ならない番号）
HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL, EYE, NOSE = range(20, 29)
BOW = 35  # 蝶ネクタイ（props=("bowtie",)）
HEART = 40  # 両手で抱えるハート（props=("heart",)）
HEART_COL = np.array((0.96, 0.42, 0.62), F)
CAP, CAP_POM, SNACK = 41, 42, 43   # ナイトキャップ（props "nightcap"）・おやつの袋（props "snack"）
CAP_COL = np.array((0.36, 0.48, 0.78), F)
CAP_BAND = np.array((0.52, 0.64, 0.9), F)
SNACK_COL = np.array((0.22, 0.45, 0.88), F)
SNACK_YEL = np.array((1.0, 0.8, 0.25), F)
SNACK_ORG = np.array((0.98, 0.5, 0.18), F)
BAGS = np.array((0.5, 0.36, 0.55), F)   # 寝不足のくま
SCARF_R, CUP, GIFT, MUFF = 44, 45, 46, 47
CARD = 48   # クリスマスカード（props "card"）
CAKE = 49   # ショートケーキ（props "cake"：お皿にのせて両手で持つ）   # 冬の小物：赤いチェックのマフラー("scarf_red")・ココアのカップ("cocoa")・プレゼント("gift"/"gift_red")・耳あて("earmuffs")
PHONE = 36  # スマホ（props=("phone",)。おすわりで arm_raise≈1 のとき両手で持つ）
PHONE_CASE = np.array((0.96, 0.62, 0.72), F)
PHONE_SCREEN = np.array((0.80, 0.93, 1.0), F)
MOUTH_DARK = np.array((0.55, 0.18, 0.16), F)
TONGUE = np.array((0.98, 0.55, 0.55), F)
BOW_COL = np.array((0.22, 0.22, 0.28), F)
FUR_MATS = (HEAD, EAR, BODY, ARM, LEG, FOOT, TAIL)
MATS = FUR_MATS + (EYE, NOSE)

# ---- カラーパレット（イラストから採色）
ORANGE = np.array((0.84, 0.52, 0.22), F)   # 毛の色（4コマ漫画の、黄みのある明るい柴色）
CREAM = np.array((1.00, 0.90, 0.74), F)    # 口まわり・麻呂眉・お腹・足先
BLUSH = np.array((0.98, 0.60, 0.58), F)    # ほっぺ
EYE_DARK = np.array((0.17, 0.08, 0.04), F)  # 目（こげ茶）
EYE_LIGHT = np.array((0.45, 0.25, 0.10), F)
NOSE_COL = np.array((0.22, 0.12, 0.08), F)
LINE = np.array((0.40, 0.22, 0.12), F)     # 口・閉じ目の線（茶色）
PAD = np.array((0.78, 0.47, 0.40), F)      # 肉球
WHITE = np.array((1.0, 1.0, 1.0), F)

# ---- 形のパラメータ（ローカル座標）
HEAD_C, HEAD_R = (0.0, 0.66, 0.0), (0.37, 0.315, 0.32)
CHEEK_C, CHEEK_R = (0.15, 0.585, 0.07), (0.19, 0.16, 0.19)
MUZZLE_C, MUZZLE_R = (0.0, 0.585, 0.22), (0.13, 0.09, 0.10)
EAR_A, EAR_B, EAR_RA, EAR_RB = (0.19, 0.86, -0.02), (0.27, 1.07, 0.0), 0.13, 0.05
EYE_C, EYE_R = (0.135, 0.67, 0.27), (0.062, 0.072, 0.035)
NOSE_C, NOSE_R = (0.0, 0.632, 0.312), (0.046, 0.031, 0.03)
BROW_C = (0.105, 0.79)
BLUSH_C = (0.215, 0.585)
TAIL_R, TAIL_r = 0.08, 0.092  # ふさふさの巻きしっぽ（大きめ）
HEAD_PIVOT = (0.0, 0.48, 0.0)
FOOT_R = {"sit": (0.095, 0.068, 0.075), "stand": (0.078, 0.05, 0.1)}


def _lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


BLUSH_DEEP = np.array((0.95, 0.40, 0.42), F)
BLUSH_LINE = np.array((0.86, 0.30, 0.32), F)


def blush_marks(paint, mask, h, ax, center, size, amount):
    """照れ：ほっぺを濃く大きく塗り、amount が大きいと「///」の斜線を足す。"""
    if amount <= 0.01:
        return
    cx0, cy0 = center
    sx, sy = size
    k = 1 + 0.45 * amount
    cx, cy = (ax - cx0) / (sx * k), (h[:, 1] - cy0) / (sy * k)
    paint(mask, BLUSH_DEEP, min(amount, 1.0) * 0.85 * _ss(1.0, 0.45, np.sqrt(cx * cx + cy * cy)))
    if amount > 0.45:
        a = min((amount - 0.45) / 0.3, 1.0)
        for off in (-0.022, 0.0, 0.022):
            u = ax - cx0 - off
            v = h[:, 1] - cy0
            across = np.abs(u * 0.87 - v * 0.5)   # 斜め線（外側が上）
            along = np.abs(u * 0.5 + v * 0.87)
            paint(mask & (across < 0.0042) & (along < 0.018), BLUSH_LINE, a)


def layout(c):
    """姿勢ごとの体のパーツ配置。左右(side=+1/-1)で別々に計算する（歩行で左右が違うため）。"""
    L = {"arms": [], "legs": [], "feet": []}
    w = c.tail_wag
    if c.pose == "stand":
        L["head_off"] = 0.15
        L["body"] = ((0.0, 0.37, 0.0), (0.29, 0.27, 0.25))
        for s in (1, -1):
            ph = c.walk_phase + (0 if s > 0 else math.pi)
            step = 0.075 * math.sin(ph)
            lift = 0.035 * max(0.0, math.cos(ph))
            swing = -0.08 * math.sin(ph)
            L["legs"].append(((s * 0.10, 0.21, 0.0), (s * 0.11, 0.075 + lift, step), 0.085, 0.075))
            L["feet"].append(((s * 0.11, 0.045 + lift, 0.045 + step), FOOT_R["stand"]))
            down = (s * 0.27, 0.30, 0.05 + swing)
            fist = (s * 0.12, 0.58, 0.21)  # 胸の前でぐっと握る（「よし、いける！」）
            end = _lerp3(down, fist, c.arm_raise)
            if c.hold and s == c.hold[0]:
                end = tuple(c.hold[1:])   # 手をつなぐ：手先を相手との真ん中へ
            L["arms"].append(((s * 0.19, 0.50, 0.02), end, 0.07, 0.068))
        L["tail"] = (0.10 + 0.05 * w, 0.33 + 0.02 * abs(w), -0.2)
    else:
        L["head_off"] = 0.0
        L["body"] = ((0.0, 0.28, -0.02), (0.36, 0.3, 0.3))
        for s in (1, -1):
            L["legs"].append(("thigh", (s * 0.21, 0.13, 0.04), (0.14, 0.12, 0.17)))
            L["feet"].append(((s * 0.22, 0.06, 0.2), FOOT_R["sit"]))
            down = (s * 0.10, 0.10, 0.20)
            up = (s * 0.11, 0.45, 0.27)
            L["arms"].append(((s * 0.12, 0.36, 0.13), _lerp3(down, up, c.arm_raise), 0.075, 0.07))
        L["tail"] = (0.16 + 0.05 * w, 0.31 + 0.02 * abs(w), -0.22)
    return L


# ---------------------------------------------------------------- SDFの部品

def _len(v):
    return np.sqrt(np.sum(v * v, axis=-1))


def ellipsoid(q, c, r):
    r = np.asarray(r, F)
    d = (q - np.asarray(c, F))
    k0 = _len(d / r)
    k1 = _len(d / (r * r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def round_cone(q, a, b, ra, rb, zscale=1.0):
    a = np.asarray(a, F)
    b = np.asarray(b, F)
    pa = q - a
    pa = pa * np.array((1, 1, zscale), F)
    ba = (b - a) * np.array((1, 1, zscale), F)
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return (_len(pa - ba * h[:, None]) - (ra + (rb - ra) * h)) / zscale, h


def mirror(q):
    """左右対称パーツ用：xを絶対値にする。"""
    m = q.copy()
    m[:, 0] = np.abs(m[:, 0])
    return m


def lerp_(a, b, t):
    return a + (b - a) * t


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def half_lid(col, h, is_eye, eye_c, fur, line):
    """半目（したり顔・ジト目）：目の上半分を毛の色のまぶたで隠し、境目に線を引く。"""
    dy = h[:, 1] - eye_c[1]
    lid_y = 0.004 + 0.12 * np.abs(np.abs(h[:, 0]) - eye_c[0])  # 少しだけ外側が下がる
    col[is_eye & (dy > lid_y + 0.008)] = fur
    col[is_eye & (np.abs(dy - lid_y) <= 0.008)] = line


# ---------------------------------------------------------------- 本体

class Renren:
    """1フレーム分のれんれんくん。renderer.World から使われる。"""

    mats = MATS
    outline_mats = MATS
    HEAD_SCALE = 1.3
    EAR_A_R, EAR_B_R = EAR_A, EAR_B   # 耳（ear_droop で耳先を動かす）

    def __init__(self, c, ground_height):
        self.c = c
        self.S = c.radius / 0.5  # radius=0.5 で座高約1.1
        gy = float(ground_height(np.array(c.x, F), np.array(c.z, F)))
        self.o = np.array([c.x, gy + c.bob - 0.01, c.z], F)
        f = np.array([math.sin(c.yaw), 0, math.cos(c.yaw)], F)
        self.f = f
        self.r = np.array([f[2], 0, -f[0]], F)
        self.up = np.array([0, 1, 0], F)
        self.sq = c.squash
        if "bowtie" in c.props:
            self.mats = self.outline_mats = tuple(self.mats) + (BOW,)
        if "phone" in c.props:
            self.mats = self.outline_mats = tuple(self.mats) + (PHONE,)
        if "heart" in c.props:
            self.mats = self.outline_mats = tuple(self.mats) + (HEART,)
        if "nightcap" in c.props:
            self.mats = self.outline_mats = tuple(self.mats) + (CAP, CAP_POM)
        if "snack" in c.props:
            self.mats = self.outline_mats = tuple(self.mats) + (SNACK,)
        for pr, m in (("scarf_red", SCARF_R), ("scarf_cream", SCARF_R), ("card", CARD), ("cake", CAKE), ("cocoa", CUP), ("gift", GIFT), ("gift_red", GIFT), ("earmuffs", MUFF)):
            if pr in c.props and m not in self.mats:
                self.mats = self.outline_mats = tuple(self.mats) + (m,)
        self.L = layout(c)
        self.apply_hands(c)
        # 体を前に倒す（lean）：足元の少し前を支点に回す
        self.lean = getattr(c, "lean", 0.0)
        self.lean_piv = np.array((0.0, 0.0, 0.22), F)
        if self.lean < 0:   # あおむけ・もたれる：背中側を支点に後ろへ倒す
            self.lean_piv = np.array((0.0, 0.0, -0.3), F)
        self.press = getattr(c, "press", 0.0)
        self.set_center((0.55 + 0.1 * (c.pose == "stand")) * c.squash)
        # 耳を垂らす：付け根を中心に、耳先を外側・下へ回す
        droop = getattr(c, "ear_droop", 0.0) * 1.35
        ea, eb = np.array(self.EAR_A_R, F), np.array(self.EAR_B_R, F)
        v = eb - ea
        cd, sd = math.cos(droop), math.sin(droop)
        self.ear_b = tuple(ea + np.array((v[0] * cd + v[1] * sd, -v[0] * sd + v[1] * cd, v[2] - 0.04 * droop), F))
        self.eye_size = getattr(c, "eye_size", 1.0)
        self.yaw_h = getattr(c, "head_turn", 0.0)
        self.bound = 0.8 * self.S * max(1.0, self.HEAD_SCALE)
        # 頭の回転（見上げる・首かしげ）
        self.pitch = 0.35 * c.look_up
        self.roll = c.head_tilt
        # 目の状態：左右それぞれ 開き具合（0なら にっこり閉じ目）
        if c.expression == "happy":
            self.eye_open = (0.0, 0.0)
        elif c.expression == "wink":
            self.eye_open = (max(c.blink, 0.0), 0.0)  # (右目, 左目)
        elif c.expression == "smug":
            self.eye_open = (c.blink, c.blink)  # 半目は色付けで「まぶた」を描く
        else:
            self.eye_open = (c.blink, c.blink)

    # -- 座標変換
    def local(self, p):
        d = p - self.o
        q = np.stack([d @ self.r, d @ self.up, d @ self.f], -1) / self.S
        s = math.sqrt(self.sq)
        q[:, 1] /= self.sq
        q[:, 0] *= s
        q[:, 2] *= s
        if self.lean:
            cl, sl = math.cos(self.lean), math.sin(self.lean)
            v = q - self.lean_piv
            y = v[:, 1] * cl + v[:, 2] * sl
            z = -v[:, 1] * sl + v[:, 2] * cl
            q = np.stack([v[:, 0], y, z], -1) + self.lean_piv
        return q

    def apply_hands(self, c):
        """hands=(右手, 左手) で手先を好きな位置へ（細かいしぐさ用）。"""
        hands = getattr(c, "hands", None)
        if hands:
            for i, tgt in enumerate(hands[:len(self.L["arms"])]):
                if tgt is not None:
                    a = self.L["arms"][i]
                    self.L["arms"][i] = (a[0], tuple(tgt), a[2], a[3])

    def set_center(self, cy):
        """当たり判定の中心（lean で前に倒れたぶんも動かす）。"""
        pz = float(self.lean_piv[2])
        ly = cy * math.cos(self.lean) + pz * math.sin(self.lean)
        lz = cy * math.sin(self.lean) - pz * math.cos(self.lean) + pz
        self.center = self.o + (self.up * ly + self.f * lz) * self.S

    def dist_scale(self):
        return self.S * min(self.sq, 1 / math.sqrt(self.sq))

    def head_local(self, q):
        """頭の回転を打ち消した座標（頭パーツはこの座標で評価）。"""
        piv = np.array(HEAD_PIVOT, F)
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

    def tail_center(self):
        return self.L["tail"]

    # -- 距離関数
    def _parts(self, q):
        h = self.head_local(q)
        hm = mirror(h)
        head = ellipsoid(h, HEAD_C, HEAD_R)
        head = smin(head, ellipsoid(hm, CHEEK_C, CHEEK_R), 0.06)
        head = smin(head, ellipsoid(h, MUZZLE_C, MUZZLE_R), 0.05)
        ear, _ = round_cone(hm, EAR_A, self.ear_b, EAR_RA, EAR_RB, zscale=2.2)

        L = self.L
        body = ellipsoid(q, *L["body"])
        arm = np.minimum(*[round_cone(q, *a)[0] for a in L["arms"]])
        legs = []
        for lg in L["legs"]:
            legs.append(ellipsoid(q, lg[1], lg[2]) if lg[0] == "thigh" else round_cone(q, *lg)[0])
        leg = np.minimum(*legs)
        foot = np.minimum(*[ellipsoid(q, fc, fr) for fc, fr in L["feet"]])
        t = q - np.array(self.tail_center(), F)
        tail = _len(np.stack([_len(t[:, 1:]) - TAIL_R, t[:, 0]], -1)) - TAIL_r

        eyes = np.full(len(q), 1e3, F)
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op <= 0.12:
                continue  # 閉じ目は線で描く（色付けで処理）
            ec = (EYE_C[0] * side, EYE_C[1], EYE_C[2])
            er = (EYE_R[0] * self.eye_size, EYE_R[1] * op * self.eye_size, EYE_R[2])
            eyes = np.minimum(eyes, ellipsoid(h, ec, er))
        nose = ellipsoid(h, NOSE_C, NOSE_R)
        return [head, ear, body, arm, leg, foot, tail], eyes, nose

    def sdf(self, p):
        q = self.local(p)
        fur, eyes, nose = self._parts(q)
        head, ear, body, arm, leg, foot, tail = fur
        d = smin(head, ear, 0.035)
        d = smin(d, body, 0.07)
        d = smin(d, arm, 0.03)
        d = smin(d, leg, 0.05)
        d = smin(d, foot, 0.03)
        d = smin(d, tail, 0.03)
        fur_mat = np.array(FUR_MATS)[np.argmin(np.stack(fur, 0), 0)]
        parts = [d, eyes, nose]
        mats = [fur_mat, EYE, NOSE]
        if "bowtie" in self.c.props:
            parts.append(self.bowtie(self.head_local(q)))
            mats.append(BOW)
        if "phone" in self.c.props:
            parts.append(self.phone(q)[0])
            mats.append(PHONE)
        if "heart" in self.c.props:
            parts.append(self.heart(q))
            mats.append(HEART)
        if "nightcap" in self.c.props:
            cap, pom = self.nightcap(self.head_local(q))
            parts += [cap, pom]
            mats += [CAP, CAP_POM]
        if "snack" in self.c.props:
            parts.append(self.snack(q)[0])
            mats.append(SNACK)
        for d_, m_ in self.winter(q):   # 冬の小物（マフラー・耳あて・ココア・プレゼント）
            parts.append(d_)
            mats.append(m_)
        for d_, m_ in self.extras(q):   # 継承したキャラの小物（サンタ帽・マフラーなど）
            parts.append(d_)
            mats.append(m_)
        dd = np.stack(parts, 0)
        which = dd.argmin(0)
        mat = np.choose(which, mats)
        d = dd.min(0)
        if self.press > 0:   # ガラスに顔をむぎゅっ：前を平らに切る
            d = np.maximum(d, q[:, 2] - lerp_(0.75, 0.2, self.press))
        return d * self.dist_scale(), mat

    def extras(self, q):
        return []

    # ---- 冬の小物
    def scarf_geo(self, q):
        """首まわりのマフラー：(距離, 輪の局所座標)"""
        stand = self.c.pose == "stand"
        y0 = 0.35 + self.L["head_off"]
        rx, rz = (0.235, 0.215) if stand else (0.29, 0.27)
        v = q - np.array((0.0, y0, -0.01 if stand else -0.02), F)
        ring = np.sqrt((np.sqrt((v[:, 0] / rx) ** 2 + (v[:, 2] / rz) ** 2) - 1.0) ** 2 * (0.5 * (rx + rz)) ** 2
                       + (v[:, 1] * 1.15) ** 2) - 0.062
        tail, _ = round_cone(q, (0.11, y0 - 0.01, rz + 0.02), (0.15, y0 - 0.24, rz + 0.06), 0.055, 0.05)
        return smin(ring, tail, 0.03), v

    def cup_centers(self):
        return [tuple(np.array(a[1], F) + np.array((0.0, 0.06, 0.05), F)) for a in self.L["arms"]]

    def cups(self, q):
        d = np.full(len(q), 1e3, F)
        for c in self.cup_centers():
            v = q - np.array(c, F)
            r = 0.058 - 0.12 * (0.075 - v[:, 1]) * 0.15
            dx = np.sqrt(v[:, 0] ** 2 + v[:, 2] ** 2) - r
            dy = np.abs(v[:, 1]) - 0.075
            d = np.minimum(d, np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) + np.minimum(np.maximum(dx, dy), 0) - 0.006)
        return d

    def gift_geo(self, q):
        v = q - np.array(self.heart_at(), F) + np.array((0, 0.02, 0.0), F)
        b = (0.11, 0.09, 0.075)
        r = 0.012
        qx, qy, qz = np.abs(v[:, 0]) - b[0] + r, np.abs(v[:, 1]) - b[1] + r, np.abs(v[:, 2]) - b[2] + r
        box = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + \
            np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r
        vm = v.copy()
        vm[:, 0] = np.abs(vm[:, 0])
        bow = ellipsoid(vm, (0.04, 0.115, 0.0), (0.045, 0.03, 0.022))
        return np.minimum(box, bow), v

    def card_geo(self, q):
        """両手で胸の前に持つカード（少し上を向けて傾ける）"""
        c = np.array(self.heart_at(), F) + np.array((0.0, 0.02, -0.01), F)
        v = q - c
        a = -0.35
        y = v[:, 1] * math.cos(a) - v[:, 2] * math.sin(a)
        z = v[:, 1] * math.sin(a) + v[:, 2] * math.cos(a)
        v = np.stack([v[:, 0], y, z], 1)
        b = (0.075, 0.1, 0.006)
        qx, qy, qz = np.abs(v[:, 0]) - b[0], np.abs(v[:, 1]) - b[1], np.abs(v[:, 2]) - b[2]
        d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + \
            np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - 0.002
        return d, v

    def cake_geo(self, q):
        """お皿にのったホールケーキ（いちご3つ）。両手の間の少し前。"""
        c = np.array(self.heart_at(), F) + np.array((0.0, -0.02, 0.04), F)
        v = q - c
        rr = np.sqrt(v[:, 0] ** 2 + v[:, 2] ** 2)
        plate = np.maximum(np.maximum(np.abs(v[:, 0]) - 0.15, np.abs(v[:, 2]) - 0.12), np.abs(v[:, 1]) - 0.008) - 0.004
        cake = np.maximum(rr - 0.1, np.abs(v[:, 1] - 0.05) - 0.042) - 0.006
        d = np.minimum(plate, cake)
        for a in (0.4, 2.5, 4.6):
            b = v - np.array((0.055 * math.cos(a), 0.112, 0.055 * math.sin(a)), F)
            d = np.minimum(d, np.sqrt(b[:, 0] ** 2 + (b[:, 1] * 0.85) ** 2 + b[:, 2] ** 2) - 0.024)
        return d, v

    def muff_geo(self, h):
        hc = getattr(self, "HEAD_C", HEAD_C)
        hr = getattr(self, "HEAD_R", HEAD_R)
        cy = hc[1] + 0.01
        hm = mirror(h)
        muff = ellipsoid(hm, (hr[0] + 0.01, cy, 0.0), (0.065, 0.105, 0.105))
        R = hr[0] + 0.015
        ring = np.sqrt((np.sqrt(h[:, 0] ** 2 + ((h[:, 1] - cy) * 0.95) ** 2) - R) ** 2 + (h[:, 2] + 0.02) ** 2) - 0.024
        ring = np.maximum(ring, cy - h[:, 1])
        return np.minimum(muff, ring)

    def winter(self, q):
        pr = self.c.props
        out = []
        if "scarf_red" in pr or "scarf_cream" in pr:
            out.append((self.scarf_geo(q)[0], SCARF_R))
        if "card" in pr:
            out.append((self.card_geo(q)[0], CARD))
        if "cake" in pr:
            out.append((self.cake_geo(q)[0], CAKE))
        if "cocoa" in pr:
            out.append((self.cups(q), CUP))
        if "gift" in pr or "gift_red" in pr:
            out.append((self.gift_geo(q)[0], GIFT))
        if "earmuffs" in pr:
            out.append((self.muff_geo(self.head_local(q)), MUFF))
        return out

    def paint_winter(self, q, mat, col):
        sel = mat == CAKE
        if sel.any():   # お皿は白、スポンジはクリーム、上はまっ白、いちごは赤
            _, v = self.cake_geo(q[sel])
            rr = np.sqrt(v[:, 0] ** 2 + v[:, 2] ** 2)
            c = np.tile(np.array((0.92, 0.93, 0.97), F), (sel.sum(), 1))
            sp = (v[:, 1] > 0.004) & (rr < 0.112)
            c[sp] = (1.0, 0.96, 0.88)
            c[sp & (np.abs(v[:, 1] - 0.045) < 0.009)] = (0.95, 0.45, 0.5)
            c[sp & (v[:, 1] > 0.085)] = (1.0, 0.99, 0.97)
            c[v[:, 1] > 0.1] = (0.9, 0.15, 0.2)
            col[sel] = c
        sel = mat == CARD
        if sel.any():   # カード：白地に赤い縁どり・緑のツリー
            _, v = self.card_geo(q[sel])
            c = np.tile(np.array((0.99, 0.97, 0.92), F), (sel.sum(), 1))
            edge = (np.abs(v[:, 0]) > 0.06) | (np.abs(v[:, 1]) > 0.085)
            c[edge] = (0.85, 0.2, 0.2)
            tree = (np.abs(v[:, 0]) < (0.035 - (v[:, 1] + 0.03) * 0.45)) & (v[:, 1] > -0.03) & (v[:, 1] < 0.05)
            c[tree & ~edge] = (0.2, 0.55, 0.3)
            c[(np.abs(v[:, 0]) < 0.04) & (np.abs(v[:, 1] + 0.055) < 0.006)] = (0.85, 0.2, 0.2)
            col[sel] = c
        sel = (mat == SCARF_R) & ("scarf_cream" in self.c.props)
        if sel.any():   # クリーム色の無地マフラー（ふち編み）
            _, v = self.scarf_geo(q[sel])
            c = np.tile(np.array((0.95, 0.9, 0.8), F), (sel.sum(), 1))
            c[np.sin(v[:, 1] * 60) > 0.85] = (0.88, 0.82, 0.72)
            col[sel] = c
            return self._paint_rest(q, mat, col)
        return self._paint_rest(q, mat, col)

    def _paint_rest(self, q, mat, col):
        sel = (mat == SCARF_R) & ("scarf_red" in self.c.props)
        if sel.any():   # 赤いタータンチェック
            _, v = self.scarf_geo(q[sel])
            ang = np.arctan2(v[:, 0], v[:, 2])
            u1, u2 = np.sin(ang * 7 + v[:, 1] * 8), np.sin(v[:, 1] * 55 + q[sel][:, 0] * 6)
            c = np.tile(np.array((0.8, 0.13, 0.14), F), (sel.sum(), 1))
            c[u1 > 0.82] = (0.13, 0.36, 0.2)
            c[u2 > 0.88] = (0.13, 0.36, 0.2)
            c[(u1 > 0.72) & (u2 > 0.8)] = (0.1, 0.12, 0.1)
            c[np.abs(u1) < 0.08] = (0.98, 0.82, 0.3)
            col[sel] = c
        sel = mat == CUP
        if sel.any():   # 紙コップ：白・茶色のスリーブ・ふた
            qq = q[sel]
            best = np.full(sel.sum(), 1e3, F)
            ys = np.zeros(sel.sum(), F)
            for c0 in self.cup_centers():   # いちばん近いカップの高さで塗り分け
                dd = (qq[:, 0] - c0[0]) ** 2 + (qq[:, 1] - c0[1]) ** 2 + (qq[:, 2] - c0[2]) ** 2
                ys = np.where(dd < best, qq[:, 1] - c0[1], ys)
                best = np.minimum(best, dd)
            c = np.tile(np.array((0.98, 0.97, 0.94), F), (sel.sum(), 1))
            c[np.abs(ys + 0.005) < 0.03] = (0.62, 0.42, 0.26)
            c[ys > 0.06] = (0.45, 0.3, 0.2)
            col[sel] = c
        sel = mat == GIFT
        if sel.any():
            _, v = self.gift_geo(q[sel])
            red = "gift_red" in self.c.props
            box_col, rib = ((0.85, 0.15, 0.15), (1.0, 0.8, 0.25)) if red else ((1.0, 0.72, 0.8), (0.9, 0.25, 0.32))
            c = np.tile(np.array(box_col, F), (sel.sum(), 1))
            c[(np.abs(v[:, 0]) < 0.018) | (np.abs(v[:, 2]) < 0.018) | (v[:, 1] > 0.09)] = rib
            col[sel] = c
        col[mat == MUFF] = (1.0, 0.97, 0.95)
        hm = mat == MUFF
        if hm.any():
            h = self.head_local(q[hm])
            hc = getattr(self, "HEAD_C", HEAD_C)
            c = np.tile(np.array((1.0, 0.98, 0.96), F), (hm.sum(), 1))
            c[h[:, 1] > hc[1] + 0.12] = (0.98, 0.62, 0.72)   # ピンクのバンド
            col[hm] = c

    PHONE_AT = (0.0, 0.43, 0.25)   # おすわり・両手の間
    PHONE_TILT = 0.65               # 画面を顔のほうへ傾ける（ラジアン）

    def phone(self, q):
        """両手で持つスマホ。(距離, 画面側の局所座標) を返す。"""
        at = self.PHONE_AT
        if getattr(self.c, "hands", None):   # 手先を指定したときは両手の間
            a, b = self.L["arms"][0][1], self.L["arms"][1][1]
            at = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.05, max(a[2], b[2]) + 0.02)
        v = q - np.array(at, F)
        ca, sa = math.cos(self.PHONE_TILT), math.sin(self.PHONE_TILT)
        y = v[:, 1] * ca - v[:, 2] * sa
        z = v[:, 1] * sa + v[:, 2] * ca
        x = v[:, 0]
        b = (0.05, 0.095, 0.008)
        r = 0.012
        qx, qy, qz = np.abs(x) - b[0] + r, np.abs(y) - b[1] + r, np.abs(z) - b[2]
        out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        d = out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r * 0.4
        return d, np.stack([x, y, z], -1)

    def paint_props(self, q, h, mat, col, nl):
        """ナイトキャップ・おやつの袋・寝不足のくま。"""
        isC = mat == CAP
        if isC.any():
            col[isC] = CAP_COL
            band = isC & (h[:, 1] < self.CAP_BASE[1] + 0.04)
            col[band] = CAP_BAND
        col[mat == CAP_POM] = (1.0, 1.0, 1.0)
        isS = mat == SNACK
        if isS.any():
            _, v = self.snack(q[isS])
            c = np.tile(SNACK_COL, (isS.sum(), 1))
            c[v[:, 1] < 0.02] = SNACK_YEL
            for cx, cy in ((-0.05, -0.06), (0.05, -0.09), (0.0, -0.03)):
                c[((v[:, 0] - cx) ** 2 + (v[:, 1] - cy) ** 2) < 0.028 ** 2] = SNACK_ORG
            c[(np.abs(v[:, 1] - 0.06) < 0.02) & (np.abs(v[:, 0]) < 0.08)] = (1.0, 1.0, 1.0)
            c[(np.abs(v[:, 1]) > 0.13)] = (0.85, 0.85, 0.9)
            col[isS] = c
        tired = getattr(self.c, "tired", 0.0)
        if tired > 0:
            isH = mat == HEAD
            ec = self.EYE_C if hasattr(self, "EYE_C") else EYE_C
            for side in (1, -1):
                dx = (h[:, 0] - ec[0] * side) / 0.06
                dy = (h[:, 1] - (ec[1] - 0.07)) / 0.022
                r = np.sqrt(dx * dx + dy * dy)
                w = (_ss(1.0, 0.6, r) * tired * 0.7).astype(F)
                m = isH & (h[:, 2] > 0.1)
                col[m] = col[m] * (1 - w[m, None]) + BAGS * w[m, None]

    def paint_phone(self, q, mat, col):
        sel = mat == PHONE
        if not sel.any():
            return
        _, l = self.phone(q[sel])
        screen = (l[:, 2] < -0.004) & (np.abs(l[:, 0]) < 0.042) & (np.abs(l[:, 1]) < 0.085)
        c = np.tile(PHONE_CASE, (sel.sum(), 1))
        c[screen] = PHONE_SCREEN
        col[sel] = c

    def heart_at(self):
        """ハートの中心：両手の真ん中の少し前。"""
        a, b = self.L["arms"][0][1], self.L["arms"][1][1]
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.02, max(a[2], b[2]) + 0.06)

    def heart(self, q):
        """両手で抱える、ぷっくりしたハート。"""
        c = np.array(self.heart_at(), F)
        v = (q - c) * np.array((1, 1, 1.9), F)   # 前後は薄く
        k = 1.0 / 1.9
        x = np.abs(v[:, 0])
        lobe = _len(np.stack([x - 0.075, v[:, 1] - 0.03, v[:, 2]], -1)) - 0.095
        tip, _ = round_cone(np.stack([x, v[:, 1], v[:, 2]], -1), (0.06, 0.0, 0.0), (0.0, -0.15, 0.0), 0.085, 0.012)
        return smin(lobe, tip, 0.04) * k

    CAP_BASE = (0.0, 0.9, -0.02)   # ナイトキャップのかぶり口（頭の座標）

    def nightcap(self, h):
        """ふにゃっと折れたナイトキャップ（先に白いぼんぼり）。"""
        b = np.array(self.CAP_BASE, F)
        mid, tip = b + np.array((-0.03, 0.2, -0.04), F), b + np.array((-0.24, 0.2, -0.12), F)
        c1, _ = round_cone(h, b, mid, 0.2, 0.1)
        c2, _ = round_cone(h, mid, tip, 0.1, 0.035)
        cap = smin(c1, c2, 0.05)
        cap = np.maximum(cap, -(h[:, 1] - (b[1] - 0.05)))   # かぶり口から下は切る
        pom = _len(h - tip) - 0.06
        return cap, pom

    def snack(self, q):
        """両手で抱えるおやつの袋。(距離, 袋の局所座標)"""
        v = q - np.array(self.heart_at(), F) + np.array((0, 0.0, 0.0), F)
        b = (0.13, 0.15, 0.045)
        r = 0.03
        qx, qy, qz = np.abs(v[:, 0]) - b[0] + r, np.abs(v[:, 1]) - b[1] + r, np.abs(v[:, 2]) - b[2] + r
        d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + \
            np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r
        return d, v

    def bowtie(self, h):
        """あごの下の蝶ネクタイ（舞台用）。"""
        hm = mirror(h)
        wing = ellipsoid(hm, (0.055, 0.40, 0.245), (0.055, 0.04, 0.025))
        knot = ellipsoid(h, (0.0, 0.40, 0.255), (0.022, 0.024, 0.022))
        return np.minimum(wing, knot)

    # -- 色（毛の模様・顔のパーツを「塗る」）
    def colorize(self, p, n, mat):
        q = self.local(p)
        h = self.head_local(q)
        nl = np.stack([n @ self.r, n @ self.up, n @ self.f], -1)
        col = np.tile(ORANGE, (len(p), 1))
        ax = np.abs(h[:, 0])

        def paint(mask, color, weight=None):
            w = mask.astype(F) if weight is None else (mask * weight).astype(F)
            col[:] = col * (1 - w[:, None]) + np.asarray(color, F) * w[:, None]

        isH = mat == HEAD
        front = h[:, 2] > 0.0
        # 顔の正面だけクリーム色にする（横・後ろはオレンジのまま）
        facing = _ss(0.02, 0.12, h[:, 2] - 0.25 * np.clip(ax - 0.2, 0, None))
        # 口まわり〜ほっぺ下のクリーム色
        edge_y = 0.565 + 0.085 * _ss(0.03, 0.18, ax)
        paint(isH, CREAM, facing * _ss(0.012, -0.012, h[:, 1] - edge_y))
        paint(isH, CREAM, facing * _ss(0.02, -0.02, h[:, 1] - 0.47))  # あごの下
        muz = ellipsoid(h, MUZZLE_C, MUZZLE_R)
        paint(isH, CREAM, _ss(0.03, 0.0, muz))
        # 麻呂眉
        bx, by = (ax - BROW_C[0]) / 0.045, (h[:, 1] - BROW_C[1]) / 0.03
        paint(isH & (h[:, 2] > 0.1), CREAM, _ss(1.0, 0.8, np.sqrt(bx * bx + by * by)))
        # ほっぺの赤み
        cx, cy = (ax - BLUSH_C[0]) / 0.07, (h[:, 1] - BLUSH_C[1]) / 0.055
        paint(isH & (h[:, 2] > 0.08), BLUSH, 0.9 * _ss(1.0, 0.6, np.sqrt(cx * cx + cy * cy)))
        blush_marks(paint, isH & (h[:, 2] > 0.08), h, ax, BLUSH_C, (0.07, 0.055), self.c.blush)
        # 口「ω」と鼻すじの線
        mf = isH & (h[:, 2] > 0.2)
        line = (np.abs(h[:, 0]) < 0.0065) & (h[:, 1] < 0.605) & (h[:, 1] > 0.575)
        mo = self.c.mouth_open
        if mo > 0.05:
            # 口を開けた笑顔（漫画で一番多い表情）：上が平らなD型＋舌
            ox, oy = h[:, 0] / 0.05, (h[:, 1] - 0.577) / (0.04 * mo + 0.01)
            r = np.sqrt(ox * ox + oy * oy)
            m = mf & (h[:, 1] < 0.58)
            paint(m, LINE, _ss(1.15, 1.0, r))
            paint(m, MOUTH_DARK, _ss(1.0, 0.9, r))
            tx, ty = h[:, 0] / 0.032, (h[:, 1] - 0.577 + 0.03 * mo) / (0.018 * mo + 0.005)
            paint(m, TONGUE, _ss(1.0, 0.8, np.sqrt(tx * tx + ty * ty)) * _ss(1.0, 0.9, r))
            paint(mf & line, LINE)
        else:
            arc_r = np.sqrt((ax - 0.033) ** 2 + (h[:, 1] - 0.578) ** 2)
            arc = (np.abs(arc_r - 0.033) < 0.0068) & (h[:, 1] < 0.58)
            paint(mf & (line | arc), LINE)
        # 閉じ目（にっこり「∩」）
        for side, op in ((1, self.eye_open[0]), (-1, self.eye_open[1])):
            if op > 0.12:
                continue
            ex = EYE_C[0] * side
            rr = np.sqrt((h[:, 0] - ex) ** 2 + (h[:, 1] - (EYE_C[1] - 0.035)) ** 2)
            closed = (np.abs(rr - 0.05) < 0.0095) & (h[:, 1] > EYE_C[1] - 0.03)
            paint(isH & front & closed, LINE)

        # 耳の内側
        isE = mat == EAR
        _, eh = round_cone(mirror(h), EAR_A, self.ear_b, EAR_RA, EAR_RB, zscale=2.2)
        axis_x = EAR_A[0] + (self.ear_b[0] - EAR_A[0]) * eh
        rad = EAR_RA + (EAR_RB - EAR_RA) * eh
        inner = (np.abs(ax - axis_x) < 0.45 * rad) & (eh > 0.15)
        paint(isE & inner & (nl[:, 2] > 0.25), CREAM)

        isB = mat == BODY
        standing = self.c.pose == "stand"
        if standing:
            # 立ち姿：胸〜お腹のクリーム色の楕円
            bx, by = q[:, 0] / 0.15, (q[:, 1] - 0.36) / 0.22
            paint(isB & (q[:, 2] > 0.05), CREAM, _ss(1.0, 0.9, np.sqrt(bx * bx + by * by)))
        else:
            # おすわり：胸〜お腹のクリーム色（漫画の座り姿）
            bx, by = q[:, 0] / 0.16, (q[:, 1] - 0.3) / 0.22
            paint(isB & (q[:, 2] > 0.05), CREAM, _ss(1.0, 0.9, np.sqrt(bx * bx + by * by)))
        # 手先（グーの手）・足先はクリーム色
        for a in self.L["arms"]:
            hand = _len(q - np.array(a[1], F))
            paint(mat == ARM, CREAM, _ss(0.1, 0.085, hand))
        isF = mat == FOOT
        paint(isF, CREAM)
        fc = np.array(self.L["feet"][0][0], F) * np.array((0, 1, 1), F)
        fc[0] = abs(self.L["feet"][0][0][0])
        fq = mirror(q) - fc
        sole = isF & (nl[:, 2] > 0.45) & (not standing)
        pad = ((fq[:, 0] / 0.04) ** 2 + ((fq[:, 1] + 0.01) / 0.03) ** 2) < 1
        for tx in (-0.04, 0.0, 0.04):
            pad |= ((fq[:, 0] - tx) ** 2 + (fq[:, 1] - 0.035) ** 2) < 0.016 ** 2
        paint(sole & pad, PAD)
        # しっぽの内側
        t = q - np.array(self.tail_center(), F)
        ring = _len(t[:, 1:])
        paint((mat == TAIL) & (np.abs(t[:, 0]) > 0.04), CREAM, _ss(TAIL_R + 0.01, TAIL_R - 0.02, ring))

        # 目：こげ茶＋下側を少し明るく＋キラキラのハイライト
        isEye = mat == EYE
        for side in (1, -1):
            ex, ey = EYE_C[0] * side, EYE_C[1]
            sel = isEye & (np.sign(h[:, 0]) == side)
            dx, dy = (h[:, 0] - ex) / self.eye_size, (h[:, 1] - ey) / self.eye_size
            paint(sel, EYE_DARK)
            paint(sel, EYE_LIGHT, 0.2 * _ss(0.0, -0.06, dy))
            hl = ((dx + 0.02) ** 2 + (dy - 0.025) ** 2) < 0.022 ** 2
            hl2 = ((dx - 0.024) ** 2 + (dy + 0.027) ** 2) < 0.0095 ** 2
            spark = ((dx - 0.028) ** 2 + (dy - 0.012) ** 2) < 0.006 ** 2
            paint(sel & (hl | hl2), WHITE)
            paint(sel & spark, (1.0, 0.85, 0.5))
        col[mat == NOSE] = NOSE_COL
        col[mat == BOW] = BOW_COL
        self.paint_props(q, h, mat, col, nl)
        isHt = mat == HEART
        if isHt.any():
            hc = np.array(self.heart_at(), F)
            hv = q - hc
            col[isHt] = HEART_COL
            paint(isHt & (((hv[:, 0] + 0.07) ** 2 + (hv[:, 1] - 0.06) ** 2) < 0.03 ** 2) & (nl[:, 2] > 0.3), (1.0, 0.85, 0.92))
        self.paint_phone(q, mat, col)
        self.paint_winter(q, mat, col)
        if self.c.expression == "smug":
            half_lid(col, h, mat == EYE, EYE_C, ORANGE, LINE)
        # 鼻のツヤ
        nq = h - np.array(NOSE_C, F)
        paint((mat == NOSE) & (((nq[:, 0] + 0.012) ** 2 + (nq[:, 1] - 0.012) ** 2) < 0.011 ** 2), (0.6, 0.5, 0.45))
        return col
