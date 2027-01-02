"""セリフの吹き出しと字幕を、描画済みのフレームに重ねる。

3D描画とは別工程なので、セリフの文言やデザインを直しても3Dを描き直す必要はない。
（ただし口パクは3D側なので、セリフの「時間」を変えたら描き直しが必要）

Shot.lines に scene.Line を並べると表示される:
  Line("aiai", "れんれんくん、お弁当つくってきたよ！", 0.2, 2.6)
  Line("renren", "（ど、どうしよう…）", 3.0, 4.5, style="think")
  Line(None, "そのころ、こころんくんは…", 0.0, 2.0)        # ナレーション → 字幕

style:
  bubble   … 話しているキャラから出る吹き出し（既定）
  think    … もくもくの「心の声」吹き出し（口は動かない）
  subtitle … 画面下の字幕
  hearts   … 話し手のまわりにハートがふわふわ（文字はいらない）
  both     … 吹き出し＋字幕
話し手が画面外にいるときは、自動で字幕に切り替わる。
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)

# キャラごとの色（字幕の縁取り・名前）と、吹き出しのしっぽを向ける頭の高さ（radius=0.5のとき）
SPEAKERS = {
    "renren":  dict(name="れんれん",  col=(176, 92, 24),  head=0.78),
    "aiai":    dict(name="あいあい",  col=(222, 96, 140), head=0.80),
    "lala":    dict(name="ララ",      col=(150, 70, 170), head=0.72, head_stand=0.9),
    "kokoron": dict(name="こころん",  col=(60, 86, 140),  head=0.80),
    "shumu":   dict(name="しゅむ",    col=(190, 40, 40),  head=0.85),
    "narrator": dict(name="ナレーション", col=(150, 110, 60), head=0.8),
}
INK = (86, 52, 36)          # キャラの輪郭線と同じこげ茶
PAPER = (255, 255, 255)
NO_BREAK_HEAD = set("、。，．・ー〜～…！？!?」』）)♡♪っゃゅょぁぃぅぇぉ")

_font_cache = {}


def font(size):
    if size not in _font_cache:
        _font_cache[size] = (ImageFont.truetype(FONT_PATH, size) if FONT_PATH
                             else ImageFont.load_default())
    return _font_cache[size]


BREAK_AFTER = set("、。，．！？!?…♡♪ 　」")


def wrap(text, max_chars):
    """日本語の折り返し。行の長さをそろえ、なるべく句読点やスペースの後ろで改行する。
    「\n」を入れればそこで必ず改行。"""
    lines = []
    for para in text.split("\n"):
        while len(para) > max_chars:
            n_lines = math.ceil(len(para) / max_chars)
            target = math.ceil(len(para) / n_lines)
            best, best_cost = None, None
            for cut in range(max(2, target - 5), min(len(para) - 1, max_chars) + 1):
                if para[cut] in NO_BREAK_HEAD:
                    continue          # 行頭に「、」や小さい文字が来ないように
                cost = abs(cut - target) + (0 if para[cut - 1] in BREAK_AFTER else 4)
                if best_cost is None or cost < best_cost:
                    best, best_cost = cut, cost
            best = best or max_chars
            lines.append(para[:best].rstrip(" 　"))
            para = para[best:].lstrip(" 　")
        lines.append(para)
    return lines


def active_lines(shot, t_local):
    return [ln for ln in getattr(shot, "lines", []) if ln.start <= t_local < ln.end]


def project(cam, p, w, h):
    """ワールド座標 → 画面座標。カメラの後ろなら None。"""
    ro = np.array(cam.pos, float)
    fwd = np.array(cam.target, float) - ro
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, (0, 1, 0))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    th = math.tan(math.radians(cam.fov) / 2)
    v = np.asarray(p, float) - ro
    z = v @ fwd
    if z < 0.05:
        return None
    x = (v @ right) / (z * th * w / h)
    y = (v @ up) / (z * th)
    return ((x + 1) / 2 * w, (1 - y) / 2 * h)


def head_positions(shot, u, w, h):
    """画面内に見えている全キャラの頭 {kind: ((x, y), 頭の半径px)}"""
    import renderer
    chars = shot.character(u)
    chars = chars if isinstance(chars, (list, tuple)) else [chars]
    cam = shot.camera(u)
    out = {}
    for c in chars:
        if not c.visible:
            continue
        S = c.radius / 0.5
        gy = float(renderer.ground_height(np.array(c.x, float), np.array(c.z, float)))
        sp = SPEAKERS.get(c.kind, {})
        hh = sp.get("head_stand", sp.get("head", 0.75)) if c.pose == "stand" else sp.get("head", 0.75)
        head_y = gy + c.bob + hh * S * c.squash
        a = project(cam, (c.x, head_y, c.z), w, h)
        b = project(cam, (c.x, head_y + 0.3 * S, c.z), w, h)
        if a is None or b is None:
            continue
        if not (-0.05 * w < a[0] < 1.05 * w and -0.1 * h < a[1] < 1.1 * h):
            continue   # 画面の外
        out[c.kind] = (a, abs(a[1] - b[1]))
    return out


def face_rect(anchor, r):
    """顔（耳の付け根〜あご）の範囲。吹き出しで隠さないようにする。"""
    x, y = anchor
    return (x - r * 1.15, y - r * 1.1, x + r * 1.15, y + r * 1.05)


def ease_pop(k):
    """ぽんっと出る（少し行き過ぎて戻る）"""
    k = min(max(k, 0.0), 1.0)
    return 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2


def _text_block(lines, f, spacing):
    widths = [f.getlength(s) for s in lines]
    lh = f.size + spacing
    return max(widths + [1]), lh * len(lines) - spacing, lh


def draw_bubble(img, text, anchor, head_r, t_in, t_out, style, others):
    """吹き出し1つを描く。others は避けたい範囲 [(矩形, 重み)]（顔・他の吹き出し）。"""
    W, H = img.size
    if style == "think":
        text = text.strip("（）()")   # もくもく吹き出し自体が「心の声」なのでカッコは不要
    k = min(t_in / 0.18, 1.0) * min(max(t_out / 0.12, 0.0), 1.0)
    if k <= 0:
        return None
    s = ease_pop(min(t_in / 0.25, 1.0))
    # 文字が少しずつ出る（1秒に14文字）
    shown = text[:max(1, int(t_in * 14) + 1)]
    fs = int(H / 22 * max(s, 0.6))
    f = font(fs)
    max_chars = 12
    full = wrap(text, max_chars)
    part, n = [], len(shown)
    for ln in full:                      # 折り返し位置を確定させてから途中まで表示
        part.append(ln[:max(0, n)])
        n -= len(ln)
    tw, th_, lh = _text_block(full, f, int(fs * 0.25))
    pad_x, pad_y = fs * 0.9, fs * 0.65
    bw, bh = tw + 2 * pad_x, th_ + 2 * pad_y

    ax, ay = anchor
    m = H * 0.03
    best = None
    for dist in ((1.8, 2.4) if style == "think" else (1.25, 1.7, 2.3)):
        for ang in (-60, -120, -90, -30, -150, 0, 180):
            dx = math.cos(math.radians(ang)) * head_r * dist
            dy = math.sin(math.radians(ang)) * head_r * dist
            # 方向に合わせて、吹き出しの角を頭のほうへ寄せる
            bx = ax + dx - bw * (0.5 - 0.5 * math.cos(math.radians(ang)))
            by = ay + dy - bh * (0.5 - 0.5 * math.sin(math.radians(ang)))
            cx = min(max(bx, m), W - bw - m)
            cy = min(max(by, m), H - bh - m)
            rect = (cx, cy, cx + bw, cy + bh)
            cost = abs(cx - bx) + abs(cy - by) + dist * head_r * 0.6 + abs(ang + 75) * 0.4
            for o, wgt in others:
                ix = max(0, min(rect[2], o[2]) - max(rect[0], o[0]))
                iy = max(0, min(rect[3], o[3]) - max(rect[1], o[1]))
                cost += ix * iy * wgt
            if best is None or cost < best[0]:
                best = (cost, rect)
    x0, y0, x1, y1 = best[1]

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lw = max(2, int(H / 300))
    cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
    if style == "think":
        # もくもく雲：周りに円を並べる
        puffs = []
        for i in range(18):
            a = i / 18 * 2 * math.pi
            px = cx_ + math.cos(a) * (bw / 2)
            py = cy_ + math.sin(a) * (bh / 2)
            pr = fs * (0.55 + 0.15 * (i % 2))
            puffs.append((px, py, pr))
        for px, py, pr in puffs:
            d.ellipse((px - pr - lw, py - pr - lw, px + pr + lw, py + pr + lw), fill=INK)
        d.rounded_rectangle((x0 - lw, y0 - lw, x1 + lw, y1 + lw), radius=fs, fill=INK)
        for px, py, pr in puffs:
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=PAPER)
        d.rounded_rectangle((x0, y0, x1, y1), radius=fs, fill=PAPER)
        # しっぽの代わりに小さな丸を3つ
        tx = min(max(ax, x0 + fs), x1 - fs)
        ty = y1 if ay > y1 else y0
        for j, rr in enumerate((0.32, 0.22, 0.14)):
            q = (j + 1) / 4.2
            px = tx + (ax - tx) * q
            py = ty + (ay - head_r * 0.9 - ty) * q
            r_ = fs * rr
            d.ellipse((px - r_ - lw, py - r_ - lw, px + r_ + lw, py + r_ + lw), fill=INK)
            d.ellipse((px - r_, py - r_, px + r_, py + r_), fill=PAPER)
    else:
        # 角の丸い吹き出し＋話し手の頭のふちまで伸びるしっぽ
        rad = min(bh / 2, fs * 1.1)
        ins = rad * 0.8
        bxx = min(max(ax, x0 + ins), x1 - ins)        # しっぽの付け根（吹き出しの内側）
        byy = min(max(ay, y0 + ins), y1 - ins)
        vx, vy = ax - bxx, ay - byy
        L = math.hypot(vx, vy) or 1.0
        ux, uy = vx / L, vy / L
        tip_d = max(L - head_r * 1.0, min(L, fs * 1.2))   # 顔の中までは刺さない
        tip = (bxx + ux * tip_d, byy + uy * tip_d)
        px, py = -uy, ux
        tw2 = fs * 0.42
        tri = [(bxx + px * tw2, byy + py * tw2), (bxx - px * tw2, byy - py * tw2), tip]
        d.polygon(tri, fill=PAPER, outline=INK, width=lw)
        d.rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=PAPER, outline=INK, width=lw)
        # 付け根の輪郭線を消す（しっぽの内側を白で塗り直す）
        sh = lw * 1.6
        tri2 = [(bxx + px * (tw2 - sh), byy + py * (tw2 - sh)), (bxx - px * (tw2 - sh), byy - py * (tw2 - sh)),
                (tip[0] - ux * sh * 2.2, tip[1] - uy * sh * 2.2)]
        d.polygon(tri2, fill=PAPER)

    ty = y0 + pad_y - fs * 0.08
    for ln, full_ln in zip(part, full):
        x = x0 + pad_x + (tw - f.getlength(full_ln)) / 2   # 行ごとに中央そろえ
        d.text((x, ty), ln, font=f, fill=INK)
        ty += lh
    if k < 1:
        a = layer.getchannel("A").point(lambda v: int(v * k))
        layer.putalpha(a)
    img.alpha_composite(layer)
    return (x0, y0, x1, y1)


def heart_poly(cx, cy, size, n=40):
    pts = []
    for i in range(n):
        a = i / n * 2 * math.pi
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((cx + x * size / 32, cy - y * size / 32))
    return pts


def draw_hearts(img, anchor, head_r, t_in, t_out, seed=0):
    """話し手の頭のまわりから、ハートがふわふわ浮かぶ。"""
    W, H = img.size
    k = min(t_in / 0.2, 1.0) * min(max(t_out / 0.4, 0.0), 1.0)
    if k <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    lw = max(2, int(H / 360))
    rng = np.random.default_rng(seed)
    for i in range(5):
        delay = i * 0.28
        tt = t_in - delay
        if tt <= 0:
            continue
        life = (tt % 1.6) / 1.6
        side = rng.choice((-1, 1)) * (0.9 + 0.6 * rng.random())
        x = ax + side * head_r * (1.0 + 0.3 * math.sin(tt * 3 + i))
        y = ay - head_r * (0.4 + 1.6 * life)
        size = head_r * (0.38 + 0.18 * rng.random()) * min(1.0, life * 5)
        alpha = int(255 * k * min(1.0, (1 - life) * 2.5))
        pts = heart_poly(x, y, size * 1.15)
        d.polygon(pts, fill=(255, 255, 255, alpha))
        d.polygon(heart_poly(x, y, size), fill=(240, 90, 120, alpha))
        d.ellipse((x - size * 0.28, y - size * 0.26, x - size * 0.12, y - size * 0.1), fill=(255, 220, 228, alpha))
    img.alpha_composite(layer)


def draw_subtitle(img, speaker, text, t_in, t_out, row):
    W, H = img.size
    k = min(t_in / 0.15, 1.0) * min(max(t_out / 0.15, 0.0), 1.0)
    if k <= 0:
        return
    fs = int(H / 17)
    f = font(fs)
    info = SPEAKERS.get(speaker)
    col = info["col"] if info else (40, 40, 40)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = wrap(text, 24)
    tw, th_, lh = _text_block(lines, f, int(fs * 0.2))
    y = H - H * 0.06 - th_ - row * (th_ + fs * 0.5)
    sw = max(3, int(fs * 0.13))
    if info:   # 名前の小さな札
        nf = font(int(fs * 0.55))
        name = info["name"]
        nw = nf.getlength(name)
        nx, ny = W / 2 - tw / 2, y - nf.size * 1.5
        d.rounded_rectangle((nx - nf.size * 0.5, ny - nf.size * 0.2, nx + nw + nf.size * 0.5, ny + nf.size * 1.15),
                            radius=nf.size * 0.6, fill=col + (235,))
        d.text((nx, ny), name, font=nf, fill=(255, 255, 255))
    for ln in lines:
        x = W / 2 - f.getlength(ln) / 2
        d.text((x, y), ln, font=f, fill=(255, 255, 255), stroke_width=sw, stroke_fill=tuple(int(c * 0.75) for c in col))
        y += lh
    if k < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(layer)


def draw_credit(img, names):
    """右下に小さくクレジット（例: VOICEVOX:四国めたん）"""
    from PIL import ImageDraw
    W, H = img.size
    out = img.convert("RGBA")
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(max(12, H // 40))
    txt = "  ".join(names)
    bx = d.textbbox((0, 0), txt, font=f)
    x, y = W - bx[2] - H // 40, H - bx[3] - H // 40
    d.text((x, y), txt, font=f, fill=(255, 255, 255, 230), stroke_width=2, stroke_fill=(60, 40, 30, 200))
    return Image.alpha_composite(out, layer).convert("RGB")


EFFECTS = ("shiver", "breath", "glow", "warm", "surprise", "burst", "gloom", "sweat", "tears", "sparkle",
           "phone", "pikon", "caption", "clock", "notes", "lyric", "lyricink", "porthole",
           "onoma", "flowers", "zzz", "chill", "pinkaura", "shodo")   # セリフではない演出（Line の style に指定）


def _fade(t_in, t_out, a=0.3, b=0.4):
    return min(t_in / a, 1.0) * min(max(t_out / b, 0.0), 1.0)


def draw_shiver(img, anchor, r, t, k):
    """ぶるぶる：頭の両わきに青い波線（漫画の「寒い」表現）"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    lw = max(2, int(r / 14))
    for side in (-1, 1):
        for j, (dy, ln) in enumerate(((-0.2, 0.5), (0.7, 0.45))):
            x0 = ax + side * r * (1.55 + 0.12 * j + 0.05 * math.sin(t * 30 + j))
            y0 = ay + dy * r
            pts = [(x0 + r * 0.07 * math.sin(i * 1.6 + t * 40), y0 + i * r * ln / 6) for i in range(7)]
            d.line(pts, fill=(70, 120, 230, int(230 * k)), width=lw, joint="curve")
    img.alpha_composite(layer)


def draw_breath(img, anchor, r, t, k, side=1):
    """白い息：口元から、ふわっと白いもやが出て消える（約1.4秒ごと）"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    life = (t % 1.4) / 1.4
    if life < 0.75:
        e = life / 0.75
        for j in range(3):
            cx = ax + side * r * (0.45 + 0.9 * e + 0.22 * j)
            cy = ay + r * (1.0 - 0.15 * e - 0.08 * j)
            rr = r * (0.12 + 0.2 * e) * (1 - 0.2 * j)
            a = int(200 * k * (1 - e) ** 0.8)
            d.ellipse((cx - rr, cy - rr * 0.8, cx + rr, cy + rr * 0.8), fill=(255, 255, 255, a))
        layer = layer.filter(ImageFilter.GaussianBlur(max(1, r * 0.05)))
    img.alpha_composite(layer)


def draw_glow(img, anchor, r, t, k, col=(255, 150, 70)):
    """ぽかぽかオーラ：体のまわりにオレンジの光（ゆっくり明滅）"""
    W, H = img.size
    ax, ay = anchor
    cx, cy = ax, ay + r * 1.2
    R = r * (2.0 + 0.08 * math.sin(t * 3))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / (R * 0.9)) ** 2 + ((yy - cy) / R) ** 2)
    ring = np.exp(-((d - 0.78) / 0.16) ** 2)
    a = np.clip(ring * k * (0.85 + 0.15 * math.sin(t * 3)), 0, 1)[..., None]
    base = np.asarray(img).astype(np.float32)
    warm = np.array([*col, 0], np.float32)
    base[..., :3] = base[..., :3] + (warm[:3] - base[..., :3] * 0.35) * a * 0.45
    img.paste(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGBA"))


def draw_warm(img, t, k, pink=False):
    """ほっこり：画面全体をあたたかい色に包み、ふわふわの光の玉を浮かべる"""
    W, H = img.size
    base = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    tint = np.array([255, 190, 212] if pink else [255, 196, 140], np.float32)
    a = (0.05 + 0.25 * np.clip(vig * 1.6 - 0.3, 0, 1))[..., None] * k
    base[..., :3] = base[..., :3] * (1 - a) + tint * a
    img.paste(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGBA"))
    layer = Image.new("RGBA", img.size, (255, 150, 180, 0) if pink else (255, 240, 200, 0))   # ぼかしで縁が黒ずまないように
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(7)
    for i in range(14):
        x = rng.random() * W
        y = (rng.random() * H - t * H * (0.02 + 0.03 * rng.random())) % H
        if 0.3 * W < x < 0.7 * W and y > 0.25 * H:
            continue   # キャラの顔のあたりには置かない
        rr = H * (0.03 + 0.05 * rng.random())
        al = int(110 * k * (0.6 + 0.4 * math.sin(t * 1.5 + i)))
        if pink:   # ピンクのときは、ふんわりハート
            d.polygon(heart_poly(x, y, rr * 1.2), fill=(255, 150, 180, al + 60))
        else:
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 240, 200, al))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(H / (300 if pink else 90))))


def draw_surprise(img, anchor, r, t_in, k):
    """はっ！：頭の横に3本のびっくり線"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    pop = min(t_in / 0.15, 1.0)
    lw = max(2, int(r / 12))
    for j, ang in enumerate((-0.5, 0.0, 0.5)):
        a = -math.pi / 2 + ang + 0.6
        x0, y0 = ax + r * 1.1 * math.cos(a), ay - r * 0.5 + r * 1.1 * math.sin(a)
        x1, y1 = ax + r * (1.1 + 0.45 * pop) * math.cos(a), ay - r * 0.5 + r * (1.1 + 0.45 * pop) * math.sin(a)
        d.line((x0, y0, x1, y1), fill=(240, 120, 40, int(255 * k)), width=lw)
    img.alpha_composite(layer)


def draw_burst(img, t, k, col=(255, 150, 150)):
    """ドキッ！：画面のまわりから中心へ向かう集中線と、ピンクの光"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = W / 2, H * 0.45
    R = math.hypot(W, H) * 0.6
    rng = np.random.default_rng(int(t * 12))   # 1秒に12回ちらつく
    for i in range(48):
        a = 2 * math.pi * (i + rng.random() * 0.6) / 48
        r0 = R * (0.62 + 0.12 * rng.random())
        wdt = 0.012 + 0.012 * rng.random()
        p = [(cx + R * 1.2 * math.cos(a - wdt), cy + R * 1.2 * math.sin(a - wdt)),
             (cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
             (cx + R * 1.2 * math.cos(a + wdt), cy + R * 1.2 * math.sin(a + wdt))]
        d.polygon(p, fill=(*col, int(170 * k)))
    img.alpha_composite(layer)
    base = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.clip(np.hypot((xx - cx) / W, (yy - cy) / H) * 2.2 - 0.6, 0, 1)[..., None] * 0.35 * k
    base[..., :3] = base[..., :3] * (1 - v) + np.array([255, 170, 150], np.float32) * v
    img.paste(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGBA"))


def draw_gloom(img, anchor, r, t, k):
    """どんより：頭の上に青いもやもや雲とうずまき"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    cx, cy = ax - r * 0.2, ay - r * (1.5 + 0.05 * math.sin(t * 2))
    for j in range(7):
        a = j / 7 * 2 * math.pi + 0.2 * math.sin(t * 1.5 + j)
        rr = r * (0.42 + 0.06 * math.sin(t * 2 + j))
        x, y = cx + r * 0.55 * math.cos(a), cy + r * 0.32 * math.sin(a)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(120, 175, 220, int(200 * k)))
    d.ellipse((cx - r * 0.6, cy - r * 0.4, cx + r * 0.6, cy + r * 0.4), fill=(120, 175, 220, int(200 * k)))
    pts = [(cx + r * 0.05 * i ** 0.9 * math.cos(i * 0.55 + t * 2), cy + r * 0.035 * i ** 0.9 * math.sin(i * 0.55 + t * 2))
           for i in range(1, 22)]
    d.line(pts, fill=(60, 110, 170, int(230 * k)), width=max(2, int(r / 14)))
    for j in range(3):   # 頭へ垂れる尻尾
        y = cy + r * (0.45 + 0.25 * j)
        x = cx + r * 0.25 * math.sin(j * 1.4 + t * 2)
        rr = r * (0.12 - 0.03 * j)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(120, 175, 220, int(200 * k)))
    img.alpha_composite(layer)


def _drop(d, x, y, s, alpha, col=(110, 190, 240)):
    """しずく（汗・涙）の形"""
    pts = [(x, y - s * 1.4)] + [(x + s * math.sin(a), y + s * math.cos(a) * 0.95) for a in np.linspace(-2.2, 2.2, 14)]
    d.polygon(pts, fill=(*col, alpha), outline=(70, 120, 180, alpha))
    d.ellipse((x - s * 0.45, y - s * 0.3, x - s * 0.1, y + s * 0.05), fill=(255, 255, 255, alpha))


def draw_sweat(img, anchor, r, t, k, side=1):
    """あせっ：頭の横に大きな汗のしずく（少しずつ垂れる）"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    slide = (t * 0.25) % 0.5
    _drop(d, ax + side * r * 0.95, ay + r * (0.55 + slide), r * 0.17, int(240 * k))
    img.alpha_composite(layer)


def draw_tears(img, anchor, r, t, k):
    """笑い泣き：目じりから涙がぽろぽろ"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    for side in (-1, 1):
        for j in range(2):
            life = ((t + j * 0.45 + (0.2 if side > 0 else 0)) % 0.9) / 0.9
            x = ax + side * r * (0.62 + 0.35 * life)
            y = ay + r * (0.3 + 0.35 * life - 0.4 * life * (1 - life))
            _drop(d, x, y, r * 0.09, int(230 * k * (1 - life ** 3)))
    img.alpha_composite(layer)


def draw_sparkle(img, t, k):
    """きらきら：画面のまわりに黄色い星がまたたく"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(11)
    for i in range(16):
        x, y = rng.random() * W, rng.random() * H
        if 0.25 * W < x < 0.75 * W and 0.2 * H < y < 0.95 * H:
            continue
        s = H * (0.012 + 0.02 * rng.random()) * (0.6 + 0.4 * math.sin(t * 4 + i * 1.3))
        a = int(230 * k)
        d.polygon([(x, y - s * 2), (x + s * 0.4, y - s * 0.4), (x + s * 2, y), (x + s * 0.4, y + s * 0.4),
                   (x, y + s * 2), (x - s * 0.4, y + s * 0.4), (x - s * 2, y), (x - s * 0.4, y - s * 0.4)],
                  fill=(255, 220, 90, a))
    img.alpha_composite(layer)


def draw_phone(img, text, t_in, t_out):
    """スマホの画面（左側にアップで出る）。text: "me:送った文" / "you:届いた文" / "ad" (広告)"""
    W, H = img.size
    k = ease_pop(t_in / 0.35) * min(max(t_out / 0.3, 0.0), 1.0)
    if k <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pw, ph = H * 0.44, H * 0.78
    x0 = W * 0.04 - (1 - k) * pw * 1.2
    y0 = H * 0.13
    lw = max(2, int(H / 240))
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=pw * 0.13, fill=(245, 160, 185, 255), outline=INK, width=lw)
    sx0, sy0, sx1, sy1 = x0 + pw * 0.06, y0 + ph * 0.06, x0 + pw * 0.94, y0 + ph * 0.94
    d.rounded_rectangle((sx0, sy0, sx1, sy1), radius=pw * 0.08, fill=(232, 240, 250, 255))
    d.rounded_rectangle((x0 + pw * 0.38, y0 + ph * 0.018, x0 + pw * 0.62, y0 + ph * 0.035), radius=4, fill=(90, 60, 70, 255))
    d.rectangle((sx0, sy0 + ph * 0.02, sx1, sy0 + ph * 0.1), fill=(210, 222, 238, 255))
    f = font(int(H / 30))
    sw = sx1 - sx0
    if text.startswith("ad"):
        d.text((sx0 + sw * 0.42, sy0 + ph * 0.03), "AD", font=font(int(H / 26)), fill=(70, 70, 90, 255))
        bx0, by0 = sx0 + sw * 0.08, sy0 + ph * 0.16
        d.rectangle((bx0, by0, sx1 - sw * 0.08, by0 + sw * 0.62), fill=(150, 200, 240, 255))
        cx, cy, r = (bx0 + sx1 - sw * 0.08) / 2, by0 + sw * 0.33, sw * 0.2   # 広告の柴犬の顔
        d.polygon([(cx - r * 0.95, cy - r * 0.3), (cx - r * 0.75, cy - r * 1.25), (cx - r * 0.25, cy - r * 0.75)], fill=(222, 140, 60, 255))
        d.polygon([(cx + r * 0.95, cy - r * 0.3), (cx + r * 0.75, cy - r * 1.25), (cx + r * 0.25, cy - r * 0.75)], fill=(222, 140, 60, 255))
        d.ellipse((cx - r, cy - r * 0.85, cx + r, cy + r * 0.85), fill=(222, 140, 60, 255), outline=INK, width=lw)
        d.ellipse((cx - r * 0.55, cy - r * 0.05, cx + r * 0.55, cy + r * 0.8), fill=(255, 240, 220, 255))
        for s in (-1, 1):
            d.ellipse((cx + s * r * 0.42 - r * 0.1, cy - r * 0.25, cx + s * r * 0.42 + r * 0.1, cy - r * 0.02), fill=(40, 30, 30, 255))
        d.ellipse((cx - r * 0.1, cy + r * 0.12, cx + r * 0.1, cy + r * 0.28), fill=(40, 30, 30, 255))
        lines = wrap("ADは広告です。", 9)
        y = by0 + sw * 0.7
        for ln in lines:
            d.text((bx0 + sw * 0.02, y), ln, font=f, fill=(60, 60, 70, 255))
            y += H / 26
    else:
        who, msg = text.split(":", 1)
        mine = who == "me"
        lines = wrap(msg, 9)
        tw, th_, lh = _text_block(lines, f, int(H / 120))
        bw, bh = tw + H * 0.05, th_ + H * 0.04
        by = sy0 + ph * 0.16
        bx = sx1 - sw * 0.06 - bw if mine else sx0 + sw * 0.06
        d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=H * 0.025,
                            fill=(190, 236, 160, 255) if mine else (255, 255, 255, 255), outline=(150, 170, 150, 255), width=1)
        y = by + H * 0.02
        for ln in lines:
            d.text((bx + H * 0.025, y), ln, font=f, fill=(50, 50, 50, 255))
            y += lh
    d.rounded_rectangle((sx0 + sw * 0.05, sy1 - ph * 0.08, sx1 - sw * 0.05, sy1 - ph * 0.025), radius=8, fill=(255, 255, 255, 255),
                        outline=(180, 190, 200, 255))
    img.alpha_composite(layer)


def draw_pikon(img, t_in, k, x=0.27, y=0.16):
    """「ピコン！」の文字がぽんっと出る"""
    W, H = img.size
    s = ease_pop(t_in / 0.25)
    if s <= 0 or k <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(H / 9 * s))
    txt = "ピコン！"
    bx = d.textbbox((0, 0), txt, font=f)
    cx, cy = W * x, H * y
    d.text((cx - bx[2] / 2, cy - bx[3] / 2), txt, font=f, fill=(255, 214, 60, int(255 * k)),
           stroke_width=max(3, int(H / 110)), stroke_fill=(110, 70, 30, int(255 * k)))
    for j, a in enumerate((-2.4, -1.9, -0.9, -0.4)):   # 振動の線
        r0, r1 = bx[2] * 0.62, bx[2] * 0.75
        d.line((cx + r0 * math.cos(a), cy + r0 * math.sin(a) * 0.6, cx + r1 * math.cos(a), cy + r1 * math.sin(a) * 0.6),
               fill=(110, 70, 30, int(255 * k)), width=max(2, int(H / 200)))
    img.alpha_composite(layer.rotate(8, center=(cx, cy)))


def draw_caption(img, text, k):
    """左上の四角い説明（「夜」「10分後」）"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(H / 20))
    right = text.endswith("@r")   # 「…@r」で右上に置く（四コマの説明書きの位置）
    text = text[:-2] if right else text
    bx = d.textbbox((0, 0), text, font=f)
    x, y, pad = W * 0.03, H * 0.04, H * 0.018
    if right:
        x = W * 0.97 - bx[2] - pad * 2
    d.rectangle((x, y, x + bx[2] + pad * 2, y + bx[3] + pad * 2), fill=(255, 252, 240, int(240 * k)),
                outline=(*INK, int(255 * k)), width=max(2, int(H / 240)))
    d.text((x + pad, y + pad), text, font=f, fill=(*INK, int(255 * k)))
    img.alpha_composite(layer)


LYRIC_COL = (236, 72, 128)


PORT = (0.5, 0.49, 0.37)   # 丸窓：中心(x, y は画面比) と 半径(横幅比)


def draw_porthole(img, mode=""):
    """丸窓（のぞき穴）：円の外を茶色のグラデーションにして、ふちに細い線。mode="haze" で窓がピンクにくもる。"""
    import numpy as _np
    W, H = img.size
    cx, cy, r = W * PORT[0], H * PORT[1], W * PORT[2]
    yy, xx = _np.mgrid[0:H, 0:W].astype(_np.float32)
    d = _np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    a = _np.asarray(img).astype(_np.float32)
    if mode.startswith("haze"):   # 顔を押しつけて、息でくもったピンク
        amt = float(mode[4:] or 1.0)
        g = _np.clip(1 - d / (r * 0.95), 0, 1) ** 1.2 * 0.38 * amt
        a[..., :3] = a[..., :3] * (1 - g[..., None]) + _np.array((236, 150, 175), _np.float32) * g[..., None]
    v = _np.clip((_np.abs(yy - cy) / (H * 0.5)) ** 1.3, 0, 1)   # 上下ほど濃い茶色
    bg = _np.array((205, 172, 140), _np.float32) * (1 - v[..., None]) + _np.array((105, 72, 50), _np.float32) * v[..., None]
    inside = _np.clip(r - d + 0.5, 0, 1)[..., None]
    a[..., :3] = a[..., :3] * inside + bg * (1 - inside)
    rim = _np.clip(1 - _np.abs(d - r) / max(1.5, W / 320), 0, 1)[..., None]
    a[..., :3] = a[..., :3] * (1 - rim) + _np.array((120, 82, 60), _np.float32) * rim
    img.paste(Image.fromarray(a.astype(_np.uint8), img.mode))


def draw_lyric(img, text, t_in, k, ink=False):
    """画面上の歌詞テロップ（中央・ピンク・白ふち）。1文字ずつ出てくる。ink=True は黒っぽい字（丸窓の上）。"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(int(min(W, H) / 13))
    if f.getlength(text) > W * 0.9:   # 長い文は画面に収まるように小さく
        f = font(int(f.size * W * 0.9 / f.getlength(text)))
    n = max(1, min(len(text), int(t_in / 0.07) + 1))
    shown = text[:n]
    full = f.getlength(text)
    x, y = W / 2 - full / 2, (H * 0.17 if ink else H * 0.1)
    sw = max(3, int(f.size * 0.14))
    fill, stroke = ((45, 30, 25, 255), (255, 244, 232, 200)) if ink else (LYRIC_COL + (255,), (255, 255, 255, 255))
    for i, ch in enumerate(shown):   # ハートだけ少し弾ませる
        dy = -f.size * 0.12 * abs(math.sin(t_in * 6)) if ch in "♡♥" else 0
        d.text((x + f.getlength(text[:i]), y + dy), ch, font=f, fill=fill,
               stroke_width=sw if not ink else max(2, sw // 2), stroke_fill=stroke)
    if k < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(layer)


def draw_clock(img, text, k, t):
    """壁掛け時計（text="2:00" の形で時刻）"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy, r = W * 0.88, H * 0.2, H * 0.11
    hh, mm = (int(v) for v in text.split(":"))
    lw = max(2, int(H / 160))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, int(240 * k)), outline=(150, 60, 80, int(255 * k)), width=lw * 2)
    for i in range(12):
        a = i / 12 * 2 * math.pi
        d.line((cx + r * 0.78 * math.sin(a), cy - r * 0.78 * math.cos(a), cx + r * 0.88 * math.sin(a), cy - r * 0.88 * math.cos(a)),
               fill=(*INK, int(255 * k)), width=lw)
    m = mm + t / 6   # 長い針がゆっくり進む
    for ang, ln_, w_ in (((hh % 12 + m / 60) / 12, 0.5, lw * 2), (m / 60, 0.75, lw)):
        a = ang * 2 * math.pi
        d.line((cx, cy, cx + r * ln_ * math.sin(a), cy - r * ln_ * math.cos(a)), fill=(*INK, int(255 * k)), width=w_)
    img.alpha_composite(layer)


def draw_notes(img, anchor, r, t, k, seed=0):
    """♪ 音符が口元からふわふわ浮かんでいく（歌っているとき）"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ax, ay = anchor
    rng = np.random.default_rng(seed)
    cols = [(240, 110, 150), (120, 160, 240), (250, 190, 70), (150, 210, 140)]
    for i in range(6):
        life = ((t + i * 0.37) % 2.2) / 2.2
        side = 1 if (i + int((t + i * 0.37) / 2.2)) % 2 else -1
        x = ax + side * r * (0.9 + 1.2 * life) + r * 0.25 * math.sin(t * 3 + i)
        y = ay + r * (0.6 - 2.4 * life)
        f = font(int(r * (0.5 + 0.25 * rng.random())))
        a = int(255 * k * min(1.0, life * 6) * min(1.0, (1 - life) * 3))
        c = cols[i % 4]
        d.text((x, y), "♪" if i % 3 else "♫", font=f, fill=(*c, a), stroke_width=max(1, int(r / 30)),
               stroke_fill=(255, 255, 255, a))
    img.alpha_composite(layer)


def draw_onoma(img, text, t, k, pos=(0.24, 0.3)):
    """「ぽわわ〜ん」のような描き文字：ゆらゆら浮かぶ太い文字"""
    W, H = img.size
    f = font(int(H / 13))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = W * pos[0] - f.getlength(text) / 2
    y0 = H * pos[1]
    for i, ch in enumerate(text):   # 1文字ずつ波打たせる
        y = y0 + H * 0.012 * math.sin(t * 2.4 - i * 0.7)
        d.text((x, y), ch, font=f, fill=(*INK, 255), stroke_width=max(3, int(H / 160)), stroke_fill=(255, 250, 235))
        x += f.getlength(ch)
    if k < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(layer)


FLOWER_COLS = ((255, 200, 120), (255, 170, 190), (255, 255, 255), (255, 214, 140))


def draw_flowers(img, t, k):
    """小さな花とハートが、画面のまわりをふわふわ舞う（ひなたぼっこのぽかぽか感）"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(5)
    lw = max(2, int(H / 400))
    for i in range(14):
        bx, by = rng.random(), rng.random()
        if 0.3 < bx < 0.7 and 0.3 < by < 0.9:
            bx = bx * 0.5 + (0.75 if bx > 0.5 else -0.05)
        sp = 0.02 + 0.03 * rng.random()
        x = W * (bx + 0.02 * math.sin(t * 0.9 + i))
        y = H * ((by - sp * t) % 1.0)
        s = H * (0.012 + 0.01 * rng.random())
        a = int(220 * k)
        if i % 4 == 3:
            d.polygon(heart_poly(x, y, s * 1.6), fill=(240, 110, 130, a))
            continue
        col = FLOWER_COLS[i % len(FLOWER_COLS)]
        rot = t * 0.8 + i
        for j in range(5):
            ang = rot + j * 2 * math.pi / 5
            px, py = x + s * math.cos(ang), y + s * math.sin(ang)
            d.ellipse((px - s * 0.7, py - s * 0.7, px + s * 0.7, py + s * 0.7), fill=(*col, a),
                      outline=(*INK, int(a * 0.6)), width=lw)
        d.ellipse((x - s * 0.45, y - s * 0.45, x + s * 0.45, y + s * 0.45), fill=(255, 210, 80, a))
    img.alpha_composite(layer)


def draw_zzz(img, anchor, r, t, k):
    """寝息の「Z z z」：頭の上の丸い吹き出しの中で、Zがゆっくりはずむ"""
    W, H = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bw, bh = r * 1.6, r * 0.8
    cx, cy = anchor[0] + r * 0.2, max(anchor[1] - r * 2.6, bh + H * 0.03)
    lw = max(3, int(H / 240))
    d.ellipse((cx - bw, cy - bh, cx + bw, cy + bh), fill=(255, 255, 255, int(245 * k)), outline=(*INK, int(255 * k)), width=lw)
    tail = [(cx - r * 0.25, cy + bh * 0.9), (cx + r * 0.25, cy + bh * 0.9), (cx, cy + bh * 1.6)]
    d.polygon(tail, fill=(255, 255, 255, int(245 * k)))
    d.line([tail[0], tail[2], tail[1]], fill=(*INK, int(255 * k)), width=lw)
    for i, (sz, dx) in enumerate(((1.0, -0.95), (0.78, 0.0), (0.6, 0.8))):
        f = font(max(8, int(r * 1.1 * sz)))
        y = cy - f.size * 0.6 + r * 0.12 * math.sin(t * 2.2 - i * 0.9)
        d.text((cx + dx * r - f.size * 0.3, y), "Z" if i == 0 else "z", font=f, fill=(*INK, int(255 * k)))
    img.alpha_composite(layer)


BRUSH_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "YujiSyuku-Regular.ttf")
_brush_cache = {}


def brush_font(size):
    if size not in _brush_cache:
        _brush_cache[size] = (ImageFont.truetype(BRUSH_FONT, size) if os.path.exists(BRUSH_FONT) else font(size))
    return _brush_cache[size]


def shodo_rect(cam, ln, W, H):
    """書き初めの文字を置く画面上の位置。文言は「文字@x,y,z,字の高さ,何文字目から,色」（x,y,z は1文字目の中心）"""
    txt, _, at = ln.text.partition("@")
    v = [p.strip() for p in at.split(",")]
    x, y, z, h = (float(q) for q in v[:4])
    first = int(v[4]) if len(v) > 4 else 0
    red = len(v) > 5 and v[5] == "red"
    a = project(cam, (x, y - h * first, z), W, H)
    b = project(cam, (x, y - h * (first + 1), z), W, H)
    if a is None or b is None:
        return None
    return txt, a, abs(b[1] - a[1]), red


def draw_shodo(img, cam, ln, t_in, k):
    """半紙に筆で書いた文字（縦書き）。1文字ずつ、書いたように現れる"""
    W, H = img.size
    r = shodo_rect(cam, ln, W, H)
    if r is None:
        return
    txt, (cx, cy), step, red = r
    if ln.text.rstrip().endswith(",done"):   # もう書いてある（カットの頭から表示）
        t_in, k = 99.0, 1.0
    col = (200, 40, 45) if red else (22, 18, 18)
    f = brush_font(max(8, int(step * 0.92)))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    per = 0.75   # 1文字を書く秒数
    for i, ch in enumerate(txt):
        p = min(max((t_in - i * per) / (per * 0.8), 0.0), 1.0)
        if p <= 0:
            break
        y = cy + step * i
        w = f.getlength(ch)
        d.text((cx - w / 2, y - f.size * 0.58), ch, font=f, fill=(*col, int(255 * p * k)))
    img.alpha_composite(layer)


def draw_effects(out, lines, heads, t_local):
    for ln in lines:
        if ln.style not in EFFECTS:
            continue
        t_in, t_out = t_local - ln.start, ln.end - t_local
        k = _fade(t_in, t_out)
        if ln.style == "warm":
            draw_warm(out, t_local, k, pink=ln.text == "pink")
            continue
        if ln.style == "phone":
            draw_phone(out, ln.text, t_in, t_out)
            continue
        if ln.style == "pikon":
            draw_pikon(out, t_in, k)
            continue
        if ln.style == "caption":
            draw_caption(out, ln.text, k)
            continue
        if ln.style == "lyric":
            draw_lyric(out, ln.text, t_in, k)
            continue
        if ln.style == "lyricink":
            draw_lyric(out, ln.text, t_in, k, ink=True)
            continue
        if ln.style == "porthole":
            draw_porthole(out, ln.text)
            continue
        if ln.style == "clock":
            draw_clock(out, ln.text, k, t_local)
            continue
        if ln.style == "burst":
            draw_burst(out, t_local, k, (255, 205, 110) if ln.text == "gold" else (255, 150, 150))
            continue
        if ln.style == "sparkle":
            draw_sparkle(out, t_local, k)
            continue
        if ln.style == "onoma":   # 「文字@x,y」で位置を指定できる
            txt, _, at = ln.text.partition("@")
            pos = tuple(float(v) for v in at.split(",")) if at else (0.24, 0.3)
            draw_onoma(out, txt, t_local, k, pos)
            continue
        if ln.style == "flowers":
            draw_flowers(out, t_local, k)
            continue
        head = heads.get(ln.speaker)
        if head is None:
            continue
        (a, r) = head
        a, r = (float(a[0]), float(a[1])), float(r)
        if ln.style == "shiver":
            draw_shiver(out, a, r, t_local, k)
        elif ln.style == "breath":
            draw_breath(out, a, r, t_local + 0.37 * len(ln.speaker), k, side=-1 if a[0] < out.size[0] / 2 else 1)
        elif ln.style == "glow":
            draw_glow(out, a, r, t_local, k)
        elif ln.style == "pinkaura":   # ときめきオーラ（ピンク）
            draw_glow(out, a, r, t_local, k * 0.55, col=(255, 120, 190))
        elif ln.style == "chill":   # ひんやりオーラ（青）
            draw_glow(out, a, r, t_local, k, col=(90, 170, 255))
        elif ln.style == "surprise":
            draw_surprise(out, a, r, t_in, k)
        elif ln.style == "gloom":
            draw_gloom(out, a, r, t_local, k)
        elif ln.style == "sweat":
            draw_sweat(out, a, r, t_local, k, side=-1 if a[0] < out.size[0] / 2 else 1)
        elif ln.style == "tears":
            draw_tears(out, a, r, t_local, k)
        elif ln.style == "zzz":
            draw_zzz(out, a, r, t_local, k)
        elif ln.style == "notes":
            draw_notes(out, a, r, t_local, k, seed=len(ln.speaker))


def compose(img, shot, u, t_local):
    """img (PIL RGB) にそのフレームのセリフを重ねて返す。"""
    lines = active_lines(shot, t_local)
    if not lines:
        return img
    W, H = img.size
    out = img.convert("RGBA")
    heads = head_positions(shot, u, W, H)
    avoid = [(face_rect(a, r), 0.25) for a, r in heads.values()]   # 顔は隠さない
    # 演出は先に（光・色 → その上に吹き出し）。glow と warm は下に敷く
    order = {"porthole": -1, "warm": 0, "burst": 0, "sparkle": 0, "flowers": 0, "clock": 0, "onoma": 4, "glow": 1, "chill": 1, "pinkaura": 1, "phone": 3, "pikon": 4, "caption": 4}
    draw_effects(out, sorted(lines, key=lambda l: order.get(l.style, 2)), heads, t_local)
    shodo = [ln for ln in lines if ln.style == "shodo"]
    if shodo:
        cam = shot.camera(u)
        for ln in shodo:
            draw_shodo(out, cam, ln, t_local - ln.start, _fade(t_local - ln.start, ln.end - t_local))
            r = shodo_rect(cam, ln, W, H)
            if r:
                _, (cx, cy), step, _ = r
                avoid.append(((cx - step * 0.7, cy - step * 0.7, cx + step * 0.7, cy + step * (len(r[0]) + 0.2)), 0.25))
    for ln in lines:   # もやもや雲の上には吹き出しを置かない
        if ln.style == "gloom" and ln.speaker in heads:
            (x, y), r = heads[ln.speaker]
            avoid.append(((x - r * 1.0, y - r * 2.1, x + r * 0.7, y - r * 0.8), 0.25))
        if ln.style == "clock":
            avoid.append(((W * 0.88 - H * 0.13, H * 0.06, W, H * 0.34), 0.25))
        if ln.style == "phone":   # スマホの画面にも吹き出しをかぶせない
            avoid.append(((W * 0.02, H * 0.1, W * 0.04 + H * 0.46, H * 0.93), 0.25))
    row = 0
    for ln in sorted(lines, key=lambda l: l.start):
        if ln.style in EFFECTS:
            continue
        t_in, t_out = t_local - ln.start, ln.end - t_local
        style = ln.style
        head = heads.get(ln.speaker) if ln.speaker else None
        if style == "hearts":
            if head is not None:
                draw_hearts(out, head[0], head[1], t_in, t_out, seed=sum(map(ord, ln.speaker)))
            continue
        if style in ("bubble", "think", "both") and head is None:
            style = "subtitle"   # 話し手が画面外 → 字幕にする
        if style in ("bubble", "think", "both"):
            r = draw_bubble(out, ln.text, head[0], head[1], t_in, t_out,
                            "think" if style == "think" else "bubble", avoid)
            if r:
                avoid.append((r, 0.5))   # 吹き出しどうしも重ねない
        if style in ("subtitle", "both"):
            draw_subtitle(out, ln.speaker, ln.text, t_in, t_out, row)
            row += 1
    return out.convert("RGB")


def mouth_for(shot, t_local, kind):
    """口パク：その時間に kind が声に出して話していれば口の開き具合（0〜1）、なければ None。"""
    for ln in active_lines(shot, t_local):
        if ln.speaker == kind and ln.style not in ("think", "hearts") + EFFECTS:
            k = t_local - ln.start
            try:   # VOICEVOX の声があれば、声の大きさで口を動かす
                import voice
                e = voice.envelope_at(kind, ln.text, (getattr(ln, "voice", None) or ln.style == "think"), k)
            except Exception:
                e = None
            if e is not None:
                return None if k > ln.end - ln.start else (0.1 + 0.85 * min(e, 1.0) if e > 0.08 else 0.05)
            talking = k < len(ln.text) / 14 + 0.15   # 文字が出ている間だけ話す
            if not talking:
                return None
            return 0.15 + 0.75 * abs(math.sin(k * 11.0)) * (0.7 + 0.3 * math.sin(k * 4.3))
    return None
