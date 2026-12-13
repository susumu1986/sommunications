# pyvideo working notes (for Claude)

- An app that makes 3D animation with Python only (NumPy SDF raymarching + SciPy audio + ffmpeg).
- **Registered character: Shiba Inu "Renren-kun"**. When the user mentions "Renren" or "Renren-kun",
  use `characters/renren.py` and follow the design rules in `characters/RENREN.md` (colors, eyebrow dots, ω mouth, expressions).
- Always work in this order: `preview` (low resolution) / `sheet` → look at the images and fix problems yourself → then the full render.
- **Registered character: white bunny "Aiai-chan"**: `characters/aiai.py`, design notes in `characters/AIAI.md` (watch out: long eyelashes make her look angry).
- **Registered character: little imp bunny "Lala-chan"**: `characters/lala.py`, design notes in `characters/LALA.md` (pink, horns, bat wings, devil tail, D-shaped smile, optional witch hat).
- **Registered character: comforting penguin "Kokoron-kun"**: `characters/kokoron.py`, design notes in `characters/KOKORON.md` (round egg shape, two-lobed white face, calm closed eyes by default, mug and snorkel props, slow and gentle movements).
- **Read `characters/CAST.md` for personalities, voices, relationships and how each character talks** (the user-set "Voice and personality" table at the top takes priority) (summarized from 11 four-panel comics). Use `python make_video.py sheet --character cast` to check all four side by side.
- To put several characters in one shot, return a list from `Shot.character`.
- Scenes are listed in `scene.SCENES` (snow / renren / renren_sheet / aiai_sheet / lala_sheet / kokoron_sheet / cast_sheet). Pick one with `--scene`.
- To add a new character, put it under `characters/` and add it to `REGISTRY`.
