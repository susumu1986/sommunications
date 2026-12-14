# Comforting penguin "Kokoron-kun" — character design notes

Design rules for drawing Kokoron-kun in 3D. Implementation: `characters/kokoron.py`
Model sheet: `python make_video.py sheet --character kokoron`

## Basic info
- Name: **Kokoron-kun** (癒しペンギンのこころんくん, a comforting penguin)
- Call him from the app with: `Character(kind="kokoron")`, or the shortcut `scene.kokoron(...)` (**calm closed eyes `expression="sleepy"` by default**)
- **Voice: gentle and heartwarming** (set by the user)
- Personality: **the comforting one; just being near him warms your heart**. Laid-back and relaxed; just being around him calms everyone down. Likes hot cocoa, naps and the sea.
- Direction: keep his movements slow and gentle (small sways, deep breaths, slow blinks).
- Proportions: **a very round egg-shaped body; the head and body are almost one piece** (hardly any neck). Shorter than the other characters.
- Pose: standing only. `walk_phase` makes it waddle; adding `head_tilt` makes the waddle feel more natural.

## Colors (matched to the 11 four-panel comics)
| Part | Color (RGB 0–1) |
|---|---|
| Head (neck and up) | **navy** `(0.24, 0.31, 0.50)` — like a cap |
| Body, flippers, tail | **blue-grey** `(0.64, 0.68, 0.77)` — like a chick's fluffy down |
| Face | white `(0.99, 0.98, 0.96)` — **two round lobes joined together; the navy forms a triangle pointing down between the eyes** |
| Belly | a white oval `(0.97, 0.96, 0.94)` |
| Beak, feet | bright orange `(0.98, 0.72, 0.22)` |
| Cheek blush | pink `(0.97, 0.62, 0.60)` |
| Eyes | small, round and dark, with one white highlight |

## Shape
- A big round head and a pear-shaped body. **The neck pinches in slightly, and the color changes from navy to grey there.**

## Expressions
| Parameter | Meaning |
|---|---|
| `expression="normal"` | small round eyes |
| `expression="sleepy"` | **calm, curved closed eyes** (default; like sipping cocoa or sleeping) — Kokoron-kun's signature look |
| `expression="happy"` | happy closed eyes "∩∩" |
| `blink`, `head_tilt`, `look_up`, `bob`, `squash`, `yaw` | same as the other characters |
| `arm_raise` | 1 = **brings both flippers to the front** (to hold the mug, etc.) |

## Props
- `props=("mug",)`: a light-blue cocoa mug with marshmallows (use with `arm_raise=1`)
- `props=("snorkel",)`: snorkel goggles (yellow frame, blue edging, black strap) and a blue snorkel tube

## Ideas for the future (from the source illustrations)
- Sipping cocoa on a cushion, surrounded by hearts
- Asleep in a futon with a stuffed polar bear (moon and "Zzz")
- Snorkelling in the sea holding a starfish (corals and bubbles)
- In the third illustration he has a devil tail (none in the comics, so it isn't added)
- From the comics: glowing warmly while everyone hugs him, the "puru-puru" dance, a second nap together

## Watch out
- Do not make him black or charcoal grey (the early version was wrong). **Navy head + blue-grey body** is correct.
- **肩を上げない**：羽（フリッパー）の付け根は体の側面の低め・内側（y≈0.42）。頭と体は smin 0.1 でなめらかにつなぎ、たまご形の丸いシルエットにする（ユーザー指定：肩が上がりすぎて見えた版は不可）。
