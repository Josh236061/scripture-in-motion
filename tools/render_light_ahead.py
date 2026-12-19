"""Render The Light Ahead, a Bible-inspired motion photo with an original score."""
import argparse
import math
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
FPS = 24
DURATION = 22
TITLE = "The Light Ahead"
ARTIST = "Dr. Josh ‘JT’ Thomas"
RIGHTS = f"© 2026 {ARTIST}"


def smooth(lo, hi, value):
    amount = np.clip((value - lo) / (hi - lo), 0, 1)
    return amount * amount * (3 - 2 * amount)


def color(r, g, b):
    return np.array((r, g, b), dtype=np.float32)


def blend(a, b, strength):
    return a + (b - a) * np.asarray(strength)[..., None]


class Wilderness:
    def __init__(self, width=960, height=540):
        self.aspect = width / height
        self.x, self.y = np.meshgrid(np.linspace(0, 1, width, dtype=np.float32),
                                    np.linspace(0, 1, height, dtype=np.float32))
        self.width, self.height = width, height
        self.horizon = .565
        self.depth = .32 / np.maximum(.009, self.y - self.horizon + .014)
        self.plane_x = (self.x - .53) * self.depth * self.aspect
        rng = np.random.default_rng(2821)
        self.noise = rng.random((128, 128), dtype=np.float32)
        self.grain = rng.normal(0, .7, (height, width, 1)).astype(np.float32)
        self.stars = rng.random((260, 3))
        self.embers = rng.random((58, 4))
        self.edges = 1 - .32 * np.minimum(1, ((self.x - .54) / .69) ** 2 +
                                                ((self.y - .41) / .79) ** 2)
        self.land_mix = smooth(self.horizon - .005, self.horizon + .026, self.y)
        self.day, self.dusk, self.night = [self.horizon_view(i) for i in range(3)]
        serif = ROOT / "fonts/CormorantGaramond_400Regular.ttf"
        cursive = Path("/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf")
        if not cursive.exists():
            cursive = ROOT / "fonts/Caveat_400Regular.ttf"
        self.titles = [ImageFont.truetype(str(serif), size) for size in (62, 63, 100)]
        self.signature = ImageFont.truetype(str(cursive), 34)
        self.reference = ImageFont.truetype("DejaVuSans.ttf", 18)

    def sample(self, x, y):
        return map_coordinates(self.noise, (y % 128, x % 128), order=1,
                               mode="grid-wrap", prefilter=False)

    def horizon_view(self, stage):
        x, y = self.x, self.y
        top = [color(30, 91, 123), color(56, 26, 90), color(9, 16, 48)][stage]
        mid = [color(106, 204, 205), color(174, 66, 139), color(40, 41, 96)][stage]
        rim = [color(255, 205, 141), color(255, 157, 102), color(116, 62, 113)][stage]
        peak = [color(112, 65, 55), color(71, 32, 62), color(23, 30, 62)][stage]
        cloud = [color(95, 132, 157), color(94, 36, 100), color(27, 27, 73)][stage]
        angle = (x - .19) * self.aspect
        sky = blend(top, mid, smooth(.035, .49, y))
        sky = blend(sky, rim, smooth(.23, .57, y) * (.74 if stage == 0 else .91))
        sunset = np.hypot(angle, y - (.40, .52, .565)[stage])
        sky = blend(sky, color(255, 227, 159), np.exp(-sunset * 4.2) * (.65, .8, .17)[stage])
        if stage < 2:
            radius = (.021, .031)[stage]
            sky = blend(sky, color(255, 247, 192), smooth(radius + .001, radius, sunset))
        strata = 1 / np.maximum(.08, self.horizon - y + .23)
        sx = x * strata * 4.5 + 6
        sy = strata * 2.3 + 39 + 2 * stage
        fibers = .68 * self.sample(sx, sy) + .24 * self.sample(sx * 2.35, sy * 2) + .08 * self.sample(sx * 6, sy * 6)
        strands = smooth(.58, .78, fibers) * .62
        sky = blend(sky, cloud, strands)
        sky = blend(sky, rim, np.exp(-((fibers - .57) / .032) ** 2) * .15 * smooth(.03, .48, y))
        if stage == 2:
            for sx, sy, power in self.stars:
                row, col = int(sy * self.height * .53), int(sx * self.width)
                sky[row, col] += (21 + 150 * power ** 3) * (1 - sy * .65)

        for i in range(5):
            breadth = .45 - i * .047
            left = np.exp(-((x + i * .023 + .02) / breadth) ** 2)
            right = np.exp(-((x - 1.02 - i * .03) / breadth) ** 2)
            skyline = self.sample(2 + x * (10 + i * 5), x * 3 + 51 + i * 7)
            skyline += .31 * self.sample(x * 57 + i, x * 6 + 19 + i * 9)
            skyline += .06 * self.sample(x * 165, x * 16 + 15 + i)
            foot = self.horizon + .012 * i
            edge = foot - (left * .92 + right) * (.17 - i * .012) * (skyline + .25)
            mask = smooth(-.003, .001, y - edge)
            desert = blend(peak * (.82 + i * .047), rim,
                           (.24 - i * .043) * np.exp(-((x - .37) * 1.4) ** 2))
            desert = blend(desert, peak * .67, self.sample(x * 89, y * 63 + i * 9) * .19)
            sky = blend(sky, desert, mask)
        return sky

    def plate(self, time):
        x, y, depth = self.x, self.y, self.depth
        afternoon = smooth(2.8, 10.9, time)
        darkness = smooth(8.8, 17.2, time)
        image = blend(blend(self.day, self.dusk, afternoon), self.night, darkness)

        # Project a moving camera onto the sand plane so foreground ridges move faster.
        px = self.plane_x + .09 * math.sin(time * .18)
        z = depth + time * .063
        hills = self.sample(px * 6 + 61, z * 4 + 30)
        detail = self.sample(px * 32 + 38, z * 29 + 10)
        ripple = np.sin(px * 16 + z * 20 + hills * 4.2)
        ripple *= .65 + .35 * detail
        road = .60 - (y - self.horizon) * .72 + .021 * np.sin(y * 16)
        road = np.exp(-((x - road + (hills - .5) * .025) / (.012 + (y - self.horizon) * .16)) ** 2)
        tone = smooth(.04, .89, hills * .64 + (ripple * .5 + .5) * .26 + detail * .1)
        ochre = blend(color(91, 47, 55), color(218, 140, 77), tone)
        twilight = blend(color(46, 32, 72), color(160, 79, 91), tone)
        midnight = blend(color(16, 24, 50), color(48, 58, 100), tone)
        floor = blend(blend(ochre, twilight, afternoon), midnight, darkness)
        for side, center in ((-1, .23), (1, .80)):
            crest = .77 - .27 * np.exp(-((x - center + side * .14) / .29) ** 2)
            crest += .029 * np.sin(x * 17 + side * .61 + time * .05)
            shade = smooth(crest + .084, crest + .011, y) * smooth(crest, crest + .015, y)
            side_mask = smooth(.19, .52, np.abs(x - .5) + .07)
            floor = blend(floor, blend(color(108, 55, 57), color(20, 25, 53), darkness),
                          shade * side_mask * .82)
        floor = blend(floor, blend(color(242, 173, 103), color(170, 98, 75), darkness), road * .24)
        image = blend(image, floor, self.land_mix)

        # The tapered column is opaque cloud in daylight and develops a hot inner core.
        hot = smooth(8.2, 15.0, time)
        base = .631 - .01 * math.sin(time * .14)
        rise = (.60 - y)
        center = base + rise * .06 + np.sin(y * 21 + time * .40) * (.012 + .007 * hot)
        span = .024 + np.maximum(0, rise) * .10
        dx = (x - center) / span
        vapour = self.sample(x * 47 + y * 19 + time * .50, y * 61 + time * 1.75 + 19)
        filament = self.sample(x * 112 + time * .72, y * 91 + time * 3.4 + 61)
        structure = vapour * .77 + filament * .23
        silhouette = np.exp(-dx * dx * (.68 + .49 * hot))
        silhouette *= smooth(.62, .55, y) * smooth(.035, .14, y)
        mass = smooth(.13, .71, silhouette * (.60 + structure * .78))
        cloud_shadow = blend(color(126, 139, 163), color(252, 231, 205), smooth(.23, .77, structure))
        cloud_shadow = blend(cloud_shadow, color(255, 244, 217), .29 * smooth(.18, -.21, dx))
        nimbus = np.exp(-((x - center) / (.052 + np.maximum(0, rise) * .038)) ** 2)
        nimbus *= smooth(.66, .52, y) * smooth(.01, .27, y)
        image = blend(image, color(231, 91, 113), nimbus * hot * .38)
        reflection = np.exp(-((x - base + .008) / (.040 + (y - self.horizon) * .14)) ** 2)
        reflection *= np.exp(-np.maximum(0, y - self.horizon) * 6.2) * self.land_mix
        image = blend(image, color(222, 113, 65), reflection * hot * (.27 + tone * .28))
        image = blend(image, cloud_shadow, mass * (.89 - .28 * hot))
        kindling = blend(color(231, 70, 92), color(255, 163, 75), smooth(.30, .66, structure))
        kindling = blend(kindling, color(255, 248, 195),
                         smooth(.27, .78, structure) * np.exp(-dx * dx * 1.52))
        image = blend(image, kindling, mass * hot * .93)
        panel = Image.fromarray(np.uint8(np.clip(image * self.edges[..., None] + self.grain, 0, 255)))
        return panel.resize((1280, 720), Image.Resampling.BICUBIC)

    def travelers(self, draw, time):
        # Place the travelers in perspective along the sweep of the distant track.
        for index, (x, y, height) in enumerate([
            (.310, .883, 52), (.372, .837, 43), (.409, .808, 35), (.439, .788, 34),
            (.477, .753, 30), (.507, .729, 24), (.524, .716, 22), (.541, .701, 15),
            (.557, .682, 13), (.571, .675, 11), (.584, .660, 9), (.598, .648, 8),
        ]):
            stride = math.sin(time * 3 + index * 1.57)
            progress = time / DURATION
            baseline = (y - (.010 + index * .0012) * progress) * 720
            track = (x + (.017 + index * .0004) * progress) * 1280
            height *= 1 - .11 * progress
            width = height * .28
            head = baseline - height * .89
            garment = [(35, 23, 40, 255), (49, 29, 44, 255), (38, 24, 39, 255)][index % 3]
            draw.ellipse((track - width * .65, baseline - .7, track + width, baseline + 3),
                         fill=(24, 18, 33, 102))
            draw.line((track - width * .14, baseline - height * .36, track - width * (.33 + .20 * stride), baseline),
                      fill=garment, width=max(1, round(width * .19)))
            draw.line((track + width * .15, baseline - height * .36, track + width * (.34 + .19 * stride), baseline - 1),
                      fill=garment, width=max(1, round(width * .19)))
            draw.polygon([(track - width * .34, head + height * .10),
                          (track + width * .37, head + height * .15),
                          (track + width * .46, baseline - height * .27),
                          (track - width * .52, baseline - height * .24)], fill=garment)
            draw.ellipse((track - width * .31, head - height * .1, track + width * .30, head + height * .12),
                         fill=garment)
            if index % 3 == 0:
                draw.line((track + width * .82, baseline, track + width * .72, head + height * .14),
                          fill=(48, 28, 41, 255), width=max(1, round(width * .10)))

    def frame(self, time, captions=True):
        plate = self.plate(time)
        marks = Image.new("RGBA", plate.size)
        draw = ImageDraw.Draw(marks)
        self.travelers(draw, time)
        flame = smooth(10.2, 17.3, time)
        for seed, offset, pace, size in self.embers:
            journey = (seed + time * (.16 + pace * .17)) % 1
            ey = (.584 - journey * .51) * 720
            ex = (.618 + .09 * journey + np.sin(journey * 12 + offset * 8 + time * .6) *
                  (.031 + .059 * journey) + (offset - .5) * .09) * 1280
            glow = math.sin(math.pi * journey) ** 2 * flame * (.35 + .65 * pace)
            radius = .55 + 1.05 * size
            if glow > .11:
                draw.ellipse((ex - radius, ey - radius, ex + radius, ey + radius),
                             fill=(255, 205, 119, round(glow * 200)))
        if captions:
            # The first two phrases are brief original descriptions of the passage.
            for index, (begin, finish, message) in enumerate([
                (.65, 7.9, "By day, a pillar of cloud"),
                (9, 15.8, "By night, a pillar of fire"),
                (16.1, 23.6, TITLE),
            ]):
                visible = min(smooth(begin, begin + 1.16, time), smooth(finish, finish - .9, time))
                if visible > 0:
                    font = self.titles[index]
                    tx, ty = 91, 210 + 11 * index
                    draw.text((tx, ty + 2), message, font=font, anchor="lm",
                              fill=(20, 15, 33, round(186 * visible)))
                    draw.text((tx, ty), message, font=font, anchor="lm",
                              fill=(255, 238, 209, round(255 * visible)))
                    draw.text((tx + 4, ty + (69 if index == 2 else 46)), "EXODUS 13:21–22",
                              font=self.reference, anchor="lm",
                              fill=(255, 211, 158, round(247 * visible)))
        draw.text((1252, 694), ARTIST, font=self.signature, anchor="rd",
                  fill=(255, 234, 204, 255), stroke_width=1, stroke_fill=(27, 18, 39, 238))
        plate.paste(marks, mask=marks.getchannel("A"))
        return plate


def make_score(path):
    rate = 48000
    track = np.zeros((DURATION * rate, 2))
    chords = [(45, 52, 59, 64), (41, 48, 55, 60), (43, 50, 57, 62),
              (40, 47, 55, 59), (45, 52, 57, 64)]
    motif = [(1.2, 64), (2.87, 69), (5.16, 67), (7.38, 64), (9.23, 62), (10.9, 65),
             (12.67, 67), (14.01, 71), (16.6, 69), (18.2, 72), (19.52, 76)]

    def voice(start, duration, note, gain, position, bowed):
        begins = round(start * rate)
        count = min(round(duration * rate), len(track) - begins)
        t = np.arange(count) / rate
        phase = 2 * np.pi * 440 * 2 ** ((note - 69) / 12) * t
        if bowed:
            sound = .65 * np.sin(phase) + .24 * np.sin(phase * 1.997) + .12 * np.sin(phase * 3.002)
            sound += .18 * np.sin(phase * .998 + .27 * np.sin(t * 4))
            envelope = smooth(0, 1.4, t) * smooth(duration, duration - 1.45, t)
        else:
            sound = np.sin(phase + .13 * np.sin(phase * 2.003) * np.exp(-2.4 * t))
            sound += .16 * np.sin(phase * 3.015) * np.exp(-3.6 * t)
            envelope = smooth(0, .035, t) * np.exp(-1.28 * t) * smooth(duration, duration - .42, t)
        track[begins:begins + count] += (sound * envelope * gain)[:, None] * np.sqrt([1 - position, position])

    for step, chord in enumerate(chords):
        for index, note in enumerate(chord):
            voice(step * 4.1 + index * .24, 6.1, note, .068 - index * .009, .20 + index * .19, True)
    for start, note in motif:
        voice(start, 4.1, note, .115, .37, False)
        voice(start + .28, 3.1, note + 12, .017, .72, False)
    dry = track.copy()
    for delay, gain in ((.126, .19), (.237, .13), (.367, .10), (.493, .068)):
        n = round(delay * rate)
        track[n:] += dry[:-n, ::-1] * gain
    t = np.arange(len(track)) / rate
    track *= (smooth(0, .63, t) * smooth(DURATION, DURATION - 1.9, t))[:, None]
    track *= .5 / np.max(np.abs(track))
    with wave.open(str(path), "wb") as audio:
        audio.setparams((2, 2, rate, 0, "NONE", "uncompressed"))
        audio.writeframes((track * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "media")
    parser.add_argument("--stills-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    film = Wilderness()
    film.frame(18, captions=False).save(args.output / "the-light-ahead-poster.webp", quality=93)
    if args.stills_only:
        for index, time in enumerate((3, 9, 13, 19), 1):
            film.frame(time).save(args.output / f"scene-{index}.jpg", quality=93)
        return
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "light-ahead.wav"
        make_score(wav)
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                   "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1280x720",
                   "-framerate", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264",
                   "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                   "-movflags", "+faststart", "-metadata", f"title={TITLE}", "-metadata", f"artist={ARTIST}",
                   "-metadata", f"copyright={RIGHTS}", "-shortest", str(args.output / "The-Light-Ahead.mp4")]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for index in range(DURATION * FPS):
                encoder.stdin.write(film.frame(index / FPS).tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("FFmpeg failed to encode the film.")


if __name__ == "__main__":
    main()
