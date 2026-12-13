# pyvideo working notes (for Claude)

- An app that makes 3D animation with Python only (NumPy SDF raymarching + SciPy audio + ffmpeg).
- **Registered character: Shiba Inu "Renren-kun"**. When the user mentions "Renren" or "Renren-kun",
  use `characters/renren.py` and follow the design rules in `characters/RENREN.md` (colors, eyebrow dots, ω mouth, expressions).
- Always work in this order: `preview` (low resolution) / `sheet` → look at the images and fix problems yourself → then the full render.
- Scenes are listed in `scene.SCENES` (snow / renren / renren_sheet). Pick one with `--scene`.
- To add a new character, put it under `characters/` and add it to `REGISTRY`.
