"""Render an original time-based cinematic and synthesized stereo score."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
TITLE = "Peace, Be Still"
CREDIT = "Dr. Josh ‘JT’ Thomas"
FPS = 24
SECONDS = 24
PALETTES = (
    dict(top=(22, 22, 68), mid=(119, 44, 105), rim=(243, 117, 115), sun=(255, 194, 118),
         cloud=(31, 21, 62), sea=(16, 32, 68), foam=(105, 195, 210), peak=(27, 19, 54),
         light=(.72, .46), rough=.8),
    dict(top=(8, 14, 33), mid=(47, 39, 107), rim=(108, 103, 183), sun=(161, 199, 255),
         cloud=(14, 18, 47), sea=(9, 31, 60), foam=(79, 211, 226), peak=(26, 22, 75),
         light=(.73, .48), rough=1.8),
    dict(top=(23, 38, 90), mid=(127, 63, 133), rim=(253, 142, 123), sun=(255, 211, 124),
         cloud=(47, 27, 78), sea=(10, 51, 71), foam=(99, 231, 219), peak=(38, 24, 73),
         light=(.69, .45), rough=.48),
)


def ease(start, end, value):
    q = np.clip((value - start) / (end - start), 0, 1)
    return q * q * (3 - 2 * q)


def mix(first, second, weight):
    return first + (np.asarray(second, dtype=np.float32) - first) * weight[..., None]


class Film:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.x, self.y = np.meshgrid(np.linspace(0, 1, width, dtype=np.float32),
                                     np.linspace(0, 1, height, dtype=np.float32))
        self.aspect = width / height
        self.horizon = .57
        rng = np.random.default_rng(89)
        self.noise = rng.random((128, 128), dtype=np.float32)
        self.grain = rng.normal(0, .85, (height, width, 1)).astype(np.float32)
        self.stars = rng.uniform(0, 1, (160, 3))
        self.vignette = 1 - .34 * np.minimum(1, ((self.x - .52) / .72) ** 2 +
                                                   ((self.y - .51) / .83) ** 2)
        self.skies = [self.sky(i) for i in range(3)]
        title_path = ROOT / "fonts/CormorantGaramond_400Regular.ttf"
        script_path = Path("/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf")
        if not script_path.is_file():
            script_path = ROOT / "fonts/Caveat_400Regular.ttf"
        self.title_fonts = [ImageFont.truetype(str(title_path), round(size * height / 720))
                            for size in (67, 86, 63)]
        self.credit_font = ImageFont.truetype(str(script_path), round(34 * height / 720))
        self.ref_font = ImageFont.truetype("DejaVuSans.ttf", round(17 * height / 720))

    def sample(self, x, y):
        return map_coordinates(self.noise, (y % 128, x % 128), order=1,
                               mode="grid-wrap", prefilter=False)

    def sky(self, scene):
        x, y, h = self.x, self.y, self.horizon
        p = PALETTES[scene]
        angle = (x - p["light"][0]) * self.aspect
        elevation = y - p["light"][1]
        radius = np.hypot(angle, elevation)
        sky = mix(np.asarray(p["top"], dtype=np.float32), p["mid"], ease(.04, .44, y))
        sky = mix(sky, p["rim"], ease(.23, h, y) * .88)
        sky = mix(sky, p["sun"], np.exp(-radius * (4.2 if scene == 1 else 5.4)) * .91)
        depth = 1 / np.maximum(.045, h - y + .09)
        cx = 30 + (x - .56) * depth * 3.6 + scene * 12
        cy = 8 + depth * 1.8 + scene * 15
        cloud = (.60 * self.sample(cx, cy) + .24 * self.sample(cx * 2.4 + 4, cy * 2.3) +
                 .11 * self.sample(cx * 5 - 6, cy * 5) + .05 * self.sample(cx * 11, cy * 11))
        threshold = (.50, .36, .52)[scene]
        density = ease(threshold - .055, threshold + .18, cloud)
        density *= 1 - .76 * np.exp(-radius * (17 if scene == 1 else 10))
        cloud_light = ease(.54, .18, np.abs(elevation)) * np.exp(-np.abs(angle) * 1.6)
        sky = mix(sky, mix(np.array(p["cloud"], dtype=np.float32), p["rim"], cloud_light * .54),
                  density * .94)
        edge = np.exp(-((cloud - threshold - .008) / .045) ** 2) * cloud_light
        sky = mix(sky, p["sun"], edge * (.20 if scene == 1 else .33))
        if scene != 1:
            sky = mix(sky, (255, 242, 190), ease(.028, .026, radius) * (1 - density * .69))
            sky = mix(sky, (255, 212, 133), np.exp(-radius * 28) * .5)
        else:
            sky = mix(sky, (198, 211, 251), np.exp(-radius * 10) * .29)
        if scene == 0:
            for sx, sy, light in self.stars:
                row, col = int(sy * self.height * .42), int(sx * self.width)
                sky[row, col] += (25 + 98 * light) * (1 - density[row, col]) * (1 - sy * .65)

        # Depth layers leave a navigable channel through the center of the scene.
        for layer in range(4):
            left = np.exp(-((x - (.02 - layer * .035)) / (.35 - layer * .036)) ** 2)
            right = np.exp(-((x - (1.08 + layer * .017)) / (.32 - layer * .027)) ** 2)
            ridge = self.sample(9 + x * (13 + layer * 7), x * 3 + 13 + layer * 12 + scene * 3)
            ridge += .29 * self.sample(x * 66 + 10, x * 7 + layer * 17)
            ridge += .09 * self.sample(x * 168, x * 11 + layer * 17)
            foot = h + layer * .007
            edge = foot - (left + .97 * right) * (.13 - layer * .016) * (ridge + .26)
            shade = mix(np.array(p["peak"], dtype=np.float32), p["rim"],
                        np.exp(-np.abs(angle) * 1.2) * (.36 - layer * .077))
            shade *= (.87 + .17 * self.sample(x * 225, y * 124 + layer * 17))[..., None]
            mask = ease(-1 / self.height, 1 / self.height, y - edge)
            mask *= 1 - ease(foot, foot + 2 / self.height, y)
            sky = mix(sky, shade, mask * (.79 + .05 * layer))
        return sky

    def frame(self, time, titles=True):
        scene = min(2, int(time // 8))
        local = time - scene * 8
        p = PALETTES[scene]
        x, y, h = self.x, self.y, self.horizon + .016
        d = .36 / np.maximum(.012, y - h + .018)
        lateral = (x - .53) * d * self.aspect
        crosswind = np.sin(lateral * 2.9 - d * 1.2 + time * .38)
        billow = np.sin(lateral * 7.2 + d * 2.3 - time * .77)
        swell = .78 * np.sin(lateral * 3.1 + d * 8.8 - time * 2.5 + crosswind * 1.8)
        swell += .57 * np.sin(lateral * 12.8 - d * 12.9 + time * 3.4 + billow)
        swell += .30 * np.sin(d * 28 + lateral * 11 - time * 4.1 + crosswind)
        texture = np.sin(lateral * 39.7 + d * 38.9 + time * 2)
        streak = ease(.64 - .17 * p["rough"], 1.44, swell + texture * .18)
        streak *= (.72 + .28 * crosswind) * (p["rough"] * .20 + .69)
        clarity = ease(.013, .46, y - h + .04)
        path = np.exp(-((x - p["light"][0] + swell * .012) / (.065 + (y - h) ** 2 * .83)) ** 2)
        water = mix(np.asarray(p["sea"], dtype=np.float32), p["foam"],
                    .12 + streak * (.52 + .18 * clarity))
        water = mix(water, p["rim"], path * (.22 - .12 * clarity))
        water = mix(water, p["sun"], path * streak * (.96 if scene != 1 else .48))
        water = mix(water, p["cloud"], ease(.45, -.82, swell) * .31)
        water = mix(water, p["rim"], np.exp(-np.abs(y - h) * 34) * .21)
        frame = mix(self.skies[scene], water, ease(-.008, .011, y - h))
        if scene == 1:
            flash = .18 * np.exp(-((local - 2.10) / .17) ** 2)
            frame = mix(frame, (213, 196, 255), np.exp(-((x - .70) ** 2 * 20 +
                                                        (y - .47) ** 2 * 19)) * flash)
        frame = frame * self.vignette[..., None] + self.grain
        panel = Image.fromarray(np.uint8(np.clip(frame, 0, 255)), "RGB")
        zoom = .018 + local * .005
        cx = self.width * (.50 + .005 * np.sin(local * .42))
        cy = self.height * (.50 - .008 * local / 8)
        hx, hy = self.width / (2 + zoom), self.height / (2 + zoom)
        panel = panel.resize(panel.size, Image.Resampling.BICUBIC, box=(cx - hx, cy - hy, cx + hx, cy + hy))
        return self.foreground(panel, local, scene, titles)

    def foreground(self, image, local, scene, titles):
        scale = self.height / 720
        rough = PALETTES[scene]["rough"]
        cx = (.755 - local / 8 * .042) * self.width
        cy = (.695 + .0038 * rough * np.sin(local * 2.6)) * self.height
        roll = .034 * rough * np.sin(local * 2.4)
        overlay = Image.new("RGBA", image.size)
        draw = ImageDraw.Draw(overlay)
        hull = (18, 18, 37, 255)
        sail = [(136, 79, 99, 255), (71, 83, 139, 255), (177, 103, 100, 255)][scene]
        rim = [(255, 178, 144, 207), (139, 151, 230, 173), (255, 210, 149, 235)][scene]

        def points(pairs):
            size = scale * (1 + local * .009)
            return [(cx + size * (x - y * roll), cy + size * (y + x * roll)) for x, y in pairs]

        for k in range(8):
            offset = 11 + k * 3
            length = 37 - k * 3 + np.sin(local * 4 + k) * 5
            draw.line(points([(-length, offset), (length * .8, offset - 1)]),
                      fill=(255, 198, 161, 47 - k * 4))
        draw.polygon(points([(-38, -3), (-22, 1), (17, -1), (40, -8),
                             (28, 8), (-17, 11), (-30, 6)]), fill=hull)
        draw.line(points([(-34, -3), (-17, 2), (25, -2), (39, -8)]), fill=rim)
        draw.line(points([(0, -91), (2, 1)]), fill=hull, width=max(1, round(scale * 3)))
        fabric = [(-2, -85), (-12, -64), (-22, -46), (-33, -26), (-35, -17),
                  (-24, -19), (-11, -19), (-2, -16)]
        draw.polygon(points(fabric), fill=sail)
        draw.line(points(fabric[:5]), fill=rim)
        draw.polygon(points([(4, -67), (16, -45), (27, -24), (30, -14), (19, -17), (5, -14)]), fill=hull)
        draw.line(points([(5, -66), (16, -44), (30, -14), (38, -8)]), fill=rim)
        if titles:
            phrase = ("When the wind rose", "“Peace, be still.”", "And there was a great calm.")[scene]
            reference = ("MARK 4:35–41", "MARK 4:39", "MARK 4:39")[scene]
            opacity = min(ease(.4, 1.8, local), ease(7.75, 6.55, local))
            if scene == 2:
                opacity = ease(.75, 2.45, local)
            tx, ty = self.width * .38, self.height * .39
            draw.text((tx, ty + 2), phrase, font=self.title_fonts[scene], anchor="mm",
                      fill=(13, 12, 31, round(100 * opacity)))
            draw.text((tx, ty), phrase, font=self.title_fonts[scene], anchor="mm",
                      fill=(255, 238, 215, round(255 * opacity)))
            draw.text((tx, ty + 65 * scale), reference, font=self.ref_font, anchor="mm",
                      fill=(249, 209, 177, round(245 * opacity)))
        draw.text((self.width - 28 * scale, self.height - 25 * scale), CREDIT,
                  font=self.credit_font, anchor="rd", fill=(255, 232, 209, 255),
                  stroke_width=max(1, round(scale)), stroke_fill=(24, 21, 42, 224))
        image.paste(overlay, mask=overlay.getchannel("A"))
        return image


def score(path):
    rate = 48000
    stereo = np.zeros((SECONDS * rate, 2))
    chords = [(43, 50, 55, 62), (39, 46, 55, 58), (36, 43, 51, 55),
              (38, 45, 50, 57), (43, 50, 55, 59), (48, 55, 59, 64)]
    melody = [(1, 67), (2.5, 70), (4.3, 74), (6.05, 70), (8.4, 67), (10.25, 63),
              (12.25, 62), (14.25, 69), (16.36, 71), (17.75, 74), (19.45, 79), (20.75, 76), (22.12, 74)]

    def add(start, duration, pitch, volume, pan, pad=False):
        begin = round(start * rate)
        count = min(round(duration * rate), len(stereo) - begin)
        time = np.arange(count) / rate
        phase = 2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * time
        if pad:
            tone = (.60 * np.sin(phase) + .22 * np.sin(phase * 2.003) +
                    .14 * np.sin(phase * 3 + .16 * np.sin(time * 3.6)) + .13 * np.sin(phase * .9977))
            tone *= ease(0, 1.5, time) * ease(duration, duration - 1.5, time)
        else:
            tone = np.sin(phase) + .28 * np.sin(phase * 2.001) * np.exp(-time * 1.7)
            tone += .15 * np.sin(phase * 3.005) * np.exp(-time * 4.1)
            tone += .07 * np.sin(phase * 4.012) * np.exp(-time * 8)
            tone *= ease(0, .023, time) * np.exp(-time * 1.19) * ease(duration, duration - .3, time)
        stereo[begin:begin + count] += tone[:, None] * volume * np.sqrt([1 - pan, pan])

    for bar, chord in enumerate(chords):
        for i, note in enumerate(chord):
            add(bar * 4, 5.5, note, .046 if i == 0 else .028, .24 + i * .17, pad=True)
            add(bar * 4 + .22 + i * .36, 3.7, note + (12 if i == 0 else 0), .046, .67 - i * .11)
    for start, note in melody:
        add(start, 3.7, note, .105, .43)
        add(start + .32, 3.5, note, .024, .69)
    dry = stereo.copy()
    for seconds, gain in ((.107, .21), (.193, .14), (.293, .11), (.433, .075)):
        delay = round(seconds * rate)
        stereo[delay:] += dry[:-delay, ::-1] * gain
    clock = np.arange(len(stereo)) / rate
    stereo *= (ease(0, .45, clock) * ease(SECONDS, SECONDS - 1.9, clock))[:, None]
    stereo *= .5 / np.max(np.abs(stereo))
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, rate, 0, "NONE", "uncompressed"))
        stream.writeframes((stereo * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "media")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--stills-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    film = Film(args.width, args.height)
    film.frame(21.2, titles=False).save(args.output / "peace-be-still-poster.webp", quality=92)
    if args.stills_only:
        for index, time in enumerate((4, 11, 21), start=1):
            film.frame(time).save(args.output / f"scene-{index}.jpg", quality=93)
        return
    with tempfile.TemporaryDirectory() as directory:
        wav = Path(directory) / "score.wav"
        score(wav)
        command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                   "-pixel_format", "rgb24", "-video_size", f"{args.width}x{args.height}", "-framerate", str(FPS),
                   "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                   "-metadata", f"title={TITLE}", "-metadata", f"artist={CREDIT}",
                   "-metadata", f"copyright=© 2026 {CREDIT}", "-shortest", str(args.output / "Peace-Be-Still.mp4")]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for index in range(FPS * SECONDS):
                encoder.stdin.write(film.frame(index / FPS).tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("FFmpeg failed to encode the film.")


if __name__ == "__main__":
    main()
