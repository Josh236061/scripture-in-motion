#!/usr/bin/env python3
"""Render a 3:12 illustrated cinematic of the Magi with an original score."""
from __future__ import annotations

import argparse
import math
import subprocess
import tempfile
import wave
from bisect import bisect_right
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

TITLE = "The Road Beneath the Star"
ARTIST = "Dr. Josh ‘JT’ Thomas"
YEAR = 2026
ART = Path(__file__).resolve().parent
WIDTH, HEIGHT = 960, 540
FPS = 24


@dataclass(frozen=True)
class Shot:
    seconds: int
    place: str
    first: str
    second: str
    motion: tuple[float, float, float, float, float, float]
    effect: str
    star: tuple[float, float] | None = None
    cut_to_detail: bool = False


# Motion gives start/end scale followed by start/end source x and y offsets.
# The film's textual narration is original and the character designs are illustrative.
SHOTS = (
    Shot(10, "MATTHEW 2:1–12", "The Road Beneath\nthe Star", "An expanded Scripture in Motion film",
         (1.02, 1.13, .00, .01, -.005, -.02), "night", (.782, .122)),
    Shot(16, "I  ·  THE EAST", "Before they had a road,\nthey had a star.",
         "Scholars from the east saw it\nand set out to honor a newborn king.",
         (1.045, 1.22, -.015, -.055, .00, -.018), "fire", cut_to_detail=True),
    Shot(15, "I  ·  THE EAST", "The eastern road carried them\nthrough unfamiliar country.",
         "Their question traveled with them.\nWhere was the child born king?",
         (1.13, 1.26, -.036, .054, .022, .036), "sand"),
    Shot(17, "I  ·  THE EAST", "They took the high road west,\ncarrying gifts they had yet to give.",
         "Ahead lay Jerusalem.",
         (1.07, 1.19, -.026, .029, .0, .014), "sun"),
    Shot(17, "II  ·  JERUSALEM", "Jerusalem rose above the valley.",
         "There they asked about the child\nand told of the star they had seen.",
         (1.07, 1.22, .024, -.055, -.009, -.019), "fire", cut_to_detail=True),
    Shot(15, "II  ·  JERUSALEM", "The question traveled\nfrom the streets to the palace.",
         "The news troubled King Herod,\nand the city was troubled with him.",
         (1.085, 1.235, -.018, .040, .009, .024), "market"),
    Shot(17, "II  ·  JERUSALEM", "Herod called the chief priests\nand the scribes.",
         "The writings of the prophet\npointed them to Bethlehem.",
         (1.07, 1.27, -.027, .062, .013, -.027), "fire", cut_to_detail=True),
    Shot(15, "II  ·  JERUSALEM", "In private, Herod asked\nwhen the star first appeared.",
         "He sent the travelers to Bethlehem\nand told them to bring back word.",
         (1.045, 1.19, .013, .037, .00, -.022), "fire"),
    Shot(17, "III  ·  BETHLEHEM", "On the road again,\nthey saw the star before them.",
         "When it stopped above the place\nwhere the child was, they rejoiced.",
         (1.065, 1.23, .014, .060, -.006, -.027), "night", (.768, .090)),
    Shot(19, "III  ·  BETHLEHEM", "They entered the house.\nThere was the child with Mary.",
         "They knelt and opened their gifts:\ngold, frankincense, and myrrh.",
         (1.05, 1.21, -.013, .034, .007, .025), "fire", cut_to_detail=True),
    Shot(16, "IV  ·  ANOTHER WAY", "That night, a warning came\nto them in a dream.",
         "They were not to return to Herod.",
         (1.041, 1.17, -.012, -.037, -.004, .007), "dream", (.807, .074)),
    Shot(18, "IV  ·  ANOTHER WAY", "As dawn opened over the hills,\nthey took another road home.",
         "They had come seeking a king.\nThey left by another way.",
         (1.22, 1.039, -.028, .0, .031, .0), "sun"),
)
STARTS = tuple(accumulate((0, *(shot.seconds for shot in SHOTS))))
RUNTIME = STARTS[-1]


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def rgb_filter(image: Image.Image, effect: str, age: float) -> Image.Image:
    if effect == "fire":
        return Image.blend(image, Image.new("RGB", image.size, (250, 132, 52)),
                           .012 + .007 * math.sin(age * 5) + .005 * math.sin(age * 9))
    if effect == "dream":
        return Image.blend(image, Image.new("RGB", image.size, (114, 147, 191)),
                           .021 + .032 * smooth(age / 7))
    return image


def soft_flare(color: tuple[int, int, int], size: int, core: bool = False) -> Image.Image:
    coordinate = np.linspace(-1, 1, size)
    dx, dy = np.meshgrid(coordinate, coordinate)
    radius = np.hypot(dx, dy)
    falloff = np.exp(-radius * (11 if core else 5.2)) * np.maximum(0, 1 - radius)
    if core:
        falloff += .42 * np.exp(-(dx * 155) ** 2 - np.abs(dy) * 13)
        falloff += .31 * np.exp(-(dy * 137) ** 2 - np.abs(dx) * 13)
    result = np.empty((size, size, 4), dtype=np.uint8)
    result[..., :3] = color
    result[..., 3] = np.uint8(230 * np.clip(falloff, 0, 1))
    return Image.fromarray(result)


def dark_gradient() -> Image.Image:
    y, x = np.meshgrid(np.linspace(0, 1, HEIGHT), np.linspace(0, 1, WIDTH), indexing="ij")
    alpha = np.uint8(np.clip(((x - .5) ** 2 + (y - .46) ** 2) * 74
                            + np.maximum(0, y - .66) ** 1.5 * 530, 0, 146))
    surface = Image.new("RGBA", (WIDTH, HEIGHT), (8, 13, 21))
    surface.putalpha(Image.fromarray(alpha))
    return surface


class Cinematic:
    def __init__(self) -> None:
        self.plates = [
            ImageOps.fit(Image.open(ART / "art" / f"{number:02d}.webp").convert("RGB"),
                         (WIDTH * 2, HEIGHT * 2), Image.Resampling.LANCZOS)
            for number in range(1, len(SHOTS) + 1)
        ]
        serif = ART / "CormorantGaramond_400Regular.ttf"
        # The bundled Caveat is consistently available when reproduced elsewhere.
        self.script = ImageFont.truetype(str(ART / "Caveat_400Regular.ttf"), 28)
        self.main_title = ImageFont.truetype(str(serif), 64)
        self.narrative = ImageFont.truetype(str(serif), 34)
        self.location = ImageFont.truetype("DejaVuSans.ttf", 13)
        self.subtitle = ImageFont.truetype("DejaVuSans.ttf", 16)
        self.glows = {
            "star": soft_flare((192, 219, 255), 169, True),
            "warm": soft_flare((241, 137, 60), 269),
            "dream": soft_flare((150, 203, 244), 253),
            "sun": soft_flare((255, 177, 77), 309),
        }
        self.darkening = dark_gradient()
        self.particles = np.random.default_rng(202655).random((54, 4))
        self.cards = [(self.card(shot, i, False), self.card(shot, i, True))
                      for i, shot in enumerate(SHOTS)]

    def card(self, shot: Shot, index: int, second: bool) -> Image.Image:
        layer = Image.new("RGBA", (WIDTH, 220))
        d = ImageDraw.Draw(layer)
        if index == 0:
            if second:
                return layer
            d.text((49, 37), shot.place, font=self.location,
                   fill=(244, 191, 127), stroke_width=1, stroke_fill=(29, 18, 13))
            d.multiline_text((43, 53), shot.first, font=self.main_title,
                             fill=(255, 239, 213), spacing=-12,
                             stroke_width=1, stroke_fill=(25, 18, 22))
            d.text((50, 185), shot.second, font=self.subtitle, fill=(230, 206, 170),
                   stroke_width=1, stroke_fill=(15, 17, 22))
            return layer
        message = shot.second if second else shot.first
        d.rounded_rectangle((43, 112, 82, 114), radius=1, fill=(233, 185, 119, 193))
        d.text((43, 123), shot.place, font=self.location, fill=(240, 193, 129),
               stroke_width=1, stroke_fill=(22, 16, 17))
        d.multiline_text((40, 145), message, font=self.narrative,
                         fill=(255, 240, 217), spacing=-4, stroke_width=1,
                         stroke_fill=(19, 18, 21))
        return layer

    def background(self, index: int, age: float) -> tuple[Image.Image, tuple[float, float, float]]:
        shot = SHOTS[index]
        progress = min(1, max(0, age / shot.seconds))
        q = smooth(progress)
        start, end, x1, x2, y1, y2 = shot.motion
        zoom, dx, dy = mix(start, end, q), mix(x1, x2, q), mix(y1, y2, q)
        if shot.cut_to_detail and progress > .57:
            accent = smooth((progress - .57) / .12)
            zoom += .065 * accent
            dx += (-.016 if index in (1, 4) else .016) * accent
            dy -= .014 * accent
        zw = WIDTH / zoom
        zh = HEIGHT / zoom
        cx = WIDTH * max(1 / zoom / 2, min(1 - 1 / zoom / 2, .5 + dx))
        cy = HEIGHT * max(1 / zoom / 2, min(1 - 1 / zoom / 2, .5 + dy))
        image = self.plates[index].resize(
            (WIDTH, HEIGHT), Image.Resampling.BILINEAR,
            box=(2 * cx - zw, 2 * cy - zh, 2 * cx + zw, 2 * cy + zh),
        )
        return rgb_filter(image, shot.effect, age), (zoom, (cx - zw / 2), (cy - zh / 2))

    def glow(self, name: str, x: float, y: float, size: float, strength: float) -> Image.Image:
        sprite = self.glows[name]
        diameter = max(1, round(sprite.width * size))
        sprite = sprite.resize((diameter, diameter), Image.Resampling.BILINEAR)
        if strength != 1:
            sprite.putalpha(sprite.getchannel("A").point(lambda a: round(a * strength)))
        surface = Image.new("RGBA", (WIDTH, HEIGHT))
        surface.paste(sprite, (round(x - diameter / 2), round(y - diameter / 2)))
        return surface

    def effects(self, background: Image.Image, index: int, time: float,
                camera: tuple[float, float, float]) -> Image.Image:
        shot = SHOTS[index]
        result = background.convert("RGBA")
        zoom, left, top = camera
        if shot.star is not None:
            sx = (shot.star[0] * WIDTH - left) * zoom
            sy = (shot.star[1] * HEIGHT - top) * zoom
            halo = "star" if shot.effect == "night" else "dream"
            pulse = .65 + .24 * math.sin(time * 1.5) + .1 * math.sin(time * 3.1)
            result = Image.alpha_composite(result, self.glow(halo, sx, sy, 1 + .23 * pulse, .6))
        if index == 9:
            pulse = .68 + .20 * math.sin(time * 3.5) + .11 * math.sin(time * 7.3)
            x = (.506 * WIDTH - left) * zoom
            y = (.744 * HEIGHT - top) * zoom
            result = Image.alpha_composite(result, self.glow("warm", x, y, .71, pulse))
        if shot.effect == "sun" and index == 11:
            x, y = (.806 * WIDTH - left) * zoom, (.238 * HEIGHT - top) * zoom
            result = Image.alpha_composite(result, self.glow("sun", x, y, 1.36, .61))

        layer = Image.new("RGBA", (WIDTH, HEIGHT))
        d = ImageDraw.Draw(layer)
        warm = shot.effect in {"sand", "fire", "sun", "market"}
        tint = (255, 197, 119) if warm else (184, 216, 255)
        lateral = 2.2 if shot.effect == "sand" else .35
        for seed_x, seed_y, speed, size in self.particles[: (47 if shot.effect == "sand" else 28)]:
            y = ((seed_y - time * (.002 + .011 * speed)) % 1)
            if shot.effect == "sand":
                y = .55 + .40 * y
            elif shot.effect == "night":
                y *= .67
            x = (seed_x + time * lateral * (.009 + speed * .015)) % 1
            opacity = round((.5 + .5 * math.sin(time * 1.2 + seed_x * 32)) * (21 + 41 * speed))
            radius = .45 + 1.1 * size
            x, y = x * WIDTH, y * HEIGHT
            if shot.effect == "sand":
                d.line((x - radius * 2.1, y, x + radius, y - .6),
                       fill=(*tint, opacity), width=1)
            else:
                d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(*tint, opacity))

        result = Image.alpha_composite(result, layer)
        return Image.alpha_composite(result, self.darkening).convert("RGB")

    def frame(self, time: float, text: bool = True) -> Image.Image:
        index = min(bisect_right(STARTS, time) - 1, len(SHOTS) - 1)
        shot = SHOTS[index]
        age = time - STARTS[index]
        image, camera = self.background(index, age)
        image = self.effects(image, index, age, camera)
        if index in (1, 4, 8, 10, 11) and age < .78:
            # Thoughtful dissolves between story locations, hard cuts for the remaining beats.
            previous = self.background(index - 1, SHOTS[index - 1].seconds)[0]
            image = Image.blend(previous, image, smooth(age / .78))
        if index == 0 and age < .85:
            image = Image.blend(Image.new("RGB", image.size, (11, 15, 26)),
                                image, smooth(age / .85))
        if index == len(SHOTS) - 1 and age > shot.seconds - 2.3:
            image = Image.blend(image, Image.new("RGB", image.size, (10, 14, 25)),
                                smooth((age - shot.seconds + 2.3) / 2.3) * .84)
        if text:
            detail = bool(index != 0 and age >= shot.seconds * .56)
            start = .8 if not detail else shot.seconds * .56
            end = shot.seconds - .38 if detail or index == 0 else shot.seconds * .56 - .40
            alpha = smooth((age - start) / .86) * smooth((end - age) / .8)
            if alpha > 0:
                card = self.cards[index][int(detail)]
                mask = card.getchannel("A").point(lambda a: round(a * alpha))
                image.paste(card, (0, HEIGHT - 220), mask)
        self.sign(image)
        return image

    def sign(self, image: Image.Image) -> None:
        ImageDraw.Draw(image).text((WIDTH - 23, HEIGHT - 17), ARTIST, anchor="rd",
                                   font=self.script, fill=(255, 237, 210), stroke_width=1,
                                   stroke_fill=(32, 22, 23))


def score(path: Path) -> None:
    """Compose a continuous, original bowed-string, oud, and reed-flute suite."""
    rate = 48_000
    track = np.zeros((rate * RUNTIME, 2), dtype=np.float32)
    chords = (
        (45, 52, 60, 64), (41, 48, 57, 64), (43, 50, 55, 62), (40, 47, 57, 64),
        (45, 52, 60, 67), (38, 45, 53, 60), (41, 48, 57, 64), (43, 50, 55, 62),
        (45, 52, 59, 64), (42, 49, 54, 62), (40, 47, 55, 64), (38, 45, 53, 60),
        (41, 48, 57, 62), (43, 50, 55, 59), (40, 47, 56, 64), (45, 52, 60, 67),
        (38, 45, 53, 60), (43, 50, 55, 62), (45, 52, 60, 64), (41, 48, 57, 64),
        (38, 45, 55, 60), (43, 50, 55, 59), (40, 47, 57, 64), (45, 52, 60, 64),
        (41, 48, 57, 64), (43, 50, 55, 62), (45, 52, 60, 67), (45, 52, 57, 64),
    )
    root = np.random.default_rng(204)
    motif_offsets = ((.44, 2.04, 4.99), (.73, 3.44, 5.48), (1.18, 3.04, 4.87))

    def voice(start: float, length: float, pitch: int,
              level: float, pan: float, kind: str) -> None:
        first = round(start * rate)
        n = min(len(track) - first, round(length * rate))
        if n <= 0:
            return
        t = np.arange(n, dtype=np.float32) / rate
        phase = (2 * np.pi * 440 * 2 ** ((pitch - 69) / 12)) * t
        if kind == "strings":
            vibrato = .11 * np.sin(2 * np.pi * 4.2 * t) * (1 - np.exp(-t * 1.2))
            tone = .67 * np.sin(phase + vibrato) + .20 * np.sin(phase * 2.002)
            tone += .12 * np.sin(phase * 3.0004 + .22 * np.sin(t * 2.1))
            attack, release = 1.48, 1.70
        elif kind == "oud":
            tone = np.sin(phase + .25 * np.sin(phase * 2.002) * np.exp(-t * 4.5))
            tone += .24 * np.sin(phase * 2.01) * np.exp(-t * 2.1)
            tone += .11 * np.sin(phase * 3.014) * np.exp(-t * 2.8)
            tone *= np.exp(-t * (1.13 + (pitch - 48) * .014))
            attack, release = .033, .45
        else:
            vibrato = .16 * np.sin(2 * np.pi * t * 5.1) * (1 - np.exp(-t * .75))
            tone = .76 * np.sin(phase + vibrato) + .10 * np.sin(phase * 2.001 + .35)
            tone += .13 * np.sin(phase * 3.006) * np.exp(-t * 1.1)
            attack, release = .22, .72
        shape = np.sin(np.pi * .5 * np.clip(t / attack, 0, 1)) ** 2
        shape *= np.sin(np.pi * .5 * np.clip((length - t) / release, 0, 1)) ** 2
        track[first : first + n] += (tone * shape * level)[:, None] * np.sqrt([1 - pan, pan])

    for bar, chord in enumerate(chords):
        start = bar * 6.80
        chapter = (.72 if 10 <= bar <= 16 else 1.0)
        for lane, pitch in enumerate(chord):
            voice(start + lane * .17, 8.6, pitch, .052 * chapter - lane * .005,
                  .23 + .17 * lane, "strings")
        plucks = (chord[1], chord[2], chord[3], chord[2] + 7)
        if bar not in (0, 14, 15, 24, 27):
            for lane, pitch in enumerate(plucks):
                voice(start + .4 + 1.37 * lane + root.uniform(-.07, .07), 3.0,
                      pitch, .048 + lane * .002, .30 + .13 * lane, "oud")
        if bar not in (1, 7, 9, 13, 21, 24, 27):
            lead = (chord[3] + 7, chord[2] + 12, chord[3] + (3 if bar % 2 else 5))
            for hit, pitch in zip(motif_offsets[bar % 3], lead):
                voice(start + hit, 1.5 + float(root.random()) * 1.3, pitch,
                      .057 + float(root.random()) * .014, .55, "flute")
    voice(184.1, 6.8, 69, .071, .49, "flute")
    dry = track.copy()
    for delay, level in ((.127, .14), (.279, .12), (.401, .10), (.671, .065), (.889, .036)):
        shift = round(rate * delay)
        track[shift:] += dry[:-shift, ::-1] * level
    ramp = np.arange(rate * 4, dtype=np.float32) / (rate * 4)
    track[: len(ramp)] *= (ramp ** .8)[:, None]
    track[-len(ramp) :] *= (ramp[::-1] ** 1.4)[:, None]
    track *= .66 / np.max(np.abs(track))
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes((track * 32767).astype("<i2").tobytes())


def render(output: Path, cinematic: Cinematic) -> None:
    with tempfile.TemporaryDirectory() as temp_directory:
        waves = Path(temp_directory) / "score.wav"
        score(waves)
        cmd = (
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0",
            "-i", str(waves), "-filter_threads", "1", "-vf", "scale=1280:720:flags=lanczos",
            "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "23",
            "-maxrate", "320k", "-bufsize", "800k", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-tag:v", "avc1",
            "-metadata", f"title={TITLE} (Expanded Edition)", "-metadata", f"artist={ARTIST}",
            "-metadata", f"copyright=© {YEAR} {ARTIST}", "-shortest", str(output),
        )
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
            assert process.stdin is not None
            for count in range(RUNTIME * FPS):
                process.stdin.write(cinematic.frame(count / FPS).tobytes())
                if count in {start * FPS for start in STARTS}:
                    print(f"Rendered through {count // FPS} of {RUNTIME} seconds", flush=True)
            process.stdin.close()
            status = process.wait()
        if status:
            raise SystemExit(status)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ART)
    parser.add_argument("--stills-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cinematic = Cinematic()
    poster = cinematic.frame(STARTS[8] + 6, text=False)
    poster.resize((1280, 720), Image.Resampling.LANCZOS).save(
        args.output / "the-road-beneath-the-star-expanded-poster.webp", quality=92)
    if args.stills_only:
        for index, start in enumerate(STARTS[:-1]):
            cinematic.frame(start + 4.5).save(args.output / f"shot-{index + 1:02d}.webp", quality=91)
        return
    render(args.output / "The-Road-Beneath-the-Star-Expanded.mp4", cinematic)


if __name__ == "__main__":
    main()
