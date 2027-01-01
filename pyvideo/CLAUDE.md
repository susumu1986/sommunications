# pyvideo working notes (for Claude)

- An app that makes 3D animation with Python only (NumPy SDF raymarching + SciPy audio + ffmpeg).
- **Registered character: Shiba Inu "Renren-kun"**. When the user mentions "Renren" or "Renren-kun",
  use `characters/renren.py` and follow the design rules in `characters/RENREN.md` (colors, eyebrow dots, ω mouth, expressions).
- Always work in this order: `preview` (low resolution) / `sheet` → look at the images and fix problems yourself → then the full render.
- **Registered character: white bunny "Aiai-chan"**: `characters/aiai.py`, design notes in `characters/AIAI.md` (watch out: long eyelashes make her look angry).
- **Registered character: little imp bunny "Lala-chan"**: `characters/lala.py`, design notes in `characters/LALA.md` (pink, horns, bat wings, devil tail, D-shaped smile, optional witch hat).
- **Registered character: comforting penguin "Kokoron-kun"**: `characters/kokoron.py`, design notes in `characters/KOKORON.md` (round egg shape, two-lobed white face, calm closed eyes by default, mug and snorkel props, slow and gentle movements).
- **Registered character: human boy "Shumu-kun" (しゅむくん)**: `characters/shumu.py`, design notes in `characters/SHUMU.md` (made from the user's photo: side-parted swept light-brown hair, straight brows, brown eyes, black/red/white high-neck jersey; same size as Renren). Voice: 玄野武宏.
- **Read `characters/CAST.md` for personalities, voices, relationships and how each character talks** (the user-set "Voice and personality" table at the top takes priority) (summarized from 11 four-panel comics). Use `python make_video.py sheet --character cast` to check all four side by side.
- To put several characters in one shot, return a list from `Shot.character`.
- Scenes are listed in `scene.SCENES` (snow / renren / renren_sheet / aiai_sheet / lala_sheet / kokoron_sheet / cast_sheet). Pick one with `--scene`.
- To add a new character, put it under `characters/` and add it to `REGISTRY`.
- **セリフ（吹き出し・字幕）**: `Shot(..., lines=[Line("aiai", "セリフ", 開始秒, 終了秒, style=...)])`。style は bubble / think（心の声）/ subtitle / both。話し手が画面外なら自動で字幕。話しているキャラは自動で口パクする。実装は `overlay.py`。セリフの文言だけ直したときは `python make_video.py lines --scene ...` → `encode` で、3Dを描き直さずに済む。
- セリフは `characters/CAST.md` の声・性格に合わせて書く（れんれん：明るく頼れるが恋愛だと噛む／あいあい：可愛らしく家庭的／ララ：色っぽいお姉さん口調で面白がる／こころん：のんびり語尾を伸ばす／しゅむ：明るくて優しい、相手を気づかう、れんれんの親友・ほかの3人とも友達）。見本は scene.py の `BENTO_SHOTS`（`--scene bento`）。
- **BGM**: `music.py` が曲調（MOODS）×シードで作曲・演奏する。曲調は snow / romance / sunny / kitchen / mischief / healing / flustered / lullaby / march / rain（一覧は `python music.py`、試聴用は `python music.py demo`）。作品ごとの既定は `scene.SCENE_MUSIC`、カットごとに変えるなら `Shot(..., music="mischief")`（0.8秒でクロスフェード）。一時的に変えるなら `make_video.py encode --music healing --music-seed 3`（3D描き直し不要）。
- キャラのテーマ曲：れんれん=sunny、あいあい=kitchen、ララ=mischief、こころん=healing。照れ・あたふた=flustered、デート=romance。
- **効果音**: `sfx.py`（pop / poyon / twinkle / boing / whoosh / sparkle / shock、すべて合成）。吹き出し=pop、心の声=poyon、ハート=twinkle が自動で鳴る。任意の場所は `Shot(..., sfx=[(秒, "boing")])`。試聴は `python sfx.py`。
- **声（VOICEVOX）**: `voice.py`。`python voice.py setup` で音声モデルを入れる（利用規約への同意はユーザー本人が行う。Claudeが代わりに同意しない）。入っていれば、セリフを読み上げ・声の大きさで口パク・BGMを下げる・最後に「VOICEVOX:話者名」のクレジットを自動で入れる。キャラと話者の対応は `voice.VOICES`。入っていなければ従来どおり字幕のみ。声がセリフの表示時間に収まらない作品は `--scene <名前>_voice`（例: date_voice）で、声の長さに合わせてカットを自動で伸ばした声つき版を作る。音声データは /home/user/voicevox/core（ユーザーは無料分の利用規約に同意済み）。
- **演出（Line の style）**: shiver（ぶるぶる青線）/ breath（白い息）/ glow（ぽかぽかオーラ）/ warm（画面全体をあたたかく）/ surprise（はっ！の線）/ burst（ドキッ！の集中線）/ gloom（どんより雲）/ sweat（汗）/ tears（笑い泣き）/ sparkle（きらきら）/ phone（スマホ画面: "me:送った文" / "you:届いた文" / "ad"）/ pikon（ピコン！）/ caption（左上の「夜」など）/ clock（時計 "2:00"）/ hearts。warm の文言を "pink" にするとピンク＋ハート。文言は "" にする。見本は `WARM_SHOTS`（`--scene warm`、四コマ「こころんくんは あったかい」）。
- だきつく・さわる：`scene.reach(キャラ, x, y, z)` で片腕の手先をワールド座標へ。環境音は `Look(ambience="quiet")` などで指定できる。
- 声の種類をセリフごとに変える：`Line(..., voice="びくびく")`（VOICEVOX のスタイル名。れんれんの震え声=びくびく）。セリフ中の（震え声）（小声）は読み上げない。
- 動く小物：`Shot(..., extra=関数)` で、コマごとに箱（Look.boxes と同じ形）を足せる（杵・お盆など。見本 `MOCHI_SHOTS`）。キャラの手の位置との変換は `_to_world` / `_to_local`。
- 小物：`props=("phone",)` でスマホを両手で持つ（おすわり＋arm_raise≈1）。家具は `Look(boxes=...)`（ベッド・壁・窓。見本 `scene._bedroom`、`--scene reply`）。
- **細かいしぐさ（れんれんくん系）**: `Character(hands=(右手, 左手), head_turn=, lean=, ear_droop=, eye_size=)`。hands はおすわりのローカル座標（見本の G_CLASP / G_BANZAI / G_FHEART / G_HUG など）。`props=("heart",)` で両手の間にハート。キーフレームは `scene._kf` / `_love`（`--scene love`、縦長 720×1280）。歌詞テロップは `Line(None, "I love you ♡", 0, 3, style="lyric")`。
- 細かいしぐさは あいあいちゃん（と継承キャラ）でも使える。`press=1` でガラスに顔をむぎゅっ。丸窓の演出は `Line(None, "", 0, T, style="porthole")`（"haze" で窓がピンクにくもる）、黒字の歌詞は style="lyricink"。見本 `--scene peek`（縦長）。
- れんれんくんの小物：`props=("nightcap",)` ナイトキャップ、`("snack",)` おやつの袋（両手の間）、`tired=1` で目の下にくま。`hands` を指定すると phone も両手の間に来る。見本 `--scene night`（縦長、テレビ部屋 `_tv_room()`・宇宙 `VOID`・分身 `_clones`）。
- **画風（4コマに合わせたイラスト調）**: `Look(outline=True, toon=...)` のとき、キャラはベタ塗り＋やわらかい影1段、頭・耳・体・腕・脚・しっぽの境目にも太いこげ茶の線、仕上げに紙の質感と暖かい色味（`renderer.py`）。頭身・目・体形は漫画の設定画（れんれん・あいあいの3体並びの画像）に合わせてある。以後の作品はこの画風で作る（ユーザー指定）。
