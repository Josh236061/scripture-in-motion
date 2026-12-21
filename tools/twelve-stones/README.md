# Twelve Stones

Scripture in Motion • 2026-12-21 • 3:28  
Joshua 3–4 • Original cinematic motion-photo short  
Creator and copyright © 2026 Dr. Josh ‘JT’ Thomas. All rights reserved. Font licenses are included separately.

## Passage and visual treatment

[Joshua 3–4](https://www.biblegateway.com/passage/?search=Joshua%203-4&version=KJV) follows Israel from the flooded east bank of the Jordan to the memorial at Gilgal. The film focuses on the priests carrying the ark, the crossing on dry ground, and the stones taken from where the priests stood. The mother and child give a visual form to Joshua’s instruction about future generations in 4:21–24. The setting, costumes, and character likenesses are artistic interpretations. On-screen captions are original paraphrases.

This motion-photo edition uses original illustrated plates, animated camera paths and depth shifts, local river and reed deformation, airborne dust, and editorial dissolves. The character performances are represented through posed imagery, framing and continuity. The instrumental track and the occasional river texture are generated from the score code.

## Rebuild

Run with Python 3.10 or newer and FFmpeg with libx264 and AAC support.

```sh
python3 -m pip install numpy scipy pillow
python3 render.py --output release --work build
```

- `scenes.json` defines plate, duration, scripture caption, camera path, atmosphere and outgoing crossfade per shot.
- `plates/` contains the original JPEG plates used by the edit.
- `render.py` composes the layers and encodes the video and poster.
- `score.py` defines the harmony, reed melody, plucked strings, bow synthesis, ambience and cue mix.
- Run the renderer with `--poster-only` to export the WebP independently.

The export is a 1280 × 720, 24 fps H.264 MP4 with stereo AAC audio and a 1280 × 720 WebP.
