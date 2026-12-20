"""Render the expanded edition of The Light Ahead, including its original score."""

import argparse
import math
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
TITLE = "The Light Ahead"
ARTIST = "Dr. Josh ‘JT’ Thomas"
YEAR = 2026
FPS = 24
WIDTH, HEIGHT = 960, 540
OUTPUT_SIZE = (1280, 720)

# Duration, first line, second line, first to last camera center, zoom in/out.
SHOTS = [
    (12, "The Light Ahead", "EXODUS 13:17–22", (.40, .48), (.54, .49), 1.07, 1.22),
    (11, "At Succoth, families gathered for the road.", "EXODUS 13:20", (.43, .46), (.51, .51), 1.16, 1.28),
    (10, "Moses carried Joseph’s remains with them.", "EXODUS 13:19", (.40, .52), (.57, .49), 1.16, 1.21),
    (12, "God guided them by a longer wilderness road.", "EXODUS 13:17–18", (.47, .49), (.56, .47), 1.10, 1.26),
    (12, "The trail wound through the wilderness by the sea.", "EXODUS 13:18", (.52, .50), (.49, .54), 1.11, 1.25),
    (10, "Along the way, neighbors looked after one another.", "A DRAMATIZED MOMENT", (.55, .48), (.45, .48), 1.18, 1.27),
    (12, "They camped at Etham, at the edge of the desert.", "EXODUS 13:20", (.44, .49), (.56, .46), 1.08, 1.23),
    (13, "A pillar of cloud went before them by day.", "EXODUS 13:21", (.46, .48), (.51, .44), 1.12, 1.28),
    (12, "They followed the cloud through the wilderness.", "EXODUS 13:21", (.51, .43), (.49, .54), 1.15, 1.24),
    (11, "As dusk fell, they were still on the road.", "EXODUS 13:21", (.54, .50), (.46, .49), 1.24, 1.14),
    (13, "At night, the Lord went before them in fire.", "EXODUS 13:21", (.46, .48), (.52, .46), 1.08, 1.24),
    (13, "Its light let the families travel after dark.", "EXODUS 13:21", (.54, .50), (.46, .48), 1.19, 1.27),
    (12, "The pillar stayed ahead of the people.", "EXODUS 13:22", (.46, .49), (.56, .51), 1.12, 1.26),
    (11, "", "", (.55, .49), (.45, .48), 1.20, 1.31),
    (11, "Night gave way to morning.", "EXODUS 13:21–22", (.54, .49), (.50, .46), 1.12, 1.27),
    (15, "The Lord’s presence stayed with them.", "EXODUS 13:22", (.55, .46), (.47, .51), 1.22, 1.07),
]
CUTS = np.cumsum([0] + [item[0] for item in SHOTS])
DURATION = int(CUTS[-1])

# Fabric-specific mesh controls. Faces sit away from the central bend points.
FABRIC_POINTS = {
    1: [(.32, .72, .027), (.71, .56, .015)],
    2: [(.35, .64, .015), (.66, .45, .015)],
    3: [(.46, .70, .025)],
    5: [(.58, .79, .017), (.43, .72, .017)],
    7: [(.24, .78, .025), (.84, .32, .013)],
    8: [(.88, .28, .014)],
    9: [(.30, .70, .028), (.72, .75, .024)],
    10: [(.72, .25, .016)],
    11: [(.31, .72, .023), (.78, .29, .017)],
    12: [(.75, .23, .019)],
    13: [(.31, .77, .024), (.68, .74, .022)],
    14: [(.55, .68, .026)],
}


def eased(amount):
    value = min(1.0, max(0.0, amount))
    return value * value * (3.0 - 2.0 * value)


def font_path(substring):
    for parent in (ROOT, *ROOT.parents):
        candidate = parent / "fonts" / substring
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(substring)


def signature_font():
    chancery = Path("/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf")
    return chancery if chancery.is_file() else font_path("Caveat_400Regular.ttf")


def scale_box(image, center, zoom):
    width, height = image.size
    span_x, span_y = width / zoom / 2, height / zoom / 2
    x = min(width - span_x, max(span_x, center[0] * width))
    y = min(height - span_y, max(span_y, center[1] * height))
    return x - span_x, y - span_y, x + span_x, y + span_y


def mesh_motion(image, time, guides):
    """Apply a continuous local cloth warp with a fixed outer boundary."""
    width, height = image.size
    step_w, step_h = width // 16, height // 12
    xs = list(range(0, width, step_w)) + [width]
    ys = list(range(0, height, step_h)) + [height]
    positions = {}
    for y in ys:
        for x in xs:
            horizontal = vertical = 0.0
            if x not in (0, width) and y not in (0, height):
                for index, (cx, cy, amount) in enumerate(guides):
                    distance = ((x / width - cx) * 11) ** 2 + ((y / height - cy) * 7.5) ** 2
                    focus = math.exp(-2.2 * distance)
                    wave_phase = time * (3.1 + index * .5) - x / width * 13 + index * 1.4
                    horizontal += width * amount * focus * math.sin(wave_phase)
                    vertical += height * amount * .6 * focus * math.cos(wave_phase * 1.19)
            positions[x, y] = (x + horizontal, y + vertical)
    transformations = []
    for left, right in zip(xs, xs[1:]):
        for top, bottom in zip(ys, ys[1:]):
            corners = ((left, top), (left, bottom), (right, bottom), (right, top))
            points = tuple(value for corner in corners for value in positions[corner])
            transformations.append(((left, top, right, bottom), points))
    return image.transform(image.size, Image.Transform.MESH, transformations, Image.Resampling.BILINEAR)


def make_titles():
    family = ImageFont.truetype(str(font_path("CormorantGaramond_400Regular.ttf")), 37)
    title_font = ImageFont.truetype(str(font_path("CormorantGaramond_400Regular.ttf")), 70)
    small_font = ImageFont.truetype("DejaVuSans.ttf", 12)
    overlays = []
    for index, (_, title, passage, *_camera) in enumerate(SHOTS):
        plate = Image.new("RGBA", (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(plate)
        if title:
            for y in range(HEIGHT - 170, HEIGHT):
                opacity = round(210 * ((y - HEIGHT + 170) / 170) ** 1.85)
                draw.line((0, y, WIDTH, y), fill=(12, 14, 28, opacity))
            size = title_font if index == 0 else family
            baseline = 454
            draw.text((31, baseline + 1), title, font=size, anchor="ls", fill=(11, 14, 23, 242))
            draw.text((31, baseline), title, font=size, anchor="ls", fill=(255, 238, 210))
            draw.text((34, 477), passage, font=small_font, fill=(255, 209, 155))
        overlays.append(plate)
    return overlays


def light_field(color, opacity, size=(245, 223)):
    xs, ys = np.meshgrid(np.linspace(-1, 1, size[0]), np.linspace(-1, 1, size[1]))
    radius = xs * xs + ys * ys
    alpha = np.clip((np.exp(-4.4 * radius) - .06), 0, 1) * opacity
    pixels = np.empty((size[1], size[0], 4), dtype=np.uint8)
    pixels[:, :, :3] = color
    pixels[:, :, 3] = alpha.astype(np.uint8)
    return Image.fromarray(pixels, "RGBA")


class Film:
    def __init__(self):
        self.plates = []
        for index in range(1, len(SHOTS) + 1):
            with Image.open(ROOT / "assets" / f"shot-{index:02d}.webp") as plate:
                self.plates.append(plate.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
        self.titles = make_titles()
        self.mark = Image.new("RGBA", (258, 54))
        draw = ImageDraw.Draw(self.mark)
        draw.text((257, 49), ARTIST, font=ImageFont.truetype(str(signature_font()), 29),
                  anchor="rd", fill=(255, 236, 207, 255), stroke_width=1, stroke_fill=(25, 20, 26, 245))
        self.particles = np.random.default_rng(132122).random((44, 5))
        self.fire = light_field((255, 130, 57), 88, (255, 372))
        self.dawn = light_field((255, 178, 111), 45, (460, 295))
        self.smoke = light_field((230, 224, 217), 22, (500, 240))
        self.glints = {
            0: (.28, .40), 4: (.42, .36), 7: (.64, .34), 8: (.60, .30),
            10: (.72, .40), 11: (.78, .39), 12: (.75, .27), 13: (.63, .50),
            14: (.57, .43), 15: (.67, .35),
        }

    def scene(self, index, local):
        seconds, _title, _reference, a, b, z0, z1 = SHOTS[index]
        phase = eased(local / seconds)
        center = tuple(start + (end - start) * phase for start, end in zip(a, b))
        zoom = z0 + (z1 - z0) * phase
        plate = self.plates[index]
        if index in FABRIC_POINTS:
            plate = mesh_motion(plate, local, FABRIC_POINTS[index])
        frame = plate.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC, scale_box(plate, center, zoom)).convert("RGBA")

        # Light spill moves on the shot plane independently of the camera.
        dark = 10 <= index <= 13
        if index in self.glints:
            px, py = self.glints[index]
            ripple = .67 + .15 * math.sin(1.4 * local + index) + .14 * math.sin(4.1 * local)
            tile = self.fire if dark else self.smoke if index in (7, 8) else self.dawn
            alpha = tile.getchannel("A").point(lambda v: round(v * ripple))
            position = (round(px * WIDTH - tile.width / 2 + 9 * math.sin(local * .46)),
                        round(py * HEIGHT - tile.height / 2 + 5 * math.sin(local * .73)))
            frame.paste(tile, position, alpha)

        air = Image.new("RGBA", (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(air)
        direction = 1 if index % 3 else -1
        count = 25 if dark else 18 if index in (1, 5, 9, 13) else 34
        for x0, y0, speed, size, opacity in self.particles[:count]:
            if dark:
                x = (x0 + .009 * local * direction + .017 * math.sin(local + y0 * 12)) % 1
                y = (y0 - local * (.009 + speed * .020)) % 1
                rgb = (255, 179 + round(42 * size), 100)
                a = round((38 + 102 * opacity) * (.63 + .37 * math.sin(local * 2.3 + x0 * 11)))
            else:
                x = (x0 + local * (.014 + .024 * speed) * direction) % 1
                y = (y0 + .025 * math.sin(local * .72 + x0 * 17)) % 1
                if y < .26:
                    continue
                rgb = (255, 219, 172)
                a = round((19 + 57 * opacity) * (.64 + .36 * math.cos(local + y0 * 10)))
            x, y = x * WIDTH, y * HEIGHT
            radius = .45 + 1.1 * size
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*rgb, a))
        frame.alpha_composite(air)
        return frame

    def frame(self, time, captions=True):
        index = min(len(SHOTS) - 1, int(np.searchsorted(CUTS[1:], time, side="right")))
        local = time - CUTS[index]
        duration = SHOTS[index][0]
        image = self.scene(index, local)
        if index in (4, 7, 10, 14, 15) and local < .66:
            previous = self.scene(index - 1, SHOTS[index - 1][0] - .03 + local)
            image = Image.blend(previous, image, eased(local / .66))
        if captions:
            opacity = eased((local - .48) / 1.22) * eased((duration - local - .55) / 1.05)
            if opacity:
                layer = self.titles[index]
                image.paste(layer, (0, 0), layer.getchannel("A").point(lambda v: round(v * opacity)))
        image.alpha_composite(self.mark, (WIDTH - self.mark.width - 22, HEIGHT - self.mark.height - 14))
        return image.convert("RGB")


def original_score(path):
    """Compose quiet harp, cello, reed flute, bells, and a soft wind bed."""
    rate = 44100
    sound = np.zeros((DURATION * rate, 2), dtype=np.float32)
    progression = [
        (38, 45, 50, 57), (34, 41, 46, 53), (41, 48, 53, 57), (36, 43, 50, 55),
        (38, 45, 52, 57), (41, 48, 53, 60), (43, 50, 55, 58), (38, 45, 50, 57),
        (34, 41, 48, 53), (36, 43, 48, 55), (38, 45, 52, 57), (41, 48, 55, 60),
        (43, 50, 57, 62), (34, 41, 46, 53), (36, 43, 52, 55), (38, 45, 50, 57),
    ]
    phrases = [
        (62, 65, 69, 67), (62, 60, 65), (64, 62, 57), (65, 69, 72, 69),
        (69, 74, 72), (65, 67, 69), (69, 67, 65, 62), (62, 69, 74),
        (70, 72, 74, 77), (69, 67, 64), (64, 69, 67), (65, 69, 72, 76),
        (67, 72, 74, 72), (70, 65, 62), (67, 69, 74), (69, 74, 76, 74),
    ]

    def envelope(t, attack, end, release):
        return np.clip(t / attack, 0, 1) ** 1.5 * np.clip((end - t) / release, 0, 1) ** 1.6

    def note(start, length, pitch, gain, pan, instrument):
        begin = round(start * rate)
        count = min(round(length * rate), len(sound) - begin)
        if count <= 0:
            return
        t = np.arange(count, dtype=np.float32) / rate
        radians = 2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * t
        if instrument == "cello":
            timbre = (.68 * np.sin(radians + .12 * np.sin(t * 4.12)) +
                      .24 * np.sin(radians * 2.0003) + .10 * np.sin(radians * 3.004) +
                      .08 * np.sin(radians * .9978))
            signal = timbre * envelope(t, 1.22, length, 1.60)
        elif instrument == "harp":
            timbre = (np.sin(radians) + .31 * np.sin(radians * 2.01) * np.exp(-t * 2.8) +
                      .10 * np.sin(radians * 3.04) * np.exp(-t * 6))
            signal = timbre * np.exp(-t * 1.38) * envelope(t, .022, length, .32)
        elif instrument == "flute":
            vibrato = .36 * np.sin(t * 5.17) * np.clip(t - .49, 0, 1)
            timbre = np.sin(radians + vibrato) + .13 * np.sin(radians * 2 + vibrato)
            signal = timbre * envelope(t, .28, length, .68)
        else:
            timbre = np.sin(radians) + .19 * np.sin(radians * 2.53) * np.exp(-t * 1.9)
            signal = timbre * np.exp(-t * 1.23) * envelope(t, .027, length, .32)
        sound[begin:begin + count, 0] += signal * gain * math.sqrt(1 - pan)
        sound[begin:begin + count, 1] += signal * gain * math.sqrt(pan)

    for i, (chord, motif) in enumerate(zip(progression, phrases)):
        start, end = float(CUTS[i]), float(CUTS[i + 1])
        span = end - start
        for j, pitch in enumerate(chord):
            note(start + .19 * j, span + .86, pitch, .067 if j == 0 else .026, .26 + j * .15, "cello")
            timing = (.72 + j * .53, span * .48 + j * .57)
            for step in timing:
                note(start + step, 3.79, pitch + (12 if j < 2 else 0), .046 - .004 * j, .68 - j * .11, "harp")
        for j, pitch in enumerate(motif):
            begin = start + 2.14 + j * (span - 2.9) / len(motif)
            lead = "flute" if i in (1, 3, 5, 7, 9, 12, 13) else "harp"
            note(begin, 2.47 if lead == "flute" else 4.14, pitch, .063, .40, lead)
            if i in (0, 7, 8, 10, 11, 12, 15) and j in (0, 2):
                note(begin + .21, 3.29, pitch + 12, .028, .67, "bell")

    rng = np.random.default_rng(1317)
    block = 5200
    anchors = rng.normal(0, 1, int(len(sound) / block) + 3)
    for start in range(0, len(sound), 441000):
        end = min(len(sound), start + 441000)
        t = np.arange(start, end, dtype=np.float32) / rate
        bed = np.interp(t * rate / block, np.arange(len(anchors)), anchors).astype(np.float32)
        multiplier = (.008 + .003 * np.sin(t * .19) + .002 * np.sin(t * .057)) * np.sin(t * .61) ** 2
        sound[start:end, 0] += bed * multiplier
        sound[start:end, 1] += np.roll(bed, 113) * multiplier * .87

    dry = sound.copy()
    for delay, strength in ((.112, .18), (.221, .12), (.347, .091), (.519, .06)):
        samples = round(delay * rate)
        sound[samples:, :] += dry[:-samples, ::-1] * strength
    t = np.arange(len(sound), dtype=np.float32) / rate
    sound *= (np.minimum(t / 1.7, 1) * np.clip((DURATION - t) / 4.5, 0, 1))[:, None]
    sound *= .58 / np.max(np.abs(sound))
    with wave.open(str(path), "wb") as output:
        output.setparams((2, 2, rate, 0, "NONE", "uncompressed"))
        output.writeframes((sound * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--stills-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    film = Film()
    poster = film.frame(float(CUTS[11] + 4), captions=False).resize(OUTPUT_SIZE, Image.Resampling.LANCZOS)
    poster.save(args.output / "the-light-ahead-expanded-poster.webp", quality=91)
    if args.stills_only:
        for i in range(len(SHOTS)):
            frame = film.frame(float(CUTS[i] + 4))
            frame.save(args.output / f"preview-{i + 1:02d}.webp", quality=82)
        return
    with tempfile.TemporaryDirectory() as directory:
        wav = Path(directory) / "score.wav"
        original_score(wav)
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{WIDTH}x{HEIGHT}",
            "-r", str(FPS), "-i", "-", "-i", str(wav), "-filter_threads", "1",
            "-vf", f"scale={OUTPUT_SIZE[0]}:{OUTPUT_SIZE[1]}:flags=lanczos",
            "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "24",
            "-maxrate", "330k", "-bufsize", "660k", "-pix_fmt", "yuv420p", "-g", "144",
            "-c:a", "aac", "-b:a", "72k", "-movflags", "+faststart", "-metadata", f"title={TITLE} — Expanded Edition",
            "-metadata", f"artist={ARTIST}", "-metadata", f"copyright=© {YEAR} {ARTIST}",
            "-shortest", str(args.output / "The-Light-Ahead-Expanded.mp4"),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                for index in range(DURATION * FPS):
                    if index % (12 * FPS) == 0:
                        print(f"Rendering {index // FPS} / {DURATION} seconds", flush=True)
                    encoder.stdin.write(film.frame(index / FPS).tobytes())
            finally:
                encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("FFmpeg could not encode the film.")


if __name__ == "__main__":
    main()
