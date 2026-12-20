# The Road Beneath the Star — Expanded Edition

A 3:12 illustrated cinematic of the Magi in Matthew 2:1–12. Created for Dr. Josh ‘JT’ Thomas.

The twelve generated cinematic plates share three recurring, illustrative Magi. Scripture describes the visitors in the plural and lists three gifts in Matthew 2:11. The three figures in this depiction are an artistic choice. On-screen narration paraphrases story beats. It includes scenes of the eastern journey, Jerusalem and Herod, arrival at the house in Bethlehem, gifts, a warning in a dream, and the travelers' departure by another route. No spoken track is used.

The renderer sequences camera moves, transitions, simulated dust and firelight, the star's glow, and on-screen text. It synthesizes and mixes an original bowed-string, oud, and reed-flute score. All source plates and fonts are included. The Cormorant Garamond and Caveat font license texts accompany their font files.

Render with Python 3, NumPy, Pillow, FFmpeg with libx264 and AAC support, and an installed DejaVu Sans font.

```sh
python3 -m pip install numpy pillow
python3 render_star_expanded.py --output rendered
```

Add `--stills-only` to test the typography, crop, and mood of all twelve shots before encoding.
