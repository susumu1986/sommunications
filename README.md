# pyvideo — Pythonだけで作る短編3Dアニメ生成アプリ

AIの画像・動画モデルも、ダウンロード素材も、既成テクスチャも使わずに、
**形・動き・雪・霧・サウンドをすべてPythonコードで生成**して mp4 を書き出します。

| ファイル | 役割 |
|---|---|
| `scene.py` | カット構成・カメラワーク・キャラの動き（ここを書き換えれば別作品になる） |
| `renderer.py` | NumPyによる3Dレンダラー（SDFレイマーチング、影・AO・霧・降雪） |
| `audio.py` | 風・雪を踏む足音・オルゴール風の旋律をSciPyで合成 |
| `characters/` | registered characters (Shiba Inu **Renren-kun**: `renren.py` + design notes `RENREN.md`) |
| `make_video.py` | プレビュー / 本番描画（途中再開あり） / 書き出しのCLI |

## 使い方

```bash
pip install -r requirements.txt   # ffmpeg も必要
python make_video.py preview      # 384x216で間引き描画 → output/contact_sheet.png で全体を確認
python make_video.py all          # 1080p/24fpsで描画 → 音声合成 → output/movie_1920x1080.mp4
python make_video.py all --width 1280 --height 720   # 解像度変更

# 柴犬れんれんくん
python make_video.py sheet                    # 設定画（正面/斜め/横/後ろ/にっこり/ウインク/首かしげ/見上げ）
python make_video.py preview --scene renren   # 春の花畑ショートの確認
python make_video.py all --scene renren       # → output/renren/movie_1920x1080.mp4
```

## 作り方の流れ（投稿と同じ考え方）

1. **低解像度で全体を描いて並べて確認**（`preview` → コンタクトシート）
2. おかしな点を `scene.py` / `renderer.py` で直して、もう一度 preview
3. 納得したら本番描画。描画済みフレームはスキップされるので、
   **途中で落ちても同じコマンドを再実行すれば続きから再開**します
   （ワーカープロセスがクラッシュした場合は自動で最大5回まで再開）

## Blenderを使いたい場合

Blenderがあるマシンなら、`renderer.render_frame` を「Blenderの `bpy` でシーンを組んで
Cyclesで1枚描く」処理に差し替えれば、残りの仕組み（カット管理・再開・音・書き出し）はそのまま使えます。
