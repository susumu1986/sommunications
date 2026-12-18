# Shiba Inu "Renren-kun" — character design notes

The design rules for drawing Renren-kun in 3D.
Whenever you make a new scene, follow these notes so he always looks the same.
Implementation: `characters/renren.py`, model sheet: `python make_video.py sheet`

## Basic info
- Name: **Renren-kun** (柴犬れんれんくん, a Shiba Inu)
- Call him from the app with: `Character(kind="renren")`, or the shortcut `scene.renren(...)`
- Proportions: about 2 heads tall, a **round** chibi with a big head. Two poses: **sitting (`pose="sit"`) and standing on two legs (`pose="stand"`)**.
- Reference: the brown Shiba from the four-panel comic (shy, kind-hearted; a bit flustered around Aiai-chan, the bunny).
- Size: `radius=0.5` gives a sitting height of about 1.1 and a standing height of about 1.25. Scale him with `radius`.

## Colors (taken from the source illustrations)
| Part | Color (RGB 0–1) |
|---|---|
| Fur (main) | **golden Shiba orange-brown** `(0.84, 0.52, 0.22)` (matched to the 11 comics; avoid a reddish tint) |
| Around the mouth, lower cheeks, eyebrow dots, belly V, paw tips, inner ears, inside of the tail | cream `(1.00, 0.90, 0.74)` |
| Cheek blush | pink `(0.98, 0.60, 0.58)` |
| Eyes | dark brown `(0.17, 0.08, 0.04)`, lighter brown toward the bottom, **one big + one small white highlight and a tiny yellow sparkle** |
| Nose | dark brown `(0.22, 0.12, 0.08)` with a small highlight |
| Mouth "ω" and closed-eye lines | brown `(0.40, 0.22, 0.12)` |
| Paw pads | pinkish brown `(0.78, 0.47, 0.40)`, one big pad + 3 small ones |
| Outline | brown `(0.42, 0.24, 0.12)` (with `Look.outline=True`) |

## Shape
- Head: a wide, plump oval; the cheeks bulge out to the sides. Small muzzle.
- Ears: triangular, standing up and slightly spread outward. Cream on the inside.
- Eyes: big and round, set low on the face. Spaced wide apart.
- **Eyebrow dots (麻呂眉, the classic Shiba eyebrow spots)**: two cream ovals above the eyes.
- Mouth: a small "ω" under the nose (smiling).
- Body (sitting): round. **A cream oval from chest to belly** (as in the comics); front paws side by side; the hind legs bulge at the sides, with the soles (paw pads) facing forward.
- Body (standing): a round, slightly egg-shaped body with a **cream oval from chest to belly**. Short legs and short arms; hands and feet are cream.
- Tail: a **big, fluffy** curled tail, wound into a round coil, sitting at the back on his right side (viewer's left when facing front).

## Expressions and motion (Character parameters)
| Parameter | Meaning |
|---|---|
| `expression="normal"` | normal round eyes |
| `expression="happy"` | happy closed eyes "∩∩" (like the sleeping and smiling illustrations) |
| `expression="wink"` | wink (closes the left eye) |
| `blink` | 1 = open → 0 = closed (blinking) |
| `head_tilt` | head tilt (radians, ±0.25 is about right) |
| `look_up` | look up (0–1) |
| `tail_wag` | tail wag (-1 to 1; animate it with something like `sin(t*10)`) |
| `bob` / `squash` | hop and squash/stretch |
| `yaw` | facing direction (0 = toward the camera at +Z) |
| `pose` | `"sit"` (sitting) / `"stand"` (standing on two legs) |
| `walk_phase` | two-legged walking (increasing it over time makes him toddle; `scene.biped_walk(t)` sets it up) |
| `mouth_open` | **open-mouthed smile** (0–1). With `expression="happy"` it's the comics' classic smile |
| `expression="smug"` | half-lidded eyes (deadpan or a little sulky) |
| `props=("bowtie",)` | bow tie (for the stage) |
| `arm_raise` | 0 = arms down → 1 = **fists clenched in front of his chest** (the "OK, I can do this!" pose) |

## Personality and voice
- **Voice: bright, full of energy, dependable** (set by the user)
- **Reliable, but bad at romance.** Gets flustered around Aiai-chan.
- From the comics: easily flustered. Has a crush on Aiai-chan. Simple-minded: one word from her and he gets fired up. More in `CAST.md`.

## Illustration look (Look)
For his scenes, use `outline=True, toon=0.6` (a brown outline and soft shading).
Matching backgrounds: spring flower meadow `scene.MEADOW`, plain studio `scene.STUDIO`.

## Ideas for the future (from the source illustrations)
- Holding a pink heart in both paws, surrounded by floating hearts
- Asleep in a futon, snuggling a stuffed bunny (night: moon and stars)
- Holding a yellow flower in a flower field, winking

- **頭身（2026-12 更新）**：参考イラストに合わせて頭を大きく（`HEAD_SCALE`、首の付け根を中心に拡大）。ちびキャラらしい大きな頭と小さめの体を保つこと。
