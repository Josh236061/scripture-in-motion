# Scripture in Motion

A film gallery by Dr. Josh ‘JT’ Thomas.

| Film | Scripture | Editable artwork, sequence, and score |
| --- | --- | --- |
| After the Fire | 1 Kings 19:1–18 | [Production files](tools/after-the-fire/) |
| Twelve Stones | Joshua 3–4 | [Production files](tools/twelve-stones/) |
| The Road Beneath the Star | Matthew 2:1–12 | [Production files](tools/expanded/the-road-beneath-the-star/) |
| The Light Ahead | Exodus 13:17–22 | [Production files](tools/expanded/the-light-ahead/) |
| Peace, Be Still | Mark 4:35–41 | [Production files](tools/expanded/peace-be-still/) |

Each film has a direct screening link. Append `?film=<catalog-id>#screening` to the gallery address or open its card in a new tab.

## Preview and publish

Run `python3 -m http.server 8000` from the repository root and open `http://localhost:8000/`. The site needs no build step. To deploy to GitHub Pages, push these files to the repository's default branch. In **Settings → Pages**, select **Deploy from a branch** and choose **main** and **/ (root)**. GitHub shows the site URL after deployment.

For a new release, add its MP4 and WebP poster to `media/` and insert its entry at the top of `catalog.js`. Give it a unique ID, scripture reference, description, runtime, and matching media paths. Update the catalog script’s version in `index.html` to the new film ID so returning viewers load the latest catalog. Test playback, check the signed credit, and confirm the gallery count before pushing.

## Render an expanded edition

Open the corresponding production directory above and follow its README. Each production pairs its sequence and score code with the illustration assets used in the film.

## Render the original shorts

The renderer requires Python 3, NumPy, SciPy, Pillow, and FFmpeg with libx264 and AAC. The default export is a 1280 × 720 video with stereo audio and a WebP cover under `media/`. Z003 supplies the signature when installed, with bundled Caveat as the fallback.

```sh
python3 -m pip install numpy scipy pillow
python3 tools/render_film.py
python3 tools/render_light_ahead.py
python3 tools/render_road_beneath_the_star.py
```

Use `--stills-only --output preview` to check artwork without encoding the film.

© 2026 Dr. Josh ‘JT’ Thomas. All rights reserved. Bundled fonts retain the separate licenses in `fonts/`.
