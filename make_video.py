#!/usr/bin/env python3
"""Pythonだけで短編3Dアニメを作るアプリ。

  python make_video.py preview          # 低解像度で全カットを描き、コンタクトシートで確認
  python make_video.py render           # 本番描画（途中で落ちても続きから再開）
  python make_video.py all              # 描画 → 音声合成 → mp4書き出し まで一括
  python make_video.py encode           # 既にあるフレームと音をmp4にまとめる（セリフもここで重ねる）
  python make_video.py lines            # セリフ（吹き出し・字幕）だけ重ね直す。3Dは描き直さない
  python make_video.py sheet [--character aiai]  # キャラの設定画（正面・横・後ろ・表情）

  --scene snow | renren                  # 作品の切り替え（既定: snow）
"""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

from PIL import Image, ImageDraw

import audio
import scene

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def frame_path(d, i):
    return os.path.join(d, f"frame_{i:05d}.png")


def render_one(i, w, h, d, scene_name):
    import renderer  # 子プロセスで読み込む
    scene.use(scene_name)
    shot, u, _ = scene.frame_info(i)
    img = renderer.render_frame(shot, u, i / scene.FPS, w, h)
    tmp = frame_path(d, i) + ".tmp.png"
    Image.fromarray(img).save(tmp)
    os.replace(tmp, frame_path(d, i))  # 書きかけのファイルを残さない
    return i


def render_frames(frames, w, h, d, workers, scene_name, retries=5):
    """描画済みフレームは飛ばす。ワーカーが落ちたら残りから再開する。"""
    os.makedirs(d, exist_ok=True)
    for attempt in range(retries + 1):
        todo = [i for i in frames if not os.path.exists(frame_path(d, i))]
        if not todo:
            return
        done0 = len(frames) - len(todo)
        if done0:
            print(f"  {done0} フレームは描画済み → 残り {len(todo)} フレームから再開")
        t0 = time.time()
        try:
            with ProcessPoolExecutor(workers) as ex:
                futs = [ex.submit(render_one, i, w, h, d, scene_name) for i in todo]
                for k, f in enumerate(as_completed(futs), 1):
                    f.result()
                    el = time.time() - t0
                    eta = el / k * (len(todo) - k)
                    print(f"\r  {done0 + k}/{len(frames)}  {el / k:.1f}s/frame  残り約{eta / 60:.1f}分 ",
                          end="", flush=True)
            print()
        except (BrokenProcessPool, MemoryError) as e:
            print(f"\n  ⚠ レンダリングが落ちました ({e!r})。再開します… [{attempt + 1}/{retries}]")
    raise SystemExit("再試行の上限に達しました")


def contact_sheet(d, frames, path, cols=6):
    ims = [Image.open(frame_path(d, i)) for i in frames]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 16)), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for k, (i, im) in enumerate(zip(frames, ims)):
        x, y = (k % cols) * w, (k // cols) * (h + 16)
        sheet.paste(im, (x, y + 16))
        shot, _, _ = scene.frame_info(i)
        dr.text((x + 4, y + 2), f"#{i} {shot.name}", fill=(230, 230, 230))
    sheet.save(path)
    return path


def has_lines():
    return any(getattr(s, "lines", None) for s in scene.SHOTS)


def compose_frames(src, dst, frames):
    """描画済みフレームにセリフ（吹き出し・字幕）を重ねる。3D描画のやり直しは不要。"""
    import overlay
    os.makedirs(dst, exist_ok=True)
    credit = []
    try:   # VOICEVOX の声を使ったら、規約どおりクレジットを入れる（最後の3秒・右下）
        import voice
        if voice.available() and voice.fits(scene.SHOTS):
            credit = voice.credits(scene.SHOTS)
    except Exception:
        pass
    total = scene.total_frames()
    for i in frames:
        shot, u, start = scene.frame_info(i)
        img = overlay.compose(Image.open(frame_path(src, i)).convert("RGB"), shot, u, (i - start) / scene.FPS)
        if credit and i >= total - 3 * scene.FPS:
            img = overlay.draw_credit(img, credit)
        img.save(frame_path(dst, i))
    return dst


def encode(d, wav, mp4, fps=scene.FPS, crf=18):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps),
           "-i", os.path.join(d, "frame_%05d.png"), "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf),
           "-c:a", "aac", "-b:a", "192k", "-shortest", mp4]
    subprocess.run(cmd, check=True)
    return mp4


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["preview", "render", "audio", "encode", "all", "sheet", "lines"])
    ap.add_argument("--scene", default="snow", help="snow / renren / bento（セリフ入り）")
    ap.add_argument("--character", default="renren", help="sheet: renren / aiai / lala / kokoron / cast（全員）")
    ap.add_argument("--music", default=None, help="BGMの曲調を指定（一覧: python music.py）。省略時は作品ごとの既定")
    ap.add_argument("--music-seed", type=int, default=None, help="BGMのシード。番号を変えると別のメロディになる")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--step", type=int, default=6, help="preview: 何フレームおきに描くか")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    if args.cmd == "sheet":
        args.scene = f"{args.character}_sheet"
    scene.use(args.scene)
    out = os.path.join(OUT, args.scene) if args.scene != "snow" else OUT

    n = scene.total_frames()
    print(f"{len(scene.SHOTS)}カット / {n}フレーム / {n / scene.FPS:.1f}秒 @ {scene.FPS}fps")

    if args.cmd == "sheet":
        d = os.path.join(out, "views")
        frames = list(range(n))
        for i in frames:
            if os.path.exists(frame_path(d, i)):
                os.remove(frame_path(d, i))
        render_frames(frames, 640, 640, d, args.workers, args.scene)
        p = contact_sheet(d, frames, os.path.join(out, "model_sheet.png"), cols=4)
        print(f"→ {p}")
        return

    if args.cmd == "preview":
        d = os.path.join(out, "preview")
        w, h = 384, 216
        frames = list(range(0, n, args.step))
        # プレビューは毎回描き直す（シーンを直したら反映させたいので）
        for i in frames:
            if os.path.exists(frame_path(d, i)):
                os.remove(frame_path(d, i))
        render_frames(frames, w, h, d, args.workers, args.scene)
        if has_lines():
            d = compose_frames(d, os.path.join(out, "preview_lines"), frames)
        p = contact_sheet(d, frames, os.path.join(out, "contact_sheet.png"))
        print(f"→ {p}")
        return

    d = os.path.join(out, f"frames_{args.width}x{args.height}")
    wav = os.path.join(out, "audio.wav")
    mp4 = os.path.join(out, f"movie_{args.width}x{args.height}.mp4")
    if args.cmd in ("render", "all", "preview"):
        try:   # 声を先に作っておく（口パクを声に合わせるため）
            import voice
            used = voice.prepare(scene.SHOTS)
            if used:
                print("→ 声を用意しました:", "、".join(used))
        except Exception as ex:
            print("（声はスキップ:", ex, ")")
    if args.cmd in ("render", "all"):
        render_frames(list(range(n)), args.width, args.height, d, args.workers, args.scene)
    if args.cmd in ("audio", "all", "encode"):
        os.makedirs(out, exist_ok=True)
        audio.build(wav, music_override=args.music, music_seed=args.music_seed)
        print(f"→ {wav}")
    if args.cmd in ("encode", "all", "lines") and has_lines():
        d = compose_frames(d, os.path.join(out, f"final_{args.width}x{args.height}"), list(range(n)))
        print(f"→ セリフを重ねました: {d}")
    if args.cmd in ("encode", "all"):
        print(f"→ {encode(d, wav, mp4)}")


if __name__ == "__main__":
    sys.exit(main())
