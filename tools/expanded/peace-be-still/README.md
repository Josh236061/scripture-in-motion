# Peace, Be Still — Expanded Edition

This film retells Mark 4:35–41 through sixteen illustrated shots. The chronology follows the evening departure, crossing, storm, disciples waking Jesus, the calm, and the disciples’ response. Dialogue uses or adapts familiar King James wording. The overnight tones, sunrise, unnamed lead disciple, and staging are dramatic interpretation.

The editable renderer combines shot plates with moving camera crops, water remapping, rain, light changes, and film lettering. The soundtrack uses original synthesized felt piano, bowed strings, bells, wind, water, and low thunder. There is no spoken narration. The signature and scripture text are rendered into the film.

## Render

Use Python 3 with NumPy, Pillow, and SciPy. Install FFmpeg with libx264 and AAC encoding support and a system DejaVu Sans font. From this directory:

```sh
python render_peace_expanded.py --output ./rendered
```

Use `--stills` to output one proof frame per scene. Adjust the shot data, effects and music in the Python source, or replace the corresponding WebP image in `plates/`. Artwork plates are original generated historical illustrations. The bundled Cormorant Garamond and Caveat fonts have their own license files.

[Scripture reference](https://www.biblegateway.com/passage/?search=Mark%204%3A35-41&version=KJV)
