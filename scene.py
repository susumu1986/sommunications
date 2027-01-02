"""シーン定義：カット構成・カメラワーク・キャラクターの動き。

ここを書き換えれば別の作品になります。
各ショットは u (0→1 のショット内進行度) を受け取り、カメラとキャラの状態を返します。
"""
import math
from dataclasses import dataclass, field

FPS = 24


def lerp(a, b, t):
    return a + (b - a) * t


def lerp3(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


@dataclass
class Camera:
    pos: tuple
    target: tuple
    fov: float = 50.0  # 縦方向の画角（度）


@dataclass
class Character:
    x: float = 0.0
    z: float = 0.0
    yaw: float = 0.0       # 0 = +Z方向を向く
    radius: float = 0.55
    squash: float = 1.0    # 縦の伸縮（体積は保存）
    bob: float = 0.0       # 上下の弾み
    look_up: float = 0.0   # 目線の高さ（見上げる）
    blink: float = 1.0     # 1=開き, 0=閉じ
    visible: bool = True
    kind: str = "mochi"    # キャラの種類: "mochi" / "renren"（characters/ を参照）
    expression: str = "normal"  # "normal" / "happy"(にっこり目) / "wink"
    head_tilt: float = 0.0  # 首かしげ（ラジアン）
    tail_wag: float = 0.0   # しっぽ振り（-1〜1）
    pose: str = "sit"       # れんれんくん: "sit"(おすわり) / "stand"(二足で立つ・歩く)
    walk_phase: float = 0.0  # 二足歩行の足の位相（ラジアン。時間とともに増やすと歩く）
    arm_raise: float = 0.0   # 腕を上げる（0=下ろす, 1=胸の前でグー）
    mouth_open: float = 0.0  # 口を開ける（0〜1。あいあいちゃんのセリフ用）
    props: tuple = ()        # 小物（ララちゃん: "witch_hat"）
    hold: tuple = None       # 手をつなぐ：(side, x, y, z) 片腕の手先をこの位置（キャラのローカル座標）へ。hold_hands() で計算
    blush: float = 0.0       # 照れ（0〜1）：ほっぺが濃く大きくなり、1に近いと「///」の線
    # ---- 細かい動作（れんれんくん系のキャラ）
    hands: tuple = None      # 手先の位置 (右手, 左手)。それぞれローカル座標 (x,y,z) か None（ふだんの位置）
    head_turn: float = 0.0   # 首を左右に向ける（ラジアン、+でキャラの左＝画面の右）
    lean: float = 0.0        # 体ごと前に倒す（ラジアン。1.4でうつぶせ）
    ear_droop: float = 0.0   # 耳を垂らす（0〜1。しょんぼり）
    eye_size: float = 1.0    # 目の大きさ（0.5で点目）
    tired: float = 0.0       # 寝不足（0〜1。目の下にくま）
    press: float = 0.0       # ガラスに顔を押しつける（0〜1。顔の前が平らになる）


@dataclass
class Look:
    sun_dir: tuple = (-0.5, 0.45, -0.6)
    sun_col: tuple = (1.0, 0.93, 0.82)
    sky_top: tuple = (0.42, 0.55, 0.72)
    sky_horizon: tuple = (0.82, 0.86, 0.9)
    fog_col: tuple = (0.8, 0.84, 0.9)
    fog_density: float = 0.035
    snow_amount: int = 5000
    particle_col: tuple = (0.97, 0.98, 1.0)   # 降るもの（雪・花びら）の色
    ground_col: tuple = (0.92, 0.94, 0.98)
    ground_amp: float = 1.0      # 地面の起伏（0で平ら）
    flowers: bool = False        # 地面に花を咲かせる
    trees: bool = True
    tree_col: tuple = (0.09, 0.24, 0.17)
    snowy: bool = True           # 木に雪を積もらせる
    outline: bool = False        # キャラにイラスト風の輪郭線
    toon: float = 0.0            # キャラの陰影をやわらかく（0〜1）
    park: bool = False           # 公園：丸い木・小道・街灯・ベンチ
    tree_kind: str = None        # 木の種類（nature.py）: broadleaf / momiji / sakura / bare。None は従来の木
    particle_kind: str = "snow"  # 舞うもの: snow / petal（花びら）/ leaf（落ち葉）/ rain / none
    wind: float = 0.2            # 風の強さ 0〜1（木の揺れ・草の波・舞うものの流れ）
    wind_dir: tuple = (1.0, 0.3)  # 風の向き (x, z)
    rain: float = 0.0            # 雨の強さ 0〜1（濡れた地面・水たまり・波紋）
    litter: str = None           # 地面に積もるもの: momiji / sakura
    boxes: tuple = ()            # 家具などの箱：((cx,cy,cz), (半幅x,y,z), (r,g,b), 角の丸み[, 光る[, 形]])。形 "cyl"=縦の円柱(半径=半幅x) / "ball"
    stars: float = 0.0           # 夜空の星（0〜1）
    ambience: str = None         # 環境音を指定: wind / rain / evening / day / quiet。None は景色から自動


@dataclass
class Line:
    """セリフ1つ。start/end はそのカットの頭からの秒数。
    speaker: "renren" / "aiai" / "lala" / "kokoron" / None(ナレーション)
    style: "bubble"(吹き出し) / "think"(心の声) / "subtitle"(字幕) / "both"
    """
    speaker: object
    text: str
    start: float
    end: float
    style: str = "bubble"
    voice: str = None    # 声の種類（VOICEVOX のスタイル名。例: れんれん "びくびく" = 震え声）


@dataclass
class Shot:
    name: str
    frames: int
    camera: callable
    character: callable
    look: Look = field(default_factory=Look)
    walking: bool = False
    lines: list = field(default_factory=list)   # セリフ（Line のリスト）
    music: str = None    # このカットから曲調を変える（music.MOODS の名前）。None なら前のカットのまま
    slow: float = 1.0    # 声つき版でカットを伸ばした倍率（足音の間隔もこれで伸ばす）
    sfx: list = field(default_factory=list)   # 効果音 [(秒, "boing"), ...]（sfx.SFX の名前）
    extra: callable = None   # u -> 動く小物の箱（Look.boxes と同じ形）。杵・お盆など


# ---------------------------------------------------------------- 動きの部品

STEP_HZ = 2.2  # 1秒あたりの歩数


def walk_pose(time_s, speed, start_z, x=0.0):
    """歩行：一歩ごとに弾んで、着地でつぶれる。"""
    phase = time_s * STEP_HZ * math.pi
    s = abs(math.sin(phase))
    return dict(
        x=x + 0.05 * math.sin(phase),
        z=start_z + speed * time_s,
        bob=0.12 * s,
        squash=1.0 + 0.10 * s - 0.08 * (1 - s) ** 4,
    )


def blink_at(time_s, times=(0.9, 2.6, 4.1)):
    for bt in times:
        d = abs(time_s - bt)
        if d < 0.08:
            return d / 0.08
    return 1.0


# ---------------------------------------------------------------- ショット

def _s1_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((6.0, 6.5, -16.0), (1.5, 1.5, -6.0), e),
                  target=lerp3((0, 1.0, 4.0), (0, 0.7, 0.0), e), fov=48)


def _s1_char(u):
    t = u * 48 / FPS
    return Character(**walk_pose(t, 0.9, -1.0), yaw=0.0,
                     blink=blink_at(t))


def _s2_cam(u):
    t = u * 60 / FPS
    z = 0.4 + 0.9 * t
    return Camera(pos=(0.6, 0.9, z + 3.6), target=(0.0, 0.55, z - 0.1), fov=42)


def _s2_char(u):
    t = u * 60 / FPS
    return Character(**walk_pose(t, 0.9, 0.0), yaw=0.15 * math.sin(t * 1.3),
                     blink=blink_at(t, (1.2,)))


def _s3_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.35, 0.8, 5.0), (0.15, 0.7, 4.2), e),
                  target=(0.0, 0.68, 2.0), fov=36)


def _s3_char(u):
    t = u * 56 / FPS
    look = smooth((u - 0.25) / 0.4) * 0.9
    breathe = 0.03 * math.sin(t * 3.0)
    return Character(x=0.0, z=2.0, yaw=0.0, squash=1.0 + breathe,
                     look_up=look, blink=blink_at(t, (0.5, 1.9)))


def _s4_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.4, 1.0, 5.2), (1.2, 4.5, 13.5), e),
                  target=lerp3((0, 0.6, 2.5), (0, 0.6, 2.0), e), fov=46)


def _s4_char(u):
    t = u * 60 / FPS
    hop = abs(math.sin(t * 3.4)) * smooth((u - 0.15) / 0.1) * (1 - smooth((u - 0.6) / 0.1))
    return Character(x=0.0, z=2.0, yaw=0.0, bob=0.35 * hop,
                     squash=1.0 + 0.15 * hop - 0.1 * (hop < 0.08),
                     look_up=0.5, blink=blink_at(t, (2.1,)))


DUSK = Look(sun_dir=(-0.8, 0.18, -0.4), sun_col=(1.0, 0.62, 0.38),
            sky_top=(0.3, 0.35, 0.58), sky_horizon=(0.98, 0.72, 0.6),
            fog_col=(0.86, 0.7, 0.68), fog_density=0.045, snow_amount=6000)

SHOTS = [
    Shot("1_forest", 48, _s1_cam, _s1_char, Look(fog_density=0.05), walking=True),
    Shot("2_walk", 60, _s2_cam, _s2_char, walking=True),
    Shot("3_closeup", 56, _s3_cam, _s3_char),
    Shot("4_pullback", 60, _s4_cam, _s4_char, DUSK),
]


SNOW_SHOTS = SHOTS


# ================================================================ れんれんくん
# 柴犬れんれんくん（characters/RENREN.md）の登場シーン

def renren(**kw):
    """れんれんくんの標準設定。座り姿勢・カメラ側(+Z)向き。"""
    base = dict(kind="renren", radius=0.5, x=0.0, z=0.0, yaw=0.0)
    base.update(kw)
    return Character(**base)


MEADOW = Look(sun_dir=(-0.5, 0.75, 0.6), sun_col=(1.0, 0.95, 0.85),
              sky_top=(0.38, 0.66, 1.0), sky_horizon=(0.8, 0.9, 1.0),
              fog_col=(0.86, 0.93, 1.0), fog_density=0.006, snow_amount=1500,
              particle_col=(1.0, 0.72, 0.82), ground_col=(0.48, 0.82, 0.3), ground_amp=0.5,
              flowers=True, tree_col=(0.3, 0.64, 0.3), snowy=False, outline=True, toon=0.6)

STUDIO = Look(sun_dir=(0.4, 0.8, 0.7), sun_col=(1.0, 0.97, 0.92),
              sky_top=(0.99, 0.95, 0.9), sky_horizon=(1.0, 0.97, 0.93),
              fog_col=(1.0, 0.97, 0.93), fog_density=0.01, snow_amount=0,
              ground_col=(1.0, 0.95, 0.9), ground_amp=0.0, trees=False,
              outline=True, toon=1.0)


def biped_walk(t, speed=0.55, hz=1.6):
    """二足歩行：とことこ歩く（walk_phase・弾み・体の左右ゆれ）。"""
    ph = t * hz * 2 * math.pi
    return dict(pose="stand", walk_phase=ph, bob=0.035 * abs(math.cos(ph)),
                squash=1 + 0.03 * abs(math.cos(ph)), head_tilt=0.06 * math.sin(ph))


def _r1_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.6, 0.85, 4.4), (0.3, 0.75, 3.2), e), target=(0, 0.6, -0.4 * (1 - e)), fov=34)


def _r1_char(u):
    t = u * 60 / FPS
    walking = u < 0.7
    tw = min(t, 0.7 * 60 / FPS)
    z = -1.6 + 0.55 * tw
    if walking:
        st = biped_walk(t)
    else:
        st = dict(pose="stand", head_tilt=0.22 * smooth((u - 0.75) / 0.15))
    return renren(z=z, blink=blink_at(t, (0.6, 2.1)), tail_wag=math.sin(t * 9), **st)


def _r2_cam(u):
    return Camera(pos=(0.0, 0.72, 2.1 - 0.15 * smooth(u)), target=(0, 0.66, 0), fov=30)


def _r2_char(u):
    t = u * 48 / FPS
    hop = abs(math.sin(t * 5.0)) * smooth(u / 0.15)
    return renren(expression="happy", bob=0.05 * hop, squash=1 + 0.05 * hop,
                  tail_wag=math.sin(t * 14))


def _r3_cam(u):
    a = lerp(-0.7, 0.5, smooth(u))
    return Camera(pos=(3.0 * math.sin(a), 0.85, 3.0 * math.cos(a)), target=(0, 0.55, 0), fov=32)


def _r3_char(u):
    t = u * 56 / FPS
    wink = u > 0.55 and u < 0.9
    return renren(expression="wink" if wink else "normal", yaw=0.3 * smooth(u),
                  head_tilt=-0.15 if wink else 0.0, look_up=0.2,
                  blink=blink_at(t, (0.4,)), tail_wag=math.sin(t * 10))


def _r4_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.3, 0.9, 3.4), (1.0, 2.4, 7.0), e), target=(0, 0.45, 0), fov=36)


def _r4_char(u):
    t = u * 60 / FPS
    hop = abs(math.sin(t * 3.6)) * smooth((u - 0.1) / 0.1)
    return renren(bob=0.3 * hop, squash=1 + 0.12 * hop - 0.08 * (hop < 0.1),
                  look_up=0.6, expression="happy" if hop > 0.3 else "normal",
                  tail_wag=math.sin(t * 12))


def _r0_cam(u):
    return Camera(pos=(0.7, 0.85, 2.6 - 0.2 * smooth(u)), target=(0, 0.68, 0), fov=32)


def _r0_char(u):
    t = u * 48 / FPS
    up = smooth((u - 0.25) / 0.2)
    pump = 0.08 * abs(math.sin(t * 7)) * up
    return renren(pose="stand", arm_raise=up, bob=pump, squash=1 + pump * 0.6,
                  look_up=0.15 * up, blink=blink_at(t, (0.3,)), tail_wag=math.sin(t * 12) * up)


RENREN_SHOTS = [
    Shot("1_walk", 60, _r1_cam, _r1_char, MEADOW),
    Shot("1b_fist", 48, _r0_cam, _r0_char, MEADOW),
    Shot("2_happy", 48, _r2_cam, _r2_char, MEADOW),
    Shot("3_wink", 56, _r3_cam, _r3_char, MEADOW),
    Shot("4_hop", 60, _r4_cam, _r4_char, MEADOW),
]


def aiai(**kw):
    """あいあいちゃんの標準設定。二足で立つ・カメラ側(+Z)向き。"""
    base = dict(kind="aiai", radius=0.54, x=0.0, z=0.0, yaw=0.0, pose="stand")
    base.update(kw)
    return Character(**base)


def _sheet(name, cam_yaw, who=None, d=3.4, ty=0.62, **kw):
    who = who or renren
    cam = Camera(pos=(d * math.sin(cam_yaw), ty + 0.06, d * math.cos(cam_yaw)), target=(0, ty, 0), fov=30)
    return Shot(name, 1, lambda u, c=cam: c, lambda u, k=kw: who(**k), STUDIO)


def lala(**kw):
    """ララちゃんの標準設定。おすわり・いたずらっぽい笑い口・カメラ側(+Z)向き。"""
    base = dict(kind="lala", radius=0.5, x=0.0, z=0.0, yaw=0.0, pose="sit", mouth_open=0.7)
    base.update(kw)
    return Character(**base)


def kokoron(**kw):
    """癒しペンギン こころんくんの標準設定。まんまるの立ち姿・おだやかな閉じ目・カメラ側(+Z)向き。"""
    base = dict(kind="kokoron", radius=0.5, x=0.0, z=0.0, yaw=0.0, pose="stand", expression="sleepy")
    base.update(kw)
    return Character(**base)


def shumu(**kw):
    """人間の男の子 しゅむくんの標準設定。立ち姿・やさしいほほえみ・カメラ側(+Z)向き。"""
    base = dict(kind="shumu", radius=0.5, x=0.0, z=0.0, yaw=0.0, pose="stand")
    base.update(kw)
    return Character(**base)


def _with_shumu(u):
    return [renren(x=-1.15, yaw=0.3, pose="stand"), shumu(x=-0.38, yaw=0.1, expression="happy", mouth_open=0.6),
            aiai(x=0.38, z=-0.1, yaw=-0.1), kokoron(x=1.15, yaw=-0.35, expression="happy")]


def _quartet(u):
    return [renren(x=-1.15, yaw=0.3), aiai(x=-0.38, z=-0.15),
            lala(x=0.38, z=-0.1, yaw=-0.2, tail_wag=0.5), kokoron(x=1.15, yaw=-0.35, expression="happy")]


def _trio(u):
    return [renren(x=-0.75, yaw=0.3),
            aiai(x=0.0, z=-0.15, tail_wag=0.4),
            lala(x=0.75, yaw=-0.35, head_tilt=-0.15, tail_wag=0.5)]


def _duo(u):
    # 4コマの2コマ目：あいあいちゃんが「れんれんくん！あのね」と声をかける
    return [renren(x=-0.42, yaw=0.35, pose="stand", walk_phase=0.9),
            aiai(x=0.42, yaw=-0.5, arm_raise=1.0, mouth_open=1.0, tail_wag=0.6)]


# 設定画（ターンアラウンド＋表情）
RENREN_SHEET = [
    _sheet("sit_front", 0.0), _sheet("sit_3/4", 0.7), _sheet("sit_side", 1.57), _sheet("sit_back", 3.14),
    _sheet("stand_front", 0.0, pose="stand"), _sheet("walk_3/4", 0.7, pose="stand", walk_phase=1.3),
    _sheet("walk_side", 1.57, pose="stand", walk_phase=1.57), _sheet("stand_back", 3.14, pose="stand"),
    _sheet("happy", 0.0, expression="happy"), _sheet("wink", 0.3, pose="stand", expression="wink"),
    _sheet("fist", 0.35, pose="stand", arm_raise=1.0), _sheet("tilt", 0.25, head_tilt=0.25),
]

AIAI_SHEET = [
    _sheet("front", 0.0, aiai, ty=0.7), _sheet("3/4", 0.7, aiai, ty=0.7),
    _sheet("side", 1.57, aiai, ty=0.7), _sheet("back", 3.14, aiai, ty=0.7),
    _sheet("walk", 0.5, aiai, ty=0.7, walk_phase=1.3), _sheet("talk", 0.3, aiai, ty=0.7, arm_raise=1.0, mouth_open=1.0),
    _sheet("happy", 0.0, aiai, ty=0.7, expression="happy", tail_wag=1.0),
    _sheet("sit", 0.4, aiai, ty=0.6, pose="sit", head_tilt=0.2),
    Shot("with_renren", 1, lambda u: Camera((0.0, 0.75, 4.4), (0, 0.62, 0), 34), _duo, STUDIO),
]

LALA_SHEET = [
    _sheet("front", 0.0, lala), _sheet("3/4", 0.7, lala), _sheet("side", 1.57, lala), _sheet("back", 3.14, lala),
    _sheet("wings_up", 2.4, lala, tail_wag=1.0, expression="happy"),
    _sheet("wink", 0.3, lala, expression="wink", head_tilt=-0.2),
    _sheet("witch_hat", 0.35, lala, props=("witch_hat",), d=3.8, ty=0.68),
    _sheet("stand", 0.5, lala, pose="stand", walk_phase=1.2, ty=0.7, arm_raise=0.6),
    Shot("trio", 1, lambda u: Camera((0.0, 0.8, 5.2), (0, 0.6, 0), 34), _trio, STUDIO),
]

KOKORON_SHEET = [
    _sheet("front", 0.0, kokoron), _sheet("3/4", 0.7, kokoron), _sheet("side", 1.57, kokoron),
    _sheet("back", 3.14, kokoron),
    _sheet("eyes_open", 0.0, kokoron, expression="normal", head_tilt=0.12),
    _sheet("cocoa", 0.35, kokoron, props=("mug",), arm_raise=1.0),
    _sheet("snorkel", 0.4, kokoron, expression="normal", props=("snorkel",), d=3.6, ty=0.66),
    _sheet("waddle", 0.6, kokoron, walk_phase=1.2, head_tilt=0.12, expression="happy"),
    Shot("all", 1, lambda u: Camera((0.0, 0.85, 6.2), (0, 0.6, 0), 34), _quartet, STUDIO),
]

SHUMU_SHEET = [
    _sheet("front", 0.0, shumu, ty=0.7), _sheet("3/4", 0.7, shumu, ty=0.7), _sheet("side", 1.57, shumu, ty=0.7),
    _sheet("back", 3.14, shumu, ty=0.7),
    _sheet("smile", 0.25, shumu, ty=0.7, expression="happy", mouth_open=0.7),
    _sheet("talk", 0.35, shumu, ty=0.7, mouth_open=0.9, arm_raise=1.0),
    _sheet("walk", 0.6, shumu, ty=0.7, walk_phase=1.3),
    _sheet("sit", 0.4, shumu, ty=0.6, pose="sit"),
    Shot("with_cast", 1, lambda u: Camera((0.0, 0.85, 6.2), (0, 0.62, 0), 34), _with_shumu, STUDIO),
]


def _lineup(u):
    return [renren(x=-1.15, yaw=0.25, expression="happy", mouth_open=0.8, tail_wag=0.5),
            aiai(x=-0.38, z=-0.15, expression="happy", mouth_open=0.7),
            lala(x=0.38, z=-0.1, yaw=-0.2, pose="stand", expression="smug", tail_wag=0.5),
            kokoron(x=1.15, yaw=-0.3, expression="happy")]


# 4コマ漫画と見比べる用：各キャラの「らしい」表情とポーズ
CAST_SHEET = [
    _sheet("renren_sit_smile", 0.35, renren, expression="happy", mouth_open=0.8, tail_wag=0.6),
    _sheet("renren_stage_bowtie", 0.3, renren, pose="stand", arm_raise=1.0, props=("bowtie",), mouth_open=0.5),
    _sheet("renren_tail", 2.5, renren, tail_wag=0.3),
    _sheet("aiai_smile", 0.3, aiai, ty=0.7, expression="happy", mouth_open=0.7),
    _sheet("aiai_normal", 0.0, aiai, ty=0.7),
    _sheet("lala_smug", 0.3, lala, pose="stand", ty=0.7, expression="smug", mouth_open=0.0),
    _sheet("lala_smile", -0.3, lala, pose="stand", ty=0.7, expression="happy", mouth_open=0.8, tail_wag=0.8),
    _sheet("lala_back", 2.6, lala, pose="stand", ty=0.7),
    _sheet("kokoron_eyes", 0.0, kokoron, expression="normal"),
    _sheet("kokoron_smile", 0.4, kokoron, expression="happy", arm_raise=0.3),
    _sheet("kokoron_side", 1.3, kokoron, expression="normal"),
    Shot("all", 1, lambda u: Camera((0.0, 0.85, 6.2), (0, 0.6, 0), 34), _lineup, STUDIO),
]


# ---------------------------------------------------------------- セリフ入りの短編「お弁当」
# CAST.md の関係そのまま：あいあいちゃんの手作り弁当に、恋愛下手なれんれんくんがあたふた。
# ララちゃんは面白がってからかい、こころんくんがみんなを和ませる。

def _blink(t, period=3.1, off=0.0):
    k = (t + off) % period
    return 0.0 if k < 0.12 else 1.0


def _b1_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.0, 0.95, 3.6), (0.0, 0.9, 3.2), e), target=(0, 0.62, 0), fov=32)


def _b1_char(u):
    t = u * 131 / FPS
    surprised = smooth((t - 3.7) / 0.3)
    return [renren(x=-0.5, yaw=0.45, pose="stand", blink=_blink(t),
                   bob=0.06 * math.sin(min(max(t - 3.7, 0), 0.5) * 2 * math.pi) ** 2,
                   head_tilt=-0.12 * surprised, tail_wag=0.5 + 0.5 * math.sin(t * 9) * surprised),
            aiai(x=0.5, yaw=-0.45, arm_raise=smooth((t - 1.3) / 0.4) - smooth((t - 3.9) / 0.5), blink=_blink(t, 2.7, 1.0),
                 head_tilt=0.1 * math.sin(t * 2.0), tail_wag=0.3)]


def _b2_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.75, 0.75, 2.6), (0.6, 0.72, 2.3), e), target=(0.1, 0.55, 0), fov=34)


def _b2_char(u):
    t = u * 83 / FPS
    return [lala(x=0.5, z=0.35, yaw=-0.25, expression="smug", blink=1.0,
                 tail_wag=0.5 + 0.5 * math.sin(t * 3.0), head_tilt=-0.12),
            renren(x=-0.45, z=-0.35, yaw=0.5, pose="stand", blink=_blink(t, 2.3),
                   look_up=-0.3, head_tilt=0.08 * math.sin(t * 7), tail_wag=0.5 + 0.5 * math.sin(t * 12))]


def _b3_cam(u):
    e = smooth(u)
    return Camera(pos=lerp3((0.0, 1.0, 4.4), (0.0, 0.95, 4.1), e), target=(0, 0.6, 0), fov=34)


def _b3_char(u):
    t = u * 83 / FPS
    yay = smooth((t - 2.2) / 0.25)
    hop = 0.08 * abs(math.sin((t - 2.2) * 6)) * yay * (t < 3.2)
    return [renren(x=-1.15, yaw=0.3, pose="stand", expression="happy" if yay > 0.5 else "normal",
                   blink=_blink(t), bob=hop, tail_wag=0.5 + 0.5 * math.sin(t * 10)),
            aiai(x=-0.38, z=-0.15, expression="happy" if yay > 0.5 else "normal", blink=_blink(t, 2.9, 0.7),
                 bob=hop, arm_raise=yay),
            lala(x=0.38, z=-0.1, yaw=-0.2, expression="smug", tail_wag=0.5 + 0.5 * math.sin(t * 3)),
            kokoron(x=1.15, yaw=-0.3, expression="happy", squash=1 + 0.03 * math.sin(t * 2.2),
                    head_tilt=0.12 * math.sin(t * 1.6))]


BENTO_SHOTS = [
    Shot("1_bento", 132, _b1_cam, _b1_char, MEADOW, lines=[
        Line(None, "ある はれた日の おひるどき", 0.0, 1.5, style="subtitle"),
        Line("aiai", "れんれんくん、お弁当つくってきたの！", 1.4, 3.7),
        Line("renren", "えっ、ぼ、ぼくに！？", 3.7, 5.5),
    ]),
    Shot("2_lala", 84, _b2_cam, _b2_char, MEADOW, music="mischief", lines=[
        Line("lala", "あらあら♡ 顔が真っ赤よ、れんれんくん", 0.2, 2.3),
        Line("renren", "（ど、どうしよう…うれしい…）", 2.1, 3.5, style="think"),
    ]),
    Shot("3_all", 84, _b3_cam, _b3_char, MEADOW, music="kitchen", lines=[
        Line("kokoron", "みんなで たべよ〜お", 0.2, 2.2),
        Line("renren", "うん！", 2.2, 3.5),
        Line("aiai", "うん！", 2.3, 3.5),
    ]),
]


# ---------------------------------------------------------------- 夕方の公園デート（れんれんくん × あいあいちゃん）

EVENING = Look(sun_dir=(-0.45, 0.2, -0.87), sun_col=(1.0, 0.64, 0.36),
               sky_top=(0.34, 0.40, 0.80), sky_horizon=(1.0, 0.60, 0.32),
               fog_col=(1.0, 0.70, 0.46), fog_density=0.006, snow_amount=350,
               particle_col=(1.0, 0.86, 0.55), ground_col=(0.44, 0.62, 0.26), ground_amp=0.0,
               flowers=False, tree_col=(0.32, 0.52, 0.22), snowy=False, outline=True, toon=0.6,
               park=True)


def key(t, pts):
    """時間 t の値。pts = [(秒, 値), ...] の間をなめらかにつなぐ（表情の切り替え用）。"""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t < t1:
            return lerp(v0, v1, smooth((t - t0) / max(t1 - t0, 1e-6)))
    return pts[-1][1]


def step(t, pts):
    """時間 t の値（パッと切り替わる。目の形など）。"""
    v = pts[0][1]
    for t0, v0 in pts:
        if t >= t0:
            v = v0
    return v


def hold_hands(a, b, y=0.36, dz=0.0):
    """2人の手先を、2人の真ん中で合わせる（手をつなぐ）。"""
    mx, mz = (a.x + b.x) / 2, (a.z + b.z) / 2 + dz
    for c in (a, b):
        S = c.radius / 0.5
        f = (math.sin(c.yaw), math.cos(c.yaw))
        r = (f[1], -f[0])
        dx, dz_ = mx - c.x, mz - c.z
        lx = (dx * r[0] + dz_ * r[1]) / S
        lz = (dx * f[0] + dz_ * f[1]) / S
        ly = (y - c.bob) / S / c.squash
        c.hold = (1 if lx > 0 else -1, lx, ly, lz)
    return [a, b]


WALK_V = 0.42     # 2人の歩く速さ（m/秒）。小道を +z 方向（カメラのほう）へ歩く
GAP = 0.36        # 小道の中心から2人までの距離


def couple(t, z0, rr=None, aa=None):
    """手をつないで歩く2人。rr / aa で表情などを上書き。"""
    z = z0 + WALK_V * t
    w = biped_walk(t, hz=1.5)
    w2 = biped_walk(t + 0.04, hz=1.5)
    r = renren(x=-GAP, z=z, yaw=0.12, blink=_blink(t, 3.3), tail_wag=0.5 + 0.5 * math.sin(t * 7), **w)
    a = aiai(x=GAP, z=z, yaw=-0.12, blink=_blink(t, 2.9, 1.3), tail_wag=0.3, **w2)
    for c, kw in ((r, rr or {}), (a, aa or {})):
        for k, v in kw.items():
            setattr(c, k, v)
    return hold_hands(r, a, dz=0.03 * math.sin(t * 1.5 * math.pi))


def _d1_cam(u):
    t = u * 83 / FPS
    zc = -2.0 + WALK_V * t
    return Camera(pos=(0.8 - 0.3 * smooth(u), 1.05, zc + 5.2 - 0.8 * smooth(u)), target=(0, 0.95, zc - 1.0), fov=36)


def _d1_char(u):
    t = u * 83 / FPS
    return couple(t, -2.0,
                  rr=dict(expression="happy", yaw=0.3),
                  aa=dict(expression=step(t, [(0, "normal"), (1.8, "happy")]), yaw=-0.35))


def _d2_cam(u):
    t = u * 119 / FPS
    zc = -0.6 + WALK_V * t
    return Camera(pos=(0.15, 0.88, zc + 2.7), target=(0, 0.66, zc), fov=33)


def _d2_char(u):
    t = u * 119 / FPS
    # あいあい：話す間はにっこり、その後れんれんくんを見つめる
    # れんれん：明るく元気に返事 → 言ってから「あっ…」と気づいて赤くなる
    return couple(t, -0.6,
                  rr=dict(expression=step(t, [(0, "normal"), (2.4, "happy"), (4.35, "normal")]),
                          blush=key(t, [(4.2, 0.0), (4.9, 0.75)]),
                          yaw=key(t, [(0, 0.15), (2.4, 0.45), (4.3, 0.1)]),
                          head_tilt=key(t, [(4.2, 0.0), (4.6, -0.12)]),
                          tail_wag=0.5 + 0.5 * math.sin(t * (7 if t < 2.4 else 13))),
                  aa=dict(expression=step(t, [(0, "happy"), (2.3, "normal")]),
                          yaw=key(t, [(0, -0.15), (2.3, -0.45)]),
                          head_tilt=key(t, [(2.3, 0.0), (3.0, 0.14)]),
                          blush=key(t, [(3.6, 0.0), (4.8, 0.35)])))


def _d3_cam(u):
    t = u * 71 / FPS
    zc = 1.5 + WALK_V * t
    return Camera(pos=(-0.5, 0.88, zc + 2.05), target=(-0.2, 0.74, zc), fov=30)


def _d3_char(u):
    t = u * 71 / FPS
    # 心の声：「キザすぎた…!?」と真っ赤。うつむいて、しっぽはぶんぶん
    return couple(t, 1.5,
                  rr=dict(expression="normal", blush=key(t, [(0, 0.8), (0.5, 1.0)]),
                          look_up=key(t, [(0, 0.0), (0.4, -0.35)]), yaw=0.05,
                          head_tilt=-0.1 + 0.05 * math.sin(t * 9), tail_wag=math.sin(t * 16),
                          arm_raise=key(t, [(0.3, 0.0), (0.8, 0.7)])),
                  aa=dict(expression="normal", yaw=-0.4, head_tilt=0.12, blush=0.4))


def _d4_cam(u):
    t = u * 95 / FPS
    zc = 2.8 + WALK_V * t
    return Camera(pos=(0.5, 0.92, zc + 2.05), target=(0.2, 0.8, zc), fov=30)


def _d4_char(u):
    t = u * 95 / FPS
    # あいあい：照れてうつむく → 小さな声で本音 → 顔を上げて、とびきりの笑顔
    return couple(t, 2.8,
                  rr=dict(expression="normal", blush=0.8, yaw=0.35, look_up=-0.1),
                  aa=dict(expression=step(t, [(0, "normal"), (2.5, "happy")]),
                          blush=key(t, [(0, 0.3), (0.8, 0.9), (3.0, 0.7)]),
                          look_up=key(t, [(0, 0.0), (0.5, -0.4), (2.2, -0.35), (2.7, 0.15)]),
                          yaw=key(t, [(0, -0.2), (2.2, -0.2), (2.7, -0.5)]),
                          head_tilt=key(t, [(2.2, 0.0), (2.8, 0.18)]),
                          tail_wag=0.3 + 0.5 * (t > 2.6) * math.sin(t * 8)))


def _d5_cam(u):
    t = u * 107 / FPS
    zc = 4.4 + WALK_V * t
    e = smooth(u)
    return Camera(pos=(lerp(0.8, 1.0, e), lerp(0.9, 1.3, e), zc + lerp(2.6, 4.8, e)),
                  target=(0, lerp(0.66, 0.9, e), zc - lerp(0.0, 0.8, e)), fov=34)


def _d5_char(u):
    t = u * 107 / FPS
    # れんれん：頼れるところを見せたくて「任せて！」とガッツポーズ（空いてる手でグー）
    # あいあい：うれしくて、にっこり
    return couple(t, 4.4,
                  rr=dict(expression=step(t, [(0, "normal"), (0.9, "happy"), (2.4, "normal"), (3.4, "happy")]),
                          blush=key(t, [(0, 0.6), (2.2, 0.3), (3.3, 0.6)]),
                          arm_raise=key(t, [(0.6, 0.0), (1.0, 1.0), (2.2, 1.0), (2.6, 0.0)]),
                          yaw=key(t, [(0, 0.2), (2.4, 0.45)]),
                          bob=0.04 * max(0.0, math.sin((t - 0.9) * 9)) * (0.9 < t < 1.6)),
                  aa=dict(expression=step(t, [(0, "normal"), (2.4, "happy")]),
                          blush=0.5, yaw=key(t, [(0, -0.35), (2.4, -0.5)]),
                          head_tilt=key(t, [(2.4, 0.0), (2.9, 0.16)])))


DATE_SHOTS = [
    Shot("1_sunset", 84, _d1_cam, _d1_char, EVENING, walking=True, lines=[
        Line(None, "ゆうやけの こうえん", 0.2, 2.4, style="subtitle"),
    ]),
    Shot("2_talk", 120, _d2_cam, _d2_char, EVENING, walking=True, lines=[
        Line("aiai", "ゆうやけ、きれいだね！", 0.3, 2.4),
        Line("renren", "うん！ あいあいちゃんと いっしょだと、もっと きれいに 見えるよ！", 2.4, 5.0),
    ]),
    Shot("3_renren", 72, _d3_cam, _d3_char, EVENING, walking=True, lines=[
        Line("renren", "（い、いまの… キザすぎた…！？）", 0.25, 2.9, style="think"),
    ]),
    Shot("4_aiai", 96, _d4_cam, _d4_char, EVENING, walking=True, lines=[
        Line("aiai", "…うれしい。わたしも、れんれんくんと いっしょが いちばん", 0.4, 2.6),
        Line("aiai", "", 2.7, 4.0, style="hearts"),
    ]),
    Shot("5_promise", 108, _d5_cam, _d5_char, EVENING, walking=True, lines=[
        Line("renren", "こ、こんどは ぼくが おべんとう つくるね！ まかせて！", 0.2, 2.5),
        Line("aiai", "ふふっ、たのしみに してるね♡", 2.5, 4.5),
        Line("renren", "", 3.3, 4.5, style="hearts"),
        Line("aiai", "", 3.5, 4.5, style="hearts"),
    ]),
]


# ---------------------------------------------------------------- 四季と天気（自然描写の見本）

SPRING = Look(sun_dir=(-0.4, 0.7, 0.6), sun_col=(1.0, 0.96, 0.9), sky_top=(0.42, 0.66, 1.0),
              sky_horizon=(0.86, 0.92, 1.0), fog_col=(0.92, 0.94, 1.0), fog_density=0.008,
              snow_amount=2200, particle_kind="petal", ground_col=(0.5, 0.78, 0.32), ground_amp=0.4,
              flowers=True, tree_kind="sakura", snowy=False, outline=True, toon=0.6,
              wind=0.6, wind_dir=(1.0, 0.4), litter="sakura")
RAINY = Look(sun_dir=(0.3, 0.8, 0.4), sun_col=(0.55, 0.58, 0.62), sky_top=(0.48, 0.52, 0.58),
             sky_horizon=(0.68, 0.71, 0.75), fog_col=(0.62, 0.65, 0.70), fog_density=0.028,
             snow_amount=7000, particle_kind="rain", ground_col=(0.36, 0.52, 0.28), ground_amp=0.4,
             tree_kind="broadleaf", snowy=False, outline=True, toon=0.6, wind=0.35, rain=1.0)
AUTUMN = Look(sun_dir=(-0.6, 0.45, 0.5), sun_col=(1.0, 0.84, 0.62), sky_top=(0.45, 0.62, 0.92),
              sky_horizon=(0.96, 0.87, 0.76), fog_col=(0.95, 0.86, 0.74), fog_density=0.01,
              snow_amount=700, particle_kind="leaf", ground_col=(0.56, 0.56, 0.3), ground_amp=0.4,
              tree_kind="momiji", snowy=False, outline=True, toon=0.6, wind=0.5, litter="momiji")
WINTER = Look(sun_dir=(-0.5, 0.42, 0.55), sun_col=(1.0, 0.94, 0.86), sky_top=(0.55, 0.64, 0.78),
              sky_horizon=(0.84, 0.87, 0.92), fog_col=(0.84, 0.87, 0.92), fog_density=0.022,
              snow_amount=7000, particle_kind="snow", ground_col=(0.93, 0.95, 0.99), ground_amp=0.4,
              tree_kind="bare", snowy=True, outline=True, toon=0.6, wind=0.3)


def _season_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(1.0, 0.5, e), lerp(1.05, 0.95, e), lerp(4.6, 4.0, e)), target=(0, 0.9, 0), fov=42)


def _season_char(mood):
    def f(u):
        t = u * 95 / FPS
        up = key(t, [(0, 0.0), (1.0, 0.0), (1.7, 0.6), (3.2, 0.6), (3.8, 0.2)])   # 空を見上げる
        happy = mood != "rain"
        r = renren(x=-0.38, z=0.2, yaw=0.15, pose="stand", look_up=up, blink=_blink(t, 3.1),
                   expression="happy" if happy and t > 1.8 else "normal", tail_wag=0.5 + 0.5 * math.sin(t * 6),
                   mouth_open=0.5 if happy and t > 1.8 else 0.0)
        a = aiai(x=0.38, z=0.2, yaw=-0.15, look_up=up * 0.9, blink=_blink(t, 2.7, 0.8),
                 expression="happy" if happy and t > 2.0 else "normal", head_tilt=0.1 * math.sin(t * 1.5),
                 mouth_open=0.5 if happy and t > 2.0 else 0.0)
        if mood == "rain":   # 雨：ちょっと困り顔で身を寄せる
            r.x, a.x = -0.3, 0.3
            r.blush = a.blush = 0.3
        return [r, a]
    return f


SEASON_SHOTS = [
    Shot("1_spring", 96, _season_cam, _season_char("spring"), SPRING, music="sunny",
         lines=[Line(None, "はる ― さくら", 0.2, 2.6, style="subtitle")]),
    Shot("2_rain", 96, _season_cam, _season_char("rain"), RAINY, music="rain",
         lines=[Line(None, "あめ", 0.2, 2.6, style="subtitle")]),
    Shot("3_autumn", 96, _season_cam, _season_char("autumn"), AUTUMN, music="healing",
         lines=[Line(None, "あき ― もみじ", 0.2, 2.6, style="subtitle")]),
    Shot("4_winter", 96, _season_cam, _season_char("winter"), WINTER, music="snow",
         lines=[Line(None, "ふゆ ― ゆき", 0.2, 2.6, style="subtitle")]),
]


# ---------------------------------------------------------------- 四コマ「こころんくんは あったかい」
# 寒い雪の日 → こころんくんが「ぼくを触ってもいいよぉ」→ みんなでぎゅっ → ほっこりリラックス

WARM = Look(sun_dir=(0.3, 0.7, 0.65), sun_col=(1.0, 0.86, 0.68), sky_top=(1.0, 0.72, 0.62),
            sky_horizon=(1.0, 0.9, 0.72), fog_col=(1.0, 0.86, 0.7), fog_density=0.01, snow_amount=0,
            particle_kind="none", ground_col=(1.0, 0.9, 0.8), ground_amp=0.2, trees=False, snowy=False,
            outline=True, toon=0.7, wind=0.0, ambience="quiet")
COLD = Look(sun_dir=(-0.4, 0.5, 0.6), sun_col=(0.92, 0.95, 1.0), sky_top=(0.5, 0.62, 0.8),
            sky_horizon=(0.82, 0.88, 0.95), fog_col=(0.82, 0.87, 0.94), fog_density=0.03,
            snow_amount=6000, particle_kind="snow", ground_col=(0.93, 0.95, 1.0), ground_amp=0.3,
            tree_kind="bare", snowy=True, outline=True, toon=0.6, wind=0.35)


def reach(c, px, py, pz):
    """c の片腕の手先を、ワールド座標 (px, py, pz) に届かせる（だきつく・さわる）。"""
    S = c.radius / 0.5
    f = (math.sin(c.yaw), math.cos(c.yaw))
    r = (f[1], -f[0])
    dx, dz = px - c.x, pz - c.z
    lx = (dx * r[0] + dz * r[1]) / S
    lz = (dx * f[0] + dz * f[1]) / S
    c.hold = (1 if lx > 0 else -1, lx, (py - c.bob) / S / c.squash, lz)
    return c


def _shiver(c, t, ph):
    c.x += 0.012 * math.sin(t * 52 + ph)
    c.squash = 0.97 + 0.01 * math.sin(t * 40 + ph)
    c.head_tilt += 0.03 * math.sin(t * 23 + ph)
    return c


def _w1_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, lerp(1.25, 1.1, e), lerp(4.2, 3.7, e)), target=(0, 0.62, 0), fov=36)


def _w1_char(u):
    t = u * 119 / FPS
    r = renren(x=-0.78, z=0.05, yaw=0.18, pose="stand", arm_raise=1.0, blink=_blink(t, 2.6),
               look_up=0.05, tail_wag=0.1)
    a = aiai(x=0.0, z=-0.1, arm_raise=1.0, mouth_open=0.35, blink=_blink(t, 3.0, 0.9))
    la = lala(x=0.78, z=0.05, yaw=-0.18, pose="stand", arm_raise=1.0, expression="smug", mouth_open=0.45,
              tail_wag=0.2 * math.sin(t * 2))
    return [_shiver(r, t, 0.0), _shiver(a, t, 1.7), _shiver(la, t, 3.1)]


def _w2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.4, 0.15, e), 1.45, lerp(4.0, 3.6, e)), target=(0.1, 0.5, 0.2), fov=38)


def _w2_char(u):
    t = u * 143 / FPS
    arrive = smooth(t / 1.7)
    kx = lerp(1.9, 0.0, arrive)
    walking = t < 1.7
    k = kokoron(x=kx, z=0.75, radius=0.42, yaw=lerp(-1.2, 0.0, smooth((t - 1.3) / 0.6)),
                **(biped_walk(t, hz=1.8) if walking else dict(pose="stand")))
    if walking:
        k.head_tilt += 0.1 * math.sin(t * 1.8 * 2 * math.pi)   # よちよち
    k.squash = (k.squash or 1.0) + 0.02 * math.sin(t * 2.0)
    look = smooth((t - 0.6) / 0.5)
    r = renren(x=-0.78, z=0.05, yaw=lerp(0.18, 0.6, look), pose="stand", arm_raise=1 - look,
               mouth_open=0.35 * look, blink=_blink(t, 2.6), tail_wag=0.3 * look * math.sin(t * 6))
    a = aiai(x=0.0, z=-0.1, yaw=0.25 * look, arm_raise=1 - 0.6 * look, mouth_open=0.3 * look,
             blink=_blink(t, 3.0, 0.9))
    la = lala(x=0.78, z=0.05, yaw=lerp(-0.18, -0.5, look), pose="stand", arm_raise=1 - look,
              expression="smug" if t < 0.9 else "normal", mouth_open=0.4, tail_wag=0.2)
    still = 1 - look
    for c, ph in ((r, 0.0), (a, 1.7), (la, 3.1)):   # こころんくんを見て、ふるえが止まる
        c.x += 0.012 * still * math.sin(t * 52 + ph)
    return [r, a, la, k]


def _w3_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, lerp(1.5, 1.4, e), lerp(3.4, 3.1, e)), target=(0, 0.55, 0.1), fov=36)


def _group(t, close, relaxed):
    """こころんくんを囲んで、みんなでぎゅっ。close=0〜1 で寄っていく。"""
    sway = 0.02 * math.sin(t * 1.3)
    k = kokoron(x=sway, z=0.4, radius=0.42, expression="sleepy" if relaxed else "happy",
                squash=1 + 0.025 * math.sin(t * 2.2))
    r = renren(x=lerp(-0.95, -0.55, close) + sway, z=0.25, yaw=0.5, pose="stand",
               expression="happy", mouth_open=0.0 if relaxed else 0.6, blush=0.6,
               blink=1.0, tail_wag=0.4 * math.sin(t * (3 if relaxed else 8)))
    a = aiai(x=sway, z=-0.02, bob=0.14, look_up=-0.25, expression="happy", mouth_open=0.0 if relaxed else 0.55,
             blush=0.6, arm_raise=1.0)
    la = lala(x=lerp(0.95, 0.55, close) + sway, z=0.25, yaw=-0.5, pose="stand", expression="happy",
              mouth_open=0.0 if relaxed else 0.6, blush=0.6, tail_wag=0.3 * math.sin(t * 2))
    if close > 0.6:
        reach(r, k.x - 0.24, 0.36, k.z + 0.0)
        reach(la, k.x + 0.24, 0.36, k.z + 0.0)
    return [r, a, la, k]


def _w3_char(u):
    t = u * 129 / FPS
    return _group(t, smooth(t / 0.7), relaxed=False)


def _w4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.25, -0.15, e), 1.4, lerp(3.1, 2.8, e)), target=(0, 0.55, 0.1), fov=36)


def _w4_char(u):
    t = u * 263 / FPS
    return _group(t, 1.0, relaxed=True)


WARM_SHOTS = [
    Shot("1_cold", 120, _w1_cam, _w1_char, COLD, music="snow", sfx=[(0.1, "whoosh", 0.7)], lines=[
        Line("renren", "", 0.0, 5.0, style="shiver"), Line("aiai", "", 0.0, 5.0, style="shiver"),
        Line("lala", "", 0.0, 5.0, style="shiver"),
        Line("renren", "", 0.2, 5.0, style="breath"), Line("aiai", "", 0.5, 5.0, style="breath"),
        Line("lala", "", 0.8, 5.0, style="breath"),
        Line("renren", "今日は 一段と 冷えるね……", 1.0, 4.4),
    ]),
    Shot("2_kokoron", 144, _w2_cam, _w2_char, COLD, sfx=[(0.4, "sparkle", 0.9), (1.0, "pop", 0.4)], lines=[
        Line("kokoron", "", 0.0, 6.0, style="glow"),
        Line("renren", "", 0.9, 2.0, style="surprise"), Line("aiai", "", 1.0, 2.1, style="surprise"),
        Line("lala", "", 1.1, 2.2, style="surprise"),
        Line("kokoron", "みんなぁ、ぼくを 触っても いいよぉ", 1.8, 6.0),
    ]),
    Shot("3_hug", 130, _w3_cam, _w3_char, WARM, music="healing", sfx=[(0.5, "poyon", 0.6)], lines=[
        Line("kokoron", "", 0.0, 5.4, style="glow"), Line(None, "", 0.0, 5.4, style="warm"),
        Line("aiai", "", 1.0, 5.2, style="hearts"),
        Line("lala", "", 1.2, 5.2, style="hearts"),
        Line("aiai", "わぁ……こころんくん、あったかい……", 0.6, 3.6),
        Line("renren", "ほんとだ……ぽかぽかする……", 3.4, 5.4),
    ]),
    Shot("4_relax", 264, _w4_cam, _w4_char, WARM, lines=[
        Line("kokoron", "", 0.0, 11.0, style="glow"), Line(None, "", 0.0, 11.0, style="warm"),
        Line("kokoron", "みんなが あったかいと、ぼくも うれしいねぇ…（ほわぁ）", 0.5, 6.0),
        Line("lala", "なにこれ…… 最高の リラックスだわ……♡", 6.0, 10.6),
    ]),
]


# ---------------------------------------------------------------- 四コマ「まだ、帰りたくないな」（れんれんくん × あいあいちゃん）
# 夕暮れの公園の入り口でお別れ → 2人とも心の中で「まだ帰りたくない」→ 同時に「あのね！」→ 手をつないで遠回り

DUSK = Look(sun_dir=(-0.45, 0.12, -0.89), sun_col=(1.0, 0.66, 0.55),
            sky_top=(0.24, 0.22, 0.52), sky_horizon=(0.92, 0.5, 0.42),
            fog_col=(0.72, 0.56, 0.66), fog_density=0.006, snow_amount=300,
            particle_col=(1.0, 0.9, 0.6), ground_col=(0.44, 0.58, 0.32), ground_amp=0.0,
            tree_col=(0.26, 0.4, 0.22), snowy=False, outline=True, toon=0.6, park=True)

BYE_Z = 1.2   # 2人が立ち止まる場所（公園の入り口）


def _bye_pair(t, rr=None, aa=None):
    """向かい合って立つ2人（手はつながない）"""
    r = renren(x=-0.42, z=BYE_Z, yaw=0.45, pose="stand", blink=_blink(t, 3.3),
               tail_wag=0.15 * math.sin(t * 3))
    a = aiai(x=0.42, z=BYE_Z, yaw=-0.45, blink=_blink(t, 2.9, 1.1), arm_raise=0.35)
    for c, kw in ((r, rr or {}), (a, aa or {})):
        for k, v in kw.items():
            setattr(c, k, v)
    return [r, a]


def _g1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.9, 0.5, e), 1.0, BYE_Z + lerp(3.6, 3.1, e)), target=(0, 0.7, BYE_Z - 0.6), fov=36)


def _g1_char(u):
    t = u * 119 / FPS
    walk = t < 1.0     # 最後の2〜3歩で立ち止まる
    if walk:
        r, a = couple(t - 1.0, BYE_Z - 0.0)
        r.hold = a.hold = None
        return [r, a]
    turn = smooth((t - 1.0) / 0.6)
    return _bye_pair(t, rr=dict(yaw=0.45 * turn, mouth_open=0.0),
                     aa=dict(yaw=-0.45 * turn, look_up=0.1 * turn))


def _g2_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, 0.95, BYE_Z + lerp(2.9, 2.6, e)), target=(0, 0.68, BYE_Z - 0.3), fov=34)


def _g2_char(u):
    t = u * 119 / FPS
    # 2人とも目をそらして、もじもじ（心の声「まだ、帰りたくないな」）
    return _bye_pair(t, rr=dict(yaw=key(t, [(0, 0.45), (0.8, 0.1)]), look_up=key(t, [(0, 0.0), (0.8, -0.3)]),
                                head_tilt=0.05 * math.sin(t * 2.0), blush=0.3, tail_wag=0.3 * math.sin(t * 4),
                                blink=_blink(t, 2.2)),
                     aa=dict(yaw=key(t, [(0, -0.45), (0.8, -0.1)]), look_up=key(t, [(0, 0.1), (0.8, -0.25)]),
                             head_tilt=0.12 + 0.04 * math.sin(t * 1.7), blush=0.3, arm_raise=0.6,
                             x=0.42 + 0.02 * math.sin(t * 3.0)))


def _g3_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, 0.9, BYE_Z + lerp(2.8, 2.55, e)), target=(0, 0.62, BYE_Z), fov=34)


def _g3_char(u):
    t = u * 109 / FPS
    jolt = smooth(t / 0.15)
    hop = 0.05 * max(0.0, math.sin(min(t, 0.5) * 2 * math.pi))
    return _bye_pair(t, rr=dict(yaw=0.6 * jolt, look_up=0.05, blush=key(t, [(0, 0.4), (0.4, 0.9)]),
                                bob=hop, arm_raise=0.8 * jolt, tail_wag=math.sin(t * 14)),
                     aa=dict(yaw=-0.6 * jolt, look_up=0.08, blush=key(t, [(0, 0.4), (0.4, 0.8)]),
                             bob=hop, arm_raise=1.0))


def _g4_cam(u):
    t = u * 191 / FPS
    zc = -1.8 + WALK_V * t
    return Camera(pos=(0.35, 0.95, zc + 3.4 - 0.4 * smooth(u)), target=(0, 0.78, zc - 0.5), fov=36)


def _g4_char(u):
    t = u * 191 / FPS
    return couple(t, -1.8,
                  rr=dict(expression=step(t, [(0, "normal"), (3.4, "happy")]), blush=0.6, yaw=0.3,
                          tail_wag=0.5 + 0.5 * math.sin(t * 9)),
                  aa=dict(expression="happy", blush=key(t, [(0, 0.4), (3.0, 0.7)]), yaw=-0.3,
                          head_tilt=0.08 * math.sin(t * 1.3)))


BYE_SHOTS = [
    Shot("1_arrive", 120, _g1_cam, _g1_char, EVENING, music="romance", lines=[
        Line(None, "夕暮れの 公園の 入り口", 0.2, 2.2, style="subtitle"),
        Line("renren", "……着いちゃったね。じゃあ、また明日……", 1.7, 4.8),
    ]),
    Shot("2_think", 120, _g2_cam, _g2_char, EVENING, lines=[
        Line("aiai", "（……まだ、帰りたくないな）", 0.4, 2.9, style="think"),
        Line("renren", "（……まだ、帰りたくないな）", 2.5, 4.9, style="think"),
    ]),
    Shot("3_same", 110, _g3_cam, _g3_char, EVENING, music="flustered", sfx=[(0.05, "shock", 0.8)], lines=[
        Line(None, "", 0.0, 4.5, style="burst"),
        Line("renren", "", 0.05, 1.1, style="surprise"), Line("aiai", "", 0.05, 1.1, style="surprise"),
        Line("aiai", "あのね！ もうちょっと……！", 0.2, 2.4),
        Line("renren", "あの！ ごめん、あと少しだけ……！", 1.6, 4.5),
    ]),
    Shot("4_detour", 192, _g4_cam, _g4_char, DUSK, music="romance", walking=True, lines=[
        Line("renren", "……あと5分だけ、遠回りしよっか", 0.6, 3.6),
        Line("aiai", "……うん。えへへ、うれしいな", 3.6, 6.6),
        Line("renren", "", 5.2, 7.9, style="hearts"), Line("aiai", "", 4.8, 7.9, style="hearts"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「グイッと強引に」（ララちゃんの恋愛指南）
# モジモジするれんれん → ララが耳打ち「グイッと強引に誘ってみるのよ♡」→ 震え声で練習 → 「『お願い』になってるわよ〜♡」

ROOM = Look(sun_dir=(0.35, 0.75, 0.6), sun_col=(1.0, 0.95, 0.86), sky_top=(1.0, 0.93, 0.8),
            sky_horizon=(1.0, 0.95, 0.86), fog_col=(1.0, 0.94, 0.84), fog_density=0.05, snow_amount=0,
            particle_kind="none", ground_col=(0.86, 0.72, 0.52), ground_amp=0.0, trees=False, snowy=False,
            outline=True, toon=0.65, wind=0.0, ambience="quiet")


def _p1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.3, 0.1, e), 1.05, lerp(3.6, 3.2, e)), target=(0.05, 0.55, 0), fov=36)


def _p1_char(u):
    t = u * 163 / FPS
    r = renren(x=-0.5, z=0.1, yaw=0.25, expression="smug", look_up=-0.4, head_tilt=0.06 * math.sin(t * 0.9),
               tail_wag=0.0, squash=0.97)                       # しょんぼり目を閉じて、うつむく
    la = lala(x=0.55, z=-0.05, yaw=-0.45, pose="stand", expression="smug", head_tilt=-0.12,
              tail_wag=0.5 + 0.5 * math.sin(t * 2.5), blink=_blink(t, 3.4))
    return [r, la]


def _p2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.3, e), 0.82, lerp(2.4, 2.15, e)), target=(0.12, 0.62, 0), fov=32)


def _p2_char(u):
    t = u * 199 / FPS
    jolt = smooth((t - 0.3) / 0.15)
    r = renren(x=-0.18, z=0.1, yaw=0.12, blink=_blink(t, 2.4), look_up=0.05,
               blush=key(t, [(0, 0.3), (1.2, 0.8), (4.0, 1.0)]), bob=0.03 * jolt * max(0.0, math.sin(min(t - 0.3, 0.5) * 6.3)),
               tail_wag=0.6 * math.sin(t * 15) * jolt, head_tilt=0.04 * math.sin(t * 11))
    la = lala(x=0.42, z=-0.12, yaw=-0.6, pose="stand", expression="normal", head_tilt=-0.25, look_up=-0.1,
              arm_raise=1.0, tail_wag=0.5 + 0.5 * math.sin(t * 2.0), blink=_blink(t, 3.2, 0.7))
    return [r, la]


def _p3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.35, 0.2, e), 0.78, lerp(2.1, 1.85, e)), target=(0.05, 0.66, 0), fov=34)


def _p3_char(u):
    t = u * 153 / FPS
    point = smooth((t - 0.3) / 0.3)
    r = renren(x=0.0, z=0.0, yaw=0.15, pose="stand", blush=0.7, look_up=0.1, blink=_blink(t, 2.0),
               tail_wag=0.3 * math.sin(t * 20))
    _shiver(r, t, 0.5)
    if point > 0.05:   # 前をビシッと指さす（でも震えている）
        reach(r, lerp(0.2, 0.42, point), lerp(0.32, 0.55, point), lerp(0.1, 0.5, point) + 0.01 * math.sin(t * 50))
    return r


def _p4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.25, -0.1, e), 0.95, lerp(3.5, 3.2, e)), target=(0.15, 0.6, -0.3), fov=36)


def _p4_char(u):
    t = u * 335 / FPS
    laugh = 0.04 * abs(math.sin(t * 9)) * smooth((t - 4.8) / 0.4)
    la = lala(x=-0.45, z=1.0, yaw=0.25, pose="stand", expression="happy", mouth_open=0.8, arm_raise=1.0,
              bob=laugh, squash=1 + laugh, head_tilt=0.1 * math.sin(t * 2.2), tail_wag=0.5 + 0.5 * math.sin(t * 5))
    r = renren(x=0.95, z=-1.7, yaw=-0.3, blush=0.6, blink=_blink(t, 2.2), tail_wag=0.2 * math.sin(t * 18))
    _shiver(r, t, 2.0)
    return [la, r]


PUSH_SHOTS = [
    Shot("1_mojimoji", 164, _p1_cam, _p1_char, ROOM, music="mischief", lines=[
        Line("renren", "", 0.0, 6.8, style="gloom"),
        Line("lala", "", 0.3, 1.2, style="surprise"),
        Line("lala", "れんれん、またモジモジしてるの〜？ じれったいわねぇ", 0.6, 6.6),
    ]),
    Shot("2_whisper", 200, _p2_cam, _p2_char, ROOM, sfx=[(0.3, "shock", 0.6)], lines=[
        Line(None, "", 0.0, 8.3, style="sparkle"),
        Line("renren", "", 0.4, 8.3, style="sweat"),
        Line("lala", "いい？ あいあいには たまには グイッと強引に 誘ってみるのよ♡", 0.5, 8.1),
    ]),
    Shot("3_practice", 154, _p3_cam, _p3_char, ROOM, music="flustered", sfx=[(0.3, "whoosh", 0.5)], lines=[
        Line("renren", "", 0.0, 6.4, style="shiver"), Line("renren", "", 0.2, 6.4, style="sweat"),
        Line("renren", "……あ、あいあいちゃん！ 明日、絶対に僕と 出かけるんだぞ……！", 0.5, 6.2, voice="びくびく"),
    ]),
    Shot("4_onegai", 336, _p4_cam, _p4_char, ROOM, music="mischief", lines=[
        Line("renren", "", 0.0, 14.0, style="shiver"), Line("renren", "", 0.0, 14.0, style="sweat"),
        Line("renren", "……あ、ありあいちゃん！ 明日、絶対に僕と 出かけるんだぞ……！（震え声）", 0.3, 5.6,
             voice="びくびく"),
        Line("lala", "", 4.8, 14.0, style="tears"),
        Line("lala", "ふふっ、今のじゃ『命令』じゃなくて『お願い』になっちゃってるわよ〜♡", 5.9, 14.0),
    ]),
]


# ---------------------------------------------------------------- 四コマ「世界で一番長い10分間」（あいあいちゃん）
# 夜、れんれんくんにメッセージ → 既読がつかない → 10分後「ピコン！」返信 → ベッドで足をぱたぱた

def _bedroom(wall, bed, sheet, pillow, window=None):
    b = [((0.0, 1.4, -1.55), (4.0, 1.4, 0.05), wall, 0.0),            # 奥の壁
         ((0.25, 0.17, -0.35), (0.78, 0.17, 0.95), bed, 0.04),         # ベッドの台
         ((0.25, 0.4, -0.35), (0.72, 0.08, 0.9), sheet, 0.07),         # マットレス
         ((0.25, 0.75, -1.3), (0.78, 0.4, 0.05), bed, 0.04),           # ヘッドボード
         ((0.25, 0.54, -1.0), (0.38, 0.07, 0.16), pillow, 0.07)]       # まくら
    if window:
        b.append(((-1.25, 1.45, -1.49), (0.5, 0.42, 0.02), window, 0.01, True))   # 夜の窓（月あかり）
    return tuple(b)


NIGHT_ROOM = Look(sun_dir=(0.45, 0.8, 0.7), sun_col=(0.78, 0.8, 1.0), sky_top=(0.22, 0.24, 0.45),
                  sky_horizon=(0.32, 0.32, 0.55), fog_col=(0.3, 0.3, 0.5), fog_density=0.02, snow_amount=0,
                  particle_kind="none", ground_col=(0.5, 0.45, 0.62), ground_amp=0.0, trees=False, snowy=False,
                  outline=True, toon=0.7, wind=0.0, ambience="quiet",
                  boxes=_bedroom((0.36, 0.38, 0.62), (0.62, 0.42, 0.28), (0.78, 0.7, 0.9), (0.92, 0.72, 0.85),
                                 window=(0.25, 0.3, 0.58)))
PINK_ROOM = Look(sun_dir=(0.45, 0.8, 0.7), sun_col=(1.0, 0.92, 0.94), sky_top=(1.0, 0.85, 0.9),
                 sky_horizon=(1.0, 0.9, 0.93), fog_col=(1.0, 0.88, 0.92), fog_density=0.02, snow_amount=0,
                 particle_kind="none", ground_col=(0.95, 0.8, 0.85), ground_amp=0.0, trees=False, snowy=False,
                 outline=True, toon=0.7, wind=0.0, ambience="quiet",
                 boxes=_bedroom((1.0, 0.86, 0.9), (0.72, 0.5, 0.34), (1.0, 0.78, 0.86), (1.0, 0.68, 0.8)))
BED_Y = 0.48   # マットレスの上に座る高さ


def _phone_girl(t, **kw):
    a = aiai(pose="sit", x=0.25, z=-0.2, bob=BED_Y, arm_raise=0.95, props=("phone",), look_up=-0.35,
             blink=_blink(t, 3.3, 0.6))
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def _n_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.85, 0.7, e), 1.3, lerp(2.6, 2.35, e)), target=(0.1, 0.9, -0.3), fov=38)


def _n1_char(u):
    t = u * 191 / FPS
    return _phone_girl(t, head_tilt=0.1 + 0.03 * math.sin(t * 1.3), blush=0.2)


def _n2_char(u):
    t = u * 215 / FPS
    sigh = smooth((t - 3.4) / 0.4)
    a = _phone_girl(t, look_up=lerp(-0.1, -0.4, sigh), expression="smug" if t > 3.4 else "normal",
                    head_tilt=-0.08 * sigh, squash=1 - 0.03 * sigh * (t < 4.4))
    if 0.6 < t < 1.6:   # ピコン！で顔を上げる
        a.look_up = -0.05
        a.blink = 1.0
    return a


def _n3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.6, 0.5, e), 1.15, lerp(1.95, 1.8, e)), target=(0.18, 0.98, -0.25), fov=36)


def _n3_char(u):
    t = u * 124 / FPS
    joy = smooth((t - 1.1) / 0.25)
    hop = 0.04 * max(0.0, math.sin((t - 1.1) * 9)) * joy * (t < 2.0)
    return _phone_girl(t, look_up=lerp(-0.35, 0.05, joy), expression="happy" if t > 1.2 else "normal",
                       mouth_open=0.6 * joy, blush=0.5 * joy, bob=BED_Y + hop, tail_wag=joy * math.sin(t * 12))


def _n4_char(u):
    t = u * 172 / FPS
    kick = 0.025 * abs(math.sin(t * 7))          # 足をぱたぱた（体がぽんぽん弾む）
    return _phone_girl(t, expression="happy", look_up=-0.2, blush=0.8, bob=BED_Y + kick,
                       squash=1 + kick * 0.6, head_tilt=0.12 * math.sin(t * 1.4), tail_wag=math.sin(t * 9))


REPLY_SHOTS = [
    Shot("1_sent", 192, _n_cam, _n1_char, NIGHT_ROOM, music="lullaby", lines=[
        Line(None, "夜", 0.0, 7.9, style="caption"),
        Line(None, "me:明日の遠足、楽しみだね", 0.2, 7.8, style="phone"),
        Line("aiai", "", 1.6, 7.9, style="sweat"),
        Line("aiai", "（独り言）送っちゃった……変じゃなかったかな？ しつこいって 思われていないかな……？", 1.6, 7.7),
    ]),
    Shot("2_waiting", 216, _n_cam, _n2_char, NIGHT_ROOM, sfx=[(0.6, "pop", 1.0)], lines=[
        Line(None, "2:00", 0.0, 8.9, style="clock"),
        Line(None, "ad", 0.6, 3.6, style="phone"), Line(None, "", 0.6, 2.0, style="pikon"),
        Line("aiai", "はぁ…", 3.5, 4.4),
        Line("aiai", "……まだ既読つかない。れんれんくん、もう寝ちゃったのかな……。", 4.4, 8.8),
    ]),
    Shot("3_reply", 125, _n3_cam, _n3_char, NIGHT_ROOM, music="romance",
         sfx=[(0.4, "pop", 1.0), (1.15, "sparkle", 0.9)], lines=[
        Line(None, "10分後", 0.0, 2.2, style="caption"),
        Line(None, "you:ごめん、今の今まで返信の内容考えてた！ 楽しみすぎて、寝られないかも(笑)", 0.4, 5.2, style="phone"),
        Line(None, "", 0.4, 1.8, style="pikon"),
        Line("aiai", "", 1.1, 2.0, style="surprise"), Line(None, "", 1.1, 5.2, style="sparkle"),
        Line("aiai", "……もう、れんれんくんったらっ！", 2.4, 5.1),
    ]),
    Shot("4_happy", 173, _n_cam, _n4_char, PINK_ROOM, sfx=[(0.3, "twinkle", 0.7)], lines=[
        Line(None, "pink", 0.0, 7.2, style="warm"),
        Line("aiai", "", 0.2, 7.2, style="hearts"),
        Line("aiai", "（……世界で一番長い10分間だったけど、世界で一番幸せな返信です♡）", 0.6, 7.0, style="think"),
    ]),
]


# ---------------------------------------------------------------- 「雪の夜のひとりライブ」（縦動画 720x1280）
# 雪原の夜、赤いスツールに座ったサンタ帽のあいあいちゃんが、マイクの前でゆらゆら歌う

STOOL_Y = 0.8   # スツールの座面の高さ
MIC_Z = 0.46


def _stage(mic=True):
    b = [((0.0, STOOL_Y - 0.05, 0.0), (0.32, 0.055, 0.0), (0.72, 0.1, 0.14), 0.03, False, "cyl"),   # 座面（赤）
         ((0.0, (STOOL_Y - 0.1) / 2, 0.0), (0.035, (STOOL_Y - 0.1) / 2, 0.0), (0.92, 0.92, 0.9), 0.01, False, "cyl"),
         ((0.0, 0.32, 0.0), (0.2, 0.015, 0.0), (0.9, 0.9, 0.88), 0.01, False, "cyl"),            # 足かけリング
         ((0.0, 0.02, 0.0), (0.24, 0.02, 0.0), (0.88, 0.88, 0.86), 0.01, False, "cyl")]          # 台座
    if mic:
        top = 1.28
        b += [((0.0, top / 2, MIC_Z + 0.2), (0.016, top / 2, 0.0), (0.08, 0.08, 0.1), 0.005, False, "cyl"),
              ((0.0, 0.015, MIC_Z + 0.2), (0.16, 0.015, 0.0), (0.08, 0.08, 0.1), 0.005, False, "cyl"),
              ((0.0, top, MIC_Z + 0.1), (0.013, 0.013, 0.1), (0.08, 0.08, 0.1), 0.006),           # ブーム
              ((0.0, top + 0.01, MIC_Z - 0.02), (0.034, 0.034, 0.07), (0.16, 0.16, 0.18), 0.0, False, "ball")]
    return tuple(b)


SNOW_NIGHT = Look(sun_dir=(0.35, 0.55, 0.75), sun_col=(0.66, 0.72, 0.95), sky_top=(0.05, 0.09, 0.26),
                  sky_horizon=(0.3, 0.38, 0.58), fog_col=(0.3, 0.37, 0.55), fog_density=0.03, snow_amount=1500,
                  particle_kind="snow", ground_col=(0.86, 0.9, 1.0), ground_amp=0.4, trees=True,
                  tree_col=(0.05, 0.09, 0.13), snowy=True, outline=True, toon=0.65, wind=0.15, stars=0.9,
                  boxes=_stage())
SNOW_DUSK = Look(sun_dir=(-0.2, 0.08, -0.97), sun_col=(1.0, 0.7, 0.55), sky_top=(0.16, 0.18, 0.42),
                 sky_horizon=(0.92, 0.7, 0.58), fog_col=(0.62, 0.6, 0.72), fog_density=0.02, snow_amount=800,
                 particle_kind="snow", ground_col=(0.92, 0.93, 1.0), ground_amp=0.3, trees=False, snowy=True,
                 outline=True, toon=0.65, wind=0.1, stars=0.6, boxes=_stage())

BEAT = 60 / 84   # 曲のテンポ（ゆったり）


def _singer(t, sing=True, **kw):
    sway = math.sin(t * math.pi / BEAT / 2)
    mouth = (0.25 + 0.45 * abs(math.sin(t * math.pi / BEAT))) if sing else 0.0
    a = aiai(pose="sit", bob=STOOL_Y, arm_raise=0.25, props=("santa_hat", "scarf"), expression="happy" if sing else "normal",
             mouth_open=mouth, head_tilt=0.12 * sway, blush=0.35, tail_wag=0.5 * sway, blink=_blink(t, 3.1))
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def _s_wide_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, lerp(2.2, 1.9, e), lerp(7.5, 6.6, e)), target=(0, 1.0, 0), fov=42)


def _s_side_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-3.0, -2.7, e), 0.7, 1.2), target=(0, 1.05, 0.1), fov=40)


def _s_close_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.35, 0.15, e), 1.5, lerp(2.8, 2.5, e)), target=(0, 1.25, 0), fov=36)


def _s_right_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(4.6, 4.2, e), 1.6, lerp(3.4, 3.0, e)), target=(0, 1.0, 0), fov=40)


def _s_dusk_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-1.0, -0.6, e), 1.3, lerp(5.8, 5.2, e)), target=(0, 1.0, 0), fov=40)


def _s_back_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.6, -0.3, e), 0.9, lerp(-2.2, -2.0, e)), target=(0, 1.15, 0.2), fov=40)


def _sing(frames, quiet_until=0.0):
    def f(u):
        t = u * (frames - 1) / FPS
        return _singer(t, sing=t >= quiet_until)
    return f


SING_SHOTS = [
    Shot("1_wide", 84, _s_wide_cam, _sing(84, 0.8), SNOW_NIGHT, music="snow", lines=[
        Line("aiai", "", 0.8, 3.5, style="notes")]),
    Shot("2_side", 48, _s_side_cam, _sing(48), SNOW_NIGHT),
    Shot("3_close", 84, _s_close_cam, _sing(84), SNOW_NIGHT, lines=[
        Line("aiai", "", 0.0, 3.5, style="notes")]),
    Shot("4_right", 60, _s_right_cam, _sing(60), SNOW_NIGHT),
    Shot("5_dusk", 48, _s_dusk_cam, _sing(48), SNOW_DUSK, lines=[
        Line("aiai", "", 0.0, 2.0, style="notes")]),
    Shot("6_back", 36, _s_back_cam, _sing(36), SNOW_DUSK),
    Shot("7_close", 72, _s_close_cam, _sing(72), SNOW_NIGHT, sfx=[(2.0, "sparkle", 0.6)], lines=[
        Line("aiai", "", 0.0, 2.8, style="notes"), Line("aiai", "", 1.8, 3.0, style="hearts")]),
]


# ---------------------------------------------------------------- れんれんくんの「I love you」（細かいしぐさの見本）
# 参考動画（TikTok）の構成だけを参考に、絵・動き・曲はすべてオリジナルで作っています。

PINK_STUDIO = Look(sun_dir=(-0.3, 0.7, 0.8), sun_col=(1.3, 1.22, 1.22), sky_top=(1.22, 0.74, 0.92),
                   sky_horizon=(1.33, 1.16, 1.22), fog_col=(1.3, 1.08, 1.16), fog_density=0.03, snow_amount=0,
                   particle_kind="none", ground_col=(1.0, 0.8, 0.87), ground_amp=0.0, trees=False, snowy=False,
                   outline=True, toon=0.75, wind=0.0, ambience="quiet")
WHITE_STUDIO = Look(sun_dir=(-0.3, 0.7, 0.8), sun_col=(1.35, 1.33, 1.3), sky_top=(1.33, 1.33, 1.35),
                    sky_horizon=(1.36, 1.36, 1.36), fog_col=(1.34, 1.34, 1.35), fog_density=0.05, snow_amount=0,
                    particle_kind="none", ground_col=(1.0, 1.0, 1.0), ground_amp=0.0, trees=False, snowy=False,
                    outline=True, toon=0.75, wind=0.0, ambience="quiet")

# しぐさ（おすわりの手先の位置。ローカル座標、(右手, 左手)）
G_DOWN = ((0.10, 0.10, 0.20), (-0.10, 0.10, 0.20))
G_SPREAD = ((0.36, 0.28, 0.16), (-0.36, 0.28, 0.16))      # 両手を横にひろげる
G_CLASP = ((0.035, 0.36, 0.31), (-0.035, 0.36, 0.31))     # 胸の前で手を合わせる
G_PRAY = ((0.03, 0.46, 0.33), (-0.03, 0.46, 0.33))        # あごの下でお願い
G_CHEEK = ((0.25, 0.55, 0.23), (-0.25, 0.55, 0.23))       # 両手でほっぺを包む
G_BANZAI = ((0.36, 0.80, 0.12), (-0.36, 0.80, 0.12))      # ばんざい
G_FHEART = ((0.07, 0.56, 0.34), (-0.20, 0.22, 0.24))      # 指ハート（右手をほっぺの横に）
G_WAVE = ((0.42, 0.70, 0.12), (-0.10, 0.14, 0.22))        # 片手をふる
G_HUG = ((0.15, 0.33, 0.27), (-0.15, 0.33, 0.27))         # ハートを抱える
G_FLOP = ((0.22, 0.32, 0.36), (-0.22, 0.32, 0.36))        # うつぶせで手を前に


KF_DEFAULT = {"eye_size": 1.0, "squash": 1.0, "blink": 1.0}


def _kf(t, keys):
    """キーフレーム [(秒, {値}), ...] をなめらかにつなぐ。hands はタプルのまま補間する。"""
    if t <= keys[0][0]:
        return dict(keys[0][1])
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            e = smooth((t - t0) / max(t1 - t0, 1e-6))
            out = dict(a)
            for k, v in b.items():
                if k not in a and isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[k] = lerp(KF_DEFAULT.get(k, 0.0), v, e)
                elif k not in a:
                    out[k] = v
                elif k == "hands":
                    out[k] = tuple(lerp3(x, y, e) for x, y in zip(a[k], v))
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[k] = lerp(a[k], v, e)
                else:
                    out[k] = v if e > 0.5 else a[k]
            return out
    return dict(keys[-1][1])


def _wiggle(hands, t, amp=0.03, speed=7.0, alt=True):
    """手先を小きざみに揺らす（ふる・ぱたぱた）。"""
    out = []
    for i, h in enumerate(hands):
        ph = speed * t + (math.pi if (alt and i) else 0.0)
        out.append((h[0] + amp * math.sin(ph), h[1] + amp * 0.6 * abs(math.cos(ph)), h[2]))
    return tuple(out)


L_BEAT = 60 / 92


def _love(keys, extra=None, who=None, base_kw=None):
    """キーフレームとリズムから、キャラ（既定はれんれんくん）を作る関数（u→Character）。"""
    def f(u, frames):
        t = u * (frames - 1) / FPS
        k = _kf(t, keys)
        beat = math.sin(t * math.pi / L_BEAT)
        wig = k.pop("wiggle", 0.0)
        hands = k.pop("hands", G_DOWN)
        if wig:
            hands = _wiggle(hands, t, amp=wig)
        base = dict(pose="sit", radius=0.5, tail_wag=0.7 * math.sin(t * 9), head_tilt=0.06 * beat,
                    blink=_blink(t, 2.7), blush=0.4, hands=hands, bob=0.012 * abs(beat))
        if base_kw:
            base.update(base_kw)
        if k.pop("shake", 0.0) > 0.5:     # ぷるぷる（しょんぼり）
            base["x"] = 0.006 * math.sin(t * 60)
        tilt_add = k.pop("tilt", 0.0)
        base.update(k)
        base["head_tilt"] = base["head_tilt"] + tilt_add
        if base.get("expression") in ("happy",):
            base["blink"] = 1.0
        if extra:
            extra(t, base)
        return (who or renren)(**base)
    return f


def _cam(pos0, pos1, tgt, fov=30):
    def c(u):
        e = smooth(u)
        return Camera(pos=lerp3(pos0, pos1, e), target=tgt, fov=fov)
    return c


def _shot(name, frames, cam, keys, look, lines=(), **kw):
    fn = _love(keys, kw.pop("extra", None))
    return Shot(name, frames, cam, lambda u, fn=fn, n=frames: fn(u, n), look, lines=list(lines), **kw)


def _pop_up(t, b):   # うつぶせから「ぴょん！」と起き上がる弾み
    if t < 0.5:
        b["squash"] = 1.0 + 0.18 * math.sin(t / 0.5 * math.pi)
        b["bob"] = 0.12 * math.sin(t / 0.5 * math.pi)


MID = ((0.0, 0.78, 3.4), (0.0, 0.74, 3.0))
LOVE_SHOTS = [
    # A：ピンクの背景
    _shot("A1_ilove", 86, _cam(*MID, (0, 0.6, 0)), [
        (0.0, dict(hands=G_SPREAD, mouth_open=0.7, expression="normal", blush=0.5, wiggle=0.02)),
        (1.0, dict(hands=G_SPREAD, mouth_open=0.5, expression="normal", blush=0.6, wiggle=0.02)),
        (1.6, dict(hands=G_CLASP, mouth_open=0.0, expression="normal", blush=0.7, tilt=0.15, wiggle=0.0)),
        (2.6, dict(hands=G_CHEEK, mouth_open=0.0, expression="happy", blush=1.0, tilt=-0.12, wiggle=0.0)),
        (3.6, dict(hands=G_CHEEK, mouth_open=0.0, expression="happy", blush=1.0, tilt=0.12, wiggle=0.0)),
    ], PINK_STUDIO, music="romance", lines=[Line(None, "I love …", 0.2, 3.58, style="lyric"),
                                            Line("renren", "", 0.3, 1.4, style="hearts")]),
    _shot("A2_iloveyou", 86, _cam((0.0, 0.8, 3.6), (0.0, 0.76, 3.2), (0, 0.66, 0)), [
        (0.0, dict(hands=G_BANZAI, mouth_open=0.8, expression="happy", wiggle=0.05, look_up=0.2)),
        (1.7, dict(hands=G_BANZAI, mouth_open=0.6, expression="happy", wiggle=0.05, look_up=0.2)),
        (2.3, dict(hands=G_FHEART, mouth_open=0.0, expression="wink", wiggle=0.0, tilt=-0.18, blush=0.8)),
        (3.6, dict(hands=G_FHEART, mouth_open=0.0, expression="wink", wiggle=0.0, tilt=-0.22, blush=0.9)),
    ], PINK_STUDIO, lines=[Line(None, "I love you ♡", 0.0, 3.58, style="lyric"),
                           Line("renren", "", 2.3, 3.5, style="hearts")], sfx=[(2.3, "twinkle", 0.5)]),
    _shot("A3_cantlive", 77, _cam((0.0, 1.0, 6.4), (0.0, 0.95, 6.0), (0, 0.55, 0)), [
        (0.0, dict(hands=G_CLASP, eye_size=0.5, ear_droop=0.0, look_up=-0.1, blush=0.3, shake=1.0)),
        (1.0, dict(hands=G_CLASP, eye_size=0.5, ear_droop=0.85, look_up=-0.45, lean=0.12, blush=0.3, shake=1.0)),
        (3.2, dict(hands=G_CLASP, eye_size=0.5, ear_droop=0.9, look_up=-0.5, lean=0.15, blush=0.3, shake=1.0)),
    ], PINK_STUDIO, lines=[Line(None, "I can't live …", 0.1, 3.18, style="lyric")]),
    _shot("A4_withoutyou", 86, _cam((0.0, 0.72, 2.4), (0.0, 0.72, 2.1), (0, 0.62, 0)), [
        (0.0, dict(hands=G_CLASP, expression="normal", blush=0.9, mouth_open=0.0)),
        (0.8, dict(hands=G_PRAY, expression="happy", blush=1.0, mouth_open=0.0, tilt=0.12)),
        (2.4, dict(hands=G_PRAY, expression="happy", blush=1.0, mouth_open=0.5, tilt=-0.12)),
        (3.6, dict(hands=G_PRAY, expression="happy", blush=1.0, mouth_open=0.3, tilt=0.1)),
    ], PINK_STUDIO, lines=[Line(None, "without you ♡", 0.0, 3.58, style="lyric"),
                           Line("renren", "", 1.0, 3.5, style="hearts")], sfx=[(1.0, "twinkle", 0.5)]),
    # B：白い背景
    _shot("B1_ilove", 77, _cam(*MID, (0, 0.6, 0)), [
        (0.0, dict(hands=G_WAVE, mouth_open=0.6, expression="normal", wiggle=0.05, tilt=0.1)),
        (1.6, dict(hands=G_WAVE, mouth_open=0.4, expression="happy", wiggle=0.05, tilt=0.1)),
        (2.2, dict(hands=G_PRAY, mouth_open=0.0, expression="normal", wiggle=0.0, tilt=-0.08, blush=0.7)),
        (3.2, dict(hands=G_PRAY, mouth_open=0.0, expression="normal", wiggle=0.0, tilt=-0.1, blush=0.7)),
    ], WHITE_STUDIO, lines=[Line(None, "I love", 0.0, 3.18, style="lyric")]),
    _shot("B2_iloveyou", 91, _cam((0.0, 0.78, 3.0), (0.0, 0.7, 2.0), (0, 0.56, 0)), [
        (0.0, dict(hands=G_HUG, props=("heart",), eye_size=0.55, blush=0.6)),
        (1.6, dict(hands=G_HUG, props=("heart",), eye_size=0.55, blush=0.8, tilt=0.12)),
        (2.4, dict(hands=((0.12, 0.36, 0.25), (-0.12, 0.36, 0.25)), props=("heart",), eye_size=1.0,
                   expression="happy", blush=1.0, tilt=-0.1)),
        (3.8, dict(hands=((0.12, 0.36, 0.25), (-0.12, 0.36, 0.25)), props=("heart",), eye_size=1.0,
                   expression="happy", blush=1.0, tilt=0.1)),
    ], WHITE_STUDIO, lines=[Line(None, "I love you", 0.0, 3.78, style="lyric")], sfx=[(2.4, "poyon", 0.5)]),
    _shot("B3_cantlive", 86, _cam((0.6, 1.3, 5.6), (0.5, 1.2, 5.2), (0, 0.4, 0.2)), [
        (0.0, dict(hands=G_CLASP, eye_size=0.5, ear_droop=0.3, look_up=-0.2, blush=0.3)),
        (0.9, dict(hands=G_DOWN, eye_size=0.5, ear_droop=0.8, look_up=-0.4, lean=0.35, blush=0.3)),
        (2.0, dict(hands=G_FLOP, eye_size=0.5, ear_droop=1.0, look_up=-0.3, lean=1.3, blush=0.3, bob=-0.02)),
        (3.6, dict(hands=G_FLOP, eye_size=0.5, ear_droop=1.0, look_up=-0.3, lean=1.32, blush=0.3, bob=-0.02, shake=1.0)),
    ], WHITE_STUDIO, lines=[Line(None, "I can't live", 0.0, 3.58, style="lyric")], sfx=[(2.0, "boing", 0.4)]),
    _shot("B4_withoutyou", 96, _cam((0.0, 0.78, 3.2), (0.0, 0.72, 2.6), (0, 0.62, 0)), [
        (0.0, dict(hands=G_BANZAI, expression="happy", mouth_open=0.9, blush=1.0, wiggle=0.03)),
        (1.4, dict(hands=G_BANZAI, expression="happy", mouth_open=0.7, blush=1.0, wiggle=0.03)),
        (2.2, dict(hands=G_CHEEK, expression="happy", mouth_open=0.4, blush=1.0, tilt=0.15)),
        (4.0, dict(hands=G_CHEEK, expression="happy", mouth_open=0.3, blush=1.0, tilt=-0.1)),
    ], WHITE_STUDIO, extra=_pop_up, lines=[Line(None, "without you ♡", 0.0, 3.98, style="lyric"),
                                           Line("renren", "", 0.6, 3.9, style="hearts")],
          sfx=[(0.0, "whoosh", 0.5), (0.7, "twinkle", 0.5)]),
]


# ---------------------------------------------------------------- あいあいちゃん「丸窓からこんにちは」（細かいしぐさの見本・あいあい版）
# 参考動画（TikTok）の構成だけを参考に、絵・動き・曲はすべてオリジナルで作っています。

PEEK_LOOK = Look(sun_dir=(-0.25, 0.6, 0.85), sun_col=(1.3, 1.26, 1.22), sky_top=(1.3, 1.12, 1.1),
                 sky_horizon=(1.32, 1.22, 1.14), fog_col=(1.32, 1.2, 1.14), fog_density=0.05, snow_amount=0,
                 particle_kind="none", ground_col=(1.0, 0.9, 0.84), ground_amp=0.0, trees=False, snowy=False,
                 outline=True, toon=0.75, wind=0.0, ambience="quiet")

# 立ち姿のあいあいちゃんの手先（ローカル座標）。窓のふち＝あごの少し下
P_RIM = ((0.15, 0.58, 0.27), (-0.15, 0.58, 0.27))         # 両手で窓のふちにつかまる
P_RIM_IN = ((0.07, 0.58, 0.29), (-0.07, 0.58, 0.29))      # ふちの真ん中に手を寄せる
P_HI = ((0.15, 0.58, 0.27), (-0.38, 0.92, 0.2))           # 片手をあげて「やっほー」
P_CHEEK = ((0.21, 0.74, 0.25), (-0.21, 0.74, 0.25))     # ほっぺに両手
P_GLASS = ((0.27, 0.78, 0.36), (-0.27, 0.78, 0.36))       # ガラスに両手をぺたっ
PEEK_T = 9.5


def _peek_cam(u):
    t = u * PEEK_T
    k = smooth((t - 6.6) / 1.2)    # 最後はぐっと寄る
    return Camera(pos=(0.0, lerp(1.02, 0.9, k), lerp(4.0, 2.6, k)), target=(0.0, lerp(1.02, 0.9, k), 0.0), fov=30)


def _peek_extra(t, b):
    # 最初は窓の右下から、体をかたむけて のぞきこむ
    b["x"] = b.get("x", 0.0)
    if 5.2 < t < 5.7:   # 「I love you」でぴょこっと弾む
        e = (t - 5.2) / 0.5
        b["squash"] = 1.0 - 0.1 * math.sin(e * math.pi)
        b["bob"] = 0.06 * math.sin(e * math.pi)


_PK = [
    (0.0, dict(x=0.95, bob=-0.25, tilt=-0.45, hands=P_RIM, expression="normal", mouth_open=0.0, blush=0.3)),
    (0.45, dict(x=0.95, bob=-0.25, tilt=-0.45, hands=P_RIM, expression="normal", mouth_open=0.0, blush=0.3)),
    (1.15, dict(x=0.32, bob=-0.05, tilt=-0.38, hands=P_HI, expression="wink", mouth_open=0.3, wiggle=0.04, blush=0.4)),
    (1.8, dict(x=0.28, bob=-0.04, tilt=-0.34, hands=P_HI, expression="wink", mouth_open=0.3, wiggle=0.04, blush=0.4)),
    (2.5, dict(x=0.0, bob=0.0, tilt=0.0, hands=P_RIM, expression="happy", mouth_open=0.0, wiggle=0.0, blush=0.4)),
    (3.0, dict(x=0.0, bob=0.0, tilt=0.06, hands=P_RIM_IN, expression="normal", mouth_open=0.25, blush=0.8)),
    (3.7, dict(x=0.0, bob=0.0, tilt=0.0, hands=P_RIM_IN, expression="normal", mouth_open=0.0, blush=0.8)),
    (4.2, dict(x=0.0, bob=0.0, tilt=0.2, hands=P_RIM, expression="wink", mouth_open=0.35, blush=0.8)),
    (4.7, dict(x=0.0, bob=0.0, tilt=-0.2, hands=P_RIM, expression="happy", mouth_open=0.2, blush=0.8)),
    (5.2, dict(x=0.0, bob=0.0, tilt=0.0, hands=P_RIM, expression="normal", eye_size=0.5, mouth_open=0.15, blush=0.9)),
    (5.6, dict(x=0.0, bob=0.0, tilt=0.0, hands=P_CHEEK, expression="happy", eye_size=1.0, mouth_open=1.0, blush=1.0)),
    (6.5, dict(x=0.0, bob=0.0, tilt=0.08, hands=P_CHEEK, expression="happy", mouth_open=0.8, blush=1.0)),
    (7.3, dict(x=0.0, bob=0.0, tilt=0.0, hands=P_GLASS, expression="happy", mouth_open=0.3, blush=1.0,
               press=1.0, squash=0.93, look_up=0.15)),
    (8.4, dict(x=0.0, bob=0.0, tilt=-0.12, hands=P_GLASS, expression="happy", mouth_open=0.45, blush=1.0,
               press=1.0, squash=0.93, look_up=0.15)),
    (9.5, dict(x=0.0, bob=0.0, tilt=0.1, hands=P_GLASS, expression="happy", mouth_open=0.3, blush=1.0,
               press=1.0, squash=0.93, look_up=0.15)),
]
_peek_fn = _love(_PK, _peek_extra, who=aiai, base_kw=dict(pose="stand", radius=0.54))
PEEK_FRAMES = int(PEEK_T * FPS)
PEEK_SHOTS = [
    Shot("peek", PEEK_FRAMES, _peek_cam, lambda u: _peek_fn(u, PEEK_FRAMES), PEEK_LOOK, music="kitchen",
         sfx=[(0.6, "pop", 0.6), (2.5, "poyon", 0.4), (5.6, "twinkle", 0.6), (7.2, "boing", 0.4)],
         lines=[Line(None, "", 0.0, PEEK_T, style="porthole"),
                Line(None, "haze0.6", 7.0, 7.4, style="porthole"),
                Line(None, "haze", 7.4, PEEK_T, style="porthole"),
                Line(None, "Hello〜", 0.3, 2.5, style="lyricink"),
                Line(None, "hello,", 2.5, 3.7, style="lyricink"),
                Line(None, "nice to meet you", 3.7, 5.2, style="lyricink"),
                Line(None, "I love you ♡", 5.2, 6.9, style="lyricink"),
                Line(None, "Do you love me?", 6.9, PEEK_T, style="lyricink"),
                Line("aiai", "", 5.6, 6.9, style="hearts")]),
]


# ---------------------------------------------------------------- れんれんくん「午前3時、まだ起きてる」（細かいしぐさの見本）
# 参考動画（TikTok）の構成だけを参考に、絵・動き・曲・セリフはすべてオリジナルで作っています。

BED3 = Look(sun_dir=(0.45, 0.8, 0.7), sun_col=(0.8, 0.82, 1.0), sky_top=(0.32, 0.33, 0.48),
            sky_horizon=(0.4, 0.4, 0.55), fog_col=(0.36, 0.36, 0.52), fog_density=0.02, snow_amount=0,
            particle_kind="none", ground_col=(0.52, 0.47, 0.6), ground_amp=0.0, trees=False, snowy=False,
            outline=True, toon=0.7, wind=0.0, ambience="quiet",
            boxes=_bedroom((0.5, 0.5, 0.66), (0.62, 0.48, 0.36), (0.86, 0.84, 0.92), (0.9, 0.88, 0.95),
                           window=(0.22, 0.26, 0.5)) +
            (((-0.25, 0.495, 0.1), (0.05, 0.008, 0.09), (0.85, 0.95, 1.0), 0.01, True),))   # ベッドの上で光るスマホ


def _tv_room(table=True):
    b = [((0.0, 1.4, -1.9), (4.0, 1.4, 0.05), (0.66, 0.66, 0.74), 0.0)]          # 奥の壁
    if table:
        b += [((0.0, 0.3, -0.9), (0.75, 0.03, 0), (0.55, 0.42, 0.33), 0.02, False, "cyl"),   # ちゃぶ台
              ((0.0, 0.14, -0.9), (0.08, 0.14, 0), (0.45, 0.34, 0.27), 0.01, False, "cyl"),
              ((-0.1, 0.62, -1.25), (0.44, 0.28, 0.03), (0.16, 0.16, 0.2), 0.02),             # テレビ
              ((-0.1, 0.62, -1.215), (0.39, 0.23, 0.006), (0.72, 0.84, 1.0), 0.005, True),   # 画面
              ((-0.1, 0.36, -1.25), (0.08, 0.04, 0.06), (0.16, 0.16, 0.2), 0.01),
              ((0.38, 0.46, -0.55), (0.065, 0.13, 0), (0.35, 0.08, 0.06), 0.03, False, "cyl"),  # コーラ
              ((0.38, 0.62, -0.55), (0.03, 0.03, 0), (0.85, 0.15, 0.15), 0.01, False, "cyl"),
              ((-0.36, 0.36, -0.5), (0.15, 0.04, 0), (0.4, 0.55, 0.9), 0.02, False, "cyl"),     # ポテチのお皿
              ((-0.36, 0.41, -0.5), (0.11, 0.05, 0.11), (1.0, 0.78, 0.3), 0.0, False, "ball"),
              ((-0.75, 0.09, 0.15), (0.15, 0.09, 0.09), (0.6, 0.72, 0.95), 0.02),               # ティッシュ
              ((-0.75, 0.2, 0.15), (0.06, 0.04, 0.05), (1.0, 1.0, 1.0), 0.0, False, "ball")]
    return tuple(b)


TV_ROOM = Look(sun_dir=(-0.3, 0.7, 0.7), sun_col=(1.0, 0.98, 1.0), sky_top=(0.7, 0.7, 0.78),
               sky_horizon=(0.8, 0.8, 0.86), fog_col=(0.75, 0.75, 0.82), fog_density=0.02, snow_amount=0,
               particle_kind="none", ground_col=(0.62, 0.55, 0.5), ground_amp=0.0, trees=False, snowy=False,
               outline=True, toon=0.7, wind=0.0, ambience="quiet", boxes=_tv_room())
GHOST_LOOK = Look(sun_dir=(-0.3, 0.7, 0.7), sun_col=(1.2, 1.2, 1.25), sky_top=(0.95, 0.95, 1.0),
                  sky_horizon=(1.2, 1.2, 1.25), fog_col=(1.1, 1.1, 1.15), fog_density=0.03, snow_amount=0,
                  particle_kind="none", ground_col=(0.62, 0.55, 0.5), ground_amp=0.0, trees=False, snowy=False,
                  outline=True, toon=0.7, wind=0.0, ambience="quiet",
                  boxes=(((0.0, 0.55, 1.0), (0.42, 0.28, 0.04), (0.14, 0.14, 0.17), 0.02),        # テレビ（裏側）
                         ((0.0, 0.2, 1.0), (0.07, 0.1, 0.05), (0.14, 0.14, 0.17), 0.01),
                         ((0.0, 0.18, 0.95), (0.9, 0.04, 0.45), (0.55, 0.42, 0.33), 0.02)))
VOID = Look(sun_dir=(-0.3, 0.7, 0.8), sun_col=(1.0, 0.98, 1.0), sky_top=(0.03, 0.03, 0.05),
            sky_horizon=(0.05, 0.05, 0.07), fog_col=(0.04, 0.04, 0.06), fog_density=0.015, snow_amount=0,
            particle_kind="none", ground_col=(0.06, 0.06, 0.08), ground_amp=0.0, trees=False, snowy=False,
            outline=True, toon=0.7, wind=0.0, ambience="quiet", stars=0.25)
GREY_VOID = Look(sun_dir=(-0.3, 0.7, 0.8), sun_col=(1.1, 1.1, 1.15), sky_top=(0.82, 0.82, 0.88),
                 sky_horizon=(0.9, 0.9, 0.95), fog_col=(0.86, 0.86, 0.92), fog_density=0.05, snow_amount=0,
                 particle_kind="none", ground_col=(0.8, 0.8, 0.86), ground_amp=0.0, trees=False, snowy=False,
                 outline=True, toon=0.7, wind=0.0, ambience="quiet")

AWAKE = dict(props=("nightcap",), tired=1.0, blink=1.0, eye_size=1.08, blush=0.15)
N_FIDGET = ((0.03, 0.34, 0.31), (-0.03, 0.34, 0.31))
N_SWIM = ((0.38, 0.42, 0.2), (-0.38, 0.42, 0.2))
N_PHONE = ((0.07, 0.4, 0.27), (-0.07, 0.4, 0.27))


def _aw(**kw):
    d = dict(AWAKE)
    d.update(kw)
    return d


def _fidget(t, b):   # 指先をもじもじ・耳をぴくっ
    h = b["hands"]
    b["hands"] = ((h[0][0] + 0.02 * math.sin(t * 11), h[0][1] + 0.012 * math.sin(t * 7), h[0][2]),
                  (h[1][0] - 0.02 * math.sin(t * 11 + 1.3), h[1][1] + 0.012 * math.sin(t * 7 + 2), h[1][2]))
    b["ear_droop"] = b.get("ear_droop", 0.0) + 0.12 * max(0.0, math.sin(t * 3.1)) ** 8


def _float(t, b):    # ふわふわ浮かぶ
    b["bob"] = b.get("bob", 0.0) + 0.06 * math.sin(t * 2.2)
    b["tail_wag"] = 0.3 * math.sin(t * 3)


def _munch(t, b):    # もぐもぐ
    b["mouth_open"] = 0.15 + 0.25 * max(0.0, math.sin(t * 13))
    b["head_turn"] = 0.28 * math.sin(t * 1.6)


def _spin(t, b):     # 虚無の中でくるくる
    b["yaw"] = -0.9 + t * 0.9
    b["lean"] = 0.25 * math.sin(t * 1.7)
    b["head_tilt"] = 0.3 * math.sin(t * 1.1)
    b["bob"] = 0.7 + 0.08 * math.sin(t * 2.0)


def _night(name, frames, cam, keys, look, text, extra=None, **kw):
    fn = _love(keys, extra)
    lines = [Line(None, text, 0.0, frames / FPS - 0.02, style="lyricink")] + kw.pop("lines", [])
    return Shot(name, frames, cam, lambda u, fn=fn, n=frames: fn(u, n), look, lines=lines, **kw)


def _clones(u):
    t = u * 52 / FPS
    spots = [(0.0, 0.0, 0.35, 0.0), (-1.1, -0.6, 0.9, 0.7), (1.15, -0.8, 0.55, -0.6), (-0.6, -1.6, 1.4, 2.4),
             (0.8, -1.9, 1.5, -2.0), (-1.7, -2.4, 0.3, 1.2), (1.8, -2.6, 1.1, 3.0)]
    out = []
    for i, (x, z, y, yaw) in enumerate(spots):
        out.append(renren(x=x, z=z, bob=y + 0.06 * math.sin(t * 2 + i), yaw=yaw + 0.3 * t * (1 if i % 2 else -1),
                          lean=0.3 * math.sin(t + i), head_tilt=0.25 * math.sin(t * 1.3 + i),
                          tail_wag=0.4 * math.sin(t * 3 + i), **AWAKE))
    return out


def _wake_up(t, b):  # 寝そう…… → ハッ！
    if t > 2.05:
        e = min((t - 2.05) / 0.25, 1.0)
        b["bob"] = BED_Y + 0.08 * math.sin(e * math.pi)
        b["squash"] = 1.0 + 0.12 * math.sin(e * math.pi)


NIGHT_SHOTS = [
    _night("1_3am", 53, _cam((1.3, 1.25, 2.9), (0.95, 1.15, 2.4), (0.25, 0.95, -0.2), fov=32),
           [(0.0, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, head_turn=0.0)),
            (2.2, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, head_turn=0.12))],
           BED3, "午前3時。", music="lullaby"),
    _night("2_close", 38, _cam((0.25, 1.14, 1.55), (0.25, 1.13, 1.3), (0.25, 1.12, -0.2), fov=30),
           [(0.0, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, head_turn=0.12)),
            (0.7, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, head_turn=-0.1)),
            (1.6, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, head_turn=-0.1, eye_size=1.2))],
           BED3, "……なのに", sfx=[(0.7, "pop", 0.3)]),
    _night("3_wide", 58, _cam((1.7, 1.55, 2.5), (1.5, 1.45, 2.3), (0.15, 0.75, -0.3), fov=34),
           [(0.0, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_FIDGET, look_up=-0.15)),
            (2.4, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_FIDGET, look_up=-0.2, head_turn=-0.3))],
           BED3, "まだ、起きてる", extra=_fidget),
    _night("4_ghost", 53, _cam((0.0, 1.55, 3.9), (0.0, 1.5, 3.6), (0.0, 0.95, 0.0), fov=34),
           [(0.0, _aw(bob=0.75, hands=N_SWIM, lean=0.25, wiggle=0.04)),
            (2.2, _aw(bob=0.8, hands=N_SWIM, lean=0.3, wiggle=0.04, head_tilt=0.2))],
           GHOST_LOOK, "理由は、とくにない", extra=_float),
    _night("5_snack", 58, _cam((0.1, 0.8, 2.9), (0.1, 0.76, 2.6), (0.1, 0.55, -0.1), fov=32),
           [(0.0, _aw(x=0.1, z=-0.1, hands=G_HUG, props=("nightcap", "snack"))),
            (2.4, _aw(x=0.1, z=-0.1, hands=G_HUG, props=("nightcap", "snack")))],
           TV_ROOM, "おやつ、ちょっとだけ……", extra=_munch, sfx=[(0.4, "pop", 0.25)]),
    _night("6_back", 48, _cam((2.3, 1.75, 3.6), (2.1, 1.65, 3.3), (-0.1, 0.5, -0.8), fov=36),
           [(0.0, _aw(x=0.1, z=-0.05, yaw=math.pi, hands=G_HUG, props=("nightcap", "snack"))),
            (2.0, _aw(x=0.1, z=-0.05, yaw=math.pi, hands=G_HUG, props=("nightcap", "snack")))],
           TV_ROOM, "まだ、起きてる", extra=_munch),
    _night("7_phone", 62, _cam((0.7, 1.15, 2.9), (0.55, 1.1, 2.6), (0.25, 0.88, -0.2), fov=32),
           [(0.0, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_PHONE, props=("nightcap", "phone"), look_up=-0.4, lean=0.15)),
            (1.4, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_PHONE, props=("nightcap", "phone"), look_up=-0.4, lean=0.18,
                      blink=0.0)),
            (1.6, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_PHONE, props=("nightcap", "phone"), look_up=-0.4, lean=0.18)),
            (2.6, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=N_PHONE, props=("nightcap", "phone"), look_up=-0.45, lean=0.2,
                      head_tilt=0.15))],
           BED3, "睡眠リズム、こわれた", sfx=[(1.0, "pop", 0.2)]),
    _night("8_void", 62, _cam((0.0, 1.25, 4.4), (0.0, 1.2, 3.9), (0.0, 1.2, 0.0), fov=32),
           [(0.0, _aw(hands=G_SPREAD)), (2.6, _aw(hands=G_CHEEK))],
           VOID, "ねむれない夜を、ただよう", extra=_spin, sfx=[(0.2, "whoosh", 0.4)]),
    Shot("9_clones", 53, _cam((0.0, 1.6, 4.4), (0.3, 1.5, 3.9), (0.0, 0.9, -0.8), fov=38), _clones, GREY_VOID,
         lines=[Line(None, "考えごとが、ふえていく", 0.0, 53 / FPS - 0.02, style="lyricink")]),
    _night("10_sleepy", 67, _cam((0.75, 1.15, 2.5), (0.6, 1.12, 2.1), (0.25, 1.0, -0.2), fov=32),
           [(0.0, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, expression="smug", blink=0.9)),
            (1.2, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, expression="smug", blink=0.6, head_tilt=0.2, lean=0.08)),
            (1.9, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, expression="normal", blink=0.0, head_tilt=0.3, lean=0.12)),
            (2.05, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_CLASP, expression="normal", blink=0.0, head_tilt=0.3, lean=0.12)),
            (2.2, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_SPREAD, expression="normal", blink=1.0, eye_size=1.3, head_tilt=0.0)),
            (2.8, _aw(x=0.25, z=-0.2, bob=BED_Y, hands=G_SPREAD, expression="normal", blink=1.0, eye_size=1.3))],
           BED3, "あしたは早くねる（たぶん）", extra=_wake_up, sfx=[(2.1, "shock", 0.5)]),
]


# ---------------------------------------------------------------- 四コマ「ひなたぼっこ」（こころんくん × みんな）
# 縁側でこころんくんがぽわわ〜ん → あいあいちゃんが寄りそう → れんれんくん・ララちゃんもあくび → みんなでおひるね

WOOD = (0.84, 0.64, 0.42)
WOOD_D = (0.6, 0.42, 0.26)
SHOJI = (1.0, 0.97, 0.86)


def _engawa():
    b = [((0.0, 0.2, 0.0), (3.4, 0.04, 0.75), WOOD, 0.01),                  # 縁側の板
         ((0.0, 0.08, 0.72), (3.4, 0.08, 0.03), WOOD_D, 0.01),              # 縁側の前の横木
         ((0.0, 1.4, -0.95), (3.6, 1.2, 0.05), (0.88, 0.78, 0.62), 0.0),    # 奥の壁
         ((0.0, 0.3, -0.86), (3.6, 0.06, 0.06), WOOD_D, 0.01),              # 敷居
         ((0.0, 2.05, -0.86), (3.6, 0.06, 0.06), WOOD_D, 0.01),             # 鴨居
         ((0.7, 0.03, 1.15), (0.32, 0.05, 0.2), (0.7, 0.7, 0.68), 0.04),    # くつぬぎ石
         ((2.6, 0.08, 0.6), (0.06, 0.12, 0.06), WOOD_D, 0.01),              # 縁側の脚
         ((-2.6, 0.08, 0.6), (0.06, 0.12, 0.06), WOOD_D, 0.01)]
    for i, x in enumerate((-2.25, -1.35, -0.45, 0.45, 1.35, 2.25)):          # 障子（明るく光る紙）
        b.append(((x, 1.18, -0.87), (0.42, 0.82, 0.02), SHOJI, 0.0, True))
        b.append(((x - 0.45, 1.18, -0.85), (0.035, 0.86, 0.04), WOOD_D, 0.005))   # 障子の枠（縦）
        for y in (0.65, 1.18, 1.7):                                               # 障子の桟（横）
            b.append(((x, y, -0.85), (0.42, 0.012, 0.015), WOOD, 0.0))
        b.append(((x, 1.18, -0.85), (0.012, 0.82, 0.015), WOOD, 0.0))
    return tuple(b)


HINATA = Look(sun_dir=(0.55, 0.55, 0.62), sun_col=(1.0, 0.9, 0.7), sky_top=(1.25, 1.12, 0.9),
              sky_horizon=(1.3, 1.2, 0.95), fog_col=(1.0, 0.92, 0.76), fog_density=0.015, snow_amount=0,
              particle_kind="none", ground_col=(0.62, 0.74, 0.42), ground_amp=0.0, trees=False, snowy=False,
              outline=True, toon=0.65, wind=0.0, ambience="day", boxes=_engawa())
DECK_Y = 0.24   # 縁側の板の上に座る高さ


def _breathe(c, t, ph=0.0, amt=0.02):
    c.squash = (c.squash or 1.0) * (1 + amt * math.sin(t * 1.6 + ph))
    return c


def _snooze_k(t, ph=0.0, lean=-0.72):
    """あおむけにごろん（ひなたぼっこ中のこころんくん）"""
    k = kokoron(x=0.15, z=-0.05, bob=DECK_Y, lean=lean + 0.03 * math.sin(t * 1.6 + ph), blush=0.5, expression="sleepy")
    return _breathe(k, t, ph, 0.025)


def _h1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.75, 0.55, e), lerp(1.75, 1.65, e), lerp(2.5, 2.2, e)), target=(0.1, 0.5, -0.15), fov=38)


def _h1_char(u):
    return _snooze_k(u * 167 / FPS)


def _h2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.2, 0.0, e), 1.5, lerp(3.4, 3.1, e)), target=(-0.15, 0.55, -0.1), fov=38)


def _h2_char(u):
    t = u * 191 / FPS
    arrive = smooth(t / 2.2)
    walking = t < 2.2
    sit = smooth((t - 2.3) / 0.4)
    snug = smooth((t - 4.2) / 1.0)
    if walking:
        a = aiai(x=lerp(-1.9, -0.55, arrive), z=0.05, bob=DECK_Y, yaw=lerp(0.9, 0.3, arrive),
                 expression="happy", blink=1.0, **{k: v for k, v in biped_walk(t, hz=1.7).items() if k != "bob"})
        a.bob = DECK_Y + biped_walk(t, hz=1.7)["bob"]
    else:
        a = aiai(x=-0.5 + 0.08 * snug, z=0.05, bob=DECK_Y, pose="sit" if sit > 0.5 else "stand", yaw=0.3 - 0.15 * snug,
                 expression="happy" if snug < 0.5 else "normal", blink=1.0 if snug < 0.5 else 0.0,
                 head_tilt=-0.35 * snug, blush=0.4 + 0.2 * snug, mouth_open=0.0)
        if snug > 0.5:
            _breathe(a, t, 1.0)
    return [_snooze_k(t), a]


def _h3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.3, 0.15, e), 1.6, lerp(4.3, 3.9, e)), target=(0.0, 0.55, -0.1), fov=38)


def _yawn(t, t0, dur=2.2):
    """あくび：口が大きく開いて、目をぎゅっ"""
    x = (t - t0) / dur
    return 0.0 if not 0 < x < 1 else math.sin(math.pi * x) ** 0.6


def _h3_char(u):
    t = u * 191 / FPS
    yl, yr = _yawn(t, 0.6, 2.6), _yawn(t, 4.4, 2.4)
    la = lala(x=1.0, z=0.0, bob=DECK_Y, yaw=-0.3, expression="normal", blink=0.0 if yl > 0.2 else _blink(t, 3.4, 1.2),
              mouth_open=0.95 * yl if yl > 0 else 0.0, arm_raise=yl, tail_wag=0.2 * math.sin(t * 1.5), blush=0.3)
    la.hands = (None, (-0.3, 0.6 + 0.45 * yl, 0.05)) if yl > 0 else None    # 片手をのばして、うーん
    r = renren(x=-1.05, z=0.0, bob=DECK_Y, yaw=0.3, blink=0.0 if yr > 0.15 else _blink(t, 2.9),
               mouth_open=0.9 * yr, blush=0.3, tail_wag=0.15 * math.sin(t * 2), ear_droop=0.3 * yr)
    if yr > 0:
        r.hands = ((0.1, 0.62, 0.3), None)    # 手で口をおさえて、ふわぁ
    a = aiai(x=-0.42, z=0.05, bob=DECK_Y, pose="sit", yaw=0.15, blink=0.0, head_tilt=-0.35, blush=0.5)
    k = kokoron(x=0.3, z=-0.05, bob=DECK_Y, lean=-0.35, blush=0.5)
    return [r, _breathe(a, t, 1.0), _breathe(k, t, 0.0, 0.025), la]


def _h4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.15, e), lerp(1.6, 1.7, e), lerp(4.1, 4.5, e)), target=(0.0, 0.5, -0.1), fov=38)


def _h4_char(u):
    t = u * 239 / FPS
    r = renren(x=-1.05, z=0.0, bob=DECK_Y, yaw=0.3, blink=0.0, head_tilt=-0.3, blush=0.5, ear_droop=0.4)
    a = aiai(x=-0.42, z=0.05, bob=DECK_Y, pose="sit", yaw=0.15, blink=0.0, head_tilt=-0.3, blush=0.5)
    k = kokoron(x=0.15, z=-0.05, bob=DECK_Y, lean=-0.3, blush=0.5)
    la = lala(x=0.72, z=0.0, bob=DECK_Y, yaw=-0.3, blink=0.0, mouth_open=0.0, head_tilt=0.3, blush=0.5,
              expression="normal", tail_wag=0.1 * math.sin(t))
    return [_breathe(r, t, 0.3), _breathe(a, t, 1.4), _breathe(k, t, 0.0, 0.025), _breathe(la, t, 2.2)]


HINATA_SHOTS = [
    Shot("1_powawa", 168, _h1_cam, _h1_char, HINATA, music="healing", lines=[
        Line(None, "ぽかぽか日和の 縁側", 0.0, 3.0, style="caption"),
        Line(None, "", 0.0, 7.0, style="warm"), Line(None, "", 0.0, 7.0, style="flowers"),
        Line(None, "ぽわわ〜ん", 0.3, 6.8, style="onoma"),
        Line("kokoron", "（ぽわわ〜ん）お日様…… あったかいなぁ…… むにゃ……", 1.2, 6.8),
    ]),
    Shot("2_aiai", 192, _h2_cam, _h2_char, HINATA, sfx=[(2.4, "poyon", 0.5)], lines=[
        Line(None, "", 0.0, 8.0, style="warm"), Line("kokoron", "", 0.0, 8.0, style="glow"),
        Line("aiai", "ふふ、こころんくん、気持ちよさそう……", 0.4, 3.9),
        Line("aiai", "私も、ちょっとだけ……", 4.1, 7.8),
        Line("aiai", "", 4.6, 7.8, style="hearts"),
    ]),
    Shot("3_yawn", 192, _h3_cam, _h3_char, HINATA, lines=[
        Line(None, "", 0.0, 8.0, style="warm"), Line("kokoron", "", 0.0, 8.0, style="glow"),
        Line("lala", "……たまには、こういうのも 悪くないわね……（あくび）", 0.4, 4.3),
        Line("renren", "……なんか、眠くなってきたな……", 4.4, 7.8),
    ]),
    Shot("4_zzz", 240, _h4_cam, _h4_char, HINATA, music="lullaby", lines=[
        Line(None, "", 0.0, 10.0, style="warm"), Line(None, "", 0.0, 10.0, style="flowers"),
        Line("kokoron", "", 0.0, 10.0, style="glow"),
        Line("kokoron", "", 0.3, 10.0, style="zzz"),
        Line("narrator", "こころんくんの周りは、いつもポカポカ。幸せの おすそ分けだね。", 1.6, 9.6, style="subtitle"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「本日限定の誘惑」（あいあいちゃん × ララちゃん）
# ダイエット中のあいあいちゃん → ララちゃんが限定ケーキ → 「一口ならカロリー半分」→ おいしい（でも罪悪感）

TABLE_Y = 0.3    # テーブルの天板の高さ
SEAT_Y = 0.1     # いすに座る高さ
TBL_Z = 0.5


def _cake(x, z):
    y = TABLE_Y + 0.02
    b = [((x, y, z), (0.2, 0.01, 0), (1.0, 1.0, 1.0), 0.008, False, "cyl"),                 # お皿
         ((x, y + 0.045, z), (0.13, 0.035, 0), (1.0, 0.82, 0.48), 0.01, False, "cyl"),     # スポンジ
         ((x, y + 0.088, z), (0.135, 0.012, 0), (1.0, 0.97, 0.94), 0.01, False, "cyl"),    # クリーム
         ((x, y + 0.13, z), (0.13, 0.032, 0), (1.0, 0.82, 0.48), 0.01, False, "cyl"),
         ((x, y + 0.17, z), (0.137, 0.014, 0), (1.0, 0.97, 0.94), 0.012, False, "cyl")]
    for i in range(7):   # まわりのクリームとイチゴ
        a = i * 2 * math.pi / 7
        px, pz = x + 0.1 * math.cos(a), z + 0.1 * math.sin(a)
        b.append(((px, y + 0.195, pz), (0.03, 0.025, 0.03), (1.0, 0.98, 0.95), 0.0, False, "ball"))
    for dx, dz, col in ((0.0, 0.0, (0.92, 0.16, 0.2)), (0.045, 0.04, (0.92, 0.16, 0.2)),
                        (-0.05, 0.03, (0.92, 0.16, 0.2)), (0.03, -0.05, (0.3, 0.3, 0.6)), (-0.03, -0.04, (0.95, 0.75, 0.3))):
        b.append(((x + dx, y + 0.215, z + dz), (0.03, 0.032, 0.03), col, 0.0, False, "ball"))
    return b


def _cafe(wall, cookies=False, cake=False, plates=False):
    b = [((0.0, 1.4, -1.2), (4.0, 1.4, 0.05), wall, 0.0),                                      # 奥の壁
         ((0.0, TABLE_Y, TBL_Z), (0.95, 0.025, 0), (0.86, 0.66, 0.44), 0.015, False, "cyl"),   # まるいテーブル
         ((0.0, TABLE_Y / 2, TBL_Z), (0.07, TABLE_Y / 2, 0), (0.62, 0.45, 0.3), 0.01, False, "cyl")]
    if cookies:   # クッキーのびん（ふたは開いていない）
        jx, jz = -0.48, 0.62
        b += [((jx, TABLE_Y + 0.13, jz), (0.12, 0.11, 0), (0.78, 0.9, 0.98), 0.03, False, "cyl"),
              ((jx, TABLE_Y + 0.26, jz), (0.125, 0.02, 0), (0.55, 0.75, 0.92), 0.01, False, "cyl")]
        for dx, dy, dz in ((-0.05, 0.08, 0.09), (0.05, 0.09, 0.09), (0.0, 0.16, 0.095), (-0.05, 0.2, 0.08), (0.055, 0.19, 0.08)):
            b.append(((jx + dx, TABLE_Y + dy, jz + dz), (0.05, 0.05, 0.018), (0.78, 0.55, 0.3), 0.0, False, "ball"))
    if cake:
        b += _cake(0.1, 0.72)
    if plates:   # 食べおわったお皿と、ケーキのかけら
        for px in (-0.3, 0.38):
            b.append(((px, TABLE_Y + 0.02, 0.72), (0.15, 0.01, 0), (1.0, 1.0, 1.0), 0.008, False, "cyl"))
            for j in range(4):
                b.append(((px + 0.07 * math.cos(j * 1.9 + px * 9), TABLE_Y + 0.035, 0.72 + 0.06 * math.sin(j * 1.9 + px * 9)),
                          (0.012, 0.01, 0.012), (0.8, 0.6, 0.38), 0.0, False, "ball"))
    return tuple(b)


def _cafe_look(wall, **kw):
    return Look(sun_dir=(0.35, 0.7, 0.75), sun_col=(1.25, 1.18, 1.1), sky_top=wall, sky_horizon=wall,
                fog_col=wall, fog_density=0.02, snow_amount=0, particle_kind="none",
                ground_col=tuple(min(1.0, c * 0.95) for c in wall), ground_amp=0.0, trees=False, snowy=False,
                outline=True, toon=0.75, wind=0.0, ambience="quiet", boxes=_cafe(wall, **kw))


CAFE_SAD = _cafe_look((0.8, 0.74, 0.92), cookies=True)
CAFE_CAKE = _cafe_look((1.0, 0.9, 0.62), cake=True)
CAFE_TEMPT = _cafe_look((1.0, 0.72, 0.62), cake=True)
CAFE_HAPPY = _cafe_look((1.0, 0.8, 0.86), plates=True)


A_CHIN = ((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3))   # あごの下で両手


def _seat(cs):
    for c in (cs if isinstance(cs, list) else [cs]):
        c.bob += SEAT_Y
    return cs


def _c1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.3, -0.15, e), 1.15, lerp(2.9, 2.55, e)), target=(-0.1, 0.62, 0.0), fov=38)


def _c1_char(u):
    t = u * 191 / FPS
    glance = 0.5 + 0.5 * math.sin(t * 0.9)   # クッキーをちらっ、ちらっ
    a = aiai(x=0.15, z=0.0, pose="sit", yaw=-0.2 * glance, head_turn=-0.15 * glance, blink=0.72,
             ear_droop=0.25, head_tilt=0.12, hands=A_CHIN, blush=0.4, look_up=-0.1, mouth_open=0.0)
    return _seat(_breathe(a, t, 0.0, 0.015))


def _c2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.3, 0.15, e), 1.2, lerp(3.1, 2.8, e)), target=(0.05, 0.62, 0.1), fov=38)


def _c2_char(u):
    t = u * 191 / FPS
    pop = smooth(t / 0.6)
    a = aiai(x=-0.38, z=0.0, pose="sit", yaw=0.3, head_turn=0.25, eye_size=lerp(1.0, 1.2, pop), blink=1.0,
             ear_droop=lerp(0.5, 0.0, pop), mouth_open=0.0, blush=0.4)
    la = lala(x=0.42, z=0.0, yaw=-0.3, expression="happy", blush=0.4, tail_wag=0.4 * math.sin(t * 3),
              head_tilt=0.12 * math.sin(t * 1.5))
    la.hands = (None, (-0.3, 0.42, 0.4))   # ケーキのお皿をすっと差し出す
    return _seat([a, la])


def _c3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.25, 0.15, e), 1.2, lerp(2.5, 2.25, e)), target=(0.0, 0.72, 0.0), fov=38)


def _c3_char(u):
    t = u * 191 / FPS
    wob = math.sin(t * 7)
    a = aiai(x=-0.28, z=0.0, pose="sit", yaw=0.2, blink=0.85, eye_size=1.1, hands=P_CHEEK, blush=0.95,
             ear_droop=0.3, head_tilt=0.05 * wob, mouth_open=0.0)
    a.x += 0.006 * wob
    la = lala(x=0.36, z=0.05, yaw=-0.35, head_turn=-0.3, expression="smug", blush=0.4,
              tail_wag=0.5 * math.sin(t * 2.5), mouth_open=0.5)
    la.hands = ((0.2, 0.5, 0.28), None)   # 口もとに手をそえて、ひそひそ
    return _seat([a, la])


def _c4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.1, e), 1.2, lerp(2.7, 3.0, e)), target=(0.05, 0.62, 0.1), fov=38)


def _c4_char(u):
    t = u * 239 / FPS
    a = aiai(x=-0.32, z=0.0, pose="sit", yaw=0.15, expression="happy", blink=1.0, hands=A_CHIN, blush=0.8,
             head_tilt=0.1 * math.sin(t * 1.3), mouth_open=0.0)
    la = lala(x=0.4, z=0.0, yaw=-0.2, expression="wink" if t > 4.0 else "happy", blush=0.5,
              tail_wag=0.5 * math.sin(t * 3), head_tilt=-0.1, mouth_open=0.0)
    la.hands = (None, (-0.18, 0.5, 0.28))   # ほおづえ
    return _seat([a, la])


CAKE_SHOTS = [
    Shot("1_diet", 192, _c1_cam, _c1_char, CAFE_SAD, music="healing", lines=[
        Line("aiai", "", 0.3, 8.0, style="tears"),
        Line("aiai", "うぅ……最近ちょっと 食べすぎちゃったから、今日は我慢なの……", 0.5, 7.8, style="think"),
    ]),
    Shot("2_cake", 192, _c2_cam, _c2_char, CAFE_CAKE, music="mischief", sfx=[(0.1, "sparkle", 0.8)], lines=[
        Line(None, "", 0.0, 8.0, style="sparkle"),
        Line("aiai", "", 0.1, 1.2, style="surprise"),
        Line("lala", "あ〜ら、これ『本日限定』の新作なんだけど、一人じゃ食べきれないわ〜♡", 0.4, 7.8),
    ]),
    Shot("3_whisper", 192, _c3_cam, _c3_char, CAFE_TEMPT, lines=[
        Line(None, "pink", 0.0, 8.0, style="warm"),
        Line("aiai", "", 0.3, 8.0, style="tears"), Line("aiai", "", 0.6, 8.0, style="sweat"),
        Line("lala", "一口だけなら、カロリーも『半分』でしょ？ ふふっ♡", 0.4, 7.8),
    ]),
    Shot("4_yummy", 240, _c4_cam, _c4_char, CAFE_HAPPY, music="kitchen", sfx=[(0.2, "sparkle", 0.8)], lines=[
        Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("aiai", "", 0.2, 10.0, style="tears"), Line("aiai", "", 0.4, 10.0, style="hearts"),
        Line("aiai", "……おいしい……", 0.3, 3.0),
        Line("aiai", "（幸せだけど 罪悪感）", 3.0, 5.0, style="think"),
        Line("lala", "でしょ？ 明日から頑張れば いいのよ〜♡", 5.0, 9.6),
        Line("lala", "", 5.0, 9.6, style="hearts"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「ぎゅうぎゅう毛布」（こころんくん × みんな）
# みんなお疲れモード → こころんくんが毛布を持ってくる → みんなでくるまって「あったかいね」→ こころんくんの寝言

BLANKET_A = (1.0, 0.95, 0.84)   # 毛布のクリーム色
BLANKET_B = (0.95, 0.48, 0.3)   # 毛布のオレンジのチェック


def _blanket(cx, cy, cz, hx, hy, hz, n=0):
    """ふかふかのチェック柄の毛布：まるいふくらみを市松にならべる（クリーム×オレンジ）"""
    b = []
    nx = max(2, int(round(hx / 0.26)))
    for i in range(nx):
        for j, (dz, dy) in enumerate(((-0.55, 0.35), (0.0, 0.15), (0.5, 0.0))):
            x = cx + hx * (2 * (i + 0.5) / nx - 1) * 0.9
            e = 1 - (abs(x - cx) / hx) ** 2 * 0.5
            col = BLANKET_B if (i + j) % 2 else BLANKET_A
            b.append(((x, cy + hy * dy + 0.05 * math.sin(i * 2.3 + j), cz + hz * dz),
                      (hx / nx * 1.25, hy * 0.75 * e, hz * 0.42), col, 0.0, False, "ball"))
    return b


def _chores():
    """1コマ目の小物：だんボール・ほうき・書類の山"""
    box = (0.78, 0.6, 0.4)
    b = [((-1.12, 0.48, 0.42), (0.26, 0.14, 0.17), box, 0.015),              # だんボール（下）
         ((-1.1, 0.75, 0.42), (0.22, 0.13, 0.15), box, 0.015),               # だんボール（上）
         ((-1.12, 0.48, 0.59), (0.012, 0.11, 0.004), (0.66, 0.5, 0.32), 0.0),  # ガムテープの線
         ((-1.1, 0.75, 0.57), (0.012, 0.1, 0.004), (0.66, 0.5, 0.32), 0.0),
         ((0.3, 0.46, 0.28), (0.022, 0.44, 0), (0.85, 0.66, 0.4), 0.005, False, "cyl"),   # ほうきの柄
         ((0.3, 0.05, 0.3), (0.13, 0.06, 0.05), (0.92, 0.76, 0.4), 0.02),               # ほうきの穂
         ((0.3, 0.12, 0.3), (0.1, 0.025, 0.045), (0.3, 0.68, 0.36), 0.01),              # 緑の金具
         ((1.08, 0.09, 0.5), (0.17, 0.09, 0.12), (0.97, 0.97, 0.95), 0.005),            # 書類の山
         ((1.1, 0.19, 0.5), (0.16, 0.012, 0.11), (1.0, 1.0, 1.0), 0.002)]
    for k in range(5):   # 書類の段（線）
        b.append(((1.08, 0.02 + 0.035 * k, 0.62), (0.17, 0.004, 0.004), (0.8, 0.8, 0.82), 0.0))
    return tuple(b)


def _room_look(wall, boxes):
    return Look(sun_dir=(0.35, 0.7, 0.75), sun_col=(1.2, 1.14, 1.06), sky_top=wall, sky_horizon=wall,
                fog_col=wall, fog_density=0.02, snow_amount=0, particle_kind="none",
                ground_col=tuple(min(1.0, c * 0.97) for c in wall), ground_amp=0.0, trees=False, snowy=False,
                outline=True, toon=0.75, wind=0.0, ambience="quiet",
                boxes=(((0.0, 1.4, -1.2), (4.0, 1.4, 0.05), wall, 0.0),) + tuple(boxes))


ROOM_TIRED = _room_look((0.7, 0.75, 0.88), _chores())
ROOM_BLANKET = _room_look((1.0, 0.92, 0.7), _blanket(0.55, 0.22, 0.15, 0.85, 0.42, 0.55, n=2))
ROOM_WARM = _room_look((1.0, 0.86, 0.66), _blanket(0.0, 0.05, 0.6, 1.75, 0.46, 0.5))
ROOM_PINK = _room_look((1.0, 0.84, 0.88), _blanket(0.0, 0.0, 0.6, 1.3, 0.46, 0.5))


def _f1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.0, e), 1.3, lerp(4.4, 4.0, e)), target=(0.0, 0.55, 0.0), fov=38)


def _f1_char(u):
    t = u * 191 / FPS
    wob = math.sin(t * 2.2)
    r = renren(x=-1.1, z=0.0, pose="stand", yaw=0.15, blink=0.55, ear_droop=0.35, mouth_open=0.0,
               head_tilt=0.06 * wob, hands=((0.29, 0.5, 0.36), (-0.29, 0.5, 0.36)))
    r.x += 0.015 * wob                                         # 重くて、よろよろ
    sweep = math.sin(t * 2.6)
    a = aiai(x=0.0, z=0.0, yaw=-0.1, blink=0.5, ear_droop=0.3, mouth_open=0.0, head_tilt=0.1,
             hands=((0.3, 0.62 + 0.03 * sweep, 0.27), (0.3, 0.4 + 0.03 * sweep, 0.27)))
    a.x += 0.01 * sweep
    flip = (t % 1.6) / 1.6
    la = lala(x=1.1, z=0.0, yaw=-0.15, blink=0.5, mouth_open=0.0, ear_droop=0.3, expression="normal",
              head_tilt=-0.08, tail_wag=0.15 * math.sin(t * 1.2))
    la.hands = ((0.12, 0.3 + 0.08 * math.sin(math.pi * flip), 0.42), (-0.1, 0.3, 0.42))   # 書類をめくる
    return [_breathe(r, t, 0.0, 0.01), a, la]


def _f2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.3, 0.1, e), 1.25, lerp(3.3, 2.9, e)), target=(0.0, 0.5, 0.0), fov=38)


def _f2_char(u):
    t = u * 191 / FPS
    wad = math.sin(t * 3.2)                                     # よちよち
    k = kokoron(x=-0.5 + 0.03 * smooth(t / 6), z=0.15, yaw=0.45, blush=0.5, head_tilt=0.08 * wad)
    k.bob = 0.02 * abs(wad)
    return _breathe(k, t, 0.0, 0.02)


def _f3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.1, e), lerp(1.12, 1.08, e), lerp(3.9, 3.6, e)), target=(0.0, 0.62, 0.0), fov=38)


ON_BLANKET = ((0.16, 0.48, 0.42), (-0.16, 0.48, 0.42))   # 毛布のふちに両手をのせる


def _f3_char(u):
    t = u * 191 / FPS
    r = renren(x=-1.1, z=0.0, yaw=0.2, blink=0.0, expression="happy", blush=0.5, tail_wag=0.3 * math.sin(t * 2),
               hands=ON_BLANKET)
    k = kokoron(x=-0.38, z=-0.05, yaw=0.1, blush=0.6)
    a = aiai(x=0.38, z=0.0, pose="sit", yaw=-0.1, expression="happy", blink=1.0, blush=0.5, hands=ON_BLANKET,
             head_tilt=-0.1)
    la = lala(x=1.1, z=0.0, yaw=-0.2, expression="happy", blush=0.5, tail_wag=0.2 * math.sin(t * 1.5),
              mouth_open=0.0)
    la.hands = ON_BLANKET
    return [_breathe(r, t, 0.3), _breathe(k, t, 0.0, 0.025), _breathe(a, t, 1.4), _breathe(la, t, 2.2)]


def _f4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.05, e), 1.08, lerp(3.0, 2.75, e)), target=(0.0, 0.68, 0.0), fov=38)


def _f4_char(u):
    t = u * 239 / FPS
    la = lala(x=-0.75, z=0.0, yaw=0.2, blink=0.0, expression="normal", head_tilt=0.12, blush=0.5, mouth_open=0.0,
              tail_wag=0.1 * math.sin(t))
    la.hands = ON_BLANKET
    k = kokoron(x=0.0, z=-0.05, blink=0.0, head_tilt=0.12 * math.sin(t * 0.8), blush=0.6)
    a = aiai(x=0.75, z=0.0, pose="sit", yaw=-0.2, expression="happy", blink=1.0, blush=0.5, hands=ON_BLANKET,
             head_tilt=-0.15)
    return [_breathe(la, t, 2.2), _breathe(k, t, 0.0, 0.03), _breathe(a, t, 1.4)]


FUWA_SHOTS = [
    Shot("1_tired", 192, _f1_cam, _f1_char, ROOM_TIRED, music="rain", lines=[
        Line("narrator", "今日はみんな、ちょっとお疲れモード……", 0.3, 7.8, style="caption"),
        Line("renren", "", 0.2, 8.0, style="gloom"), Line("aiai", "", 0.4, 8.0, style="gloom"),
        Line("lala", "", 0.6, 8.0, style="gloom"),
        Line("renren", "", 0.8, 8.0, style="sweat"), Line("aiai", "", 1.0, 8.0, style="sweat"),
    ]),
    Shot("2_blanket", 192, _f2_cam, _f2_char, ROOM_BLANKET, music="healing", sfx=[(0.2, "poyon", 0.5)], lines=[
        Line(None, "", 0.0, 8.0, style="warm"), Line("kokoron", "", 0.0, 8.0, style="glow"),
        Line("kokoron", "みんなぁ……一回、座ろぉ……？", 0.4, 3.9),
        Line("kokoron", "ぎゅうぎゅうしよぉ……", 4.1, 7.8),
    ]),
    Shot("3_warm", 192, _f3_cam, _f3_char, ROOM_WARM, lines=[
        Line(None, "", 0.0, 8.0, style="warm"),
        Line("renren", "……ふぅ。", 0.4, 2.6),
        Line("aiai", "……あったかいね", 2.8, 6.4),
        Line("renren", "", 3.0, 8.0, style="hearts"), Line("lala", "", 3.4, 8.0, style="hearts"),
        Line("aiai", "", 4.0, 8.0, style="breath"),
    ]),
    Shot("4_dream", 240, _f4_cam, _f4_char, ROOM_PINK, music="lullaby", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "pink", 0.0, 10.0, style="warm"), Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("kokoron", "", 4.6, 10.0, style="zzz"),
        Line("aiai", "こころんくんが いるだけで、優しくなれるね", 0.4, 4.6),
        Line("kokoron", "（寝言）むにゃ……世界中が……綿あめに なぁれ……", 4.8, 9.6, style="subtitle"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「雪だるま大作戦」（みんな）
# 大きな雪玉づくり → ドサッと崩れて全員うもれる → しょんぼり、でもこころんくん「もういっかい？」→ みんなで再挑戦

SNOWW = (0.97, 0.98, 1.0)


def _snowlook(sky_top, sky_hor, sun_col=(1.0, 0.96, 0.9), boxes=(), snow=4000, ambience="wind"):
    return Look(sun_dir=(-0.4, 0.6, 0.7), sun_col=sun_col, sky_top=sky_top, sky_horizon=sky_hor,
                fog_col=sky_hor, fog_density=0.03, snow_amount=snow, particle_kind="snow" if snow else "none",
                ground_col=(0.93, 0.95, 1.0), ground_amp=0.0, tree_kind="bare", snowy=True, outline=True,
                toon=0.7, wind=0.25, ambience=ambience, boxes=tuple(boxes))


def _twig(a, b, n=7, r=0.022):
    """細い枝（小さな玉を線の上にならべる）"""
    return [(tuple(a[i] + (b[i] - a[i]) * k / (n - 1) for i in range(3)), (r, r, r), (0.45, 0.3, 0.18), 0.0, False, "ball")
            for k in range(n)]


BALL_C = (-0.05, 0.4, 0.15)
SNOW_DAY = _snowlook((0.62, 0.78, 0.95), (0.88, 0.93, 0.98),
                     boxes=[(BALL_C, (0.42, 0.42, 0.42), SNOWW, 0.0, False, "ball")] + _twig((1.58, 0.66, -0.15), (1.72, 1.34, -0.15)))
_PILE = ([((0.1, 0.05, -0.7), (1.45, 1.05, 0.75), SNOWW, 0.0, False, "ball"),
          ((-0.4, 0.0, 0.62), (0.42, 0.32, 0.3), SNOWW, 0.0, False, "ball"),     # れんれんくんの前の雪
          ((0.55, 0.0, 0.62), (0.4, 0.3, 0.3), SNOWW, 0.0, False, "ball"),       # こころんくんの前の雪
          ((-1.15, 0.0, 0.25), (0.42, 0.3, 0.35), SNOWW, 0.0, False, "ball"),
          ((1.15, 0.0, 0.25), (0.42, 0.3, 0.35), SNOWW, 0.0, False, "ball"),
          ((0.15, 0.75, -0.05), (0.07, 0.06, 0.09), (0.98, 0.5, 0.2), 0.0, False, "ball")]   # にんじん
         + _twig((0.45, 0.95, -0.3), (0.7, 1.45, -0.25)) + _twig((0.64, 1.33, -0.26), (0.8, 1.42, -0.28), 3, 0.018))
SNOW_FALL = _snowlook((0.36, 0.38, 0.6), (0.62, 0.62, 0.78), sun_col=(0.8, 0.82, 0.98), boxes=_PILE, snow=2500)
SNOW_SAD = _snowlook((0.2, 0.24, 0.38), (0.45, 0.48, 0.6), sun_col=(0.72, 0.76, 0.92), snow=2000,
                     boxes=[((0.98, 0.3, 0.55), (0.2, 0.19, 0.2), SNOWW, 0.0, False, "ball"),       # こころんくんの小さな雪玉
                            ((1.05, 0.0, 0.55), (0.45, 0.12, 0.35), SNOWW, 0.0, False, "ball")])
SNOW_SUN = _snowlook((1.3, 0.98, 0.62), (1.35, 1.12, 0.8), sun_col=(1.25, 1.1, 0.9), snow=0, ambience="quiet")


def _y1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.1, 0.1, e), 1.75, lerp(4.4, 4.0, e)), target=(0.25, 0.6, -0.1), fov=40)


def _y1_char(u):
    t = u * 191 / FPS
    push = math.sin(t * 2.4)
    r = renren(x=-0.82 + 0.02 * push, z=0.15, pose="stand", yaw=1.15, expression="happy", blink=1.0, blush=0.4,
               tail_wag=0.6 * math.sin(t * 4), hands=((0.12, 0.55, 0.36), (-0.12, 0.5, 0.36)))
    a = aiai(x=-0.35, z=-0.55, yaw=0.15, expression="happy", blush=0.4, mouth_open=0.0,
             hands=((0.18, 0.55, 0.3), (-0.12, 0.62, 0.3)))
    la = lala(x=1.4, z=-0.25, pose="stand", yaw=-0.5, expression="smug", blush=0.4, tail_wag=0.5 * math.sin(t * 2.5))
    la.hands = ((0.18, 0.62, 0.1), (-0.15, 0.34, 0.12))   # 枝を持って、ポーズ
    k = kokoron(x=0.62, z=0.4, yaw=-1.1, blush=0.5)
    k.bob = 0.02 * abs(push)
    return [r, a, la, k]


def _y2_cam(u):
    e = smooth(u)
    sh = 0.03 * math.sin(u * 60) * max(0.0, 1 - u * 4)    # ドサッ！で画面がゆれる
    return Camera(pos=(lerp(0.0, 0.1, e) + sh, 1.45, lerp(4.4, 4.1, e)), target=(0.0, 0.6 + sh, 0.0), fov=40)


def _y2_char(u):
    t = u * 191 / FPS
    wob = math.sin(t * 9)
    r = renren(x=-0.4, z=0.42, bob=-0.35, pose="stand", eye_size=1.3, mouth_open=1.0, blush=0.3, ear_droop=0.4,
               hands=((0.22, 0.45, 0.32), (-0.22, 0.45, 0.32)))
    k = kokoron(x=0.55, z=0.42, blink=0.0, expression="happy", blush=0.5)
    k.bob = -0.3
    a = aiai(x=-1.15, z=0.05, bob=-0.12, yaw=0.3, eye_size=1.3, mouth_open=1.0, blush=0.3,
             hands=((0.25, 0.6, 0.2), (-0.25, 0.6, 0.2)))
    a.x += 0.01 * wob
    la = lala(x=1.15, z=0.05, bob=-0.1, pose="stand", yaw=-0.3, eye_size=1.3, mouth_open=1.0, blush=0.3)
    la.hands = ((0.3, 0.8, 0.12), (-0.25, 0.45, 0.2))
    la.x += 0.01 * wob
    return [r, k, a, la]


def _y3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.1, 0.25, e), 1.3, lerp(4.2, 3.9, e)), target=(0.0, 0.55, 0.0), fov=40)


def _y3_char(u):
    t = u * 239 / FPS
    r = renren(x=-1.2, z=0.0, yaw=0.15, blink=0.3, ear_droop=0.8, head_tilt=0.08, mouth_open=0.0)
    a = aiai(x=-0.42, z=-0.05, pose="sit", yaw=0.1, blink=0.0, ear_droop=0.55, head_tilt=-0.1, mouth_open=0.0)
    la = lala(x=0.32, z=-0.05, yaw=0.0, expression="smug", ear_droop=0.4, mouth_open=0.0, blink=0.7)
    hop = smooth((t - 1.0) / 0.4) * (1 - smooth((t - 1.6) / 0.4))
    k = kokoron(x=1.05, z=0.15, yaw=-0.35, expression="happy", blush=0.6, head_tilt=0.1 * math.sin(t * 1.5))
    k.bob = 0.08 * hop
    return [_breathe(r, t, 0.3, 0.01), a, la, _breathe(k, t, 0.0, 0.02)]


def _y4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.0, e), 1.3, lerp(3.6, 3.2, e)), target=(0.0, 0.7, 0.0), fov=40)


def _y4_char(u):
    t = u * 239 / FPS
    pump = 0.05 * math.sin(t * 5)
    r = renren(x=-0.82, z=0.0, pose="stand", yaw=0.25, expression="happy" if t > 6 else "normal", mouth_open=0.0,
               blush=0.4, tail_wag=0.7 * math.sin(t * 5), hands=(None, (-0.62, 0.98 + pump, 0.2)))
    a = aiai(x=0.0, z=-0.05, expression="happy", blush=0.4, mouth_open=0.0,
             hands=((0.56, 0.98 + pump, 0.1), (-0.56, 0.98 - pump, 0.1)))
    la = lala(x=0.82, z=0.0, pose="stand", yaw=-0.25, expression="smug", blush=0.4, mouth_open=0.0,
              tail_wag=0.5 * math.sin(t * 3))
    la.hands = ((-0.1, 0.42, 0.24), (0.12, 0.4, 0.26))    # 腕組み
    return [r, a, la]


YUKI_SHOTS = [
    Shot("1_build", 192, _y1_cam, _y1_char, SNOW_DAY, music="sunny", lines=[
        Line("renren", "よし！ この調子で、公園で一番大きな雪だるまを 作るぞ！", 0.3, 4.0),
        Line("lala", "フフン、私の芸術的センスで 仕上げてあげるわ！", 4.1, 7.8),
    ]),
    Shot("2_crash", 192, _y2_cam, _y2_char, SNOW_FALL, music="flustered", sfx=[(0.0, "shock", 1.0)], lines=[
        Line(None, "ドサーッ！", 0.0, 2.0, style="onoma"),
        Line("renren", "", 0.0, 8.0, style="sweat"), Line("lala", "", 0.0, 8.0, style="sweat"),
        Line("aiai", "", 0.0, 8.0, style="sweat"), Line("renren", "", 0.1, 1.4, style="surprise"),
        Line("renren", "あぁーーーっ!!（絶望）", 0.8, 4.2),
        Line("lala", "いやぁーーっ!!", 3.6, 7.6),
    ]),
    Shot("3_again", 240, _y3_cam, _y3_char, SNOW_SAD, music="rain", lines=[
        Line("renren", "", 0.0, 10.0, style="gloom"), Line("aiai", "", 0.2, 10.0, style="gloom"),
        Line("lala", "", 0.4, 10.0, style="gloom"), Line("renren", "", 0.3, 10.0, style="tears"),
        Line("kokoron", "", 1.0, 10.0, style="glow"),
        Line("kokoron", "……まだ、雪は いっぱい あるよぉ。もういっかい、もういっかい？", 1.2, 9.6),
    ]),
    Shot("4_retry", 240, _y4_cam, _y4_char, SNOW_SUN, music="march", sfx=[(0.1, "sparkle", 0.8)], lines=[
        Line(None, "gold", 0.0, 10.0, style="burst"), Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("lala", "仕方ないわね。魔界の根性、見せてやるわよ！", 0.3, 3.4),
        Line("aiai", "うん！ みんなで力を合わせれば、さっきより すごいのが作れるよ！", 3.4, 6.6),
        Line("renren", "……そうだね！ まだまだ、終わってない！", 6.6, 9.6),
    ]),
]

# ---------------------------------------------------------------- 四コマ「ぷるぷるダンス」（こころんくん × みんな）
# 雨の日でだらーん → こころんくんの ぷるぷるダンス → みんな大笑い → 雨も気にならない


def _rain_window(x0):
    """雨の窓：ガラス・窓わく・雨すじ・カーテン（奥の壁）"""
    z = -1.13
    b = [((x0, 1.25, z), (0.62, 0.62, 0.02), (0.36, 0.44, 0.58), 0.0, True),      # くもった空のガラス
         ((x0, 1.25, z + 0.03), (0.66, 0.025, 0.02), (0.88, 0.9, 0.94), 0.005),     # 窓わく（横）
         ((x0, 1.25, z + 0.03), (0.025, 0.66, 0.02), (0.88, 0.9, 0.94), 0.005),     # 窓わく（たて）
         ((x0, 0.6, z + 0.05), (0.7, 0.03, 0.06), (0.88, 0.9, 0.94), 0.005),        # 窓のふち
         ((x0 - 0.8, 1.2, z + 0.1), (0.14, 0.78, 0.05), (0.42, 0.5, 0.66), 0.05),  # カーテン（左）
         ((x0 + 0.8, 1.2, z + 0.1), (0.14, 0.78, 0.05), (0.42, 0.5, 0.66), 0.05)]  # カーテン（右）
    for i in range(14):   # 雨すじ
        xi = x0 - 0.55 + 1.1 * ((i * 0.37) % 1.0)
        yi = 0.95 + 0.6 * ((i * 0.61) % 1.0)
        b.append(((xi, yi, z + 0.025), (0.005, 0.07, 0.003), (0.75, 0.82, 0.95), 0.0, True))
    return tuple(b)


def _shelf(x0):
    """本棚"""
    b = [((x0, 0.45, -1.0), (0.32, 0.45, 0.13), (0.55, 0.38, 0.25), 0.02)]
    cols = ((0.45, 0.6, 0.5), (0.4, 0.5, 0.65), (0.7, 0.55, 0.4), (0.55, 0.45, 0.6))
    for r_ in range(3):
        for i in range(5):
            b.append(((x0 - 0.22 + 0.11 * i, 0.2 + 0.28 * r_, -0.87), (0.04, 0.1, 0.01), cols[(i + r_) % 4], 0.005))
    return tuple(b)


PILLOW = (0.4, 0.48, 0.66)
ROOM_RAINY = _room_look((0.55, 0.6, 0.7), _rain_window(-0.9) + _shelf(1.75) + (
    ((-1.25, 0.1, -0.22), (0.26, 0.1, 0.18), PILLOW, 0.0, False, "ball"),    # れんれんくんのまくら
    ((0.1, 0.22, -0.62), (0.32, 0.22, 0.14), PILLOW, 0.0, False, "ball")))  # あいあいちゃんの背もたれクッション
ROOM_RAINY = Look(**{**ROOM_RAINY.__dict__, "ambience": "rain"})
ROOM_DANCE = _room_look((1.0, 0.88, 0.72), (
    ((1.5, 0.4, -1.0), (0.45, 0.4, 0.17), (0.75, 0.56, 0.36), 0.02),         # たんす
    ((1.5, 0.55, -0.82), (0.38, 0.13, 0.01), (0.68, 0.5, 0.32), 0.01),
    ((1.5, 0.25, -0.82), (0.38, 0.13, 0.01), (0.68, 0.5, 0.32), 0.01)))
ROOM_LAUGH = _room_look((1.0, 0.82, 0.68), ())
ROOM_GLOW = _room_look((1.0, 0.86, 0.6), ())


def _p1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.15, e), 2.3, lerp(4.0, 3.7, e)), target=(0.05, 0.3, -0.1), fov=40)


def _p1_char(u):
    t = u * 191 / FPS
    r = renren(x=-0.95, z=0.1, pose="sit", yaw=-0.6, lean=-1.35, blink=0.0, ear_droop=0.6, mouth_open=0.0,
               hands=((0.4, 0.5, 0.2), (-0.4, 0.5, 0.2)), tail_wag=0.05 * math.sin(t))
    a = aiai(x=0.1, z=-0.25, pose="sit", yaw=0.15, lean=-0.45, blink=0.0, ear_droop=0.5, mouth_open=0.0,
             head_tilt=0.12)
    la = lala(x=1.05, z=0.15, yaw=-0.35, lean=-0.6, blink=0.0, mouth_open=0.0, ear_droop=0.4,
              expression="normal", head_tilt=-0.1, tail_wag=0.1 * math.sin(t * 0.8))
    return [_breathe(r, t, 0.0, 0.03), _breathe(a, t, 1.3, 0.025), _breathe(la, t, 2.4, 0.025)]


def _p2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.25, -0.1, e), 2.3, lerp(3.6, 3.3, e)), target=(-0.1, 0.4, -0.5), fov=40)


def _p2_char(u):
    t = u * 191 / FPS
    jig = math.sin(t * 14)                                  # ぷるぷる
    sway = math.sin(t * 3.2)
    up = 0.5 + 0.5 * math.sin(t * 3.2)
    k = kokoron(x=-0.15 + 0.05 * sway, z=-0.55, expression="happy", blush=0.6, head_tilt=0.14 * sway + 0.03 * jig,
                hands=((0.42, 0.5 + 0.18 * up + 0.02 * jig, 0.08), (-0.42, 0.5 + 0.18 * (1 - up) - 0.02 * jig, 0.08)))
    k.bob = 0.04 * abs(math.sin(t * 6.4))
    k.squash = 1 + 0.03 * jig
    r = renren(x=-1.15, z=1.0, pose="stand", yaw=2.6, eye_size=1.25, mouth_open=0.6, ear_droop=0.0,
               tail_wag=math.sin(t * 6))
    a = aiai(x=0.7, z=1.2, yaw=2.9, mouth_open=0.0)
    la = lala(x=1.45, z=0.8, pose="stand", yaw=-2.45, mouth_open=0.8, tail_wag=0.4 * math.sin(t * 3))
    return [k, r, a, la]


def _p3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.05, e), 0.95, lerp(2.6, 2.35, e)), target=(0.0, 0.72, 0.0), fov=38)


def _p3_char(u):
    t = u * 191 / FPS
    ha = abs(math.sin(t * 7))                                # あははっ（笑いで弾む）
    a = aiai(x=-0.45, z=0.0, yaw=0.25, expression="happy", blink=1.0, blush=0.6, mouth_open=0.4 + 0.4 * ha,
             head_tilt=0.1, hands=((0.1, 0.55 + 0.02 * ha, 0.3), (-0.1, 0.55 + 0.02 * ha, 0.3)))
    a.bob = 0.02 * ha
    r = renren(x=0.45, z=0.0, pose="stand", yaw=-0.25, expression="happy", blush=0.6, mouth_open=0.6 + 0.4 * ha,
               head_tilt=-0.08, tail_wag=math.sin(t * 10), hands=((0.14, 0.5 + 0.03 * ha, 0.3), (-0.14, 0.5 + 0.03 * ha, 0.3)))
    r.bob = 0.03 * ha
    return [a, r]


def _p4_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, 1.2, lerp(4.1, 3.7, e)), target=(0.0, 0.62, 0.0), fov=40)


def _p4_char(u):
    t = u * 239 / FPS
    pop = smooth(u / 0.12)
    k = kokoron(x=0.0, z=0.0, expression="happy", blush=0.6, head_tilt=0.08 * math.sin(t * 2),
                hands=((0.48, 0.45 + 0.25 * pop, 0.08), (-0.48, 0.45 + 0.25 * pop, 0.08)))
    k.bob = 0.06 * pop * abs(math.sin(t * 3))
    a = aiai(x=-1.05, z=0.4, yaw=0.35, expression="happy", blush=0.6, mouth_open=0.0, head_tilt=0.08,
             hands=((0.1, 0.55, 0.3), (-0.1, 0.55, 0.3)))
    r = renren(x=-0.55, z=-0.85, pose="stand", yaw=0.25, expression="happy", blush=0.5, mouth_open=0.7,
               tail_wag=math.sin(t * 9), hands=((0.12, 0.5, 0.3), (-0.12, 0.5, 0.3)))
    la = lala(x=0.95, z=0.35, pose="stand", yaw=-0.35, expression="smug", blush=0.5, mouth_open=0.6,
              head_tilt=-0.08, tail_wag=0.5 * math.sin(t * 2.5))
    la.hands = ((0.3, 0.33, 0.06), (-0.3, 0.33, 0.06))      # 腰に手
    return [_breathe(k, t, 0.0, 0.02), a, r, la]


PURU_SHOTS = [
    Shot("1_rain", 192, _p1_cam, _p1_char, ROOM_RAINY, music="rain", lines=[
        Line(None, "ザーザー…@0.62,0.02", 0.0, 8.0, style="onoma"),
        Line("renren", "", 0.2, 8.0, style="gloom"), Line("aiai", "", 0.5, 8.0, style="gloom"),
        Line("lala", "", 0.8, 8.0, style="gloom"),
        Line("renren", "はぁ……なんだか 力が抜けるなぁ……", 1.0, 7.4),
    ]),
    Shot("2_puru", 192, _p2_cam, _p2_char, ROOM_DANCE, music="healing", sfx=[(0.3, "poyon", 0.6)], lines=[
        Line(None, "ぷるぷる@0.78,0.12", 0.2, 8.0, style="onoma"),
        Line("kokoron", "", 0.2, 8.0, style="shiver"),
        Line("renren", "", 0.4, 2.0, style="surprise"), Line("lala", "", 0.5, 2.0, style="surprise"),
        Line("kokoron", "みんなぁ、ぼくを見てぇ。", 0.4, 3.8),
        Line("kokoron", "ぷるぷるぅ、ニコニコぉ〜", 4.0, 7.8),
    ]),
    Shot("3_laugh", 192, _p3_cam, _p3_char, ROOM_LAUGH, music="sunny", lines=[
        Line(None, "", 0.0, 8.0, style="burst"),
        Line("aiai", "ふふっ、こころんくん、面白い動き！", 0.3, 3.8),
        Line("renren", "あはは！ 見てるだけで 元気が出てくるよ", 4.0, 7.8),
    ]),
    Shot("4_paa", 240, _p4_cam, _p4_char, ROOM_GLOW, music="healing", sfx=[(0.2, "sparkle", 0.8)], lines=[
        Line(None, "gold", 0.0, 10.0, style="burst"), Line(None, "", 0.0, 10.0, style="sparkle"),
        Line(None, "パァアッ@0.5,0.08", 0.1, 3.0, style="onoma"),
        Line("kokoron", "", 0.0, 10.0, style="glow"),
        Line("kokoron", "わぁい。みんなが笑うと、お外の雨も 気にならないねぇ（ほわぁ）", 0.4, 5.6),
        Line("lala", "まったく、こころんには 敵わないわね♡", 5.8, 9.6),
        Line("lala", "", 5.8, 10.0, style="hearts"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「あと数センチ」（れんれんくん × あいあいちゃん）
# 夕焼けの帰り道、距離が近い → 星を指さしたら手がパチッ → 離れるれんれん → 「心臓、爆発するぅぅ!!」

STARRY = Look(**{**DUSK.__dict__, "stars": 0.5})


def _walk_pair(t, z0, gap=GAP, rr=None, aa=None):
    """並んで歩く2人（手はつながない）"""
    r, a = couple(t, z0, rr=rr, aa=aa)
    r.hold = a.hold = None
    r.x, a.x = -gap, gap
    for c, kw in ((r, rr or {}), (a, aa or {})):
        for k, v in kw.items():
            setattr(c, k, v)
    return [r, a]


def _k1_cam(u):
    t = u * 191 / FPS
    zc = -1.6 + WALK_V * t
    return Camera(pos=(0.15, 0.95, zc + lerp(3.3, 2.9, smooth(u))), target=(0, 0.78, zc - 0.4), fov=36)


def _k1_char(u):
    t = u * 191 / FPS
    return _walk_pair(t, -1.6, gap=0.4,
                      rr=dict(blush=0.8, yaw=0.05, head_turn=key(t, [(0, 0.0), (4.0, 0.25), (5.5, -0.05)]),
                              mouth_open=0.0, eye_size=1.1, tail_wag=0.4 + 0.4 * math.sin(t * 9)),
                      aa=dict(blush=0.3, yaw=-0.05, mouth_open=0.0, head_turn=-0.15))


def _k2_cam(u):
    e = smooth(u)
    sh = 0.02 * math.sin(u * 90) * max(0.0, 1 - abs(u - 0.24) * 10)   # パチッ！で少しゆれる
    return Camera(pos=(0.35 + sh, 0.7, lerp(2.75, 2.5, e)), target=(0.05, 0.92 + sh, 0.0), fov=40)


def _k2_char(u):
    t = u * 167 / FPS
    jump = smooth((t - 1.6) / 0.25)                         # 手が当たって、とびのく
    hop = 0.1 * max(0.0, math.sin((t - 1.6) * 6)) * (1.6 < t < 2.1)
    r = renren(x=-0.38 - 0.4 * jump, z=0.0, pose="stand", yaw=0.15 + 0.35 * jump, blush=key(t, [(0, 0.6), (1.7, 1.0)]),
               eye_size=lerp(1.0, 1.45, jump), mouth_open=jump, ear_droop=0.0, look_up=0.15 * (1 - jump),
               tail_wag=math.sin(t * 16) * jump,
               hands=((0.45, 0.62, 0.12), (-0.45, 0.62, 0.12)) if jump > 0.5 else None)
    r.bob = hop
    pt = smooth(t / 0.6)
    a = aiai(x=0.38, z=0.0, yaw=-0.25 * pt, expression=step(t, [(0, "normal"), (0.5, "happy"), (1.65, "normal")]),
             blush=0.4, mouth_open=0.5 * (t < 1.6), look_up=0.4 * pt * (t < 1.7),
             eye_size=1.0 + 0.15 * (t > 1.65),
             hands=((0.3 + 0.2 * pt, 0.6 + 0.6 * pt, 0.3), (-0.34 - 0.06 * pt, 0.38, 0.14)))   # 星を指さす／もう片手が当たる
    return [r, a]


def _k3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.5, 0.35, e), 0.9, lerp(3.3, 3.0, e)), target=(0.0, 0.72, -0.1), fov=38)


def _k3_char(u):
    t = u * 191 / FPS
    w = biped_walk(t, hz=1.2)
    r = renren(x=-0.62, z=0.1 + 0.05 * t, yaw=0.35, head_turn=-0.3, blink=_blink(t, 3.3), blush=0.4,
               mouth_open=0.0, tail_wag=0.15, **w)
    a = aiai(x=0.42, z=-0.25 + 0.05 * t, yaw=-0.35, expression="normal", blush=0.3, ear_droop=0.45,
             mouth_open=0.0, eye_size=1.15, head_tilt=0.1, look_up=-0.1,
             hands=((0.3, 0.42, 0.1), (-0.42, 0.42, 0.32)))   # 手をのばしかける
    a.walk_phase = w["walk_phase"] + 0.5
    return [r, a]


def _k4_cam(u):
    t = u * 239 / FPS
    zc = -1.4 + WALK_V * 0.8 * t
    return Camera(pos=(0.15, 0.95, zc + lerp(3.4, 3.0, smooth(u))), target=(0, 0.75, zc - 0.4), fov=36)


def _k4_char(u):
    t = u * 239 / FPS
    r, a = couple(t * 0.8, -1.4,
                  rr=dict(blush=1.0, eye_size=1.15, mouth_open=0.0, yaw=0.1, tail_wag=math.sin(t * 14)),
                  aa=dict(blush=0.6, yaw=-0.1, mouth_open=0.0, head_turn=-0.1))
    r.x, a.x = -0.4, 0.4
    hold_hands(r, a)
    r.hold = None                                   # あいあいちゃんの手だけ、そっと近づく
    return [r, a]


CHIKA_SHOTS = [
    Shot("1_close", 192, _k1_cam, _k1_char, EVENING, music="romance", walking=True, lines=[
        Line("renren", "", 0.3, 8.0, style="sweat"),
        Line("renren", "（やばい、今日 いつもより 距離が近い気がする……！）", 0.4, 4.2, style="think"),
        Line("renren", "（手が……手が 当たりそうなんだ……！）", 4.3, 7.8, style="think"),
    ]),
    Shot("2_pachi", 168, _k2_cam, _k2_char, STARRY, music="flustered", sfx=[(1.6, "shock", 0.8)], lines=[
        Line("aiai", "あっ、一番星！", 0.2, 1.6),
        Line(None, "パチッ@0.45,0.55", 1.6, 3.4, style="onoma"),
        Line(None, "", 1.6, 7.0, style="burst"),
        Line("renren", "", 1.6, 3.0, style="surprise"), Line("renren", "", 1.8, 7.0, style="sweat"),
        Line("renren", "うわわわ！ ご、ごめんっ!!", 1.9, 6.6),
    ]),
    Shot("3_apart", 192, _k3_cam, _k3_char, EVENING, music="lullaby", lines=[
        Line("aiai", "……れんれんくん。そんなに 離れなくても、いいのに。", 0.6, 7.6),
    ]),
    Shot("4_heart", 240, _k4_cam, _k4_char, EVENING, music="romance", walking=True, lines=[
        Line("renren", "", 0.3, 10.0, style="sweat"),
        Line("renren", "（心臓、爆発するぅぅぅ!!）", 0.6, 4.6, style="think"),
        Line(None, "その数センチが 縮まるまで、あと少し。", 5.0, 9.8, style="caption"),
        Line("aiai", "", 5.0, 10.0, style="hearts"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「こたつとお別れ」（こころんくん × れんれんくん）
# こたつを片づけたくない → 広い部屋でスースー → 日だまりを見つける → 春のぽかぽか

KOTA_RED = (0.85, 0.36, 0.3)
KOTA_ORANGE = (0.96, 0.62, 0.36)
WOOD = (0.78, 0.56, 0.34)


def _sun_window(x0, curtain, glass=(0.75, 0.88, 0.98), sunny=False):
    """窓：明るいガラス・窓わく・カーテン（奥の壁）"""
    z = -1.13
    b = [((x0, 1.15, z), (0.6, 0.72, 0.02), glass, 0.0, True),
         ((x0, 1.15, z + 0.03), (0.022, 0.75, 0.02), (0.92, 0.93, 0.95), 0.005),   # 窓わく（たて）
         ((x0, 0.42, z + 0.04), (0.66, 0.03, 0.05), (0.92, 0.93, 0.95), 0.005),    # 窓のふち
         ((x0 - 0.72, 1.15, z + 0.1), (0.13, 0.85, 0.05), curtain, 0.05),
         ((x0 + 0.72, 1.15, z + 0.1), (0.13, 0.85, 0.05), curtain, 0.05)]
    if sunny:   # 外の緑
        b.append(((x0, 0.62, z + 0.005), (0.58, 0.18, 0.01), (0.55, 0.78, 0.45), 0.05, True))
    return tuple(b)


def _tv(x0):
    """テレビ台とテレビ"""
    return (((x0, 0.2, -0.95), (0.5, 0.2, 0.2), WOOD, 0.02),
            ((x0 - 0.2, 0.2, -0.74), (0.2, 0.14, 0.01), (0.7, 0.5, 0.3), 0.01),
            ((x0 + 0.2, 0.2, -0.74), (0.2, 0.14, 0.01), (0.7, 0.5, 0.3), 0.01),
            ((x0, 0.68, -1.0), (0.4, 0.26, 0.04), (0.18, 0.18, 0.22), 0.02),
            ((x0, 0.68, -0.955), (0.36, 0.22, 0.005), (0.28, 0.3, 0.36), 0.0))


def _kotatsu(cx, cz):
    """こたつ：天板・赤いふとん＋オレンジのチェック・白いふち"""
    fz = cz + 0.6
    b = [((cx, 0.64, cz), (0.78, 0.035, 0.66), WOOD, 0.02),                    # 天板
         ((cx, 0.31, cz), (0.72, 0.31, 0.58), KOTA_RED, 0.1),                 # ふとん
         ((cx, 0.03, cz), (0.86, 0.03, 0.72), (0.98, 0.96, 0.92), 0.03)]      # 白いふち
    for i in range(4):
        for j in range(2):
            if (i + j) % 2 == 0:
                b.append(((cx - 0.54 + 0.36 * i, 0.43 - 0.24 * j, fz - 0.005), (0.14, 0.1, 0.012), KOTA_ORANGE, 0.01))
                b.append(((cx + 0.725, 0.43 - 0.24 * j, cz - 0.4 + 0.27 * i), (0.012, 0.1, 0.1), KOTA_ORANGE, 0.01))
    return tuple(b)


def _mikan_box(x0, z0):
    """みかんの入った箱"""
    b = [((x0, 0.1, z0), (0.3, 0.1, 0.22), (0.82, 0.66, 0.44), 0.01)]
    for i, col in enumerate(((1.0, 0.6, 0.15), (1.0, 0.65, 0.2), (0.55, 0.75, 0.4), (1.0, 0.6, 0.15))):
        b.append(((x0 - 0.2 + 0.13 * i, 0.22, z0), (0.07, 0.06, 0.07), col, 0.0, False, "ball"))
    return tuple(b)


def _sunspot(x, z, r=0.55, a=1.0):
    """床の日だまり（光る楕円）"""
    return (((x, 0.0, z), (r, 0.006, 0), (1.0, 0.93 * a + 0.05, 0.62), 0.0, True, "cyl"),)


ROOM_KOTATSU = _room_look((1.0, 0.92, 0.8), _tv(-1.35) + _kotatsu(-0.1, -0.35) + _mikan_box(1.35, 0.75))
ROOM_EMPTY = _room_look((0.86, 0.9, 0.96), _sun_window(0.2, (0.55, 0.78, 0.45)) + _tv(-1.6))
ROOM_SUNNY = _room_look((1.0, 0.9, 0.74), _sun_window(-0.6, (0.95, 0.62, 0.5), glass=(1.0, 0.95, 0.75), sunny=True)
                        + _sunspot(-0.35, 0.35))
ROOM_POKA = _room_look((1.0, 0.86, 0.64), _sun_window(-0.9, (0.95, 0.62, 0.5), glass=(1.0, 0.95, 0.75), sunny=True)
                       + _sunspot(0.05, 0.05, r=0.85))


def _o1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.2, 0.05, e), 1.7, lerp(4.2, 3.8, e)), target=(0.0, 0.5, 0.0), fov=40)


def _o1_char(u):
    t = u * 191 / FPS
    sob = math.sin(t * 9)
    k = kokoron(x=-0.95, z=0.45, yaw=0.6, expression="normal", blush=0.5, ear_droop=0.0,
                head_tilt=0.06 * sob, hands=((0.45, 0.42, 0.2), (0.15, 0.45, 0.35)))   # ふとんにしがみつく
    k.squash = 1 + 0.02 * sob
    r = renren(x=0.95, z=-0.2, pose="sit", yaw=-0.55, eye_size=1.15, mouth_open=0.5 + 0.2 * math.sin(t * 5),
               ear_droop=0.25, head_tilt=0.08, hands=((0.22, 0.6, 0.3), (-0.22, 0.6, 0.3)), tail_wag=0.1)
    return [k, r]


def _o2_cam(u):
    e = smooth(u)
    return Camera(pos=(0.0, 1.5, lerp(4.6, 4.0, e)), target=(0.0, 0.6, -0.2), fov=42)


def _o2_char(u):
    t = u * 191 / FPS
    jig = math.sin(t * 22)
    k = kokoron(x=0.05 + 0.01 * jig, z=-0.1, expression="normal", blush=0.3, head_tilt=0.02 * jig,
                hands=((0.12, 0.5, 0.32), (-0.12, 0.5, 0.32)))   # 胸の前で羽をあわせる
    return [_breathe(k, t, 0.0, 0.015)]


def _o3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.4, 0.2, e), 1.4, lerp(4.0, 3.6, e)), target=(-0.1, 0.4, 0.0), fov=40)


def _o3_char(u):
    t = u * 191 / FPS
    look = smooth(min(1.0, u / 0.35))
    k = kokoron(x=0.85 - 0.15 * smooth(u), z=0.3, yaw=-0.2 - 0.5 * look, expression="normal", blush=0.4 + 0.2 * look,
                head_tilt=0.1 * look, eye_size=1.0 + 0.15 * look)
    return [_breathe(k, t, 0.0, 0.02)]


def _o4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.0, e), 1.25, lerp(3.5, 3.1, e)), target=(0.05, 0.45, 0.0), fov=40)


def _o4_char(u):
    t = u * 239 / FPS
    k = kokoron(x=0.05, z=0.0, lean=-0.55 + 0.03 * math.sin(t * 1.6), expression="happy", blush=0.7,
                hands=((0.5, 0.55 + 0.04 * math.sin(t * 1.3), 0.0), (-0.5, 0.55 + 0.04 * math.sin(t * 1.3 + 1), 0.0)))
    return [_breathe(k, t, 0.0, 0.025)]


KOTA_SHOTS = [
    Shot("1_kotatsu", 192, _o1_cam, _o1_char, ROOM_KOTATSU, music="mischief", lines=[
        Line("kokoron", "", 0.2, 8.0, style="tears"), Line("renren", "", 0.3, 8.0, style="sweat"),
        Line("renren", "こころん、もう春だから しまわないと！", 0.3, 3.6),
        Line("kokoron", "やだぁ……こたもん 行かないでぇ……。もっと温めてよぉ……", 3.8, 7.8),
    ]),
    Shot("2_empty", 192, _o2_cam, _o2_char, ROOM_EMPTY, music="rain", lines=[
        Line("kokoron", "", 0.0, 8.0, style="chill"), Line("kokoron", "", 0.2, 8.0, style="shiver"),
        Line("kokoron", "……お部屋、広くなっちゃったねぇ。なんだか スースー", 0.4, 4.4),
        Line("kokoron", "なんだか スースー するよぉ……", 4.6, 7.8),
    ]),
    Shot("3_sun", 192, _o3_cam, _o3_char, ROOM_SUNNY, music="healing", sfx=[(0.6, "sparkle", 0.5)], lines=[
        Line(None, "", 0.4, 8.0, style="warm"), Line(None, "", 0.6, 8.0, style="sparkle"),
        Line("kokoron", "ん……？ わぁ……", 0.6, 2.8),
        Line("kokoron", "お日様が、お部屋に 入ってきたねぇ……", 3.0, 7.8),
    ]),
    Shot("4_poka", 240, _o4_cam, _o4_char, ROOM_POKA, music="lullaby", lines=[
        Line(None, "", 0.0, 10.0, style="warm"), Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("kokoron", "", 0.0, 10.0, style="glow"), Line("kokoron", "", 0.3, 10.0, style="breath"),
        Line("kokoron", "……春の温かいのも、気持ちいいねぇ……。ポカポカだぁ……（うっとり）", 0.3, 5.0),
        Line("narrator", "新しい季節の温かさを、見つけたようです。", 5.2, 9.8, style="caption"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「ときめき指数」（こころんくん × れんれんくん・あいあいちゃん）
# カフェで、あっちのテーブルだけピンク色 → ときめきが見えるこころんくん → 空気が甘い → お腹も心もいっぱい

TOKI_WALL = (1.0, 0.92, 0.82)
CHAIR = (0.7, 0.5, 0.33)


def _toki_cafe(wall, near=True, far=True, cup=False, menu=False):
    b = [((0.0, 1.4, -1.2), (4.0, 1.4, 0.05), wall, 0.0)]
    if far:   # 奥のテーブル（れんれんくん・あいあいちゃん）
        b += [((0.55, TABLE_Y, -0.2), (0.5, 0.025, 0), (0.86, 0.66, 0.44), 0.015, False, "cyl"),
              ((0.55, TABLE_Y / 2, -0.2), (0.05, TABLE_Y / 2, 0), (0.55, 0.55, 0.58), 0.01, False, "cyl"),
              ((0.55, TABLE_Y + 0.045, -0.05), (0.06, 0.04, 0), (1.0, 1.0, 1.0), 0.01, False, "cyl")]   # カップ
        for x in (0.05, 1.05):
            b.append(((x, SEAT_Y / 2, -0.55), (0.2, SEAT_Y / 2, 0), CHAIR, 0.01, False, "cyl"))
        if menu:   # 二人で広げるメニュー
            b += [((0.55, 0.58, -0.32), (0.3, 0.2, 0.012), (0.45, 0.25, 0.15), 0.01),
                  ((0.55, 0.58, -0.305), (0.004, 0.19, 0.004), (0.3, 0.16, 0.1), 0.0),
                  ((0.4, 0.64, -0.305), (0.1, 0.012, 0.003), (0.85, 0.7, 0.5), 0.0),
                  ((0.7, 0.64, -0.305), (0.1, 0.012, 0.003), (0.85, 0.7, 0.5), 0.0)]
    if near:  # 手前のテーブル（こころんくん）
        b += [((-0.45, TABLE_Y + 0.08, 1.0), (0.75, 0.03, 0.32), (0.84, 0.64, 0.42), 0.015)]
        if cup:
            b += [((-0.6, TABLE_Y + 0.17, 1.0), (0.07, 0.06, 0), (1.0, 1.0, 1.0), 0.015, False, "cyl"),
                  ((-0.6, TABLE_Y + 0.115, 1.0), (0.13, 0.008, 0), (1.0, 1.0, 1.0), 0.005, False, "cyl")]
    return tuple(b)


def _toki_look(wall, **kw):
    lk = _cafe_look(wall)
    return Look(**{**lk.__dict__, "boxes": _toki_cafe(wall, **kw)})


TOKI_WIDE = _toki_look(TOKI_WALL)
TOKI_MENU = _toki_look((1.0, 0.86, 0.88), near=False, menu=True)
TOKI_SWEET = _toki_look((1.0, 0.88, 0.86), menu=True)
TOKI_FULL = _toki_look((1.0, 0.86, 0.88), far=False, cup=True)
MENU_HANDS_R = ((0.38, 0.5, 0.36), (0.12, 0.48, 0.4))
MENU_HANDS_A = ((-0.12, 0.48, 0.4), (-0.38, 0.5, 0.36))


def _couple_cafe(t, talk=1.0, menu=False):
    r = renren(x=0.05, z=-0.55, pose="sit", yaw=0.3, head_turn=0.15, expression="happy", blush=0.6,
               mouth_open=talk * (0.4 + 0.3 * math.sin(t * 6)), tail_wag=math.sin(t * 6),
               hands=MENU_HANDS_R if menu else ((0.12, 0.45, 0.32), (-0.12, 0.45, 0.32)))
    a = aiai(x=1.05, z=-0.55, pose="sit", yaw=-0.3, head_turn=-0.15, expression="happy", blink=1.0, blush=0.6,
             head_tilt=0.08 * math.sin(t * 1.4), mouth_open=0.0,
             hands=MENU_HANDS_A if menu else ((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3)))
    return _seat([r, a])


def _t1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.2, -0.05, e), 1.25, lerp(3.2, 2.95, e)), target=(0.0, 0.45, 0.0), fov=42)


def _t1_char(u):
    t = u * 191 / FPS
    k = kokoron(x=-0.85, z=0.55, yaw=0.45, expression="normal", blush=0.5, props=("mug",), arm_raise=1.0,
                head_tilt=0.06 * math.sin(t * 1.2))
    k.bob += 0.08
    return [_breathe(k, t, 0.0, 0.015)] + _couple_cafe(t)


def _t2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.8, 0.7, e), 0.95, lerp(1.9, 1.7, e)), target=(0.8, 0.55, -0.4), fov=40)


def _t2_char(u):
    t = u * 191 / FPS
    k = kokoron(x=1.75, z=-0.3, yaw=-0.5, expression="happy", blush=0.6, hands=((0.12, 0.45, 0.32), (-0.12, 0.45, 0.32)))
    return _couple_cafe(t, menu=True) + [_breathe(k, t, 0.0, 0.02)]


def _t3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.05, 0.05, e), 1.25, lerp(3.0, 2.8, e)), target=(0.05, 0.45, 0.0), fov=42)


def _t3_char(u):
    t = u * 191 / FPS
    sniff = smooth(min(1.0, u / 0.3))
    k = kokoron(x=-0.75, z=0.55, yaw=0.35, expression="happy", blush=0.7, head_tilt=-0.1 * sniff,
                hands=((0.1, 0.5, 0.34), (-0.1, 0.5, 0.34)))   # 胸の前で手をあわせる
    k.bob += 0.08
    k.squash = 1 + 0.03 * math.sin(min(1.0, u / 0.3) * math.pi)   # スゥー（息を吸ってふくらむ）
    return [k] + _couple_cafe(t, menu=True)


def _t4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.55, -0.6, e), 1.0, lerp(2.7, 2.45, e)), target=(-0.65, 0.6, 0.4), fov=40)


def _t4_char(u):
    t = u * 239 / FPS
    k = kokoron(x=-0.65, z=0.45, yaw=0.0, expression="happy", blush=0.7, head_tilt=0.07 * math.sin(t * 1.1),
                hands=((0.17, 0.3 + 0.03 * math.sin(t * 2), 0.4), (-0.17, 0.32, 0.4)))   # お腹をなでなで
    k.bob += 0.08
    return [_breathe(k, t, 0.0, 0.025)]


TOKI_SHOTS = [
    Shot("1_pink", 192, _t1_cam, _t1_char, TOKI_WIDE, music="healing", lines=[
        Line("renren", "", 0.0, 8.0, style="pinkaura"), Line("aiai", "", 0.0, 8.0, style="pinkaura"),
        Line(None, "（ぽわわ〜ん）@0.62,0.06", 0.3, 8.0, style="onoma"),
        Line("kokoron", "……今日も、あっちの テーブルだけ ピンク色の空気が すごいねぇ……。", 0.6, 7.8),
    ]),
    Shot("2_menu", 192, _t2_cam, _t2_char, TOKI_MENU, music="romance", lines=[
        Line(None, "", 0.0, 8.0, style="sparkle"),
        Line("narrator", "こころんくんは、空気中の『ときめき指数』が 視覚化できるのです（？）", 0.4, 7.8, style="caption"),
    ]),
    Shot("3_sweet", 192, _t3_cam, _t3_char, TOKI_SWEET, music="healing", lines=[
        Line("renren", "", 0.0, 8.0, style="pinkaura"), Line("aiai", "", 0.0, 8.0, style="pinkaura"),
        Line(None, "", 0.0, 8.0, style="sparkle"),
        Line("aiai", "", 0.2, 8.0, style="hearts"), Line("renren", "", 0.5, 8.0, style="hearts"),
        Line("kokoron", "（スゥー……）", 0.2, 1.8, style="think"),
        Line("kokoron", "", 1.8, 8.0, style="breath"),
        Line("kokoron", "……はぁ、今日の空気は 特別に甘いねぇ。砂糖入れなくても 美味しいよぉ……。", 1.9, 7.8),
    ]),
    Shot("4_full", 240, _t4_cam, _t4_char, TOKI_FULL, music="lullaby", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "pink", 0.0, 10.0, style="warm"), Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("kokoron", "二人が幸せだと、僕のお腹も 心も、いーっぱいに なるんだよぉ……（ほわぁ）", 0.4, 9.6),
    ]),
]

# ---------------------------------------------------------------- 四コマ「ララちゃんの作戦」（ララちゃん × れんれんくん・あいあいちゃん・こころんくん）
# お菓子を渡してきなさい！ → 柱のかげで作戦勝ち → デレデレしちゃって、つまんない → こころんくんのペロペロキャンディ

TSUN_WALL = (1.0, 0.86, 0.88)


def _gift(x, y, z, col=(0.5, 0.82, 0.72), s=1.0):
    """リボンつきのプレゼントの箱"""
    rb = (0.92, 0.3, 0.32)
    return [((x, y, z), (0.13 * s, 0.11 * s, 0.11 * s), col, 0.01),
            ((x, y, z), (0.135 * s, 0.11 * s, 0.02 * s), rb, 0.005),
            ((x, y, z), (0.02 * s, 0.11 * s, 0.115 * s), rb, 0.005),
            ((x - 0.04 * s, y + 0.13 * s, z), (0.045 * s, 0.03 * s, 0.02 * s), rb, 0.0, False, "ball"),
            ((x + 0.04 * s, y + 0.13 * s, z), (0.045 * s, 0.03 * s, 0.02 * s), rb, 0.0, False, "ball")]


def _lolly(x, y, z, col=(0.75, 0.55, 0.95)):
    """ペロペロキャンディ"""
    return [((x, y - 0.12, z), (0.008, 0.12, 0), (1.0, 1.0, 1.0), 0.004, False, "cyl"),
            ((x, y + 0.04, z), (0.065, 0.065, 0.02), col, 0.0, False, "ball"),
            ((x, y + 0.04, z + 0.018), (0.035, 0.035, 0.005), (1.0, 0.95, 1.0), 0.0, False, "ball")]


TSUN_GIVE = _room_look(TSUN_WALL, _gift(0.0, 0.5, 0.25))
TSUN_PILLAR = _room_look(TSUN_WALL, [((-0.5, 1.2, 0.55), (0.14, 1.2, 0.14), (0.88, 0.85, 0.86), 0.02)]
                         + _gift(0.66, 0.5, -0.38, col=(1.0, 0.75, 0.82), s=0.8))
TSUN_SAD = _room_look((0.92, 0.86, 0.95), _gift(-0.72, 0.5, -0.1, col=(1.0, 0.75, 0.82), s=0.8))
TSUN_CANDY = _room_look(TSUN_WALL, _lolly(-0.18, 0.42, 0.42) + _lolly(0.42, 0.62, 0.42, col=(1.0, 0.5, 0.6)))


def _u1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.1, 0.05, e), 1.0, lerp(2.7, 2.45, e)), target=(0.0, 0.62, 0.0), fov=40)


def _u1_char(u):
    t = u * 191 / FPS
    la = lala(x=-0.45, z=0.0, pose="stand", yaw=0.45, expression="normal", blush=0.4, mouth_open=0.6,
              head_tilt=-0.08, tail_wag=0.4 * math.sin(t * 3))
    la.hands = ((0.32, 0.45, 0.42), (0.05, 0.45, 0.5))      # お菓子の箱をぐいっと差し出す
    r = renren(x=0.45, z=0.0, pose="stand", yaw=-0.45, eye_size=1.15, mouth_open=0.4, ear_droop=0.2,
               head_tilt=0.06, tail_wag=0.2 * math.sin(t * 4), hands=((-0.05, 0.45, 0.5), (-0.32, 0.45, 0.42)))
    return [la, r]


def _u2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.2, -0.05, e), 1.1, lerp(3.2, 2.95, e)), target=(0.0, 0.55, -0.1), fov=42)


def _u2_char(u):
    t = u * 191 / FPS
    la = lala(x=-0.82, z=0.15, pose="stand", yaw=0.35, expression="smug", blush=0.4, mouth_open=0.4,
              head_tilt=-0.15, tail_wag=0.6 * math.sin(t * 3))
    la.hands = ((0.3, 0.62, 0.35), None)                    # 柱に手をかけて、のぞく
    r = renren(x=0.32, z=-0.5, pose="stand", yaw=0.6, blush=0.6, mouth_open=0.4, tail_wag=math.sin(t * 6),
               hands=((0.32, 0.45, 0.4), (0.1, 0.45, 0.45)))
    a = aiai(x=1.0, z=-0.5, yaw=-0.6, expression="happy", blink=1.0, blush=0.7, mouth_open=0.0,
             hands=((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3)))
    return [la, r, a]


def _u3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.1, 0.0, e), 1.0, lerp(3.0, 2.75, e)), target=(0.0, 0.6, 0.0), fov=42)


def _u3_char(u):
    t = u * 191 / FPS
    r = renren(x=-1.05, z=-0.3, pose="stand", yaw=0.45, expression="happy", blush=0.7, mouth_open=0.5,
               tail_wag=math.sin(t * 7), hands=((0.32, 0.45, 0.4), (0.1, 0.45, 0.45)))
    a = aiai(x=-0.35, z=-0.3, yaw=-0.45, expression="happy", blink=1.0, blush=0.8, mouth_open=0.0,
             head_tilt=0.08 * math.sin(t * 1.4), hands=((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3)))
    la = lala(x=0.7, z=0.35, pose="stand", yaw=-0.3, expression="normal", blush=0.5, mouth_open=0.0,
              ear_droop=0.4, eye_size=1.1, head_tilt=0.06, tail_wag=0.1 * math.sin(t))
    la.hands = ((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3))     # 口もとで両手をぎゅっ
    return [r, a, la]


def _u4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.05, e), 1.0, lerp(2.6, 2.4, e)), target=(0.05, 0.62, 0.0), fov=40)


def _u4_char(u):
    t = u * 239 / FPS
    k = kokoron(x=-0.45, z=0.0, yaw=0.35, expression="happy", blush=0.6, head_tilt=0.08 * math.sin(t * 1.2),
                hands=((0.26, 0.42, 0.38), (-0.3, 0.35, 0.15)))   # キャンディを差し出す
    la = lala(x=0.42, z=0.0, pose="stand", yaw=-0.3, expression="normal", blush=0.9, mouth_open=0.5,
              head_tilt=-0.1, tail_wag=0.5 * math.sin(t * 4))
    la.hands = ((0.0, 0.58, 0.4), None)                     # キャンディを口もとに
    return [_breathe(k, t, 0.0, 0.02), la]


TSUN_SHOTS = [
    Shot("1_give", 192, _u1_cam, _u1_char, TSUN_GIVE, music="mischief", lines=[
        Line("renren", "", 0.2, 8.0, style="sweat"),
        Line("lala", "あんたの そのヘタレ、あんたと、見てて イライラするのよ！", 0.3, 4.2),
        Line("lala", "ほら、このお菓子を あいあいに 渡してきなさい！", 4.4, 7.8),
    ]),
    Shot("2_peek", 192, _u2_cam, _u2_char, TSUN_PILLAR, music="romance", lines=[
        Line("aiai", "", 0.3, 8.0, style="hearts"), Line("renren", "", 0.3, 8.0, style="sweat"),
        Line("lala", "ふん、私の作戦勝ちね。これで 一件落着……な はずよね。", 0.4, 7.8),
    ]),
    Shot("3_sulk", 192, _u3_cam, _u3_char, TSUN_SAD, music="rain", lines=[
        Line("renren", "", 0.0, 8.0, style="hearts"), Line("aiai", "", 0.2, 8.0, style="hearts"),
        Line("lala", "", 0.3, 8.0, style="tears"),
        Line("lala", "（小声）……なによ、あんなに デレデレしちゃって。つまんないわ。", 0.5, 7.8),
    ]),
    Shot("4_candy", 240, _u4_cam, _u4_char, TSUN_CANDY, music="healing", sfx=[(5.0, "boing", 0.6)], lines=[
        Line("kokoron", "ララちゃん、ララちゃんも、お疲れ様だねぇ。", 0.4, 4.6),
        Line(None, "ぷんっ@0.86,0.1", 4.8, 10.0, style="onoma"),
        Line("lala", "なによっ！ 私はただ、暇つぶしを してただけ なんだからねっ！", 4.8, 9.6),
    ]),
]

# ---------------------------------------------------------------- 四コマ「ふたりのクリスマスデート」（れんれんくん × あいあいちゃん）
# ツリーの前で待ち合わせ → イルミネーションの中でココア → ぎゅっと手をつないで → ベンチでプレゼント交換

def _xtree(x, z, s=1.0):
    """飾りつきのクリスマスツリー（円すい3段・星・オーナメント・電球・プレゼント）"""
    g = (0.16, 0.46, 0.26)
    b = [((x, 0.2 * s, z), (0.09 * s, 0.2 * s, 0), (0.45, 0.3, 0.18), 0.01, False, "cyl"),
         ((x, 0.62 * s, z), (0.62 * s, 0.42 * s, 0), g, 0.03, False, "cone"),
         ((x, 1.02 * s, z), (0.48 * s, 0.36 * s, 0), g, 0.03, False, "cone"),
         ((x, 1.4 * s, z), (0.33 * s, 0.3 * s, 0), g, 0.03, False, "cone"),
         ((x, 1.76 * s, z), (0.09 * s, 0.09 * s, 0.05 * s), (1.0, 0.85, 0.3), 0.0, True, "ball")]
    orn = [(0.0, 0.52, (0.92, 0.2, 0.2)), (0.32, 0.45, (1.0, 0.8, 0.3)), (-0.32, 0.5, (0.35, 0.55, 0.95)),
           (0.18, 0.92, (0.35, 0.55, 0.95)), (-0.2, 0.9, (0.92, 0.2, 0.2)), (0.05, 1.3, (1.0, 0.8, 0.3)),
           (-0.48, 0.32, (1.0, 0.8, 0.3)), (0.5, 0.3, (0.92, 0.2, 0.2))]
    for ox, oy, col in orn:   # 手前の面にオーナメント（円すいの表面に乗せる）
        y = oy * s
        R = 0.62 if y < 0.75 * s else 0.48 if y < 1.2 * s else 0.33
        base = 0.2 if R == 0.62 else 0.66 if R == 0.48 else 1.1
        rr = R * s * (1 - (y - base * s) / ((2 * {0.62: 0.42, 0.48: 0.36, 0.33: 0.3}[R]) * s)) * 0.96
        oz = math.sqrt(max(rr * rr - (ox * s) ** 2, 0.0))
        b.append(((x + ox * s, y, z + oz), (0.065 * s, 0.065 * s, 0.065 * s), col, 0.0, True, "ball"))
    for k in range(7):        # 電球（らせん）
        a = -1.2 + k * 0.4
        y = (0.35 + k * 0.17) * s
        R = 0.62 if y < 0.75 * s else 0.48 if y < 1.2 * s else 0.33
        base = 0.2 if R == 0.62 else 0.66 if R == 0.48 else 1.1
        rr = R * s * (1 - (y - base * s) / ((2 * {0.62: 0.42, 0.48: 0.36, 0.33: 0.3}[R]) * s)) * 0.98
        b.append(((x + rr * math.sin(a), y, z + rr * math.cos(a)), (0.038 * s,) * 3, (1.0, 0.95, 0.7), 0.0, True, "ball"))
    b += _gift(x - 0.3 * s, 0.1, z + 0.45 * s, col=(0.92, 0.25, 0.25), s=0.8) [:3]
    b += _gift(x + 0.32 * s, 0.1, z + 0.4 * s, col=(0.4, 0.7, 0.55), s=0.8)[:3]
    return b


def _house(x, z, w, h, col=(0.86, 0.72, 0.6)):
    """奥の家：壁・屋根の雪・あかりのついた窓"""
    b = [((x, h / 2, z), (w / 2, h / 2, 0.4), col, 0.02),
         ((x, h + 0.04, z), (w / 2 + 0.06, 0.05, 0.45), (0.97, 0.98, 1.0), 0.04)]
    for wx in (-0.25, 0.25):
        b.append(((x + wx * w, h * 0.62, z + 0.41), (0.12, 0.15, 0.01), (1.0, 0.82, 0.45), 0.0, True))
    return b


def _string_lights(a, b, n=11, sag=0.25, col=(1.0, 0.9, 0.6)):
    """たるんだ電球のひも（光る玉を並べる）"""
    out = []
    for k in range(n):
        u = k / (n - 1)
        p = [a[i] + (b[i] - a[i]) * u for i in range(3)]
        p[1] -= sag * 4 * u * (1 - u)
        out.append((tuple(p), (0.055, 0.055, 0.055), col, 0.0, True, "ball"))
    return out


def _stall(x, z, col):
    """クリスマスマーケットの屋台（台・しま模様の屋根）"""
    return [((x, 0.4, z), (0.5, 0.4, 0.3), (0.8, 0.58, 0.4), 0.02),
            ((x, 1.15, z + 0.1), (0.58, 0.06, 0.42), col, 0.03),
            ((x, 0.86, z + 0.31), (0.4, 0.1, 0.01), (1.0, 0.85, 0.5), 0.0, True)]


def _xmas_look(boxes, **kw):
    base = dict(sun_dir=(0.3, 0.6, 0.75), sun_col=(1.0, 0.9, 0.78), sky_top=(0.08, 0.12, 0.32),
                sky_horizon=(0.45, 0.42, 0.6), fog_col=(0.42, 0.42, 0.6), fog_density=0.03, snow_amount=2500,
                particle_kind="snow", ground_col=(0.93, 0.94, 1.0), ground_amp=0.2, trees=True,
                tree_col=(0.07, 0.18, 0.13), snowy=True, outline=True, toon=0.65, wind=0.15, stars=0.6,
                ambience="quiet", boxes=tuple(boxes))
    base.update(kw)
    return Look(**base)


XMAS_TREE = _xmas_look(_xtree(0.0, -1.0, 1.25) + _house(-3.0, -4.6, 1.6, 1.5) + _house(3.1, -4.8, 1.6, 1.8, (0.8, 0.66, 0.62)))
XMAS_MARKET = _xmas_look(_stall(-1.55, -1.2, (0.85, 0.2, 0.22)) + _stall(1.6, -1.3, (0.22, 0.55, 0.35))
                         + _string_lights((-2.0, 1.6, -1.0), (2.0, 1.6, -1.0), 13, sag=0.2)
                         + _string_lights((-2.0, 1.4, -2.4), (2.0, 1.4, -2.4), 11, sag=0.2, col=(1.0, 0.75, 0.5))
                         + _house(-0.2, -4.0, 2.6, 1.7))
XMAS_PINK = _room_look((1.0, 0.84, 0.88), [])
XMAS_BENCH = _xmas_look([((0.0, 0.3, 0.0), (0.72, 0.03, 0.2), (0.6, 0.4, 0.25), 0.015),            # 座面
                         ((0.0, 0.62, -0.19), (0.72, 0.13, 0.025), (0.6, 0.4, 0.25), 0.015),       # 背もたれ
                         ((-0.62, 0.15, 0.0), (0.03, 0.15, 0.18), (0.25, 0.25, 0.28), 0.01),
                         ((0.62, 0.15, 0.0), (0.03, 0.15, 0.18), (0.25, 0.25, 0.28), 0.01)]
                        + _string_lights((-2.2, 1.35, -1.6), (0.6, 1.45, -2.0), 10, sag=0.15)
                        + _xtree(2.0, -2.2, 0.85)[:5], snow_amount=1800)


def _xr(**kw):
    p = kw.pop("props", ())
    return renren(pose="stand", props=("scarf_red",) + tuple(p), **kw)


def _xa(**kw):
    p = kw.pop("props", ())
    return aiai(props=("scarf", "earmuffs") + tuple(p), **kw)


def _x1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.0, e), 1.1, lerp(3.7, 3.4, e)), target=(0.0, 0.88, -0.4), fov=44)


def _x1_char(u):
    t = u * 191 / FPS
    wave = 0.05 * math.sin(t * 9)
    talk = t < 3.6
    r = _xr(x=-0.62, z=0.25, yaw=0.3, expression="happy" if talk else "normal", mouth_open=0.6 if talk else 0.3,
            blink=_blink(t, 3.2), tail_wag=0.6 * math.sin(t * 7),
            hands=(None, (-0.6 + wave, 0.98, 0.12) if t < 4.5 else None))
    a = _xa(x=0.62, z=0.25, yaw=-0.3, expression="normal" if t < 6.5 else "happy", eye_size=1.12, look_up=0.25,
            blush=0.4, mouth_open=0.4, blink=_blink(t, 2.9, 0.7), head_tilt=0.08 * math.sin(t * 1.3),
            hands=((0.09, 0.52, 0.28), (-0.09, 0.52, 0.28)))
    return [r, a]


def _x2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.1, 0.05, e), 1.0, lerp(3.0, 2.75, e)), target=(0.0, 0.72, -0.2), fov=42)


def _x2_char(u):
    t = u * 191 / FPS
    give = key(t, [(0, 0.0), (1.0, 1.0)])
    r = _xr(x=-0.42, z=0.15, yaw=0.35, props=("cocoa",), expression="normal" if t < 0.5 else "happy",
            mouth_open=0.5, blink=_blink(t, 3.0), tail_wag=0.5 * math.sin(t * 6),
            hands=((lerp(0.22, 0.34, give), lerp(0.4, 0.5, give), lerp(0.25, 0.38, give)), (-0.2, 0.38, 0.28)))
    happy = t > 3.6
    a = _xa(x=0.46, z=0.15, yaw=-0.35, expression="happy" if happy else "normal", eye_size=1.08,
            blush=lerp(0.4, 0.7, smooth(min(max((t - 3.6) / 1.0, 0), 1))), mouth_open=0.5,
            blink=_blink(t, 2.8, 0.5), head_tilt=0.1 * math.sin(t * 1.4),
            hands=((0.13, 0.62, 0.2), (-0.13, 0.62, 0.2)) if happy else ((0.09, 0.5, 0.3), (-0.09, 0.5, 0.3)))
    return [r, a]


def _x3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.05, e), 0.95, lerp(2.6, 2.35, e)), target=(0.0, 0.66, 0.0), fov=40)


def _x3_char(u):
    t = u * 191 / FPS
    held = t > 3.6
    r = _xr(x=-0.36, z=0.0, yaw=0.25, blush=0.85, mouth_open=0.3, expression="normal" if not held else "happy",
            head_turn=-0.25 if not held else 0.0, blink=_blink(t, 3.4), tail_wag=0.3 + 0.7 * held * math.sin(t * 7))
    a = _xa(x=0.36, z=0.0, yaw=-0.25, blush=0.6 if not held else 0.9, mouth_open=0.5,
            expression="normal" if t < 4.6 else "happy", eye_size=1.15 if 3.6 < t < 4.6 else 1.0,
            blink=_blink(t, 2.8, 0.4), head_tilt=0.12 * held, hands=(None, (-0.09, 0.55, 0.28)))
    if held:
        return hold_hands(r, a, y=0.4)
    r.hands = ((0.3, 0.38, 0.3), None)      # 手をそっと差し出す
    return [r, a]


def _x4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.0, e), 1.0, lerp(3.0, 2.65, e)), target=(0.0, 0.66, 0.0), fov=40)


def _x4_char(u):
    t = u * 239 / FPS
    r = renren(x=-0.36, z=0.02, yaw=0.12, pose="sit", bob=0.31, props=("scarf_red", "gift"), arm_raise=1.0,
               expression="happy", blush=0.6, mouth_open=0.5, tail_wag=0.6 * math.sin(t * 6),
               hands=((0.06, 0.42, 0.3), (-0.12, 0.42, 0.3)))
    a = _xa(x=0.36, z=0.02, yaw=-0.12, pose="sit", bob=0.31, props=("gift_red",), arm_raise=1.0,
            expression="happy", blush=0.7, mouth_open=0.5, head_tilt=0.14 + 0.04 * math.sin(t * 1.2),
            hands=((0.1, 0.42, 0.28), (-0.06, 0.42, 0.28)))
    return [r, a]


XMAS_SHOTS = [
    Shot("1_meet", 192, _x1_cam, _x1_char, XMAS_TREE, music="snow", sfx=[(0.3, "twinkle", 0.5)], lines=[
        Line(None, "待ち合わせ@r", 0.0, 8.0, style="caption"),
        Line("renren", "あいあい、お待たせ！ ツリー すごく 綺麗だね！", 0.3, 3.6),
        Line("aiai", "れんれんくん！ わぁ、キラキラ してる……！", 3.9, 7.8),
        Line("aiai", "", 3.9, 8.0, style="sparkle"),
    ]),
    Shot("2_cocoa", 192, _x2_cam, _x2_char, XMAS_MARKET, music="romance", lines=[
        Line(None, "イルミネーションの 中を 歩いて@r", 0.0, 3.5, style="caption"),
        Line("renren", "はい、あったかい ココアだよ！", 0.3, 3.4),
        Line("aiai", "わぁ、ありがとう！ 体 ぽかぽかに なるね♪", 3.6, 7.8),
        Line("aiai", "", 3.6, 8.0, style="glow"), Line("aiai", "", 0.5, 8.0, style="breath"),
    ]),
    Shot("3_hands", 192, _x3_cam, _x3_char, XMAS_PINK, lines=[
        Line(None, "ぎゅっと 手をつないで@r", 0.0, 8.0, style="caption"),
        Line(None, "pink", 0.0, 8.0, style="warm"),
        Line("renren", "……手、つなごう？ あったまるよ", 0.3, 3.4),
        Line("aiai", "えっ……（ぎゅっ） うん、あったかいね……！", 3.7, 7.8),
        Line("renren", "", 4.2, 8.0, style="hearts"), Line("aiai", "", 4.6, 8.0, style="hearts"),
    ]),
    Shot("4_gift", 240, _x4_cam, _x4_char, XMAS_BENCH, music="snow", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line("renren", "あいあい、メリークリスマス！ いつも ありがとう", 0.3, 3.6),
        Line("aiai", "メリークリスマス！ これからも ずっと 一緒だよ♪", 3.8, 7.0),
        Line("renren", "", 4.0, 10.0, style="hearts"), Line("aiai", "", 4.2, 10.0, style="hearts"),
        Line("narrator", "世界で いちばん 幸せな クリスマス。", 7.0, 10.0, style="subtitle"),
    ]),
]

# ---------------------------------------------------------------- 四コマ「聖夜の勇気（れんれんくんの作戦）」
# 夕方の学校の廊下。カードを握って緊張 → あいあいが来てビクッ → 単語を連発して誘う → 「喜んで！」で腰が抜ける

HALL_WALL = (0.96, 0.87, 0.74)


def _hall(sky=((0.97, 0.48, 0.38), (1.0, 0.7, 0.38)), board=True):
    """廊下の奥の壁：夕焼けの窓・窓わく・柱・掲示板"""
    z = -1.13
    top, low = sky
    b = []
    for x0 in (-1.9, -0.55, 0.8, 2.15):
        b += [((x0, 1.42, z), (0.55, 0.32, 0.02), top, 0.0, True),
              ((x0, 0.9, z), (0.55, 0.22, 0.02), low, 0.0, True),
              ((x0, 1.12, z + 0.03), (0.56, 0.018, 0.02), (0.9, 0.86, 0.8), 0.004),   # 横のさん
              ((x0, 1.12, z + 0.03), (0.018, 0.56, 0.02), (0.9, 0.86, 0.8), 0.004),   # たてのさん
              ((x0, 0.64, z + 0.05), (0.6, 0.03, 0.06), (0.9, 0.85, 0.78), 0.006)]    # 窓のふち
    for x0 in (-1.22, 0.12, 1.47):   # 窓の間の柱
        b.append(((x0, 1.4, z + 0.12), (0.1, 1.4, 0.1), (0.93, 0.84, 0.72), 0.01))
    b.append(((0.0, 2.15, z + 0.1), (4.0, 0.25, 0.08), (0.94, 0.86, 0.75), 0.0))       # 窓の上の壁
    b.append(((0.0, 0.02, 0.0), (4.0, 0.02, 2.0), (0.82, 0.7, 0.56), 0.0))             # 廊下の床
    if board:
        b += [((-2.6, 1.25, z + 0.06), (0.4, 0.3, 0.02), (0.35, 0.5, 0.38), 0.01),
              ((-2.65, 1.3, z + 0.085), (0.12, 0.09, 0.005), (0.97, 0.95, 0.9), 0.0)]
    return tuple(b)


def _hall_look(**kw):
    lk = _room_look(HALL_WALL, _hall(**kw))
    lk.sun_dir = (-0.6, 0.45, 0.65)
    lk.sun_col = (1.25, 1.05, 0.85)
    return lk


HALL = _hall_look()
HALL_NIGHT = _hall_look(sky=((0.45, 0.4, 0.72), (0.92, 0.58, 0.55)))


def _sr(**kw):
    p = kw.pop("props", ())
    return renren(pose=kw.pop("pose", "stand"), props=("scarf_cream",) + tuple(p), **kw)


def _sa(**kw):
    p = kw.pop("props", ())
    return aiai(props=("scarf",) + tuple(p), **kw)


CARD_HANDS = ((0.08, 0.55, 0.3), (-0.08, 0.55, 0.3))


def _s1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.25, 0.1, e), 1.05, lerp(2.4, 2.1, e)), target=(-0.1, 0.72, -0.2), fov=40)


def _s1_char(u):
    t = u * 191 / FPS
    beat = abs(math.sin(t * 4.2)) ** 8   # ドクン
    r = _sr(x=-0.1, z=0.1, yaw=0.15, props=("card",), expression="normal", blink=0.28 if t < 6.0 else 1.0,
            blush=0.75, mouth_open=0.05, ear_droop=0.15, head_tilt=-0.05, hands=CARD_HANDS, tail_wag=0.0)
    r.squash = 1 + 0.025 * beat
    return [r]


def _s2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.3, 0.45, e), 1.05, lerp(3.5, 3.3, e)), target=(0.3, 0.72, -0.2), fov=42)


def _s2_char(u):
    t = u * 191 / FPS
    jump = key(t, [(0.15, 0.0), (0.35, 1.0), (0.9, 0.3)])
    r = _sr(x=-0.55, z=0.2, yaw=key(t, [(0, 0.1), (0.5, 0.55)]), props=("card",), eye_size=lerp(1.0, 1.3, min(jump * 2, 1)),
            blush=0.8, mouth_open=lerp(0.1, 1.0, min(jump * 2, 1)), ear_droop=0.0,
            hands=((0.1, lerp(0.55, 0.7, jump), 0.3), (-0.1, lerp(0.55, 0.7, jump), 0.3)), tail_wag=0.0)
    r.bob = 0.06 * jump
    if t < 2.6:   # 右からとことこ歩いてくる
        st = biped_walk(t)
        ax = lerp(2.0, 0.95, smooth(t / 2.6))
    else:
        st = dict(pose="stand", head_tilt=0.12)
        ax = 0.95
    st.pop("pose", None)
    a = _sa(x=ax, z=0.1, yaw=-0.75, expression="happy", mouth_open=0.5, blush=0.4, blink=_blink(t, 3.0),
            hands=((0.28, 0.42, 0.1), (-0.28, 0.42, 0.1)) if t < 2.6 else ((0.25, 0.62, 0.15), (-0.12, 0.4, 0.2)), **st)
    return [r, a]


def _s3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.0, e), 1.05, lerp(3.3, 2.9, e)), target=(0.0, 0.7, -0.2), fov=42)


def _s3_char(u):
    t = u * 239 / FPS
    rush = t < 5.6
    shake = 0.02 * math.sin(t * 40)
    r = _sr(x=0.5 + shake, z=0.15, yaw=-0.55, eye_size=1.25 if rush else 1.1, blush=0.9,
            mouth_open=0.6 + 0.4 * abs(math.sin(t * 11)), ear_droop=0.0, head_tilt=0.05 * math.sin(t * 13),
            hands=((0.2, 0.45, 0.2), (-0.2, 0.45, 0.2)) if rush else ((0.12, 0.6, 0.35), (-0.12, 0.6, 0.35)),
            tail_wag=0.0)
    r.squash = 1.02
    a = _sa(x=-0.55, z=0.15, yaw=0.55, expression="normal", eye_size=1.15 + 0.1 * (not rush), blush=0.35,
            mouth_open=0.45, blink=_blink(t, 3.4), head_tilt=0.1 if rush else 0.18,
            hands=((0.06, 0.72, 0.3), (-0.12, 0.42, 0.2)))   # 口もとに手
    return [r, a]


def _s4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.2, 0.3, e), 1.0, lerp(2.7, 2.45, e)), target=(-0.15, 0.68, -0.3), fov=44)


def _s4_char(u):
    t = u * 287 / FPS
    a = _sa(x=0.45, z=0.6, yaw=-0.25, expression="happy" if t > 2.0 else "normal", blush=0.6, mouth_open=0.5,
            blink=_blink(t, 3.0), head_tilt=0.12 * math.sin(t * 1.2),
            hands=((0.08, 0.68, 0.28), (-0.15, 0.4, 0.2)))
    melt = key(t, [(5.5, 0.0), (6.5, 1.0)])
    r = _sr(pose="sit", x=-0.75, z=-0.45, yaw=0.35, expression="happy", blush=0.9, mouth_open=0.55,
            ear_droop=0.3, lean=lerp(0.0, -0.25, melt), head_tilt=0.15, tail_wag=0.8 * math.sin(t * 6),
            hands=((0.35, 0.18, 0.15), (-0.35, 0.18, 0.15)))
    return [a, r]


SEIYA_SHOTS = [
    Shot("1_dokun", 192, _s1_cam, _s1_char, HALL, music="flustered", sfx=[(0.3, "heartbeat", 0.6)], lines=[
        Line(None, "緊張のピーク", 0.0, 8.0, style="caption"),
        Line(None, "ドクン…@0.13,0.42", 0.2, 8.0, style="onoma"), Line(None, "ドクン…@0.16,0.7", 1.2, 8.0, style="onoma"),
        Line("renren", "", 0.0, 8.0, style="sweat"), Line("renren", "", 0.3, 8.0, style="breath"),
        Line("renren", "（よし、言うぞ……！ 『今度の クリスマス、一緒に 過ごしませんか』 ……シンプルに、男らしく……！）", 0.4, 7.6, style="think"),
    ]),
    Shot("2_biku", 192, _s2_cam, _s2_char, HALL, music="mischief", sfx=[(0.3, "shock", 0.7)], lines=[
        Line(None, "想定外の ハプニング", 0.0, 8.0, style="caption"),
        Line(None, "ビクッ@0.17,0.33", 0.25, 3.0, style="onoma"),
        Line("renren", "", 0.25, 2.0, style="surprise"), Line("renren", "", 0.3, 8.0, style="sweat"),
        Line("renren", "わっ！！", 0.3, 1.6),
        Line("aiai", "", 2.0, 8.0, style="sparkle"),
        Line("aiai", "あ、れんれんくん！ ちょうど よかった、今 帰るところ？", 2.0, 7.8),
    ]),
    Shot("3_gachi", 240, _s3_cam, _s3_char, HALL, music="flustered", sfx=[(0.3, "whoosh", 0.5)], lines=[
        Line(None, "暴走する 緊張感", 0.0, 10.0, style="caption"),
        Line(None, "ガチガチガチ…@0.84,0.45", 0.2, 10.0, style="onoma"),
        Line("renren", "", 0.0, 10.0, style="shiver"), Line("renren", "", 0.0, 10.0, style="sweat"),
        Line("aiai", "", 0.6, 2.0, style="surprise"),
        Line("renren", "あ、あいあいさん！ クリスマス！ サンタ！ チキン！ イルミネーション！", 0.3, 5.4, voice="びくびく"),
        Line("renren", "……と、とにかく 24日、僕と デートしてくださいっ！！", 5.6, 9.8),
    ]),
    Shot("4_present", 288, _s4_cam, _s4_char, HALL_NIGHT, music="romance", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "最高の クリスマスプレゼント", 0.0, 12.0, style="caption"),
        Line("aiai", "", 0.0, 12.0, style="sparkle"),
        Line("aiai", "……ふふっ、単語が いっぱい。 ……うん、喜んで！ 私も 誘おうと 思ってたんだ", 0.3, 6.0),
        Line("renren", "", 5.6, 12.0, style="hearts"),
        Line("renren", "（サンタさん…… もう プレゼントは 十分です……！）", 6.4, 11.8, style="think"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「聖夜の賑やかクリスマスデート」（4人）
# ツリーの前のベンチでいい雰囲気 → ララがケーキを持って乱入 → ツンデレ → 4人でケーキ

def _xbench(cx=0.0, half=0.72, z=0.0):
    wood, leg = (0.6, 0.4, 0.25), (0.25, 0.25, 0.28)
    return [((cx, 0.3, z), (half, 0.03, 0.2), wood, 0.015),
            ((cx, 0.62, z - 0.19), (half, 0.13, 0.025), wood, 0.015),
            ((cx - half + 0.1, 0.15, z), (0.03, 0.15, 0.18), leg, 0.01),
            ((cx + half - 0.1, 0.15, z), (0.03, 0.15, 0.18), leg, 0.01)]


NIGI_TREE = _xmas_look(_xbench() + _xtree(0.0, -2.4, 2.1) + _house(-3.2, -4.8, 1.6, 1.5)
                       + _string_lights((-2.6, 1.3, -2.2), (-1.0, 1.45, -2.0), 8, sag=0.12), snow_amount=1500, toon=1.0)
NIGI_PARK = _xmas_look(_xbench(-1.0) + _xtree(-1.9, -2.6, 1.7) + _xtree(2.4, -2.6, 0.8)[:5]
                       + _string_lights((-0.6, 1.5, -2.2), (2.2, 1.4, -2.4), 10, sag=0.15), snow_amount=1500, toon=1.0)
NIGI_PINK = _room_look((1.0, 0.85, 0.86), _xbench(-0.95, 0.65) + _xbench(1.25, 0.45)
                       + [((0.0, 2.0, -1.1), (9.0, 3.0, 0.02), (1.0, 0.85, 0.86), 0.0)])
NIGI_PINK.toon = 1.0
NIGI_ALL = _xmas_look(_xbench(0.0, 1.75) + _xtree(0.0, -2.6, 2.3)
                      + _string_lights((-2.6, 1.3, -2.2), (2.6, 1.3, -2.2), 14, sag=0.2), snow_amount=1500, toon=1.0)

SEAT = 0.31


def _nr(**kw):
    p = kw.pop("props", ())
    return renren(pose="sit", bob=SEAT, props=("scarf_cream",) + tuple(p), **kw)


def _na(**kw):
    p = kw.pop("props", ())
    return aiai(pose="sit", bob=SEAT, props=("scarf",) + tuple(p), **kw)


def _n1_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.1, 0.0, e), 1.25, lerp(4.0, 3.6, e)), target=(0.0, 1.15, -0.6), fov=46)


def _n1_char(u):
    t = u * 191 / FPS
    sway = 0.04 * math.sin(t * 1.3)
    r = _nr(x=-0.42, yaw=0.15, blink=0.0, expression="happy", blush=0.6, mouth_open=0.35 if t < 3.6 else 0.15,
            head_tilt=-0.08 + sway, tail_wag=0.4 * math.sin(t * 4), hands=((0.08, 0.36, 0.28), (-0.08, 0.36, 0.28)))
    a = _na(x=0.42, yaw=-0.15, blink=0.0, expression="happy", blush=0.7, mouth_open=0.3 if t > 3.8 else 0.1,
            head_tilt=0.12 + sway, hands=((0.07, 0.38, 0.26), (-0.07, 0.38, 0.26)))
    return [r, a]


def _n2_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.2, 0.1, e), 1.2, lerp(4.8, 4.5, e)), target=(0.0, 0.85, -0.4), fov=48)


def _n2_char(u):
    t = u * 191 / FPS
    shock = key(t, [(0.3, 0.0), (0.6, 1.0)])
    r = _nr(x=-1.35, yaw=0.45, eye_size=lerp(1.0, 1.25, shock), blush=0.4, mouth_open=lerp(0.2, 0.9, shock),
            ear_droop=0.0, hands=((0.1, 0.42, 0.3), (-0.1, 0.42, 0.3)), tail_wag=0.0)
    a = _na(x=-0.65, yaw=0.45, eye_size=lerp(1.0, 1.2, shock), blush=0.4, mouth_open=lerp(0.1, 0.6, shock),
            hands=((0.07, 0.6, 0.28), (-0.07, 0.6, 0.28)))
    if t < 1.2:   # ララが小走りで入ってくる
        st = biped_walk(t, hz=2.2)
        lx = lerp(1.2, 0.45, smooth(t / 1.2))
    else:
        st = dict(pose="stand", head_tilt=0.0)
        lx = 0.45
    st.pop("pose", None)
    la = lala(pose="stand", x=lx, z=0.35, yaw=-0.55, expression="normal", eye_size=1.05, blush=0.4,
              mouth_open=0.8, props=("cake",), hands=((0.12, 0.42, 0.28), (-0.3, 0.62, 0.32)), **st)
    k = kokoron(x=1.45, z=0.2, yaw=-0.4, expression="happy", blush=0.5, props=("mug",), bob=0.02 * math.sin(t * 5))
    return [r, a, la, k]


def _n3_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.1, e), 1.1, lerp(4.6, 4.3, e)), target=(0.15, 0.75, -0.2), fov=46)


def _n3_char(u):
    t = u * 239 / FPS
    r = _nr(x=-1.25, z=0.05, yaw=0.4, expression="normal", blush=0.3, mouth_open=0.5, blink=_blink(t, 3.1),
            tail_wag=0.6 * math.sin(t * 6), hands=((0.08, 0.38, 0.28), (-0.08, 0.38, 0.28)))
    a = _na(x=-0.6, z=0.05, yaw=0.35, expression="normal", blush=0.4, mouth_open=0.5, blink=_blink(t, 2.8, 0.6),
            head_tilt=0.12, hands=((0.07, 0.48, 0.28), (-0.07, 0.48, 0.28)))
    turn = key(t, [(0.0, 0.0), (0.6, -0.45)])
    la = lala(pose="stand", x=0.35, z=0.35, yaw=-0.15, head_turn=turn, expression="normal", blush=0.85,
              mouth_open=0.35, eye_size=0.95, props=("cake",), hands=((0.1, 0.4, 0.3), (-0.1, 0.4, 0.3)))
    k = kokoron(x=1.25, z=0.05, bob=SEAT, yaw=-0.3, expression="happy", blush=0.6, props=("mug",),
                head_tilt=0.08 * math.sin(t * 1.2))
    return [r, a, la, k]


def _n4_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.1, 0.05, e), 1.3, lerp(5.2, 4.9, e)), target=(0.0, 1.05, -0.6), fov=46)


def _n4_char(u):
    t = u * 287 / FPS
    bounce = 0.01 * math.sin(t * 6)
    r = _nr(x=-1.25, yaw=0.12, expression="happy", blush=0.5, mouth_open=0.6, props=("cake",),
            tail_wag=0.7 * math.sin(t * 6), hands=((0.08, 0.34, 0.3), (-0.12, 0.34, 0.3)))
    a = _na(x=-0.42, yaw=0.05, expression="happy", blush=0.6, mouth_open=0.4, props=("cocoa",),
            head_tilt=0.08, hands=((0.06, 0.4, 0.28), (-0.06, 0.4, 0.28)))
    la = lala(x=0.42, z=0.0, bob=SEAT, yaw=-0.05, expression="happy", blush=0.7, mouth_open=0.5, props=("cocoa",),
              hands=((0.06, 0.4, 0.28), (-0.06, 0.4, 0.28)), tail_wag=0.5 * math.sin(t * 3))
    k = kokoron(x=1.25, bob=SEAT + bounce, yaw=-0.12, expression="happy", blush=0.6, props=("mug",))
    return [r, a, la, k]


NIGI_SHOTS = [
    Shot("1_romance", 192, _n1_cam, _n1_char, NIGI_TREE, music="romance", lines=[
        Line(None, "いい雰囲気の ふたり……。@r", 0.0, 8.0, style="caption"),
        Line("renren", "", 0.3, 8.0, style="hearts"), Line("aiai", "", 0.5, 8.0, style="hearts"),
        Line("renren", "あいあい、今日は 特別だね…", 0.4, 3.6),
        Line("aiai", "うん、れんれんくん……♡", 3.8, 7.6),
    ]),
    Shot("2_ranyu", 192, _n2_cam, _n2_char, NIGI_PARK, music="mischief", sfx=[(0.3, "shock", 0.7)], lines=[
        Line(None, "突然の 乱入!?@r", 0.0, 8.0, style="caption"),
        Line(None, "", 0.2, 2.4, style="burst"),
        Line(None, "バッ!@0.62,0.2", 0.2, 2.6, style="onoma"),
        Line("renren", "", 0.3, 2.0, style="surprise"), Line("aiai", "", 0.4, 8.0, style="sweat"),
        Line("renren", "ええっ!?", 0.5, 1.8),
        Line("lala", "ちょっと！ ふたりだけで 盛り上がるなんて ずるいわよ！", 2.0, 5.4),
        Line("kokoron", "わぁ、みんな 揃って 嬉しいねぇ〜", 5.6, 7.9),
    ]),
    Shot("3_tsundere", 240, _n3_cam, _n3_char, NIGI_PINK, music="flustered", lines=[
        Line(None, "ツンデレな ララちゃん@r", 0.0, 10.0, style="caption"),
        Line(None, "pink", 0.0, 10.0, style="warm"),
        Line(None, "ぷいっ@0.63,0.62", 0.5, 3.0, style="onoma"),
        Line("lala", "べ、別に 寂しかったわけじゃ ないんだから！ ケーキ 余っただけよ！", 0.4, 6.0),
        Line("kokoron", "ほっこり するねぇ〜", 6.3, 9.8),
        Line("kokoron", "", 6.3, 10.0, style="glow"),
    ]),
    Shot("4_party", 288, _n4_cam, _n4_char, NIGI_ALL, music="snow", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "賑やかなのも、悪くない。@r", 0.0, 12.0, style="caption"),
        Line(None, "", 0.0, 12.0, style="sparkle"),
        Line("renren", "みんなで 食べると もっと 美味しいな！", 0.4, 5.0),
        Line("lala", "ふふっ、メリークリスマス♪", 5.4, 9.0),
        Line("lala", "", 5.4, 12.0, style="hearts"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「年末のほっこり魔法」（4人）
# カフェのテラスでしんみり → ララの強がり → こころんの癒しの一言 → 残りの今年を楽しもう

def _cafe_front(z=-1.7, w=5.6, h=2.0):
    """夜のカフェの店先：壁・あかりの窓・入口・ひさし・ランプ"""
    wall, frame = (0.62, 0.46, 0.34), (0.42, 0.28, 0.18)
    b = [((0.6, h / 2, z), (w / 2, h / 2, 0.2), wall, 0.02),
         ((0.6, h + 0.05, z + 0.1), (w / 2 + 0.05, 0.06, 0.32), (0.97, 0.98, 1.0), 0.04),     # 屋根の雪
         ((1.9, 1.55, z + 0.45), (1.3, 0.04, 0.3), (0.78, 0.3, 0.28), 0.02)]                   # ひさし
    for wx in (0.6, 1.5, 2.4):   # あかりの窓
        b += [((wx, 0.95, z + 0.21), (0.36, 0.5, 0.012), (1.0, 0.8, 0.45), 0.0, True),
              ((wx, 0.95, z + 0.23), (0.02, 0.5, 0.012), frame, 0.0),
              ((wx, 0.95, z + 0.23), (0.36, 0.02, 0.012), frame, 0.0)]
    b += [((-0.45, 1.2, z + 0.28), (0.07, 0.1, 0.07), (1.0, 0.85, 0.5), 0.02, True),           # かべのランプ
          ((-0.45, 1.33, z + 0.28), (0.09, 0.02, 0.09), (0.2, 0.18, 0.18), 0.01)]
    return b


def _terrace_table(x, z, cal=False):
    b = [((x, 0.48, z), (0.36, 0.02, 0), (0.62, 0.42, 0.26), 0.012, False, "cyl"),
         ((x, 0.24, z), (0.04, 0.24, 0), (0.25, 0.22, 0.22), 0.01, False, "cyl")]
    if cal:   # 卓上カレンダー（白い紙・赤い数字の列）
        b += [((x + 0.08, 0.6, z + 0.05), (0.13, 0.1, 0.01), (0.98, 0.98, 0.98), 0.005),
              ((x + 0.08, 0.705, z + 0.05), (0.13, 0.012, 0.012), (0.3, 0.3, 0.35), 0.0)]
        for i in range(4):
            b.append(((x + 0.08, 0.66 - i * 0.04, z + 0.062), (0.1, 0.006, 0.002), (0.55, 0.55, 0.6), 0.0))
        b.append(((x + 0.18, 0.54, z + 0.062), (0.015, 0.006, 0.002), (0.9, 0.2, 0.2), 0.0))
    return b


NEN_TERRACE = _xmas_look(_cafe_front() + _xbench(-0.45, 0.42, -0.1) + _xbench(0.75, 0.42, -0.1)
                         + _terrace_table(0.15, 0.55, cal=True)
                         + _string_lights((-1.5, 1.7, -1.3), (2.8, 1.75, -1.3), 12, sag=0.12),
                         snow_amount=1400, toon=1.0)
NEN_PINK = _room_look((1.0, 0.86, 0.8), _xbench(-0.95, 0.65) + _xbench(1.0, 0.65)
                      + [((0.0, 2.0, -1.1), (9.0, 3.0, 0.02), (1.0, 0.86, 0.8), 0.0),
                         ((1.42, SEAT + 0.42, 0.33), (0.075, 0.05, 0.05), (0.62, 0.22, 0.32), 0.03),      # 焼きいも
                         ((1.42, SEAT + 0.47, 0.36), (0.055, 0.025, 0.035), (1.0, 0.82, 0.3), 0.02)])
NEN_PINK.toon = 1.0
NEN_GLOW = _room_look((1.0, 0.88, 0.78), [((0.0, 2.0, -1.1), (9.0, 3.0, 0.02), (1.0, 0.88, 0.78), 0.0)])
NEN_GLOW.toon = 1.0
NEN_NIGHT = _xmas_look(_cafe_front(-2.0) + _string_lights((-2.4, 1.6, -0.9), (2.4, 1.6, -0.9), 14, sag=0.22),
                       snow_amount=1600, toon=1.0)


def _y1_n_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.0, 0.1, e), 1.2, lerp(3.7, 3.35, e)), target=(0.15, 0.9, -0.3), fov=46)


def _y1_n_char(u):
    t = u * 191 / FPS
    r = _nr(x=-0.45, z=-0.1, yaw=0.25, blink=1.0 if t < 3.8 else _blink(t, 2.9), expression="normal",
            ear_droop=0.35, blush=0.3, mouth_open=0.35 + 0.15 * math.sin(t * 7) if t < 3.8 else 0.05,
            hands=((0.12, 0.42, 0.3), (-0.1, 0.4, 0.3)), tail_wag=0.0, head_tilt=-0.05)
    a = _na(x=0.75, z=-0.1, yaw=-0.3, blink=0.35, expression="normal", ear_droop=0.25, blush=0.45,
            mouth_open=0.3 if t > 3.9 else 0.05, head_tilt=0.15,
            hands=((0.1, 0.56, 0.28), (-0.08, 0.4, 0.28)))
    return [r, a]


def _y2_n_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.1, 0.0, e), 1.15, lerp(4.7, 4.4, e)), target=(0.05, 0.8, -0.2), fov=46)


ARMS_CROSS = ((-0.1, 0.44, 0.3), (0.1, 0.46, 0.32))


def _y2_n_char(u):
    t = u * 239 / FPS
    r = _nr(x=-1.25, z=0.0, yaw=0.3, expression="normal", eye_size=1.05, blink=_blink(t, 3.0), mouth_open=0.05,
            hands=((0.1, 0.36, 0.3), (-0.1, 0.36, 0.3)), ear_droop=0.1)
    a = _na(x=-0.62, z=0.0, yaw=0.3, expression="normal", eye_size=1.05, blink=_blink(t, 2.6, 0.5), mouth_open=0.05,
            blush=0.4, hands=((0.07, 0.5, 0.28), (-0.07, 0.5, 0.28)), ear_droop=0.2)
    turn = key(t, [(0.0, 0.0), (0.5, 0.35), (4.8, 0.35), (5.4, 0.0)])
    la = lala(x=0.62, z=0.0, bob=SEAT, yaw=-0.25, head_turn=turn, expression="normal", blush=0.8,
              mouth_open=0.35 + 0.2 * math.sin(t * 8), eye_size=0.95, hands=ARMS_CROSS, tail_wag=0.3 * math.sin(t * 2))
    k = kokoron(x=1.42, z=0.0, bob=SEAT + 0.008 * math.sin(t * 9), yaw=-0.1, expression="happy", blush=0.5,
                mouth_open=0.2 + 0.2 * abs(math.sin(t * 5)))
    return [r, a, la, k]


def _y3_n_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(0.15, 0.05, e), 1.05, lerp(3.7, 3.4, e)), target=(0.0, 0.75, -0.2), fov=44)


def _y3_n_char(u):
    t = u * 287 / FPS
    k = kokoron(x=0.7, z=0.35, yaw=-0.2, expression="happy", blush=0.7, props=("mug",),
                mouth_open=0.35 + 0.2 * math.sin(t * 6) if t > 2.0 else 0.05, head_tilt=0.06 * math.sin(t * 1.3))
    turn = key(t, [(0.0, 0.0), (1.2, 0.25)])
    r = renren(pose="stand", x=-1.45, z=-0.4, yaw=0.45, expression="normal", eye_size=1.1, mouth_open=0.25,
               props=("scarf_cream",), hands=((0.1, 0.36, 0.28), (-0.1, 0.36, 0.28)), ear_droop=0.0)
    a = aiai(pose="stand", x=-0.88, z=-0.55, yaw=0.4, expression="happy" if t > 6 else "normal", blush=0.5,
             props=("scarf",), hands=((0.07, 0.48, 0.26), (-0.07, 0.48, 0.26)))
    la = lala(pose="stand", x=-0.32, z=-0.65, yaw=0.3, head_turn=turn, expression="normal", blush=0.8,
              eye_size=0.95, hands=ARMS_CROSS)
    return [r, a, la, k]


def _y4_n_cam(u):
    e = smooth(u)
    return Camera(pos=(lerp(-0.05, 0.05, e), 1.2, lerp(4.4, 4.1, e)), target=(0.0, 0.85, -0.3), fov=46)


def _y4_n_char(u):
    t = u * 287 / FPS
    pump = 0.06 * abs(math.sin(t * 5)) if t < 4.5 else 0.0
    r = renren(pose="stand", x=-1.2, yaw=0.25, expression="happy", blink=0.0, blush=0.5,
               mouth_open=0.5 + 0.25 * math.sin(t * 7) if t < 4.5 else 0.4, props=("scarf_cream",),
               hands=((0.14, 0.62 + pump, 0.28), (-0.12, 0.45 + pump, 0.3)), tail_wag=0.8 * math.sin(t * 7),
               bob=0.015 * abs(math.sin(t * 5)))
    a = aiai(pose="stand", x=-0.4, yaw=0.08, expression="happy", blink=0.0, blush=0.6, props=("scarf", "cocoa"),
             mouth_open=0.5 if 4.6 < t < 6.0 else 0.25, hands=((0.06, 0.42, 0.28), (-0.06, 0.42, 0.28)),
             head_tilt=0.06 * math.sin(t * 2))
    la = lala(pose="stand", x=0.4, yaw=-0.08, expression="happy", blink=0.0, blush=0.6, props=("cocoa",),
              mouth_open=0.45 if t > 6.0 else 0.2, hands=((0.06, 0.42, 0.28), (-0.06, 0.42, 0.28)),
              tail_wag=0.5 * math.sin(t * 3))
    k = kokoron(x=1.15, z=0.15, yaw=-0.25, expression="happy", blush=0.6, props=("mug",),
                bob=0.015 * abs(math.sin(t * 4)))
    return [r, a, la, k]


NEN_SHOTS = [
    Shot("1_shinmiri", 192, _y1_n_cam, _y1_n_char, NEN_TERRACE, music="rain", lines=[
        Line(None, "今年も あと わずか……。@r", 0.0, 8.0, style="caption"),
        Line("renren", "", 0.3, 3.6, style="breath"),
        Line("renren", "はぁ〜、今年も もう 終わりかぁ……。 なんだか あっという間だったな", 0.3, 4.0),
        Line("aiai", "楽しいことが いっぱい あったから、 ちょっと 寂しいね……。", 4.2, 7.8),
    ]),
    Shot("2_tsuyogari", 240, _y2_n_cam, _y2_n_char, NEN_PINK, music="flustered", lines=[
        Line(None, "ララちゃんの 強がり@r", 0.0, 10.0, style="caption"),
        Line(None, "pink", 0.0, 10.0, style="warm"),
        Line(None, "もぐもぐ…@0.86,0.42", 0.4, 9.8, style="onoma"),
        Line("lala", "べ、別に 私は 寂しくなんか ないわよ！", 0.4, 4.4),
        Line("lala", "……ただ、来年まで 少し 退屈な だけ なんだから！", 4.8, 9.6),
    ]),
    Shot("3_iyashi", 288, _y3_n_cam, _y3_n_char, NEN_GLOW, music="healing", sfx=[(0.3, "twinkle", 0.5)], lines=[
        Line(None, "こころんくんの 癒しの 一言", 0.0, 12.0, style="caption"),
        Line(None, "", 0.0, 12.0, style="sparkle"),
        Line(None, "ズズッ…@0.5,0.55", 0.3, 2.2, style="onoma"),
        Line(None, "ほっこり@0.9,0.5", 1.6, 12.0, style="onoma"),
        Line("kokoron", "", 0.0, 12.0, style="glow"),
        Line("kokoron", "", 0.3, 2.2, style="breath"),
        Line("renren", "", 1.0, 2.6, style="surprise"),
        Line("kokoron", "だって まだ「今年も ありがとう」って 笑い合える日が、 あと 数日も 残ってるねぇ〜。 とっても 贅沢だねぇ〜。", 2.2, 11.6),
    ]),
    Shot("4_tanoshimo", 288, _y4_n_cam, _y4_n_char, NEN_NIGHT, music="sunny", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "残りわずかの 今年を 全力で 楽しもう！@r", 0.0, 12.0, style="caption"),
        Line(None, "", 0.0, 12.0, style="sparkle"),
        Line("renren", "確かに！ 最後まで 最高に 楽しもうぜ！", 0.3, 4.4),
        Line("aiai", "うんっ！", 4.6, 5.9),
        Line("lala", "しょうが ないわね♪", 6.1, 8.4),
        Line("narrator", "残りわずかな 今年、 思いっきり 楽しもう！", 8.6, 11.8, style="subtitle"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「こたつでドキドキ！年越しカウントダウン」（4人）
# こたつで年越しそば → こころんが眠りかける → カウントダウン → ハッピーニューイヤー

TATAMI = (0.8, 0.84, 0.58)
KZ = 0.2   # こたつの奥行き中心
SIT_Z = KZ - 0.75


KT = 0.42   # こたつの天板の高さ


def _low_kotatsu(cx, cz, hx=1.12, hz=0.5):
    """背の低いこたつ（天板・赤いふとん＋オレンジのチェック・白いふち）"""
    b = [((cx, KT, cz), (hx + 0.04, 0.03, hz + 0.04), WOOD, 0.02),
         ((cx, KT / 2, cz), (hx, KT / 2 - 0.01, hz), KOTA_RED, 0.08),
         ((cx, 0.025, cz), (hx + 0.12, 0.025, hz + 0.12), (0.98, 0.96, 0.92), 0.03)]
    for i in range(6):
        for j in range(2):
            if (i + j) % 2 == 0:
                b.append(((cx - hx + 0.2 + 0.38 * i, KT * 0.68 - 0.16 * j, cz + hz + 0.005), (0.15, 0.07, 0.012), KOTA_ORANGE, 0.01))
    return b


def _bowls(cx, cz, xs):
    """年越しそばのどんぶり（黒いうつわ・そばの色）とみかん"""
    y = KT + 0.03
    b = []
    for x in xs:
        b += [((cx + x, y + 0.05, cz + 0.32), (0.12, 0.055, 0), (0.22, 0.16, 0.14), 0.03, False, "cyl"),
              ((cx + x, y + 0.1, cz + 0.32), (0.1, 0.008, 0), (0.66, 0.56, 0.44), 0.0, False, "cyl"),
              ((cx + x + 0.03, y + 0.112, cz + 0.34), (0.03, 0.01, 0.03), (0.45, 0.7, 0.35), 0.0, False, "ball")]
    b.append(((cx, y + 0.012, cz + 0.05), (0.2, 0.012, 0), (0.75, 0.52, 0.3), 0.01, False, "cyl"))   # みかんのお皿
    for dx, dz, dy in ((-0.07, 0.03, 0.0), (0.07, 0.03, 0.0), (0.0, 0.1, 0.0), (0.0, 0.02, 0.07)):
        b.append(((cx + dx, y + 0.07 + dy, cz + dz), (0.065, 0.055, 0.065), (1.0, 0.58, 0.12), 0.0, False, "ball"))
    for dx in (-0.55, 0.55):
        b.append(((cx + dx, y + 0.06, cz + 0.45), (0.065, 0.055, 0.065), (1.0, 0.58, 0.12), 0.0, False, "ball"))
    return b


def _nye_room(tv=False, newyear=False):
    wall = (1.0, 0.93, 0.8)
    b = list(_sun_window(-1.35, (0.95, 0.66, 0.6), glass=(0.12, 0.16, 0.36)))
    b += [((-1.35, 1.35, -1.105), (0.03, 0.03, 0.01), (1.0, 0.95, 0.6), 0.0, True, "ball"),
          ((-1.6, 1.0, -1.105), (0.02, 0.02, 0.01), (1.0, 0.95, 0.6), 0.0, True, "ball"),
          ((-1.1, 0.8, -1.105), (0.02, 0.02, 0.01), (1.0, 0.95, 0.6), 0.0, True, "ball")]
    for x in (1.15, 1.75):   # しょうじ
        b.append(((x, 1.05, -1.13), (0.28, 0.95, 0.02), (0.98, 0.96, 0.9), 0.0))
        for k in range(1, 4):
            b.append(((x, 0.1 + k * 0.48, -1.1), (0.28, 0.012, 0.01), (0.72, 0.52, 0.32), 0.0))
        b.append(((x, 1.05, -1.1), (0.012, 0.95, 0.01), (0.72, 0.52, 0.32), 0.0))
    if tv:
        b += list(_tv(-1.85))
        if newyear:   # 画面がお正月のはなやかな色に
            b.append(((-1.85, 0.68, -0.95), (0.34, 0.2, 0.005), (1.0, 0.75, 0.55), 0.0, True))
        else:
            b.append(((-1.85, 0.68, -0.95), (0.34, 0.2, 0.005), (0.1, 0.12, 0.18), 0.0))
    b += _low_kotatsu(0.0, KZ) + _bowls(0.0, KZ, (-0.8, -0.27, 0.27, 0.8))
    for x in (-1.32, -0.45, 0.45):   # ざぶとん
        b.append(((x, 0.03, SIT_Z), (0.26, 0.03, 0.24), (0.45, 0.52, 0.72), 0.03))
    lk = _room_look(wall, b)
    lk.ground_col = TATAMI
    lk.toon = 1.0
    return lk


NYE_1 = _nye_room()
NYE_3 = _nye_room(tv=True)
NYE_4 = _nye_room(tv=True, newyear=True)


def _nye_cast(t, r_kw={}, a_kw={}, l_kw={}, k_kw={}):
    r = renren(pose="sit", x=-1.32, z=SIT_Z, yaw=0.15, expression="happy", blush=0.4,
               hands=((0.12, 0.5, 0.3), (-0.12, 0.5, 0.3)), tail_wag=0.5 * math.sin(t * 5))
    a = aiai(pose="sit", x=-0.45, z=SIT_Z, yaw=0.05, expression="happy", blush=0.5,
             hands=((0.07, 0.52, 0.28), (-0.07, 0.52, 0.28)))
    la = lala(pose="sit", x=0.45, z=SIT_Z, yaw=-0.05, expression="happy", blush=0.5, mouth_open=0.3,
              hands=((0.08, 0.5, 0.3), (-0.08, 0.5, 0.3)), tail_wag=0.4 * math.sin(t * 2.5))
    k = kokoron(x=1.55, z=KZ - 0.05, yaw=-0.6, expression="happy", blush=0.5, bob=0.0)
    for c, kw in ((r, r_kw), (a, a_kw), (la, l_kw), (k, k_kw)):
        for key_, v in kw.items():
            setattr(c, key_, v)
    return [r, a, la, k]


def _ny_cam(z0, z1, ty=0.85):
    def cam(u):
        e = smooth(u)
        return Camera(pos=(lerp(0.12, 0.04, e), 1.3, lerp(z0, z1, e) - 0.75), target=(0.05, ty - 0.1, -0.3), fov=46)
    return cam


def _ny1_char(u):
    t = u * 215 / FPS
    talk_r = t < 4.2
    return _nye_cast(t, r_kw=dict(mouth_open=0.4 + 0.25 * math.sin(t * 7) if talk_r else 0.2,
                                  hands=((0.14, 0.72, 0.36), (-0.12, 0.62, 0.36))),
                     a_kw=dict(mouth_open=0.4 + 0.2 * math.sin(t * 6) if not talk_r else 0.1, expression="normal",
                               eye_size=1.08, hands=((0.06, 0.58, 0.28), (-0.06, 0.58, 0.28))),
                     k_kw=dict(head_tilt=0.05 * math.sin(t * 1.5)))


def _ny2_char(u):
    t = u * 263 / FPS
    shake = math.sin(t * 14)
    nod = 0.12 + 0.1 * math.sin(t * 1.6)
    return _nye_cast(t, r_kw=dict(expression="normal", mouth_open=0.3, eye_size=1.1),
                     a_kw=dict(expression="normal", mouth_open=0.3, eye_size=1.1,
                               hands=((0.06, 0.6, 0.28), (-0.06, 0.6, 0.28))),
                     l_kw=dict(expression="normal", x=0.6, yaw=-0.55, eye_size=1.1, mouth_open=0.5 + 0.3 * abs(shake),
                               blush=0.6, hands=((-0.18 + 0.03 * shake, 0.55, 0.38), (-0.32 + 0.03 * shake, 0.58, 0.3))),
                     k_kw=dict(expression="sleepy", blink=1.0, head_tilt=-nod + 0.03 * shake, x=1.48,
                               mouth_open=0.15 if t < 5 else 0.05))


def _ny3_char(u):
    t = u * 239 / FPS
    up = key(t, [(0.0, 0.0), (0.8, 1.0)])
    hop = 0.02 * abs(math.sin(t * 6))
    hr = ((0.3, lerp(0.5, 0.95, up), 0.25), (-0.3, lerp(0.5, 0.95, up), 0.25))
    return _nye_cast(t, r_kw=dict(hands=hr, mouth_open=0.6, bob=hop, blink=0.0),
                     a_kw=dict(hands=((0.2, lerp(0.5, 0.85, up), 0.28), (-0.2, lerp(0.5, 0.85, up), 0.28)),
                               mouth_open=0.6, bob=hop, blink=0.0),
                     l_kw=dict(hands=((0.22, lerp(0.5, 0.8, up), 0.3), (-0.22, lerp(0.5, 0.8, up), 0.3)),
                               mouth_open=0.6, expression="normal", eye_size=1.05),
                     k_kw=dict(expression="happy", mouth_open=0.4 + 0.2 * math.sin(t * 6), bob=hop,
                               hands=((0.35, 0.75, 0.2), (-0.3, 0.6, 0.25))))


def _ny4_char(u):
    t = u * 263 / FPS
    hop = 0.03 * abs(math.sin(t * 7))
    hr = ((0.32, 0.98, 0.25), (-0.32, 0.98, 0.25))
    return _nye_cast(t, r_kw=dict(hands=hr, mouth_open=0.7, bob=hop, blink=0.0, blush=0.6),
                     a_kw=dict(hands=((0.22, 0.9, 0.28), (-0.22, 0.9, 0.28)), mouth_open=0.7, bob=hop, blink=0.0,
                               blush=0.6),
                     l_kw=dict(hands=((0.24, 0.85, 0.3), (-0.24, 0.85, 0.3)), mouth_open=0.7, bob=hop, blink=0.0,
                               blush=0.6),
                     k_kw=dict(hands=((0.4, 0.85, 0.2), (-0.4, 0.85, 0.2)), mouth_open=0.5, bob=hop))


NYE_SHOTS = [
    Shot("1_soba", 216, _ny_cam(4.3, 4.0), _ny1_char, NYE_1, music="kitchen", lines=[
        Line(None, "大晦日、 年越しまで あと5分……。", 0.0, 9.0, style="caption"),
        Line(None, "11:55", 0.0, 9.0, style="clock"),
        Line("renren", "いよいよ 今年も あと 少しだな！", 0.3, 4.2),
        Line("aiai", "なんだか ドキドキ するね♪", 4.5, 8.6),
    ]),
    Shot("2_suima", 264, _ny_cam(4.0, 3.7), _ny2_char, NYE_1, music="mischief", lines=[
        Line(None, "こころんくんの 睡魔ピンチ！", 0.0, 11.0, style="caption"),
        Line(None, "11:58", 0.0, 11.0, style="clock"),
        Line("kokoron", "", 0.2, 11.0, style="zzz"),
        Line("renren", "", 4.6, 11.0, style="sweat"), Line("aiai", "", 4.6, 11.0, style="sweat"),
        Line("kokoron", "ふぁ〜…… こたつ、 ぽかぽかで 極楽だねぇ〜…… すやぁ", 0.3, 4.4),
        Line("lala", "ちょっと こころん！ 今 寝たら 来年に なっちゃうわよ！ 起きなさい！", 4.6, 10.6),
    ]),
    Shot("3_count", 240, _ny_cam(4.2, 3.9, 0.9), _ny3_char, NYE_3, music="march", sfx=[(4.4, "pop", 0.5), (5.4, "pop", 0.5), (6.4, "pop", 0.6)], lines=[
        Line(None, "みんなで カウントダウン！", 0.0, 10.0, style="caption"),
        Line(None, "11:59", 0.0, 10.0, style="clock"),
        Line(None, "23:59:57@0.13,0.3", 0.0, 4.2, style="onoma"),
        Line(None, "", 0.3, 10.0, style="sparkle"),
        Line("kokoron", "おめめ パッチリ だねぇ〜！", 0.3, 4.0),
        Line(None, "3@0.5,0.6", 4.4, 5.3, style="onoma"),
        Line(None, "2@0.5,0.6", 5.4, 6.3, style="onoma"),
        Line(None, "1……!!@0.5,0.6", 6.4, 9.8, style="onoma"),
        Line("narrator", "3、 2、 1……！！", 4.4, 9.6, style="subtitle"),
    ]),
    Shot("4_newyear", 264, _ny_cam(4.4, 4.1, 0.9), _ny4_char, NYE_4, music="sunny", sfx=[(0.2, "pop", 0.9), (0.3, "sparkle", 0.7)], lines=[
        Line(None, "笑顔の ハッピーニューイヤー！", 0.0, 11.0, style="caption"),
        Line(None, "12:00", 0.0, 11.0, style="clock"),
        Line(None, "gold", 0.0, 3.0, style="burst"),
        Line(None, "", 0.0, 11.0, style="sparkle"),
        Line(None, "パーン!@0.7,0.42", 0.1, 3.2, style="onoma"),
        Line(None, "Happy New Year!@0.2,0.3", 3.8, 11.0, style="onoma"),
        Line("renren", "あけまして おめでとう！！", 0.4, 3.6),
        Line("aiai", "今年も よろしくねっ♪", 3.9, 6.6),
        Line("narrator", "新しい 一年の 幕開け！", 7.0, 10.6, style="subtitle"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「晴れ着でわいわい初詣」（4人）
# 神社で待ち合わせ → ララ乱入 → お参り → おみくじ
# 手づくりの感じを出すため：手持ちカメラの小さなゆれ・ばらばらのまばたき・左右非対称のしぐさ・間のあるセリフ

AKA = (0.86, 0.22, 0.18)     # 朱色
STONE = (0.72, 0.72, 0.74)


def _hand_cam(pos, target, fov, t, amt=1.0):
    """手持ちカメラ：周期のそろわない小さなゆれ"""
    dx = amt * (0.012 * math.sin(t * 0.73 + 1.1) + 0.006 * math.sin(t * 1.91))
    dy = amt * (0.008 * math.sin(t * 0.97 + 0.4) + 0.004 * math.sin(t * 2.3 + 2.0))
    return Camera(pos=(pos[0] + dx, pos[1] + dy, pos[2]), target=(target[0] + dx * 0.4, target[1] + dy * 0.4, target[2]), fov=fov)


def _nblink(t, seed):
    """間隔がばらばらのまばたき（_blink と同じ向き）"""
    gaps = (2.7, 4.1, 1.6, 3.4, 5.2, 2.2, 3.8)
    k, acc = seed % len(gaps), -0.3 * seed
    while acc + gaps[k] < t:
        acc += gaps[k]
        k = (k + 1) % len(gaps)
    return 0.0 if t - acc < 0.11 else 1.0


def _torii(x, z, s=1.0):
    h = 2.0 * s
    return [((x - 0.75 * s, h / 2, z), (0.07 * s, h / 2, 0), AKA, 0.01, False, "cyl"),
            ((x + 0.75 * s, h / 2, z), (0.07 * s, h / 2, 0), AKA, 0.01, False, "cyl"),
            ((x, h * 0.82, z), (0.95 * s, 0.05 * s, 0.06 * s), AKA, 0.01),
            ((x, h + 0.04, z), (1.15 * s, 0.07 * s, 0.09 * s), (0.2, 0.18, 0.18), 0.02),
            ((x, h + 0.13, z), (1.18 * s, 0.03 * s, 0.1 * s), (0.96, 0.97, 1.0), 0.02),        # 屋根の雪
            ((x, h * 0.91, z + 0.07 * s), (0.12 * s, 0.09 * s, 0.01), (0.25, 0.22, 0.2), 0.0)]


def _lantern(x, z):
    """石どうろう（雪つき・あかり）"""
    return [((x, 0.05, z), (0.2, 0.05, 0.2), STONE, 0.01),
            ((x, 0.4, z), (0.06, 0.32, 0), STONE, 0.01, False, "cyl"),
            ((x, 0.82, z), (0.14, 0.11, 0.14), STONE, 0.01),
            ((x, 0.82, z + 0.13), (0.07, 0.06, 0.012), (1.0, 0.85, 0.5), 0.0, True),
            ((x, 0.99, z), (0.22, 0.05, 0.22), STONE, 0.02),
            ((x, 1.06, z), (0.2, 0.035, 0.2), (0.97, 0.98, 1.0), 0.03)]


def _shrine(x, z, w=3.0, bell=False, box=False):
    """お社：木の柱・かべ・屋根（雪）・しめなわ・すず・おさいせん箱"""
    wood, dark = (0.66, 0.46, 0.3), (0.32, 0.22, 0.16)
    b = [((x, 0.12, z), (w / 2 + 0.2, 0.12, 0.7), STONE, 0.01),
         ((x, 0.95, z - 0.2), (w / 2, 0.72, 0.4), wood, 0.01),
         ((x, 1.85, z), (w / 2 + 0.45, 0.1, 0.85), dark, 0.03),
         ((x, 2.05, z - 0.1), (w / 2 + 0.2, 0.14, 0.6), dark, 0.03),
         ((x, 2.22, z - 0.1), (w / 2 + 0.25, 0.04, 0.62), (0.97, 0.98, 1.0), 0.04)]
    for px in (-w / 2, -w / 6, w / 6, w / 2):
        b.append(((x + px, 0.95, z + 0.22), (0.06, 0.72, 0), (0.55, 0.36, 0.22), 0.01, False, "cyl"))
    for px in (-w / 3, 0.0, w / 3):   # 格子戸
        b.append(((x + px, 0.95, z + 0.205), (w / 7, 0.55, 0.01), (0.86, 0.76, 0.58), 0.0))
    b.append(((x, 1.55, z + 0.3), (w / 2, 0.04, 0.04), (0.88, 0.8, 0.55), 0.02))   # しめなわ
    for px in (-0.5, 0.0, 0.5):
        b.append(((x + px, 1.42, z + 0.31), (0.04, 0.08, 0.005), (1.0, 1.0, 1.0), 0.0))
    if bell:
        b += [((x, 1.45, z + 0.45), (0.1, 0.09, 0.1), (0.95, 0.75, 0.3), 0.01, False, "ball"),
              ((x, 0.95, z + 0.45), (0.025, 0.45, 0), (0.85, 0.72, 0.5), 0.0, False, "cyl"),
              ((x + 0.04, 0.95, z + 0.46), (0.008, 0.45, 0.008), (0.9, 0.2, 0.2), 0.0)]
    if box:
        b += [((x, 0.3, z + 0.95), (0.6, 0.3, 0.25), (0.55, 0.38, 0.24), 0.02),
              ((x, 0.61, z + 0.95), (0.62, 0.02, 0.27), (0.4, 0.27, 0.17), 0.01)]
        for k in range(6):
            b.append(((x - 0.5 + k * 0.2, 0.625, z + 0.95), (0.03, 0.006, 0.24), (0.25, 0.16, 0.1), 0.0))
    return b


def _sando(z0, z1):
    """石だたみの参道"""
    b = []
    for i in range(int((z1 - z0) / 0.5)):
        z = z0 + 0.25 + i * 0.5
        for j, x in enumerate((-0.42, 0.42) if i % 2 else (-0.6, 0.0, 0.6)):
            w = 0.4 if i % 2 else 0.28
            b.append(((x + (0.02 if j % 2 else -0.015), 0.006, z), (w, 0.006, 0.22), (0.78, 0.78, 0.8), 0.01))
    return b


HATSU_GATE = _snowlook((0.45, 0.66, 0.92), (0.82, 0.89, 0.98), boxes=_torii(0.0, -2.6, 1.3)
                       + _shrine(0.0, -5.2, 3.2) + _lantern(-1.75, -1.0) + _lantern(1.75, -1.0)
                       + _sando(-4.4, 1.0), snow=1200, ambience="quiet")
HATSU_GATE.toon = 1.0
HATSU_GATE.fog_density = 0.012
HATSU_PINK = _room_look((1.0, 0.86, 0.8), [((0.0, 2.0, -1.1), (9.0, 3.0, 0.02), (1.0, 0.86, 0.8), 0.0)])
HATSU_PINK.toon = 1.0
HATSU_PRAY = _snowlook((0.45, 0.66, 0.92), (0.82, 0.89, 0.98), boxes=_shrine(0.0, -2.3, 3.4, bell=True, box=True)
                       + _lantern(2.3, -0.6) + _sando(-0.9, 1.5), snow=1000, ambience="quiet")
HATSU_PRAY.toon = 1.0
HATSU_PRAY.fog_density = 0.012
HATSU_OMI = _snowlook((0.45, 0.66, 0.92), (0.82, 0.89, 0.98), boxes=_shrine(-1.6, -3.2, 2.6) + _torii(2.2, -2.6, 0.8)
                      + _lantern(1.3, -1.6) + _sando(-2.0, 1.2), snow=1000, ambience="quiet")
HATSU_OMI.toon = 1.0
HATSU_OMI.fog_density = 0.012


def _h1_n_cam(u):
    t = u * 215 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.15, 0.0, e), 1.25, lerp(3.4, 3.1, e)), (0.0, 1.15, -0.6), 48, t)


def _h1_n_char(u):
    t = u * 215 / FPS
    talk_r = t < 4.6
    r = renren(pose="stand", x=-0.72, yaw=0.32, props=("scarf_cream",), blush=lerp(0.4, 0.75, min(t / 2, 1)),
               expression="normal", eye_size=1.08, blink=_nblink(t, 1),
               mouth_open=(0.3 + 0.25 * abs(math.sin(t * 6.3))) if talk_r and t > 0.5 else 0.12,
               head_tilt=0.04 * math.sin(t * 0.8) - 0.03, ear_droop=0.0,
               hands=((0.16, 0.4, 0.26), (-0.1, 0.5, 0.32)), tail_wag=0.5 * math.sin(t * 6.1) * min(t / 1.5, 1))
    a = aiai(pose="stand", x=0.72, yaw=-0.3, props=("scarf",), blush=0.6 + 0.2 * (t > 4.6),
             expression="happy" if t > 4.8 else "normal", blink=_nblink(t, 4) if t < 4.8 else 0.0,
             mouth_open=(0.3 + 0.2 * abs(math.sin(t * 5.7))) if t > 5.0 else 0.1,
             head_tilt=0.08 + 0.05 * math.sin(t * 0.9 + 1), hands=((0.08, 0.6, 0.26), (-0.12, 0.42, 0.28)))
    return [r, a]


def _h2_n_cam(u):
    t = u * 263 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.1, 0.0, e), 1.2, lerp(4.6, 4.3, e)), (0.1, 0.85, -0.3), 46, t, 1.3)


def _h2_n_char(u):
    t = u * 263 / FPS
    shock = key(t, [(0.0, 0.0), (0.35, 1.0), (3.0, 1.0), (4.0, 0.4)])
    r = renren(pose="stand", x=-1.3, yaw=0.45, props=("scarf_cream",), expression="normal",
               eye_size=lerp(1.0, 1.22, shock), mouth_open=lerp(0.2, 0.85, shock) if t < 2.4 else 0.2,
               blush=0.6, blink=_nblink(t, 2), hands=((0.16, 0.5 + 0.06 * shock, 0.3), (-0.13, 0.42, 0.3)),
               tail_wag=0.0 if t < 3 else 0.4 * math.sin(t * 5))
    a = aiai(pose="stand", x=-0.55, yaw=0.3, props=("scarf",), expression="happy" if t > 5.5 else "normal",
             eye_size=lerp(1.0, 1.15, shock), blush=0.55, blink=_nblink(t, 5),
             mouth_open=0.4 if 1.6 < t < 2.3 else 0.12, hands=((0.07, 0.62, 0.26), (-0.06, 0.6, 0.27)))
    lx = lerp(1.0, 0.35, smooth(min(t / 0.9, 1.0)))
    la = lala(pose="stand", x=lx, z=0.15, yaw=-0.35, expression="happy", blink=0.0 if 2.5 < t < 7.0 else _nblink(t, 3),
              blush=0.5, mouth_open=(0.35 + 0.3 * abs(math.sin(t * 7.1))) if 2.5 < t < 7.0 else 0.25,
              hands=((0.12, 0.42, 0.3), (-0.32, 0.72 + 0.04 * math.sin(t * 9), 0.34)), tail_wag=0.6 * math.sin(t * 3.3))
    k = kokoron(x=1.35, z=0.1, yaw=-0.3, expression="happy", blush=0.55,
                mouth_open=(0.3 + 0.2 * abs(math.sin(t * 4.9))) if t > 7.2 else 0.05,
                bob=0.012 * abs(math.sin(t * 3.7)), head_tilt=0.05 * math.sin(t * 1.1))
    return [r, a, la, k]


def _h3_n_cam(u):
    t = u * 287 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.0, 0.08, e), 1.4, lerp(4.1, 3.8, e)), (0.0, 1.1, -0.6), 48, t, 0.8)


def _h3_n_char(u):
    t = u * 287 / FPS
    pray = key(t, [(0.0, 0.0), (0.9, 1.0)])
    def hp(w):   # 胸の前で手を合わせる
        return ((lerp(0.12, 0.02, pray), lerp(0.42, 0.58, pray), 0.3), (lerp(-0.12, -0.02, pray), lerp(0.42, 0.58, pray), 0.3))
    r = renren(pose="stand", x=-1.25, yaw=0.3, props=("scarf_cream",), expression="normal", blink=lerp(1.0, 0.3, pray),
               blush=0.5, mouth_open=0.05, hands=hp(0), head_tilt=-0.05)
    a = aiai(pose="stand", x=-0.42, yaw=0.12, props=("scarf",), expression="happy", blink=0.0 if pray > 0.5 else 1.0,
             blush=0.6, mouth_open=0.05, hands=hp(0), head_tilt=0.06)
    la = lala(pose="stand", x=0.48, yaw=-0.12, expression="happy", blink=0.0 if pray > 0.5 else 1.0, blush=0.6,
              mouth_open=0.2, hands=hp(0), head_tilt=-0.04, tail_wag=0.3 * math.sin(t * 2.1))
    k = kokoron(x=1.3, z=0.05, yaw=-0.25, expression="happy", blush=0.5,
                hands=((0.05, 0.55, 0.3), (-0.05, 0.55, 0.3)), head_tilt=0.04 * math.sin(t * 0.9))
    return [r, a, la, k]


def _h4_n_cam(u):
    t = u * 311 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.1, 0.05, e), 1.25, lerp(3.95, 3.65, e)), (0.05, 1.0, -0.4), 47, t)


def _h4_n_char(u):
    t = u * 311 / FPS
    r = renren(pose="stand", x=-1.25, yaw=0.25, props=("scarf_cream", "card"), expression="happy", blink=0.0,
               blush=0.6, mouth_open=(0.45 + 0.25 * abs(math.sin(t * 6.7))) if t < 3.8 else 0.3,
               tail_wag=0.8 * math.sin(t * 6.4), bob=0.015 * abs(math.sin(t * 4.3)) if t < 3.8 else 0.0)
    a = aiai(pose="stand", x=-0.42, yaw=0.1, props=("scarf", "card"), expression="happy", blink=0.0, blush=0.65,
             mouth_open=(0.35 + 0.2 * abs(math.sin(t * 5.3))) if 4.0 < t < 6.6 else 0.15,
             head_tilt=0.06 * math.sin(t * 1.3 + 0.5))
    la = lala(pose="stand", x=0.45, yaw=-0.1, props=("card",), expression="normal", eye_size=0.92, blush=0.7,
              blink=_nblink(t, 6), mouth_open=(0.3 + 0.25 * abs(math.sin(t * 7.3))) if 6.8 < t < 9.8 else 0.15,
              head_tilt=-0.08, tail_wag=0.2 * math.sin(t * 1.7))
    k = kokoron(x=1.3, z=0.05, yaw=-0.25, expression="happy", blush=0.55, mouth_open=(0.3 + 0.2 * abs(math.sin(t * 4.1))) if t > 10.0 else 0.05,
                bob=0.01 * abs(math.sin(t * 2.9)))
    return [r, a, la, k]


HATSU_SHOTS = [
    Shot("1_machiawase", 216, _h1_n_cam, _h1_n_char, HATSU_GATE, music="romance", lines=[
        Line(None, "お正月、 初詣の 待ち合わせ……。@r", 0.0, 9.0, style="caption"),
        Line("renren", "", 1.2, 9.0, style="pinkaura"),
        Line("renren", "あ、 あいあい……！ 着物、 すごく 似合ってて、 可愛い……！", 0.5, 4.6),
        Line("aiai", "えへへ、 ありがとう……。 れんれんくんも、 すごく かっこいいよ……♡", 5.0, 8.8),
        Line("aiai", "", 5.0, 9.0, style="hearts"),
    ]),
    Shot("2_ranyu", 264, _h2_n_cam, _h2_n_char, HATSU_PINK, music="mischief", sfx=[(0.25, "shock", 0.6)], lines=[
        Line(None, "pink", 0.0, 11.0, style="warm"),
        Line(None, "gold", 0.1, 2.0, style="burst"),
        Line("renren", "", 0.3, 2.2, style="surprise"), Line("aiai", "", 0.4, 6.0, style="sweat"),
        Line("renren", "ラ、 ララちゃん!?", 0.4, 1.6),
        Line("aiai", "ふふっ", 1.7, 2.4),
        Line("lala", "ちょっと！ また 2人だけで 世界に 入っちゃって！ 初詣よ、 初詣！", 2.6, 7.0),
        Line("kokoron", "みんなで 晴れ着、 とっても 華やかだねぇ〜", 7.3, 10.8),
    ]),
    Shot("3_negai", 288, _h3_n_cam, _h3_n_char, HATSU_PRAY, music="healing", sfx=[(0.6, "twinkle", 0.45)], lines=[
        Line(None, "新年の 願い事@r", 0.0, 12.0, style="caption"),
        Line("renren", "（今年も あいあいと たくさん 一緒に いられますように……！）", 1.0, 4.8, style="think"),
        Line("aiai", "（れんれんくんと、 みんなが 健康で 過ごせますように♡）", 5.1, 8.6, style="think"),
        Line("lala", "べ、 別に 欲張って ないんだから！", 8.9, 11.7),
    ]),
    Shot("4_omikuji", 312, _h4_n_cam, _h4_n_char, HATSU_OMI, music="sunny", sfx=[(0.2, "sparkle", 0.6)], lines=[
        Line(None, "今年も みんなで、 笑顔 あふれる 一年に！@r", 0.0, 13.0, style="caption"),
        Line(None, "", 0.0, 13.0, style="sparkle"),
        Line(None, "大吉@0.3,0.8", 0.2, 13.0, style="onoma"),
        Line(None, "小吉@0.66,0.8", 6.8, 13.0, style="onoma"),
        Line("renren", "大吉だ！ 今年も よろしくな、 あいあい！", 0.3, 3.8),
        Line("aiai", "うん、 よろしくね、 れんれんくん！", 4.0, 6.6),
        Line("lala", "なによ、 私だって 次は 大吉よ！", 6.8, 9.8),
        Line("kokoron", "のんびり いこうねぇ〜", 10.0, 12.7),
    ]),
]


# ---------------------------------------------------------------- 親友（しゅむくん × れんれんくん）

WOODB = (0.6, 0.4, 0.25)


def _park_bench(x=0.0, z=0.0):
    return [((x, 0.3, z), (1.08, 0.03, 0.2), WOODB, 0.015),
            ((x, 0.62, z - 0.19), (1.08, 0.13, 0.025), WOODB, 0.015),
            ((x - 0.95, 0.15, z), (0.03, 0.15, 0.18), (0.25, 0.25, 0.28), 0.01),
            ((x + 0.95, 0.15, z), (0.03, 0.15, 0.18), (0.25, 0.25, 0.28), 0.01),
            ((x, 0.345, z + 0.02), (1.06, 0.012, 0.17), SNOWW, 0.01)]   # 座面の うっすら雪（あとで人の所は見えない）


def _park_lamp(x, z):
    return [((x, 0.9, z), (0.035, 0.9, 0), (0.22, 0.24, 0.28), 0.0, False, "cyl"),
            ((x, 1.86, z), (0.11, 0.11, 0.11), (1.0, 0.92, 0.7), 0.0, True, "ball")]


SHIN_PARK = _snowlook((0.5, 0.7, 0.95), (0.86, 0.92, 0.98), boxes=_park_lamp(-1.9, -1.4) + _park_lamp(3.2, -2.2), snow=900, ambience="quiet")
SHIN_PARK.toon = 1.0
SHIN_PARK.fog_density = 0.012
SHIN_BENCH = _snowlook((0.5, 0.7, 0.95), (0.86, 0.92, 0.98), boxes=_park_bench(0.0, 0.0) + _park_lamp(-1.7, -1.3),
                       snow=700, ambience="quiet")
SHIN_BENCH.toon = 1.0
SHIN_BENCH.fog_density = 0.012
SHIN_DUSK = _snowlook((0.34, 0.36, 0.62), (1.0, 0.72, 0.52), sun_col=(1.0, 0.76, 0.58),
                      boxes=_park_lamp(-2.2, -1.6) + _park_lamp(2.6, -2.4), snow=500, ambience="quiet")
SHIN_DUSK.toon = 1.0
SHIN_DUSK.fog_density = 0.016
SHIN_DUSK.sun_dir = (-0.6, 0.22, -0.7)


def _s1_cam(u):
    t = u * 259 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.25, 0.05, e), 1.15, lerp(4.0, 3.7, e)), (0.05, 0.8, 0.0), 40, t)


def _s1_char(u):
    t = u * 259 / FPS
    arrive = smooth(min(t / 1.8, 1.0))
    walking = t < 1.8
    sx = lerp(1.9, 0.55, arrive)
    wave = 0.06 * math.sin(t * 9.0)
    s_hands = ((0.12, 0.46, 0.24), (-0.56, 0.95 + wave, 0.2)) if t < 5.0 else ((0.12, 0.46, 0.24), (-0.12, 0.46, 0.24))
    sh = shumu(x=sx, z=0.05, yaw=lerp(-1.2, -0.42, arrive), walk_phase=t * 7.0 if walking else 0.0,
               expression="happy" if 1.6 < t < 2.4 else "normal", blink=_nblink(t, 2), mouth_open=0.12,
               hands=s_hands, head_tilt=0.06 * math.sin(t * 0.9) + (0.08 if t > 5.4 else 0.0),
               bob=0.015 * abs(math.sin(t * 7.0)) if walking else 0.0)
    seen = t > 1.0
    r = renren(pose="stand", x=-0.55, yaw=lerp(0.1, 0.45, smooth(min(max(t - 0.6, 0) / 0.8, 1))),
               expression="happy" if 5.4 < t < 6.2 or t > 9.4 else "normal", blink=_nblink(t, 5),
               eye_size=1.1 if seen and t < 2.4 else 1.0, mouth_open=0.15,
               arm_raise=0.6 if t > 5.4 else 0.0, tail_wag=(0.9 if seen else 0.2) * math.sin(t * 6.6),
               head_tilt=0.05 * math.sin(t * 1.1 + 0.4))
    return [r, sh]


def _s2_cam(u):
    t = u * 365 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.1, -0.05, e), 1.05, lerp(3.55, 3.3, e)), (0.0, 0.72, 0.0), 40, t, 0.8)


def _s2_char(u):
    t = u * 365 / FPS
    shy = key(t, [(0.0, 0.2), (1.2, 1.0), (7.6, 1.0), (9.0, 0.6)])
    r = renren(x=-0.56, z=0.03, yaw=0.15, pose="sit", bob=0.31, expression="normal", blink=_nblink(t, 3),
               blush=lerp(0.3, 0.8, shy), ear_droop=0.35 * shy, look_up=-0.35 * shy, mouth_open=0.1,
               hands=((0.06, 0.3, 0.26), (-0.06, 0.3, 0.26)), head_tilt=-0.04 * shy,
               tail_wag=0.15 * math.sin(t * 2.3))
    soft = t > 8.0
    sh = shumu(x=0.56, z=0.03, yaw=-0.3, pose="sit", bob=0.31, expression="happy" if t > 13.8 else "normal",
               blink=_nblink(t, 6), mouth_open=0.1, head_tilt=(0.12 if soft else 0.04) + 0.03 * math.sin(t * 0.8),
               hands=((0.1, 0.26, 0.24), (-0.1, 0.26, 0.24)))
    return [r, sh]


def _s3_cam(u):
    t = u * 245 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.05, 0.1, e), 1.05, lerp(3.4, 3.15, e)), (0.0, 0.74, 0.0), 40, t, 1.1)


def _s3_char(u):
    t = u * 245 / FPS
    pump = key(t, [(0.0, 0.0), (0.5, 1.0), (5.8, 1.0), (6.6, 0.3)])
    sh = shumu(x=0.56, z=0.03, yaw=-0.32, pose="sit", bob=0.31 + 0.02 * pump, expression="normal" if t < 5.9 else "happy",
               blink=_nblink(t, 4), mouth_open=0.12, eye_size=1.05,
               hands=((lerp(0.1, 0.2, pump), lerp(0.26, 0.62, pump), 0.24), (-0.1, 0.3, 0.26)),
               head_tilt=-0.05 * pump + 0.03 * math.sin(t * 1.4))
    lift = key(t, [(0.0, 0.0), (3.5, 0.2), (6.2, 1.0)])
    r = renren(x=-0.56, z=0.03, yaw=0.25, pose="sit", bob=0.31, expression="happy" if t > 9.0 else "normal",
               blink=_nblink(t, 1), blush=0.5, eye_size=lerp(1.0, 1.18, lift), look_up=lerp(-0.3, 0.1, lift),
               ear_droop=lerp(0.35, 0.0, lift), mouth_open=0.12,
               hands=((lerp(0.06, 0.1, lift), lerp(0.3, 0.45, lift), 0.27), (lerp(-0.06, -0.1, lift), lerp(0.3, 0.45, lift), 0.27)),
               tail_wag=lerp(0.1, 0.9, lift) * math.sin(t * 6.8))
    return [r, sh]


def _s4_cam(u):
    t = u * 276 / FPS
    cx = -0.4 + 0.1 * t
    return _hand_cam((cx + 0.2, 1.2, 3.9), (cx, 0.8, 0.0), 40, t, 0.7)


def _s4_char(u):
    t = u * 276 / FPS
    cx = -0.4 + 0.1 * t
    ph = t * 6.0
    r = renren(pose="stand", x=cx - 0.5, yaw=0.6, walk_phase=ph, head_turn=-0.2, expression="happy" if t < 6.4 else "normal",
               blink=_nblink(t, 2) if t >= 6.4 else 0.0, mouth_open=0.15, blush=0.35, tail_wag=0.8 * math.sin(t * 6.3),
               bob=0.012 * abs(math.sin(ph)))
    sh = shumu(x=cx + 0.5, yaw=0.6, walk_phase=ph + 1.6, head_turn=-0.85, expression="happy" if t > 6.4 else "normal",
               blink=_nblink(t, 5), mouth_open=0.12, bob=0.012 * abs(math.sin(ph + 1.6)),
               head_tilt=0.05 * math.sin(t * 1.2))
    return [r, sh]


SHIN_SHOTS = [
    Shot("1_aisatsu", 259, _s1_cam, _s1_char, SHIN_PARK, music="sunny", lines=[
        Line(None, "冬休みの 公園@r", 0.0, 10.8, style="caption"),
        Line("shumu", "れんれん、 おまたせ！ 寒く なかった？", 1.6, 5.2),
        Line("renren", "しゅむ！ ぜんぜん 平気だよ！ 来てくれて ありがとう！", 5.4, 10.4),
    ]),
    Shot("2_soudan", 365, _s2_cam, _s2_char, SHIN_BENCH, music="flustered", lines=[
        Line(None, "ちょっとした 相談@r", 0.0, 15.2, style="caption"),
        Line("renren", "", 0.8, 7.6, style="sweat"),
        Line("renren", "じつは…… あいあいに、 いつも ありがとうって 伝えたいんだけど…… なかなか 言えなくて……", 0.5, 7.8),
        Line("shumu", "そっか。 れんれんは、 あいあいちゃんの こと、 すごく 大切に 思ってるんだね。", 8.0, 14.8),
    ]),
    Shot("3_ouen", 245, _s3_cam, _s3_char, SHIN_BENCH, music="sunny", sfx=[(0.45, "sparkle", 0.5)], lines=[
        Line(None, "", 0.4, 6.0, style="sparkle"),
        Line("shumu", "大丈夫！ れんれんの まっすぐな 気持ちは、 ちゃんと 伝わるよ！", 0.4, 6.1),
        Line("renren", "……うん！ ぼく、 がんばって みる！", 6.3, 10.0),
        Line("renren", "", 6.4, 10.2, style="glow"),
    ]),
    Shot("4_yuuyake", 276, _s4_cam, _s4_char, SHIN_DUSK, music="romance", lines=[
        Line(None, "親友って、 いいね。@r", 0.0, 11.5, style="caption"),
        Line("renren", "しゅむ、 ありがとう！ やっぱり しゅむは 最高の 親友だよ！", 0.5, 6.4),
        Line("shumu", "えへへ、 ぼくもだよ！ いつでも 応援してるからね！", 6.6, 10.8),
    ]),
]


# ---------------------------------------------------------------- 四コマ「ありがとうの気持ち」（れんれんくん × あいあいちゃん、しゅむくん）
# 勇気をふりしぼる → 噛んで「とうもろこし」 → 深呼吸して言い直す → あいあいちゃんうるっ、しゅむくんこっそりガッツポーズ

ARI_WALL = (1.0, 0.9, 0.76)
ARI_WOOD = (0.86, 0.66, 0.44)
ARI_TOP = (0.96, 0.95, 0.92)


def _ari_kitchen(island=True):
    b = [((0.7, 0.42, -0.95), (1.25, 0.42, 0.25), ARI_WOOD, 0.02),                 # 流し台（下の戸棚）
         ((0.7, 0.86, -0.95), (1.28, 0.03, 0.28), ARI_TOP, 0.01),                  # 天板
         ((0.7, 0.86, -0.66), (0.5, 0.015, 0.005), (0.72, 0.52, 0.34), 0.0),
         ((0.35, 0.4, -0.695), (0.012, 0.3, 0.005), (0.72, 0.52, 0.34), 0.0),       # 戸棚の線
         ((1.05, 0.4, -0.695), (0.012, 0.3, 0.005), (0.72, 0.52, 0.34), 0.0),
         ((0.2, 0.55, -0.69), (0.05, 0.012, 0.01), (0.55, 0.42, 0.3), 0.005),       # 取っ手
         ((0.5, 0.55, -0.69), (0.05, 0.012, 0.01), (0.55, 0.42, 0.3), 0.005),
         ((0.9, 0.55, -0.69), (0.05, 0.012, 0.01), (0.55, 0.42, 0.3), 0.005),
         ((1.2, 0.55, -0.69), (0.05, 0.012, 0.01), (0.55, 0.42, 0.3), 0.005),
         ((0.7, 1.95, -1.05), (1.2, 0.32, 0.15), ARI_WOOD, 0.02),                   # 吊り戸棚
         ((0.7, 1.95, -0.895), (0.012, 0.28, 0.005), (0.72, 0.52, 0.34), 0.0),
         ((1.25, 1.05, -1.05), (0.035, 0.17, 0), (0.75, 0.77, 0.8), 0.005, False, "cyl"),   # 蛇口
         ((1.25, 1.2, -0.97), (0.03, 0.03, 0.09), (0.75, 0.77, 0.8), 0.01),
         ((-0.1, 0.93, -1.0), (0.09, 0.07, 0.09), (0.95, 0.55, 0.45), 0.03, False, "ball"),  # 赤いやかん
         ((0.25, 0.94, -1.0), (0.07, 0.08, 0), (0.6, 0.78, 0.6), 0.01, False, "cyl"),       # 調味料のびん
         ((0.38, 0.93, -1.0), (0.05, 0.07, 0), (1.0, 0.88, 0.55), 0.01, False, "cyl"),
         ((-1.55, 0.9, -0.6), (0.34, 0.9, 0.32), (0.96, 0.96, 0.94), 0.05),          # 冷蔵庫
         ((-1.55, 1.15, -0.275), (0.33, 0.006, 0.005), (0.75, 0.75, 0.75), 0.0),
         ((-1.3, 1.45, -0.27), (0.012, 0.18, 0.012), (0.7, 0.7, 0.72), 0.005),
         ((-1.3, 0.85, -0.27), (0.012, 0.18, 0.012), (0.7, 0.7, 0.72), 0.005),
         ((-1.55, 1.6, -0.27), (0.06, 0.05, 0.004), (1.0, 0.72, 0.75), 0.01),        # マグネットのメモ
         ]
    b += list(_sun_window(-0.5, (0.98, 0.78, 0.6), glass=(1.0, 0.74, 0.52)))
    if island:   # 手前の作業台と、洗っているお弁当箱
        b += [((0.55, 0.27, 0.12), (0.55, 0.27, 0.2), ARI_WOOD, 0.02),
              ((0.55, 0.56, 0.12), (0.58, 0.025, 0.23), ARI_TOP, 0.01),
              ((0.55, 0.62, 0.08), (0.12, 0.04, 0.08), (1.0, 0.62, 0.7), 0.02),     # ピンクのお弁当箱
              ((0.9, 0.6, 0.12), (0.1, 0.02, 0.07), (0.62, 0.78, 0.95), 0.015),     # 水切りかご
              ((0.47, 0.69, 0.06), (0.035, 0.03, 0.035), (1, 1, 1), 0.0, False, "ball"),   # あわ
              ((0.62, 0.7, 0.1), (0.028, 0.025, 0.028), (1, 1, 1), 0.0, False, "ball"),
              ((0.56, 0.72, 0.02), (0.022, 0.02, 0.022), (1, 1, 1), 0.0, False, "ball")]
    return tuple(b)


def _ari_look(island=True, wall=ARI_WALL):
    L = _room_look(wall, _ari_kitchen(island))
    L.sun_dir = (-0.6, 0.35, 0.7)
    L.sun_col = (1.25, 1.0, 0.78)
    L.toon = 1.0
    return L


ARI_K1 = _ari_look(True)
ARI_K2 = _ari_look(False)
ARI_K3 = _ari_look(False, (1.0, 0.84, 0.66))
ARI_K4 = _ari_look(False, (1.0, 0.86, 0.86))


def _a1_cam(u):
    t = u * 240 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.1, -0.25, e), 1.2, lerp(3.9, 3.6, e)), (-0.25, 0.72, -0.3), 42, t)


def _a1_char(u):
    t = u * 240 / FPS
    scrub = math.sin(t * 5.3) * 0.03 + math.sin(t * 2.1) * 0.01
    a = aiai(x=0.55, z=-0.3, pose="stand", yaw=-0.12, props=("apron",), expression="happy" if 3.0 < t < 6.5 else "normal",
             blink=_nblink(t, 3), look_up=-0.35, head_tilt=0.08 * math.sin(t * 1.3) + 0.06, mouth_open=0.0,
             hands=((0.1 + scrub, 0.58, 0.36), (-0.12 - scrub * 0.5, 0.58, 0.34)), tail_wag=0.3 * math.sin(t * 2.6))
    peek = key(t, [(0.0, 0.0), (0.9, 1.0), (7.2, 1.0), (8.0, 0.55)])
    r = renren(x=lerp(-1.32, -1.06, peek), z=-0.55, pose="stand", yaw=0.75, lean=0.12 * peek, blink=_nblink(t, 1),
               blush=0.55, eye_size=1.05, ear_droop=0.15 + 0.1 * math.sin(t * 0.7), mouth_open=0.0,
               head_tilt=-0.08 + 0.03 * math.sin(t * 2.2), hands=((0.16, 0.5, 0.25), (-0.14, 0.45, 0.24)),
               tail_wag=0.25 * math.sin(t * 9))
    return [r, a]


def _a2_cam(u):
    t = u * 300 / FPS
    e = smooth(u)
    shake = 0.03 * math.sin(t * 40) * max(0.0, 1 - abs(t - 6.6) / 0.35)   # 「とうもろこし」でガクッ
    c = _hand_cam((lerp(0.1, 0.0, e), 1.1 + shake, lerp(3.4, 3.1, e)), (0.0, 0.72, -0.2), 40, t)
    return c


def _a2_char(u):
    t = u * 300 / FPS
    run = smooth(min(t / 0.55, 1.0))
    rx = lerp(-1.5, -0.48, run)
    stop = 0.03 * math.sin(max(t - 0.55, 0) * 14) * math.exp(-max(t - 0.55, 0) * 5)   # とまったときの反動
    flub = t > 6.3
    r = renren(x=rx + stop, z=-0.2, pose="stand", yaw=0.55, walk_phase=t * 12 if t < 0.55 else 0.0,
               blush=1.0, eye_size=1.15 if not flub else 1.0, blink=_nblink(t, 4) if not flub else 0.0,
               ear_droop=0.0 if not flub else key(t, [(6.3, 0.0), (6.8, 0.6)]),
               hands=((0.24, 0.62, 0.22), (-0.2, 0.5, 0.26)) if not flub else ((0.12, 0.62, 0.3), (-0.12, 0.62, 0.3)),
               head_tilt=(0.04 * math.sin(t * 11) if not flub else -0.12), tail_wag=0.9 * math.sin(t * 15) if not flub else 0.1,
               bob=0.04 * abs(math.sin(t * 12)) if t < 0.55 else 0.0)
    turn = smooth(min(max(t - 0.3, 0) / 0.5, 1.0))
    puzzled = t > 7.0
    a = aiai(x=0.5, z=-0.2, pose="stand", yaw=lerp(0.1, -0.5, turn), props=("apron",), blink=_nblink(t, 6),
             eye_size=lerp(1.0, 1.12, turn), mouth_open=0.0, blush=0.35,
             head_tilt=key(t, [(0.0, 0.0), (7.0, 0.0), (7.5, 0.22)]) + 0.02 * math.sin(t * 1.7),
             hands=((0.08, 0.42, 0.3), (-0.08, 0.42, 0.3)) if not puzzled else ((0.16, 0.56, 0.3), (-0.08, 0.4, 0.3)),
             tail_wag=0.2 * math.sin(t * 2))
    return [r, a]


def _a3_cam(u):
    t = u * 300 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.2, -0.1, e), 1.05, lerp(3.1, 2.8, e)), (-0.02, 0.74, -0.2), 38, t, 0.6)


def _a3_char(u):
    t = u * 300 / FPS
    breath = key(t, [(0.0, 0.0), (0.6, 1.0), (1.4, 1.0), (2.0, 0.0)])     # すーっ……はーっ
    calm = smooth(min(max(t - 1.8, 0) / 0.8, 1.0))
    r = renren(x=-0.42, z=-0.2, pose="stand", yaw=0.5, squash=1.0 + 0.04 * breath, blink=0.0 if t < 2.0 else _nblink(t, 2),
               blush=lerp(0.9, 0.6, calm), eye_size=lerp(1.0, 1.08, calm), ear_droop=0.0,
               expression="happy" if t > 10.5 else "normal", look_up=0.05 * breath,
               hands=((0.06, 0.4, 0.3), (-0.06, 0.4, 0.3)) if t > 2.0 else ((0.2, 0.32, 0.2), (-0.2, 0.32, 0.2)),
               head_tilt=0.03 * math.sin(t * 0.9), tail_wag=lerp(0.05, 0.35, calm) * math.sin(t * 3.4))
    a = aiai(x=0.45, z=-0.2, pose="stand", yaw=-0.5, props=("apron",), blink=_nblink(t, 5),
             eye_size=lerp(1.0, 1.15, smooth(min(max(t - 3.0, 0) / 2.0, 1.0))), mouth_open=0.0,
             blush=key(t, [(0.0, 0.3), (4.0, 0.3), (8.0, 0.85)]),
             hands=((0.07, 0.4, 0.3), (-0.07, 0.4, 0.3)), head_tilt=0.06 * math.sin(t * 0.8) + 0.04)
    return [r, a]


def _a4_cam(u):
    t = u * 330 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.15, 0.3, e), 1.15, lerp(3.7, 3.95, e)), (0.25, 0.75, -0.35), 42, t)


def _a4_char(u):
    t = u * 330 / FPS
    a = aiai(x=0.45, z=-0.2, pose="stand", yaw=-0.42, props=("apron",), expression="happy", blink=1.0,
             blush=1.0, eye_size=1.1, hands=G_CHEEK, mouth_open=0.0,
             head_tilt=0.1 * math.sin(t * 1.4) + 0.05, tail_wag=0.5 * math.sin(t * 3.0))
    a.x += 0.008 * math.sin(t * 6.0)   # うれしくて、もじもじ
    r = renren(x=-0.4, z=-0.2, pose="stand", yaw=0.48, expression="happy", blink=_nblink(t, 3), blush=0.85,
               mouth_open=0.0, hands=((0.15, 0.62, 0.3), (-0.06, 0.38, 0.3)), head_tilt=-0.06,
               tail_wag=0.9 * math.sin(t * 13))
    pump = key(t, [(5.8, 0.0), (6.3, 1.0), (10.5, 1.0)]) * (0.5 + 0.5 * abs(math.sin(t * 4.0)))
    sh = shumu(x=1.5, z=-0.55, pose="stand", yaw=-0.45, lean=0.12, blink=_nblink(t, 7),
               expression="happy", mouth_open=0.0, head_tilt=0.08,
               hands=((lerp(0.16, 0.56, pump), lerp(0.45, 0.88, pump), 0.2), (-0.12, 0.45, 0.24)))
    return [sh, r, a]


ARI_SHOTS = [
    Shot("1_yuuki", 240, _a1_cam, _a1_char, ARI_K1, music="flustered", lines=[
        Line(None, "次の日の 夕方@r", 0.0, 9.6, style="caption"),
        Line("aiai", "", 0.2, 9.6, style="notes"),
        Line("renren", "", 0.6, 9.6, style="sweat"),
        Line("renren", "（しゅむが 言ってた…… まっすぐな 気持ちは、 ちゃんと 伝わるって……！）", 1.0, 8.6, style="think"),
    ]),
    Shot("2_kanda", 300, _a2_cam, _a2_char, ARI_K2, music="flustered", sfx=[(0.05, "whoosh", 0.7), (6.5, "shock", 0.9)], lines=[
        Line("renren", "", 0.6, 6.3, style="sweat"),
        Line("renren", "あ、 あいあい！ いつも、 あ、 あり、 ありが…… とうもろこしっ！", 0.7, 6.4),
        Line(None, "", 6.4, 8.4, style="burst"),
        Line("aiai", "……と、 とうもろこし？", 7.0, 11.6),
        Line(None, "？@0.9,0.36", 7.4, 11.8, style="onoma"),
    ]),
    Shot("3_iinaosu", 300, _a3_cam, _a3_char, ARI_K3, music="romance", sfx=[(2.1, "sparkle", 0.4)], lines=[
        Line(None, "すー…… はー……@0.3,0.2", 0.2, 2.0, style="onoma"),
        Line(None, "", 2.0, 12.0, style="sparkle"),
        Line("renren", "……いつも おいしい お弁当、 作ってくれて ありがとう。 あいあいが いてくれて、 ぼく、 すごく うれしいんだ。", 2.1, 11.6),
    ]),
    Shot("4_hokkori", 330, _a4_cam, _a4_char, ARI_K4, music="romance", sfx=[(0.2, "twinkle", 0.6)], lines=[
        Line(None, "pink", 0.0, 13.2, style="warm"),
        Line("aiai", "", 0.1, 13.2, style="tears"),
        Line("aiai", "", 0.3, 13.2, style="hearts"),
        Line("aiai", "れんれんくん……！ えへへ、 明日の お弁当、 もっと がんばっちゃうね♪", 0.3, 5.6),
        Line("shumu", "（小声）やったね、 れんれん……！", 6.0, 8.6),
        Line("narrator", "まっすぐな 『ありがとう』は、 ちゃんと 届きました。", 8.8, 13.0, style="subtitle"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「ぺったん、ほっこり」（れんれんくん × あいあいちゃん × こころんくん）
# はりきって餅つき → くたくた → こころんくんが甘酒を持ってくる → 縁側でみんなでほっこり

MOCHI_W = (1.0, 0.99, 0.96)
USU_C = (0.0, 0.0, 0.2)         # 臼の位置（地面の中心）
USU_R, USU_H = 0.3, 0.42
KINE_WOOD = (0.82, 0.64, 0.42)
KINE_DARK = (0.62, 0.44, 0.28)


def _shift(boxes, dx=0.0, dz=0.0):
    out = []
    for b in boxes:
        (x, y, z) = b[0]
        out.append(((x + dx, y, z + dz),) + tuple(b[1:]))
    return out


def _to_world(c, lx, ly, lz):
    """キャラのローカル座標（手の位置など）→ ワールド座標（lean は無視）"""
    S = c.radius / 0.5
    cy, sy = math.cos(c.yaw), math.sin(c.yaw)
    return (c.x + S * (lx * cy + lz * sy), c.bob + S * (c.squash or 1.0) * ly, c.z + S * (-lx * sy + lz * cy))


def _beads(a, b, r, col, n=None):
    """a→b に玉をならべて棒をつくる（ななめの柄）"""
    L = math.dist(a, b)
    n = n or max(3, int(L / (r * 1.1)) + 1)
    return [(tuple(a[i] + (b[i] - a[i]) * k / (n - 1) for i in range(3)), (r, r, r), col, 0.0, False, "ball")
            for k in range(n)]


def _kadomatsu(x, z):
    b = [((x, 0.2, z), (0.2, 0.2, 0), (0.86, 0.74, 0.45), 0.02, False, "cyl"),          # わらのはかま
         ((x, 0.28, z + 0.0), (0.205, 0.025, 0), (0.55, 0.32, 0.2), 0.0, False, "cyl"),   # なわ
         ((x, 0.12, z), (0.205, 0.025, 0), (0.55, 0.32, 0.2), 0.0, False, "cyl")]
    for dx, dz, h in ((0.0, -0.05, 1.05), (-0.08, 0.06, 0.85), (0.08, 0.06, 0.72)):      # 竹3本
        b.append(((x + dx, h / 2 + 0.1, z + dz), (0.045, h / 2, 0), (0.45, 0.72, 0.35), 0.005, False, "cyl"))
        b.append(((x + dx, h + 0.1, z + dz + 0.015), (0.04, 0.012, 0.03), (0.92, 0.95, 0.8), 0.0))   # 切り口
    for dx, dy in ((-0.16, 0.48), (0.16, 0.5), (0.0, 0.56), (-0.1, 0.6), (0.12, 0.62)):     # 松
        b.append(((x + dx, dy, z + 0.1), (0.1, 0.07, 0.08), (0.22, 0.5, 0.28), 0.0, False, "ball"))
    b.append(((x + 0.14, 0.44, z + 0.16), (0.025, 0.025, 0.025), (0.9, 0.2, 0.2), 0.0, False, "ball"))   # 南天の実
    b.append(((x + 0.18, 0.42, z + 0.15), (0.025, 0.025, 0.025), (0.9, 0.2, 0.2), 0.0, False, "ball"))
    return b


def _usu(squash=0.0, x=USU_C[0], z=USU_C[2]):
    """石の臼と、その上のお餅（つかれると平たくなる）"""
    stone, dark = (0.72, 0.7, 0.66), (0.55, 0.53, 0.5)
    b = [((x, USU_H / 2, z), (USU_R, USU_H / 2, 0), stone, 0.03, False, "cyl"),
         ((x, USU_H - 0.01, z), (USU_R * 0.78, 0.02, 0), dark, 0.0, False, "cyl"),
         ((x, USU_H * 0.35, z), (USU_R + 0.005, 0.012, 0), dark, 0.0, False, "cyl"),
         ((x, USU_H + 0.02 - 0.02 * squash, z), (0.2 + 0.05 * squash, 0.075 - 0.035 * squash, 0.19 + 0.05 * squash),
          MOCHI_W, 0.0, False, "ball")]
    return b


def _oshogatsu_yard():
    """お正月の庭：奥に縁側と障子、門松、石だたみ"""
    b = _shift(_engawa(), 0.0, -2.6)
    b += _kadomatsu(-2.1, -1.5) + _kadomatsu(2.1, -1.5)
    b += [((0.9, 0.08, -1.1), (0.22, 0.08, 0.16), (0.55, 0.42, 0.3), 0.02),              # 水おけ
          ((0.9, 0.16, -1.1), (0.2, 0.01, 0.14), (0.62, 0.8, 0.95), 0.0),
          ((-1.15, 0.06, -0.9), (0.3, 0.06, 0.22), (0.9, 0.9, 0.88), 0.02),              # もち取り粉の台
          ((-1.15, 0.13, -0.9), (0.26, 0.01, 0.18), (0.98, 0.97, 0.94), 0.0)]
    return b


def _oshogatsu_look(boxes, sky=((0.5, 0.72, 0.98), (0.92, 0.95, 1.0)), warm=False):
    L = Look(sun_dir=(0.45, 0.6, 0.66), sun_col=(1.15, 1.05, 0.9), sky_top=sky[0], sky_horizon=sky[1],
             fog_col=sky[1], fog_density=0.015, snow_amount=0, particle_kind="none",
             ground_col=(0.78, 0.72, 0.58), ground_amp=0.0, trees=False, snowy=False,
             outline=True, toon=1.0, wind=0.0, ambience="day", boxes=tuple(boxes))
    if warm:
        L.sun_col = (1.2, 1.0, 0.78)
    return L


MOCHI_YARD = _oshogatsu_look(_oshogatsu_yard())
MOCHI_TIRED = _oshogatsu_look(_oshogatsu_yard(), sky=((0.62, 0.68, 0.86), (0.88, 0.88, 0.92)))
MOCHI_ENGAWA = _oshogatsu_look(list(_engawa()) + _kadomatsu(-2.9, 0.9)
                               + [((0.0, DECK_Y + 0.012, 0.5), (0.2, 0.012, 0), (0.95, 0.95, 0.97), 0.005, False, "cyl"),   # お皿
                                  ((-0.08, DECK_Y + 0.06, 0.5), (0.065, 0.045, 0.06), MOCHI_W, 0.0, False, "ball"),        # つきたてのお餅
                                  ((0.08, DECK_Y + 0.06, 0.52), (0.065, 0.045, 0.06), MOCHI_W, 0.0, False, "ball"),
                                  ((0.0, DECK_Y + 0.06, 0.42), (0.065, 0.045, 0.06), MOCHI_W, 0.0, False, "ball")],
                               warm=True)


PERIOD = 1.7    # 1回つく周期（秒）


def _kine_phase(t, t0=0.9):
    """杵の角度：0=ふり上げ、1=お餅にとどく。ヒットの時刻も返す"""
    if t < t0:
        return key(t, [(0.0, 1.0), (t0, 0.0)]), False
    ph = ((t - t0) % PERIOD) / PERIOD
    if ph < 0.22:
        return smooth(ph / 0.22) ** 2, False                # ふり下ろす（速く）
    if ph < 0.34:
        return 1.0, True                                    # ぺったん
    return 1.0 - smooth((ph - 0.34) / 0.66), False          # ゆっくり持ち上げる


def _to_local(c, wx, wy, wz):
    S = c.radius / 0.5
    cy, sy = math.cos(c.yaw), math.sin(c.yaw)
    dx, dz = wx - c.x, wz - c.z
    return ((dx * cy - dz * sy) / S, (wy - c.bob) / S / (c.squash or 1.0), (dx * sy + dz * cy) / S)


KINE_GRIP_UP, KINE_GRIP_DN = (-0.36, 1.0, 0.56), (-0.36, 0.7, 0.42)
KINE_LEN = 0.78


def _kine_geo(a):
    """杵：にぎる所と頭の位置（a=0 ふり上げ、1=お餅の上）"""
    g = tuple(lerp(KINE_GRIP_UP[i], KINE_GRIP_DN[i], a) for i in range(3))
    up = (0.12, 1.0, -0.25)
    tgt = (USU_C[0] - 0.02, USU_H + 0.12, USU_C[2])
    dn = tuple(tgt[i] - KINE_GRIP_DN[i] for i in range(3))
    d = tuple(lerp(up[i] / math.hypot(*up), dn[i] / math.hypot(*dn), a) for i in range(3))
    n = math.hypot(*d)
    d = tuple(v / n for v in d)
    L = lerp(KINE_LEN, math.hypot(*dn), a)
    return g, tuple(g[i] + d[i] * L for i in range(3)), d


def _m1_renren(t):
    a, _ = _kine_phase(t)
    r = renren(x=-0.78, z=0.3, pose="stand", yaw=0.55, expression="happy" if a > 0.8 else "normal",
               blink=_nblink(t, 2), mouth_open=0.0, blush=0.45, eye_size=1.05,
               bob=0.03 * a, head_tilt=0.05 * math.sin(t * 1.3), tail_wag=0.7 * math.sin(t * 9))
    g, _, d = _kine_geo(a)
    g2 = tuple(g[i] - d[i] * 0.1 for i in range(3))
    r.hands = (_to_local(r, *g), _to_local(r, *g2))
    return r, None, a


def _kine_boxes(r, hand, a):
    g, tip, d = _kine_geo(a)
    back = tuple(g[i] - d[i] * 0.18 for i in range(3))
    return _beads(back, tip, 0.035, KINE_WOOD) + [(tip, (0.17, 0.12, 0.12), KINE_DARK, 0.0, False, "ball")]


def _m1_cam(u):
    t = u * 300 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.2, 0.05, e), 1.25, lerp(3.6, 3.3, e)), (0.0, 0.62, 0.0), 42, t)


def _m1_aiai(t):
    _, hit = _kine_phase(t)
    ph = ((t - 0.9) % PERIOD) / PERIOD if t > 0.9 else 0.0
    turn = math.sin(math.pi * min(max((ph - 0.45) / 0.35, 0.0), 1.0))   # ついたあとに手をのばして、お餅を返す
    a = aiai(x=0.72, z=0.25, pose="stand", yaw=-0.85, expression="happy" if t > 4.0 else "normal",
             blink=_nblink(t, 4), mouth_open=0.0, blush=0.4,
             hands=((lerp(0.15, 0.08, turn), lerp(0.45, 0.5, turn), lerp(0.3, 0.55, turn)),
                    (lerp(-0.15, -0.12, turn), lerp(0.45, 0.52, turn), lerp(0.3, 0.5, turn))),
             lean=0.15 * turn, head_tilt=0.06 * math.sin(t * 1.7) - 0.05, tail_wag=0.3 * math.sin(t * 4))
    return a


def _m1_char(u):
    t = u * 300 / FPS
    r, _, _ = _m1_renren(t)
    return [r, _m1_aiai(t)]


def _m1_extra(u):
    t = u * 300 / FPS
    r, hand, a = _m1_renren(t)
    _, hit = _kine_phase(t)
    return _kine_boxes(r, hand, a) + _usu(1.0 if hit else 0.35)


def _m2_cam(u):
    t = u * 330 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.0, 0.1, e), 1.05, lerp(3.2, 2.95, e)), (0.0, 0.5, 0.0), 42, t, 0.6)


def _m2_char(u):
    t = u * 330 / FPS
    pant = abs(math.sin(t * 5.0))
    r = renren(x=-0.62, z=0.3, pose="sit", yaw=0.35, blink=0.0 if t < 5.0 else _nblink(t, 3), mouth_open=0.35 + 0.25 * pant,
               blush=0.7, ear_droop=0.6, look_up=-0.15, squash=1.0 + 0.03 * pant,
               hands=((0.12, 0.55, 0.32), (-0.02, 0.5, 0.34)), head_tilt=-0.12, tail_wag=0.05 * math.sin(t))
    rub = math.sin(t * 3.2)
    a = aiai(x=0.6, z=0.3, pose="sit", yaw=-0.35, blink=_nblink(t, 6), mouth_open=0.0, blush=0.5, ear_droop=0.9,
             look_up=-0.2, hands=((0.2, 0.38 + 0.04 * rub, 0.2), (-0.02, 0.36 + 0.03 * rub, 0.3)),
             head_tilt=0.14, tail_wag=0.0)
    return [_breathe(r, t, 0.0, 0.03), _breathe(a, t, 1.2, 0.02)]


def _m2_extra(u):
    t = u * 330 / FPS
    r = _m2_char(u)[0]
    hw = _to_world(r, 0.07, 0.55, 0.33)
    foot = (hw[0] + 0.05, 0.11, hw[2] + 0.1)             # 杵をたてて、よりかかる
    return _beads(foot, (hw[0], hw[1] + 0.08, hw[2]), 0.028, KINE_WOOD) + \
        [(foot, (0.1, 0.13, 0.1), KINE_DARK, 0.0, False, "ball")] + _usu(1.0)


def _m3_cam(u):
    t = u * 390 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.35, 0.2, e), 1.15, lerp(3.6, 3.35, e)), (0.3, 0.55, 0.0), 42, t)


def _m3_kokoron(t):
    arrive = smooth(min(t / 3.0, 1.0))
    walking = t < 3.0
    x = lerp(2.4, 1.2, arrive)
    wob = math.sin(t * 7.0) if walking else 0.0
    k = kokoron(x=x, z=0.55, yaw=-0.45, expression="happy", blink=1.0, blush=0.5, mouth_open=0.0,
                head_tilt=0.08 * wob, bob=0.02 * abs(wob))
    k.x += 0.01 * wob
    return k


def _m3_char(u):
    t = u * 390 / FPS
    k = _m3_kokoron(t)
    see = smooth(min(max(t - 1.2, 0) / 0.6, 1.0))
    moved = t > 8.6
    r = renren(x=-0.62, z=0.3, pose="sit", yaw=lerp(0.35, 0.75, see), blink=_nblink(t, 2),
               eye_size=lerp(1.0, 1.2, see), mouth_open=0.0, blush=0.7, ear_droop=lerp(0.6, 0.1, see),
               hands=G_CLASP if moved else ((0.12, 0.55, 0.32), (-0.02, 0.5, 0.34)),
               tail_wag=lerp(0.05, 0.8, see) * math.sin(t * 8))
    a = aiai(x=0.2, z=0.2, pose="sit", yaw=lerp(-0.35, 0.6, see), blink=_nblink(t, 5), eye_size=lerp(1.0, 1.2, see),
             mouth_open=0.0, blush=0.6, ear_droop=lerp(0.9, 0.2, see),
             hands=G_CLASP if moved else ((0.2, 0.38, 0.2), (-0.02, 0.36, 0.3)), head_tilt=0.08)
    return [r, a, k]


def _m3_extra(u):
    t = u * 390 / FPS
    k = _m3_kokoron(t)
    c = _to_world(k, 0.0, 0.42, 0.42)
    tray = [((c[0], c[1], c[2]), (0.24, 0.015, 0.15), (0.72, 0.2, 0.18), 0.01)]          # 赤いお盆
    for dx in (-0.09, 0.09):                                                             # 甘酒の湯のみ
        tray.append(((c[0] + dx, c[1] + 0.06, c[2]), (0.05, 0.05, 0), (0.95, 0.93, 0.88), 0.005, False, "cyl"))
        tray.append(((c[0] + dx, c[1] + 0.108, c[2]), (0.043, 0.004, 0), (1.0, 0.98, 0.93), 0.0, False, "cyl"))
    return tray + _usu(1.0) + _beads((-1.2, 0.02, 0.9), (-0.6, 0.14, 0.75), 0.028, KINE_WOOD) + \
        [((-1.25, 0.1, 0.92), (0.1, 0.1, 0.13), KINE_DARK, 0.0, False, "ball")]


def _m4_cam(u):
    t = u * 600 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.1, -0.05, e), 1.2, lerp(3.3, 3.6, e)), (0.0, 0.55, 0.0), 40, t, 0.6)


M4_CUP = ((0.05, 0.42, 0.33), (-0.05, 0.4, 0.33))


def _m4_char(u):
    t = u * 600 / FPS
    k = kokoron(x=0.0, z=0.0, bob=DECK_Y, expression="sleepy" if t < 5.0 or t > 15.0 else "happy", blush=0.55,
                mouth_open=0.0, head_tilt=0.05 * math.sin(t * 0.7), props=("mug",))
    lean_in = key(t, [(0.0, 0.0), (1.5, 1.0)])
    r = renren(x=-0.62, z=0.05, bob=DECK_Y, pose="sit", yaw=0.3, expression="happy" if t > 10.5 else "normal",
               blink=0.0 if t < 10.5 else _nblink(t, 3), blush=0.55, mouth_open=0.0,
               head_tilt=-0.25 * lean_in if t < 10.5 else 0.05, hands=M4_CUP, tail_wag=0.3 * math.sin(t * 3))
    a = aiai(x=0.62, z=0.05, bob=DECK_Y, pose="sit", yaw=-0.3, expression="happy" if 5.5 < t < 11.0 else "normal",
             blink=0.0 if t < 5.5 or t > 11.0 else 1.0, blush=0.65, mouth_open=0.0,
             head_tilt=0.28 * lean_in, hands=M4_CUP)
    return [_breathe(r, t, 0.4), _breathe(a, t, 1.5), _breathe(k, t, 0.0, 0.025)]


def _m4_extra(u):
    out = []
    for c in _m4_char(u)[:2]:
        w = _to_world(c, 0.0, 0.42, 0.36)
        out.append(((w[0], w[1], w[2]), (0.05, 0.05, 0), (0.95, 0.93, 0.88), 0.005, False, "cyl"))
        out.append(((w[0], w[1] + 0.048, w[2]), (0.043, 0.004, 0), (1.0, 0.98, 0.93), 0.0, False, "cyl"))
    return out


MOCHI_SHOTS = [
    Shot("1_pettan", 300, _m1_cam, _m1_char, MOCHI_YARD, music="march", extra=_m1_extra,
         sfx=[(0.9 + PERIOD * k + 0.3, "poyon", 0.7) for k in range(6)], lines=[
        Line(None, "お正月の 餅つき@r", 0.0, 10.0, style="caption"),
        Line(None, "", 0.0, 10.0, style="sparkle"),
        Line("renren", "よーし、 いくよ！ よいしょーっ！", 0.5, 4.2),
        Line("aiai", "はいっ！ ……よいしょっ♪", 4.6, 8.0),
        Line(None, "ぺったん！@0.5,0.62", 1.25, 2.2, style="onoma"),
        Line(None, "ぺったん！@0.45,0.55", 4.65, 5.6, style="onoma"),
        Line(None, "ぺったん！@0.55,0.6", 8.05, 9.0, style="onoma"),
    ]),
    Shot("2_kutakuta", 330, _m2_cam, _m2_char, MOCHI_TIRED, music="rain", extra=_m2_extra, lines=[
        Line(None, "……数十分後@r", 0.0, 11.0, style="caption"),
        Line("renren", "", 0.2, 11.0, style="sweat"), Line("aiai", "", 0.4, 11.0, style="sweat"),
        Line("renren", "", 0.3, 11.0, style="gloom"), Line("aiai", "", 0.5, 11.0, style="gloom"),
        Line("renren", "ぜぇ…… はぁ…… お餅って、 こんなに 重かったっけ……", 0.5, 5.8),
        Line("aiai", "う、 腕が…… もう 上がらないよぉ……", 6.1, 10.6),
    ]),
    Shot("3_kokoron", 390, _m3_cam, _m3_char, MOCHI_TIRED, music="healing", extra=_m3_extra,
         sfx=[(8.6, "twinkle", 0.5)], lines=[
        Line(None, "", 0.0, 13.0, style="warm"),
        Line("kokoron", "", 0.5, 13.0, style="glow"),
        Line("kokoron", "", 0.8, 13.0, style="breath"),
        Line("kokoron", "ふたりとも〜、 おつかれさまぁ〜。 あったかい 甘酒、 持ってきたよぉ〜", 0.8, 8.3),
        Line("renren", "こ、 こころん〜！", 8.6, 11.0),
        Line("aiai", "こ、 こころんくん〜！", 10.2, 12.8),
        Line("renren", "", 8.6, 13.0, style="tears"), Line("aiai", "", 8.8, 13.0, style="tears"),
    ]),
    Shot("4_hokkori", 600, _m4_cam, _m4_char, MOCHI_ENGAWA, music="healing", extra=_m4_extra,
         sfx=[(0.3, "sparkle", 0.4)], lines=[
        Line(None, "", 0.0, 20.0, style="warm"),
        Line("kokoron", "", 0.0, 20.0, style="glow"),
        Line("kokoron", "がんばった あとは、 ゆっくり するのが いちばんだよぉ〜", 0.5, 5.3),
        Line("aiai", "あったかい…… こころんくんが いると、 疲れが とんでいくね♪", 5.6, 10.4),
        Line("renren", "よーし、 元気 出た！ あとで 一緒に お餅 食べようね！", 10.7, 15.0),
        Line("narrator", "今年も、 みんなで ぽかぽかの 一年に なりそうです。", 15.3, 19.6, style="subtitle"),
    ]),
]


# ---------------------------------------------------------------- 四コマ「ララちゃんの書き初めいたずら」
# れんれん「元気」→ ララがこっそり朱墨で「な恋」→ あいあい真っ赤・れんれんあたふた → こころん「のんびり」でほっこり

TATAMI = (0.8, 0.76, 0.52)
PAPER_W = (0.99, 0.98, 0.95)
BOARD_A = (0.15, -0.3)          # 書き初めの板（x, z）
BOARD_B = (1.08, -0.3)
KAKI_TOP, KAKI_H = 1.08, 0.17   # 1文字目の中心の高さ・1文字ぶんの高さ


def _kaki_board(x, z):
    """書き初めを貼った板（たてかけ台つき）"""
    return [((x, 0.79, z - 0.02), (0.3, 0.47, 0.015), WOOD_D, 0.01),
            ((x, 0.79, z), (0.25, 0.42, 0.006), PAPER_W, 0.0),
            ((x - 0.2, 0.2, z - 0.08), (0.025, 0.2, 0.07), WOOD, 0.005),
            ((x + 0.2, 0.2, z - 0.08), (0.025, 0.2, 0.07), WOOD, 0.005)]


def _kaki_room(second=False):
    b = [bx for i, bx in enumerate(_engawa()) if i not in (0, 1, 5, 6, 7)]
    b = _shift(b, 0.0, -0.6)
    b.append(((0.0, 1.6, -1.64), (7.0, 1.7, 0.03), (0.88, 0.78, 0.62), 0.0))          # 部屋の壁（横に広く）
    for x in (-2.7, -1.8, -0.9, 0.0, 0.9, 1.8, 2.7):                                 # たたみのへり
        b.append(((x, 0.004, 0.0), (0.012, 0.004, 2.4), (0.42, 0.36, 0.22), 0.0))
    b.append(((0.0, 0.004, 0.45), (3.0, 0.004, 0.012), (0.42, 0.36, 0.22), 0.0))
    b += _kaki_board(*BOARD_A)
    if second:
        b += _kaki_board(*BOARD_B)
    b += [((0.72, 0.1, 0.05), (0.2, 0.1, 0.14), WOOD_D, 0.02),                       # 小さな机
          ((0.66, 0.215, 0.05), (0.06, 0.015, 0.09), (0.15, 0.14, 0.16), 0.01),       # すずり
          ((0.82, 0.215, 0.02), (0.05, 0.02, 0.05), (0.86, 0.3, 0.3), 0.01, False, "cyl"),   # 朱墨のお皿
          ((-1.9, 0.12, -1.15), (0.22, 0.12, 0.2), WOOD, 0.01),                       # 鏡餅の台
          ((-1.9, 0.33, -1.15), (0.17, 0.09, 0.17), MOCHI_W, 0.0, False, "ball"),
          ((-1.9, 0.47, -1.15), (0.12, 0.07, 0.12), MOCHI_W, 0.0, False, "ball"),
          ((-1.9, 0.57, -1.15), (0.06, 0.05, 0.06), (1.0, 0.6, 0.15), 0.0, False, "ball")]
    L = _oshogatsu_look(b, sky=((1.2, 1.1, 0.92), (1.25, 1.15, 0.95)), warm=True)
    L.ground_col = TATAMI
    return L


KAKI_ROOM = _kaki_room()
KAKI_ROOM2 = _kaki_room(second=True)


def _char_pt(board, i):
    return (board[0], KAKI_TOP - KAKI_H * i, board[1] + 0.02)


def _shodo(text, board, first=0, red=False, done=False):
    x, y, z = _char_pt(board, 0)
    return f"{text}@{x},{y},{z},{KAKI_H},{first},{'red' if red else 'ink'}" + (",done" if done else "")


def _brush(hand, tip, ink=(0.08, 0.07, 0.07)):
    d = tuple(tip[i] - hand[i] for i in range(3))
    n = math.hypot(*d) or 1.0
    back = tuple(hand[i] - d[i] / n * 0.12 for i in range(3))
    neck = tuple(tip[i] - d[i] / n * 0.05 for i in range(3))
    return _beads(back, neck, 0.018, (0.82, 0.6, 0.35)) + [(tip, (0.03, 0.03, 0.03), ink, 0.0, False, "ball")]


def _stroke_tip(t, board, i):
    """筆の先：i 文字目のまわりを、はね・はらいのように動く"""
    c = _char_pt(board, i)
    return (c[0] + 0.05 * math.sin(t * 11.0) + 0.02 * math.sin(t * 23.0),
            c[1] + 0.045 * math.cos(t * 7.5), c[2] + 0.025)


K1_WRITE0 = 1.0   # 書きはじめる時刻（1文字0.75秒）


def _k1_state(t):
    write = K1_WRITE0 <= t < K1_WRITE0 + 1.5
    done = smooth(min(max(t - (K1_WRITE0 + 1.7), 0) / 0.6, 1.0))
    r = renren(x=-0.62, z=0.0, pose="stand", yaw=lerp(1.0, 0.35, done), blink=_nblink(t, 2),
               expression="happy" if done > 0.5 else "normal", mouth_open=0.0, blush=0.45,
               eye_size=lerp(1.0, 1.1, done), head_tilt=0.04 * math.sin(t * 1.3) + 0.08 * done,
               tail_wag=lerp(0.2, 0.9, done) * math.sin(t * 9))
    if t < K1_WRITE0 + 1.5:
        i = 0 if t < K1_WRITE0 + 0.75 else 1
        tip = _stroke_tip(t, BOARD_A, i) if write else (BOARD_A[0] - 0.05, KAKI_TOP + 0.08, BOARD_A[1] + 0.12)
        hand = (tip[0] - 0.2, tip[1] - 0.04, tip[2] + 0.12)
        r.hands = (_to_local(r, *hand), (-0.12, 0.3, 0.25))
    else:
        up = (0.3, lerp(0.55, 0.85, done), 0.22)                     # 筆をかかげて、得意げ
        r.hands = (up, (-0.3, 0.28, 0.12))
        hand = _to_world(r, *up)
        tip = (hand[0] + 0.02, hand[1] + 0.2, hand[2] - 0.03)
    return r, hand, tip


def _k1_cam(u):
    t = u * 240 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.35, 0.25, e), 1.0, lerp(3.0, 2.75, e)), (-0.12, 0.72, -0.2), 40, t)


def _k1_char(u):
    return _k1_state(u * 240 / FPS)[0]


def _k1_extra(u):
    _, hand, tip = _k1_state(u * 240 / FPS)
    return _brush(hand, tip)


def _k2_lala(t):
    arrive = smooth(min(t / 2.2, 1.0))
    walking = t < 2.2
    x = lerp(1.9, 0.8, arrive)
    kw = biped_walk(t) if walking else dict(pose="stand")
    la = lala(x=x, z=0.08, yaw=lerp(-1.2, -0.75, arrive), expression="smug", mouth_open=0.35,
              blink=_nblink(t, 3), blush=0.35, tail_wag=0.6 * math.sin(t * 5), **kw)
    la.x = x
    pick = t > 4.2
    write = 5.2 <= t < 6.7
    if not pick:
        hand, tip = None, None
    else:
        if write:
            i = 2 if t < 5.95 else 3
            tip = _stroke_tip(t * 1.1, BOARD_A, i)
        else:
            tip = (BOARD_A[0] + 0.12, KAKI_TOP - KAKI_H * 2 + 0.1, BOARD_A[1] + 0.14) if t < 5.2 else \
                (BOARD_A[0] + 0.32, 0.55, BOARD_A[1] + 0.3)
        hand = (tip[0] + 0.2, tip[1] - 0.04, tip[2] + 0.12)
        la.hands = (None, _to_local(la, *hand))
    if t > 6.9:
        la.expression = "wink"
        la.hands = (None, (-0.12, 0.62, 0.3))    # 口もとに手を当てて、くすっ
        hand = _to_world(la, -0.12, 0.62, 0.3)
        tip = (hand[0] - 0.04, hand[1] + 0.16, hand[2] + 0.02)
    return la, hand, tip


def _k2_cam(u):
    t = u * 250 / FPS
    e = smooth(u)
    return _hand_cam((lerp(0.45, 0.35, e), 0.98, lerp(2.9, 2.65, e)), (0.35, 0.68, -0.2), 40, t)


def _k2_char(u):
    return _k2_lala(u * 250 / FPS)[0]


def _k2_extra(u):
    _, hand, tip = _k2_lala(u * 250 / FPS)
    if hand is None:        # 机の上に置いてある筆
        return _brush((0.62, 0.225, 0.14), (0.82, 0.225, 0.1))
    return _brush(hand, tip, ink=(0.78, 0.15, 0.18))


def _k3_cam(u):
    t = u * 300 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.3, -0.2, e), 1.1, lerp(3.5, 3.25, e)), (-0.25, 0.7, -0.15), 46, t)


def _k3_char(u):
    t = u * 300 / FPS
    see = smooth(min(max(t - 0.6, 0) / 0.5, 1.0))
    panic = t > 4.4
    flap = math.sin(t * 13.0)
    a = aiai(x=-1.3, z=0.3, yaw=lerp(0.55, 0.35, see), blink=_nblink(t, 5), eye_size=lerp(1.0, 1.25, see),
             mouth_open=0.0, blush=lerp(0.4, 1.0, smooth(min(max(t - 1.0, 0) / 1.5, 1.0))),
             expression="happy" if t > 6.5 else "normal",
             hands=G_CHEEK if t > 1.3 else G_CLASP, head_tilt=0.1 * see + 0.04 * math.sin(t * 1.9),
             tail_wag=0.3 * math.sin(t * 4))
    r = renren(x=-0.5, z=0.35, pose="stand", yaw=lerp(0.6, -0.6, smooth(min(max(t - 4.2, 0) / 0.35, 1.0))),
               blink=_nblink(t, 1), eye_size=lerp(1.0, 1.3, see), mouth_open=0.0, blush=lerp(0.5, 1.0, see),
               hands=((0.36, 0.5 + 0.12 * flap, 0.2), (-0.36, 0.5 - 0.12 * flap, 0.2)) if panic else G_SPREAD,
               head_tilt=0.05 * flap if panic else 0.0, ear_droop=0.0, tail_wag=0.9 * math.sin(t * 14) if panic else 0.0)
    la = lala(x=1.05, z=-0.05, yaw=-0.55, pose="stand", expression="smug" if t < 7.5 else "wink", mouth_open=0.35,
              blink=_nblink(t, 3), blush=0.35, hands=(None, (-0.12, 0.62, 0.3)), head_tilt=-0.1,
              tail_wag=0.6 * math.sin(t * 5))
    if panic:
        r.x += 0.015 * math.sin(t * 17)
    return [a, r, la]


def _k4_cam(u):
    t = u * 480 / FPS
    e = smooth(u)
    return _hand_cam((lerp(-0.15, -0.2, e), 1.15, lerp(4.2, 4.0, e)), (-0.15, 0.66, -0.15), 50, t, 0.7)


def _k4_char(u):
    t = u * 480 / FPS
    arrive = smooth(min(t / 2.4, 1.0))
    wob = math.sin(t * 7.0) if t < 2.4 else 0.0
    k = kokoron(x=lerp(2.6, 1.7, arrive), z=0.15, yaw=lerp(-0.6, -0.35, arrive), expression="happy", blink=1.0,
                blush=0.5, mouth_open=0.0, head_tilt=0.08 * wob + 0.05 * math.sin(t * 0.8), bob=0.02 * abs(wob))
    laugh = abs(math.sin(t * 6.0)) if 6.8 < t < 9.0 else 0.0
    a = aiai(x=-1.35, z=0.3, yaw=0.4, blink=_nblink(t, 5), expression="happy" if t > 6.5 else "normal",
             mouth_open=0.0, blush=0.6, hands=G_CLASP if t > 6.5 else G_CHEEK,
             head_tilt=0.08 + 0.04 * laugh, squash=1 + 0.02 * laugh, tail_wag=0.4 * math.sin(t * 4))
    relief = t > 10.5
    r = renren(x=-0.62, z=0.35, pose="stand", yaw=0.45, blink=_nblink(t, 2),
               expression="happy" if t > 6.5 else "normal", mouth_open=0.0, blush=0.7 if not relief else 0.5,
               hands=((0.22, 0.62, 0.3), (-0.3, 0.28, 0.12)) if relief else G_SPREAD,
               head_tilt=-0.08 if relief else 0.03 * laugh, tail_wag=0.6 * math.sin(t * 6))
    la = lala(x=-2.05, z=0.05, yaw=0.35, pose="stand", expression="wink" if t > 14.0 else "smug",
              mouth_open=0.35, blink=_nblink(t, 3), blush=0.4,
              hands=((0.3, 0.75, 0.2), (-0.1, 0.3, 0.25)) if t > 14.0 else (None, (-0.12, 0.62, 0.3)),
              tail_wag=0.6 * math.sin(t * 5))
    return [_breathe(a, t, 0.3), r, la, _breathe(k, t, 1.0, 0.025)]


KAKI_SHOTS = [
    Shot("1_genki", 240, _k1_cam, _k1_char, KAKI_ROOM, music="sunny", extra=_k1_extra,
         sfx=[(K1_WRITE0 + 1.75, "twinkle", 0.5)], lines=[
        Line(None, "お正月の 書き初め@r", 0.0, 10.0, style="caption"),
        Line(None, _shodo("元気", BOARD_A), K1_WRITE0, 10.0, style="shodo"),
        Line("renren", "よーし…… えいっ！ とりゃっ！", 0.3, 2.6),
        Line("renren", "できたっ！ 今年の 目標は 『元気』！", 3.0, 7.0),
        Line(None, "", 3.0, 10.0, style="sparkle"),
    ]),
    Shot("2_itazura", 250, _k2_cam, _k2_char, KAKI_ROOM, music="mischief", extra=_k2_extra,
         sfx=[(0.3, "whoosh", 0.3), (7.0, "twinkle", 0.4)], lines=[
        Line(None, "……その すきに@r", 0.0, 10.5, style="caption"),
        Line(None, _shodo("元気", BOARD_A, done=True), 0.0, 10.5, style="shodo"),
        Line(None, _shodo("な恋", BOARD_A, first=2, red=True), 5.2, 10.5, style="shodo"),
        Line("renren", "ちょっと お茶 いれてくるね〜", 0.2, 2.2),
        Line("lala", "あら…… 元気だけじゃ つまらないわね♡", 2.5, 5.0),
        Line(None, "こそこそ@0.78,0.2", 5.2, 6.8, style="onoma"),
        Line("lala", "ちょこっと 足して あ・げ・る♡", 7.0, 10.0),
    ]),
    Shot("3_dokiri", 300, _k3_cam, _k3_char, KAKI_ROOM, music="flustered",
         sfx=[(1.0, "shock", 0.5)], lines=[
        Line(None, _shodo("元気", BOARD_A, done=True), 0.0, 12.5, style="shodo"),
        Line(None, _shodo("な恋", BOARD_A, first=2, red=True, done=True), 0.0, 12.5, style="shodo"),
        Line("aiai", "", 0.8, 3.5, style="surprise"),
        Line(None, "", 1.0, 3.0, style="burst"),
        Line("aiai", "れ、 れんれんくん…… 『元気な恋』 って……♡", 1.2, 4.3),
        Line("renren", "", 4.3, 12.5, style="sweat"),
        Line("renren", "ち、 ちがっ……！ ぼ、 ぼくが 書いたのは 『元気』 だけで……！", 4.5, 8.8),
        Line("lala", "ふふっ♡", 9.2, 11.8),
    ]),
    Shot("4_nonbiri", 480, _k4_cam, _k4_char, KAKI_ROOM2, music="healing",
         sfx=[(3.0, "sparkle", 0.4)], lines=[
        Line(None, _shodo("元気", BOARD_A, done=True), 0.0, 20.0, style="shodo"),
        Line(None, _shodo("な恋", BOARD_A, first=2, red=True, done=True), 0.0, 20.0, style="shodo"),
        Line(None, _shodo("のんびり", BOARD_B, done=True), 0.0, 20.0, style="shodo"),
        Line("kokoron", "", 2.4, 20.0, style="glow"),
        Line("kokoron", "ぼくはねぇ〜、 『のんびり』 って 書いたよぉ〜", 2.6, 6.5),
        Line("aiai", "ふふっ、 こころんくんらしいね♪", 6.8, 9.6),
        Line("renren", "……ぼくも 今年は のんびり いこうかな", 10.0, 13.6),
        Line("lala", "今年も 楽しく なりそうね♡", 14.0, 16.6),
        Line("narrator", "今年の 目標は、 みんな それぞれ。", 16.9, 19.8, style="subtitle"),
    ]),
]


SCENES = {"snow": SNOW_SHOTS, "renren": RENREN_SHOTS, "renren_sheet": RENREN_SHEET,
          "aiai_sheet": AIAI_SHEET, "lala_sheet": LALA_SHEET,
          "kokoron_sheet": KOKORON_SHEET, "shumu_sheet": SHUMU_SHEET, "shinyu": SHIN_SHOTS, "cast_sheet": CAST_SHEET,
          "bento": BENTO_SHOTS, "date": DATE_SHOTS, "seasons": SEASON_SHOTS, "warm": WARM_SHOTS,
          "bye": BYE_SHOTS, "push": PUSH_SHOTS,
          "reply": REPLY_SHOTS, "sing": SING_SHOTS, "love": LOVE_SHOTS, "peek": PEEK_SHOTS, "night": NIGHT_SHOTS, "hinata": HINATA_SHOTS, "cake": CAKE_SHOTS, "fuwa": FUWA_SHOTS, "yuki": YUKI_SHOTS, "puru": PURU_SHOTS, "chika": CHIKA_SHOTS, "kotatsu": KOTA_SHOTS, "toki": TOKI_SHOTS, "tsun": TSUN_SHOTS, "xmas": XMAS_SHOTS, "seiya": SEIYA_SHOTS, "nigiyaka": NIGI_SHOTS, "hokkori": NEN_SHOTS, "toshikoshi": NYE_SHOTS, "hatsumode": HATSU_SHOTS, "arigato": ARI_SHOTS, "mochi": MOCHI_SHOTS, "kakizome": KAKI_SHOTS}


# 作品ごとのBGM（曲調, シード）。曲調の一覧は `python music.py`
SCENE_MUSIC = {"snow": ("snow", 1), "renren": ("sunny", 1), "bento": ("kitchen", 1),
               "date": ("romance", 1), "seasons": ("sunny", 1), "warm": ("snow", 2), "bye": ("romance", 2), "push": ("mischief", 2), "reply": ("lullaby", 1), "sing": ("snow", 3), "love": ("romance", 3), "peek": ("kitchen", 3), "night": ("lullaby", 2), "hinata": ("healing", 3), "cake": ("kitchen", 4), "fuwa": ("healing", 4), "yuki": ("sunny", 4), "puru": ("healing", 5), "chika": ("romance", 5), "kotatsu": ("healing", 6), "toki": ("healing", 7), "tsun": ("mischief", 6), "xmas": ("snow", 8), "seiya": ("romance", 9), "nigiyaka": ("snow", 9), "hokkori": ("healing", 9), "toshikoshi": ("sunny", 9), "hatsumode": ("romance", 10), "shinyu": ("sunny", 11), "arigato": ("romance", 12), "mochi": ("march", 12), "kakizome": ("mischief", 12)}
CURRENT = "snow"


def use(name):
    """使うシーンを切り替える。"""
    global SHOTS, CURRENT
    if name.endswith("_voice") and name[:-6] in SCENES:   # 声つき版：声の長さに合わせてカットを伸ばす
        SHOTS = fit_to_voice(SCENES[name[:-6]])
        CURRENT = name
        return
    if name not in SCENES:
        raise SystemExit(f"シーン '{name}' はありません（{', '.join(SCENES)}）")
    SHOTS = SCENES[name]
    CURRENT = name


def fit_to_voice(shots, pad=0.35):
    """声（VOICEVOX）の長さに合わせて、カットごとに時間を伸ばした版を返す。
    動き・表情・セリフの位置関係は保ったまま、カット全体をゆっくりにする。"""
    import dataclasses
    import voice
    out = []
    for s in shots:
        f = 1.0
        for ln in s.lines:
            if ln.speaker in voice.VOICES and ln.text and ln.style != "hearts":
                x, _ = voice.synth(ln.speaker, ln.text, (getattr(ln, "voice", None) or ln.style == "think"))
                f = max(f, (len(x) / voice.SR + pad) / max(ln.end - ln.start, 0.1))
        lines = [dataclasses.replace(ln, start=ln.start * f, end=ln.end * f) for ln in s.lines]
        sfx = [(t * f, *rest) for t, *rest in s.sfx]
        out.append(dataclasses.replace(s, frames=int(round(s.frames * f)), lines=lines, sfx=sfx, slow=f))
    return out


def total_frames():
    return sum(s.frames for s in SHOTS)


def characters_at(shot, u):
    """そのフレームのキャラ。セリフを話しているキャラは口が自動で動く（口パク）。"""
    ch = shot.character(u)
    if not shot.lines:
        return ch
    import overlay
    t = u * (shot.frames - 1) / FPS
    for c in (ch if isinstance(ch, (list, tuple)) else [ch]):
        m = overlay.mouth_for(shot, t, c.kind)
        if m is not None:
            c.mouth_open = m
    return ch


def frame_info(i):
    """全体フレーム番号 → (ショット, u, ショット開始フレーム)"""
    start = 0
    for s in SHOTS:
        if i < start + s.frames:
            local = i - start
            u = local / max(s.frames - 1, 1)
            return s, u, start
        start += s.frames
    raise IndexError(i)


def footstep_times():
    """サウンド用：足音のタイミング（秒）"""
    out, start = [], 0
    for s in SHOTS:
        if s.walking:
            dur = s.frames / FPS
            k = 1
            hz = STEP_HZ / s.slow
            while k / hz < dur:
                out.append(start / FPS + k / hz)
                k += 1
        start += s.frames
    return out


def cut_times():
    out, start = [], 0
    for s in SHOTS:
        out.append(start / FPS)
        start += s.frames
    return out
