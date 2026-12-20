# The Light Ahead · Expanded Edition

**Runtime** 3:10 · **Picture** 1280 × 720, 24 fps · **Format** H.264 video and stereo AAC audio

This visual retelling follows Exodus 13:17–22 from Succoth to Etham and through day and night on the wilderness road. Moses and a recurring mother, son, and elder anchor the story. The unnamed family, their encounters, and much of the staging are dramatic interpretation. The text cites the passage at each narrative beat. No spoken dialogue appears in the film.

An original generative score for simulated cello, harp, reed flute, and bell tones plays over a quiet wind bed. The sixteen photographic art plates are separately editable. The renderer animates camera movement, fabric, light, dust, and embers, then composites the typeset story cues and constant signature. The poster uses the same signature and a frame from the night walk.

## Render

Run from the repository with Python 3, Pillow, NumPy, and FFmpeg installed. The renderer discovers the collection's Cormorant Garamond and Caveat fonts in the root-level `fonts` directory. On a Linux system with Z003 installed, the signature uses that face.

```sh
python tools/expanded/the-light-ahead/render_light_expanded.py --output media
```

Use `--stills-only` to inspect all sixteen shots without encoding the full film. Replace plates in `assets/` at 16:9 and edit the `SHOTS` table to change timing, title cards, or camera motion. `FABRIC_POINTS` contains normalized locations of the localized warp controls. The score lives in `original_score()` and has no external sample dependencies.

Scripture reference online at the [Exodus 13:17–22 reading](https://www.biblegateway.com/passage/?search=Exodus%2013%3A17-22&version=NRSVUE).
