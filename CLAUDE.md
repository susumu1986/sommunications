# pyvideo working notes (for Claude)

- An app that makes 3D animation with Python only (NumPy SDF raymarching + SciPy audio + ffmpeg).
- **Registered character: Shiba Inu "Renren-kun"**. When the user mentions "Renren" or "Renren-kun",
  use `characters/renren.py` and follow the design rules in `characters/RENREN.md` (colors, eyebrow dots, ω mouth, expressions).
- Always work in this order: `preview` (low resolution) / `sheet` → look at the images and fix problems yourself → then the full render.
- **Registered character: white bunny "Ai-chan"**: `characters/aiai.py`, design notes in `characters/AIAI.md` (watch out: long eyelashes make her look angry).
- **Registered character: little imp bunny "Lala-chan"**: `characters/lala.py`, design notes in `characters/LALA.md` (pink, horns, bat wings, devil tail, D-shaped smile, optional witch hat).
- **Registered character: penguin (name not decided yet)**: `characters/penguin.py`, design notes in `characters/PENGUIN.md` (round egg shape, two-lobed white face, sleepy closed eyes, mug and snorkel props).
- To put several characters in one shot, return a list from `Shot.character`.
- Scenes are listed in `scene.SCENES` (snow / renren / renren_sheet / aiai_sheet / lala_sheet / penguin_sheet). Pick one with `--scene`.
- To add a new character, put it under `characters/` and add it to `REGISTRY`.
