"""キャラクターの声（VOICEVOX）。

VOICEVOX が入っていれば、セリフ（Line）を各キャラの声で読み上げ、
  ・音声を作品の音に混ぜる（BGMは声の間だけ少し下げる）
  ・声の大きさに合わせて口を動かす（口パク）
を自動で行う。入っていなければ何もしない（これまでどおり字幕と吹き出しだけ）。

セットアップ（初回のみ。音声モデルの利用規約への同意が必要）:
  python voice.py setup        # 利用規約を表示し、同意するとダウンロード
  python voice.py test         # 4人の声を試聴用に書き出す
"""
import hashlib
import json
import os
import subprocess
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.abspath(__file__))
CORE = os.environ.get("VOICEVOX_CORE_DIR", os.path.join(os.path.dirname(ROOT), "voicevox", "core"))
CACHE = os.path.join(ROOT, "output", "voice_cache")
SR = 44100
ENV_FPS = 100   # 口パク用の音量の時間分解能（1秒あたり）

# キャラ → (話者名, スタイル名, 話し方)。CAST.md の声の設定から選んだもの。好みで変えてよい。
VOICES = {
    "renren": ("白上虎太郎", "ふつう", dict(speed=1.08, pitch=0.0, intonation=1.25)),   # 明るく元気・頼れる
    "aiai": ("雨晴はう", "ノーマル", dict(speed=1.0, pitch=0.02, intonation=1.15)),      # 可愛らしく家庭的
    "lala": ("もち子さん", "セクシー／あん子", dict(speed=0.94, pitch=0.0, intonation=1.1)),   # 色っぽいお姉さん
    "kokoron": ("猫使ビィ", "おちつき", dict(speed=0.86, pitch=0.0, intonation=1.0)),    # ほのぼの
    "shumu": ("玄野武宏", "ノーマル", dict(speed=1.05, pitch=0.01, intonation=1.3)),    # 明るくて優しい
    "narrator": ("No.7", "読み聞かせ", dict(speed=0.95, pitch=0.0, intonation=1.05)),   # ナレーション（やさしい語り）
}
# 規約で表記が決まっている話者（それ以外は話者名そのまま）
CREDIT_NAME = {"もち子さん": "もち子(cv 明日葉よもぎ)"}
THINK_STYLES = ("ささやき", "ヒソヒソ", "囁き")   # 心の声はささやき声があれば使う

_syn = None
_metas = None


def available():
    try:
        import voicevox_core  # noqa: F401
    except ImportError:
        return False
    return bool(_find("libvoicevox_onnxruntime", ".so")) and os.path.isdir(os.path.join(CORE, "dict")) \
        and bool(_vvms())


def _find(prefix, suffix):
    for dp, _, fs in os.walk(CORE):
        for f in fs:
            if f.startswith(prefix) and suffix in f:
                return os.path.join(dp, f)
    return None


def _vvms():
    out = []
    for dp, _, fs in os.walk(CORE):
        out += [os.path.join(dp, f) for f in fs if f.endswith(".vvm")]
    return sorted(out)


def _dict_dir():
    for dp, ds, _ in os.walk(os.path.join(CORE, "dict")):
        for d in ds:
            if d.startswith("open_jtalk_dic"):
                return os.path.join(dp, d)
    return os.path.join(CORE, "dict")


def synthesizer():
    global _syn, _metas
    if _syn is None:
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=_find("libvoicevox_onnxruntime", ".so"))
        _syn = Synthesizer(ort, OpenJtalk(_dict_dir()))
        for p in _vvms():
            with VoiceModelFile.open(p) as m:
                _syn.load_voice_model(m)
        _metas = _syn.metas()
    return _syn


def style_id(kind, think=False):
    synthesizer()
    name, style, _ = VOICES[kind]
    for sp in _metas:
        if sp.name == name:
            styles = {s.name: s.id for s in sp.styles}
            if isinstance(think, str):   # Line(voice="びくびく") のように声の種類を指定
                return styles.get(think, styles.get(style, next(iter(styles.values())))), name
            if think:
                for st in THINK_STYLES:
                    if st in styles:
                        return styles[st], name
            return styles.get(style, next(iter(styles.values()))), name
    raise KeyError(f"VOICEVOXに話者「{name}」が見つかりません（voice.py の VOICES を変えてください）")


def _clean(text):
    import re
    text = re.sub(r"@r$", "", text)
    text = re.sub(r"（(震え声|小声|ささやき|独り言|ひとりごと|絶望|ほわぁ|うっとり|ぎゅっ)）", "", text)   # ト書きは読まない
    return text.replace("（", "").replace("）", "").replace("♡", "").replace("〜", "ー").replace("～", "ー").strip()


def key(kind, text, think):
    h = hashlib.sha1(json.dumps([kind, VOICES[kind], text, think], ensure_ascii=False).encode()).hexdigest()[:16]
    return os.path.join(CACHE, f"{kind}_{h}")


def synth(kind, text, think=False):
    """(音声 44.1kHz mono float, 口パク用の音量カーブ) を返す。キャッシュあり。"""
    base = key(kind, text, think)
    if os.path.exists(base + ".wav"):
        sr, x = wavfile.read(base + ".wav")
        return x.astype(np.float32) / 32767, np.load(base + ".env.npy")
    syn = synthesizer()
    sid, _ = style_id(kind, think)
    q = syn.create_audio_query(_clean(text), sid)
    opt = VOICES[kind][2]
    q.speed_scale = opt.get("speed", 1.0)
    q.pitch_scale = opt.get("pitch", 0.0)
    q.intonation_scale = opt.get("intonation", 1.0)
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.1
    wav = syn.synthesis(q, sid)
    import io
    sr, x = wavfile.read(io.BytesIO(wav))
    x = x.astype(np.float32) / 32767
    if x.ndim > 1:
        x = x.mean(1)
    x = signal.resample_poly(x, SR, sr).astype(np.float32)
    hop = SR // ENV_FPS
    rms = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same")[::hop])
    env = np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.2).astype(np.float32)
    os.makedirs(CACHE, exist_ok=True)
    wavfile.write(base + ".wav", SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))
    np.save(base + ".env.npy", env)
    return x, env


def prepare(shots):
    """作品の全セリフを先に合成しておく（口パクを3D描画に使うため）。"""
    if not available():
        return []
    used = set()
    for s in shots:
        for ln in getattr(s, "lines", []):
            if ln.speaker in VOICES and ln.text and ln.style != "hearts":
                x, _ = synth(ln.speaker, ln.text, (getattr(ln, "voice", None) or ln.style == "think"))
                dur = len(x) / SR
                if dur > (ln.end - ln.start) + 0.3:
                    print(f"  ⚠ セリフの声（{dur:.1f}秒）が表示時間（{ln.end - ln.start:.1f}秒）より長い: {ln.text}")
                used.add(VOICES[ln.speaker][0])
    return sorted(used)


def fits(shots):
    """すべてのセリフの声が表示時間に収まるか（収まらない作品は *_voice 版で作る）"""
    for s in shots:
        for ln in s.lines:
            if ln.speaker in VOICES and ln.text and ln.style != "hearts":
                x, _ = synth(ln.speaker, ln.text, (getattr(ln, "voice", None) or ln.style == "think"))
                if len(x) / SR > (ln.end - ln.start) + 0.3:
                    return False
    return True


def envelope_at(kind, text, think, t):
    """口パク：声の大きさ（0〜1）。キャッシュが無ければ None。"""
    base = key(kind, text, think)
    p = base + ".env.npy"
    if not os.path.exists(p):
        return None
    env = np.load(p, mmap_mode="r")
    i = int(t * ENV_FPS)
    if i < 0 or i >= len(env):
        return 0.0
    return float(env[i])


def credits(shots):
    """VOICEVOX の利用規約で必要なクレジット表記（例: VOICEVOX:四国めたん）"""
    names = []
    for s in shots:
        for ln in getattr(s, "lines", []):
            if ln.speaker in VOICES and ln.text and ln.style != "hearts":
                n = VOICES[ln.speaker][0]
                if n not in names:
                    names.append(n)
    return ["VOICEVOX:" + CREDIT_NAME.get(n, n) for n in names]


def setup():
    """VOICEVOX の音声モデルなどをダウンロードする。利用規約への同意はダウンローダーがその場で確認する。"""
    d = os.path.dirname(CORE)
    os.makedirs(d, exist_ok=True)
    dl = os.path.join(d, "download")
    if not os.path.exists(dl):
        subprocess.run(["curl", "-sL", "-o", dl,
                        "https://github.com/VOICEVOX/voicevox_core/releases/download/0.16.4/download-linux-x64"], check=True)
        os.chmod(dl, 0o755)
    # 利用規約が表示され、同意を求められます（同意するかどうかはご自身で判断してください）
    subprocess.run([dl, "--only", "onnxruntime", "dict", "models",
                    "--onnxruntime-version", "voicevox_onnxruntime-1.17.3", "--models-version", "0.16.4",
                    "-o", CORE], check=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        setup()
    elif cmd == "test":
        if not available():
            raise SystemExit("VOICEVOX が見つかりません。先に `python voice.py setup` を実行してください。")
        os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
        demo = {"renren": "やあ！ ぼく、れんれん！ 今日もいっしょに がんばろうね！",
                "aiai": "あいあいだよ。おべんとう、つくってきたの。いっしょに たべよ？",
                "lala": "あらあら、ふたりとも顔が真っ赤よ。ふふっ、かわいいわね。",
                "kokoron": "みんなー、だいじょうぶだよー。ゆっくり、いこうねー。",
                "shumu": "やあ、しゅむだよ！ 大丈夫？ 困ったことがあったら、いつでも言ってね！"}
        mix = []
        for k, txt in demo.items():
            x, _ = synth(k, txt)
            mix += [x, np.zeros(int(0.6 * SR), np.float32)]
            print(f"  {k}: {VOICES[k][0]}（{VOICES[k][1]}）「{txt}」")
        out = os.path.join(ROOT, "output", "voice_test.wav")
        wavfile.write(out, SR, (np.concatenate(mix) * 32767 * 0.9).astype(np.int16))
        print("→", out)
    else:
        print(__doc__)
        print("使える状態:", "はい" if available() else "いいえ（python voice.py setup が必要）")
