# After the Fire

Scripture in Motion • December 23, 2026 • 3:35  
1 Kings 19:1–18 • Cinematic layered animation  
Creator and copyright © 2026 Dr. Josh ‘JT’ Thomas. All rights reserved. Bundled fonts carry separate licenses.

Elijah flees Jezebel, receives food and water in the wilderness, and journeys to Horeb. At the mountain, the sound recedes from wind, earthquake, and fire to a still small voice. The film closes with the call to return and the assurance of seven thousand who remained faithful.

The film adapts [1 Kings 19:1–18](https://www.biblegateway.com/passage/?search=1%20Kings%2019%3A1-18&version=KJV). Narrative cards use original paraphrases and two short KJV quotations, which are identified on screen. The landscapes and garments are interpretive reconstructions. The darker cave images and the return journey are visualizations, and the angel is depicted as a traveler in plain linen.

## Edit and render

```sh
python3 -m pip install numpy scipy pillow
python3 render.py --output release --work build
```

Requires Python 3.10 or newer and FFmpeg with libx264 and AAC. Use `--poster-only` for the signed WebP.

- `timeline.json` stores each shot's plate ID, duration, title mode, atmosphere, camera path, caption, verse label and dissolve time.
- `plates/` holds the original illustrated backgrounds and character likenesses.
- `atmosphere.py` animates airborne dust, ember light, drifting fog, moving rock fragments and the articulated distant traveler.
- `render.py` animates plate deformation and camera paths, composites transitions and credits, and writes the 1280 × 720, 24 fps H.264 master and WebP.
- `score.py` synthesizes the zither, reed flute, bowed strings and atmospheric sound. The cue order follows the timeline, with a musical pause at the still small voice.
