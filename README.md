# Scripture in Motion

A film gallery by Dr. Josh ‘JT’ Thomas.

| Film | Scripture | Scene-by-scene description |
| --- | --- | --- |
| [A Place at the Table](https://josh236061.github.io/scripture-in-motion/?film=a-place-at-the-table#screening) | Matthew 25:35–40 | [Read the description](https://josh236061.github.io/scripture-in-motion/read/a-place-at-the-table.html) |
| [At the Barley Harvest](https://josh236061.github.io/scripture-in-motion/?film=at-the-barley-harvest#screening) | Ruth 1–2 | [Read the description](https://josh236061.github.io/scripture-in-motion/read/at-the-barley-harvest.html) |
| [Here Is Water](https://josh236061.github.io/scripture-in-motion/?film=here-is-water#screening) | Acts 8:26–40 | [Read the description](https://josh236061.github.io/scripture-in-motion/read/here-is-water.html) |
| [While They Kept Watch](https://josh236061.github.io/scripture-in-motion/?film=while-they-kept-watch#screening) | Luke 2:8–20 | [Read the description](https://josh236061.github.io/scripture-in-motion/read/while-they-kept-watch.html) |
| [After the Fire](https://josh236061.github.io/scripture-in-motion/?film=after-the-fire#screening) | 1 Kings 19:1–18 | — |
| [Twelve Stones](https://josh236061.github.io/scripture-in-motion/?film=twelve-stones#screening) | Joshua 3–4 | — |
| [The Road Beneath the Star](https://josh236061.github.io/scripture-in-motion/?film=the-road-beneath-the-star#screening) | Matthew 2:1–12 | — |
| [The Light Ahead](https://josh236061.github.io/scripture-in-motion/?film=the-light-ahead#screening) | Exodus 13:17–22 | — |
| [Peace, Be Still](https://josh236061.github.io/scripture-in-motion/?film=peace-be-still#screening) | Mark 4:35–41 | — |

## Preview and publish

Run `python3 -m http.server 8000` from the repository root and open `http://localhost:8000/`. The site needs no build step. To deploy to GitHub Pages, push these files to the repository's default branch. In **Settings → Pages**, select **Deploy from a branch** and choose **main** and **/ (root)**. GitHub shows the site URL after deployment.

For a new release, add its MP4 and WebP poster to `media/` and insert its entry at the top of `catalog.js`. Give it a unique ID, scripture reference, description, runtime, and matching media paths. Update the catalog script’s version in `index.html` to the new film ID so returning viewers load the latest catalog. Update the gallery script version when its code changes. When a film has a reading companion, record its relative URL in the catalog and check that it matches the selected film. Test playback, check the signed credit, and confirm the gallery count before pushing.

© 2026 Dr. Josh ‘JT’ Thomas. All rights reserved. Bundled fonts retain separate licenses.
