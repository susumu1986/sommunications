# Penguin (name not decided yet) — character design notes

Design rules for drawing the penguin in 3D. Implementation: `characters/penguin.py`
Model sheet: `python make_video.py sheet --character penguin`
※ Once we have a name, rename `kind="penguin"` and the files to match.

## Basic info
- Call it from the app with: `Character(kind="penguin")`, or the shortcut `scene.penguin(...)`
- Personality (from the illustrations): laid-back and relaxed. Likes hot cocoa, naps and the sea.
- Proportions: **a very round egg-shaped body; the head and body are almost one piece** (hardly any neck). Shorter than the other characters.
- Pose: standing only. `walk_phase` makes it waddle; adding `head_tilt` makes the waddle feel more natural.

## Colors
| Part | Color (RGB 0–1) |
|---|---|
| Head, back, flippers | warm blackish grey `(0.27, 0.25, 0.26)` |
| Face | white `(0.99, 0.96, 0.92)` — **two round lobes joined together; the dark fur forms a triangle pointing down between the eyes** |
| Belly | cream `(0.98, 0.94, 0.88)`, flowing straight on from the white face (no line between them) |
| Beak, feet | orange `(0.98, 0.64, 0.14)`, slightly darker underneath the beak |
| Cheek blush | pink `(0.97, 0.62, 0.60)` |
| Eyes | small, round and dark, with one white highlight |

## Expressions
| Parameter | Meaning |
|---|---|
| `expression="normal"` | small round eyes |
| `expression="sleepy"` | **calm, curved closed eyes** (like sipping cocoa or sleeping) — the most penguin-like look |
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
- In the third illustration it has a devil tail (maybe dressed up in Lala-chan's style?)

## Watch out
- If the face white ends at the head/body boundary, a straight dark line appears under the chin.
  Paint the face white and the belly cream so they connect.
