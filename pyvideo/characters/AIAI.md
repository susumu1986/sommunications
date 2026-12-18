# White bunny "Aiai-chan" — character design notes

Design rules for drawing Aiai-chan in 3D. Implementation: `characters/aiai.py`
Model sheet: `python make_video.py sheet --character aiai`

## Basic info
- Name: **Aiai-chan** (うさぎのあいあいちゃん, a bunny)
- **Voice: cute** (set by the user)
- **Personality: loves housework and cooking. Has feelings for Renren-kun.**
- Reference: the white bunny from the four-panel comic. Cheerful and easygoing; friends with Renren-kun (who has a crush on her).
- Call her from the app with: `Character(kind="aiai")`, or the shortcut `scene.aiai(...)` (standing on two legs by default, `radius=0.54`)
- Proportions: a round chibi bunny. A little slimmer than Renren-kun. About the same height as him without the ears.
- Poses: `pose="stand"` (default; walks with `walk_phase`) / `pose="sit"`

## Colors
| Part | Color (RGB 0–1) |
|---|---|
| Fur | white `(0.98, 0.97, 0.95)` (faintly cream around the mouth) |
| Inside the ears | pink `(0.97, 0.68, 0.70)` |
| Cheek blush | pink `(0.98, 0.62, 0.64)` |
| Eyes | brown `(0.24, 0.12, 0.06)`, lighter toward the bottom, one big and one small highlight |
| Eyelashes | **one short flick at the outer top corner of each eye** (brown) |
| Nose | small, dark brown `(0.42, 0.24, 0.20)` |
| Mouth | a small "ω"; open-mouth version has a dark red inside and a pink tongue |
| Outline | brown, same as Renren-kun |

## Shape
- Head: round, a little smaller than Renren-kun's. Soft cheeks.
- Ears: long and standing straight up (from the top of her head to about 1.4x her head height), rounded tips, pink inside.
- Body: round and slightly egg-shaped, short arms and legs. Bunny feet are a little long front to back.
- Tail: a round pom-pom.

## ⚠ Watch out
- **If the eyelashes are long and slanted, they look like eyebrows and make her look angry.**
  Keep them short, attached to the edge of the eye (this was fixed during the first render).

## Expressions and motion (Character parameters)
| Parameter | Meaning |
|---|---|
| `expression="normal" / "happy" / "wink" / "talk"` | normal / happy closed eyes / wink / talking (open mouth) |
| `mouth_open` | how wide the mouth is open, 0–1 (animate it for dialogue lip-sync). **With `expression="happy"` it becomes a wide D-shaped smile** (the comics' classic smile) |
| `expression="smug"` | half-lidded eyes |
| `arm_raise` | 1 = **one hand reaching forward** ("You know what…!", offering the candy) |
| `tail_wag` | wiggles the ears (and the tail) |
| plus `blink`, `head_tilt`, `look_up`, `bob`, `squash`, `yaw` | same as Renren-kun |

## Appearing together
`Shot.character` can return **a list of characters**:
`lambda u: [scene.renren(x=-0.4, pose="stand"), scene.aiai(x=0.4)]`

- **頭身（2026-12 更新）**：参考イラストに合わせて頭を大きく（`HEAD_SCALE`、首の付け根を中心に拡大）。ちびキャラらしい大きな頭と小さめの体を保つこと。
