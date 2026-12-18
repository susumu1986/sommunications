# Little imp bunny "Lala-chan" — character design notes

Design rules for drawing Lala-chan in 3D. Implementation: `characters/lala.py` (builds on Aiai-chan's bunny body)
Model sheet: `python make_video.py sheet --character lala`

## Basic info
- Name: **Lala-chan** (小悪魔うさぎのララちゃん, a little imp bunny)
- **Voice: a sexy big-sister voice** (set by the user)
- **Amused by the romance between Renren-kun and Aiai-chan**, and enjoys stirring it up.
- Personality: mischievous and playful. Likes whispering in Renren-kun's ear to tease him. Into marshmallows by the campfire and potion-making.
- Call her from the app with: `Character(kind="lala")`, or the shortcut `scene.lala(...)` (sitting pose and mischievous open-mouth smile by default)
- Proportions: a round chibi bunny. Slightly smaller and plumper than Aiai-chan. **Long ears, about as long as Aiai-chan's**, spreading slightly outward.
- Poses: `pose="sit"` (default) / `pose="stand"` (walks with `walk_phase`)

## Colors
| Part | Color (RGB 0–1) |
|---|---|
| Fur | **pink** `(0.96, 0.63, 0.66)` (matched to the comics; lighter pink around the mouth) |
| Inside the ears | deep pink `(0.93, 0.50, 0.50)` |
| Cheek blush | deep pink `(0.95, 0.44, 0.42)`, darker than Aiai-chan's |
| Eyes | big and dark `(0.14, 0.07, 0.05)` with highlights; one short eyelash flick at each outer corner |
| Mouth | **a "D"-shaped open smile, flat on top** (pink tongue showing) — her signature mischievous look |
| Horns | reddish-purple dark brown `(0.34, 0.17, 0.26)`, **pinkish-red gloss on the front** |
| Wings, devil tail | **deep purple** `(0.30, 0.20, 0.34)` |
| Witch hat | violet `(0.40, 0.32, 0.46)`, band `(0.52, 0.42, 0.70)` |

## Imp parts
- **Horns**: just outside the base of the ears, **curving outward**, with pinkish-red gloss on the front.
- **Bat wings**: on her back, opening outward. Points facing up, scalloped (wavy) lower edge. Animate them flapping with `tail_wag`.
- **Devil tail**: a thin tail that curls up from her bottom, ending in a **spade (diamond)** tip.
- **Witch hat** (optional): `props=("witch_hat",)`. A drooping brim and a tip bent to the side. Her ears go inside the hat; her horns poke out.

## Expressions and motion
- **`expression="smug"` (half-lidded, mischievous smile) is her signature look**. `expression="normal" / "happy" / "wink"`, `mouth_open` (0 closes it to an "ω"), `blink`, `head_tilt`, `look_up`
- `tail_wag`: flaps the wings and swings the tail
- `arm_raise`, `bob`, `squash`, `yaw`: same as Aiai-chan

## Ideas for the future (from the source illustrations)
- Toasting a marshmallow over a campfire
- Whispering in Renren-kun's ear (Renren-kun breaks into a sweat)
- Holding a potion bottle with a spell book open, wearing the witch hat
- A pink apron

- **頭身（2026-12 更新）**：参考イラストに合わせて頭を大きく（`HEAD_SCALE`、首の付け根を中心に拡大）。ちびキャラらしい大きな頭と小さめの体を保つこと。
