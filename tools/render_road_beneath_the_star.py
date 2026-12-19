"""Render The Road Beneath the Star, a six-scene coded cinematic with original music."""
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
TITLE = "The Road Beneath the Star"
ARTIST = "Dr. Josh ‘JT’ Thomas"
YEAR = 2026
W, H, FPS = 960, 540, 24
LENGTHS = (10, 12, 11, 12, 13, 12)
CUTS = np.cumsum((0,) + LENGTHS)
RUNTIME = int(CUTS[-1])
# RGB colors for zenith, horizon, brightest sky, rock, and atmosphere.
PALETTES = (
    ((14, 22, 67), (102, 65, 164), (195, 144, 246), (26, 24, 61), (132, 116, 183)),
    ((30, 27, 88), (185, 72, 118), (255, 163, 117), (79, 37, 72), (214, 120, 143)),
    ((30, 20, 59), (146, 63, 92), (248, 144, 96), (49, 29, 57), (148, 80, 105)),
    ((10, 42, 79), (36, 126, 153), (126, 235, 219), (25, 53, 75), (59, 141, 143)),
    ((19, 21, 42), (99, 49, 51), (255, 185, 102), (44, 31, 52), (137, 78, 78)),
    ((10, 49, 72), (222, 103, 106), (255, 214, 142), (56, 49, 76), (180, 106, 105)),
)
CAPTIONS = (
    ("The Road Beneath the Star", "MATTHEW 2:1–12"),
    ("They set out from the east.", "MATTHEW 2:1–2"),
    ("In Jerusalem, they asked for the child.", "MATTHEW 2:2–8"),
    ("The star led them to Bethlehem.", "MATTHEW 2:9–10"),
    ("They knelt and offered their gifts.", "MATTHEW 2:11"),
    ("They returned by another road.", "MATTHEW 2:12"),
)


def ease(start, end, t):
    a = np.clip((t - start) / (end - start), 0, 1)
    return a * a * (3 - 2 * a)


def lerp(first, second, alpha):
    a = np.asarray(first, dtype=np.float32)
    b = np.asarray(second, dtype=np.float32)
    return a + (b - a) * np.asarray(alpha)[..., None]


def color(rgb, strength=1):
    return tuple(min(255, round(c * strength)) for c in rgb)


def geometry(points, x, y, scale):
    return [(x + px * scale, y + py * scale) for px, py in points]


def arch_shape(cx, top, width, floor):
    rx = width / 2
    return ([(cx - rx, floor)] +
            [(cx + rx * math.cos(a), top + rx + rx * math.sin(a))
             for a in np.linspace(math.pi, 2 * math.pi, 37)] + [(cx + rx, floor)])


class Journey:
    def __init__(self):
        self.x, self.y = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32),
                                     np.linspace(0, 1, H, dtype=np.float32))
        self.rng = np.random.default_rng(221122)
        self.noise = self.rng.random((192, 192), dtype=np.float32)
        self.grain = self.rng.normal(0, 1.0, (H, W, 1)).astype(np.float32)
        self.vignette = 1 - .40 * np.minimum(1, ((self.x - .52) / .84) ** 2 +
                                               ((self.y - .48) / .85) ** 2)
        self.sparkles = self.rng.random((155, 4))
        self.scenes = [self.render_stage(scene) for scene in range(len(LENGTHS))]
        family = ROOT / "fonts/CormorantGaramond_400Regular.ttf"
        script = Path("/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf")
        if not script.exists():
            script = ROOT / "fonts/Caveat_400Regular.ttf"
        self.heading = ImageFont.truetype(str(family), 75)
        self.captions = ImageFont.truetype(str(family), 43)
        self.ref = ImageFont.truetype("DejaVuSans.ttf", 12)
        self.signature = ImageFont.truetype(str(script), 27)
        self.caption_art = [self.caption_layer(i) for i in range(len(LENGTHS))]
        self.star = self.make_star()

    def sample(self, x, y):
        return map_coordinates(self.noise, (y % 192, x % 192), order=1,
                               mode="grid-wrap", prefilter=False)

    def skies(self, scene):
        x, y = self.x, self.y
        zenith, rim, light, _, hue = PALETTES[scene]
        beam_x = (.65, .66, .42, .65, .54, .69)[scene]
        sky = lerp(zenith, rim, ease(.02, .70, y))
        distance = np.hypot((x - beam_x) * 1.65, y - (.46 if scene < 5 else .435))
        sky = lerp(sky, light, np.exp(-distance * 6.5) * (.74 if scene in (1, 2, 5) else .48))
        flow_x = x * 12 + y * 8 + scene * 29
        flow_y = y * 6 + np.sin(x * 8) * 1.6 + 21
        folds = (.67 * self.sample(flow_x, flow_y) +
                 .21 * self.sample(flow_x * 2.5, flow_y * 2) +
                 .12 * self.sample(flow_x * 5.6, flow_y * 5.8))
        haze = ease(.46, .71, folds) * ease(.68, .32, y)
        sky = lerp(sky, hue, haze * .49)
        sky = lerp(sky, light, np.exp(-((folds - .51) / .05) ** 2) * (1 - y) * .11)
        if scene in (0, 2, 3):
            for sx, sy, brightness, size in self.sparkles:
                row, col = int(sy * H * .55), int(sx * W)
                sky[row, col] += 10 + (146 * brightness ** 3) * (.45 + .55 * size)
        if scene in (1, 5):
            sun_height = .49 if scene == 1 else .424
            disc = np.hypot((x - beam_x) * W / H, y - sun_height)
            sky = lerp(sky, (255, 177, 92), np.exp(-disc*18) * (.30 if scene==1 else .59))
            sky = lerp(sky, (255, 241, 184), ease(.024, .021, disc) * .95)
        return sky

    def topography(self, sky, scene):
        x, y = self.x, self.y
        _, rim, light, rock, hue = PALETTES[scene]
        horizon = (.57, .57, .61, .56, .59, .60)[scene]
        for j in range(5):
            x_curve = x * (8 + j * 2.9) + 10 + 11 * j + 21 * scene
            ridge = .72 * self.sample(x_curve, j * 9 + x * 2.1) + .19 * self.sample(x_curve * 3.6, x * 5 + j * 3)
            ridge += .09 * self.sample(x_curve * 8, x * 12 + 14 + j)
            edge = horizon + j * .027 - (.044 + ridge * (.18 - j * .022))
            shading = lerp(rock, rim, (.26 - j * .044) * ease(.96, .26, x))
            grain = self.sample(x * 95 + j * 7, y * 60 + j * 12)
            shade = lerp(shading, np.asarray(rock) * .64, (.03 + j * .04) * grain)
            sky = lerp(sky, shade, ease(edge - .0005, edge + .003, y))
        depth = .29 / np.maximum(.013, y - horizon + .06)
        local_x = (x - .47) * depth * W / H
        mounds = self.sample(local_x * 7 + 19 * scene, depth * 6 + 20)
        ripples = np.sin(local_x * 19 - depth * 25 + mounds * 4)
        sand = lerp(np.asarray(rock) * .67, hue, .10 + .43 * mounds + .042 * ripples)
        trail = .51 - .18 * (y - horizon) + .039 * np.sin((y - horizon) * 7.2 + scene)
        trail *= 1.07 if scene == 5 else 1
        path = np.exp(-((x - trail) / (.017 + np.maximum(0, y - horizon) * .25)) ** 2)
        sand = lerp(sand, light, path * .27 * ease(horizon, .99, y))
        sky = lerp(sky, sand, ease(horizon + .001, horizon + .099, y))
        return Image.fromarray(np.uint8(np.clip(sky * self.vignette[..., None] + self.grain, 0, 255)))

    def town(self, scene):
        """Generate stepped limestone houses across four planes of depth."""
        layer = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(layer)
        rng = np.random.default_rng(113 + scene)
        lights = []
        walls = (71, 44, 64) if scene == 2 else (42, 72, 79)
        for row in range(4):
            count = 10 + row * 3
            for i in range(count):
                x = -22 + i * W / (count - 1) + rng.uniform(-21, 21)
                width = rng.integers(18, 60) * (1 + row * .14)
                bottom = 317 + row * 22 + rng.uniform(-12, 16) - 19 * math.cos(x / 200)
                height = rng.integers(18, 56) * (1 + row * .11)
                if scene == 3 and row > 1 and 430 < x < 593:
                    continue
                y = bottom - height
                shade = color(walls, .84 + rng.random() * .48 - row * .05)
                d.rectangle((x, y, x + width, bottom), fill=shade)
                d.polygon([(x + width, y), (x + width + 7, y + 4), (x + width + 7, bottom),
                           (x + width, bottom)], fill=color(shade, .69))
                d.line((x + 2, y + 1, x + width, y + 1), fill=color(shade, 1.40))
                for course in range(1,int(height/8)):
                    mortar = y + course*8
                    d.line((x+2,mortar,x+width-2,mortar),fill=color(shade,.94))
                    divider = x + 6 + (course%3)*5
                    d.line((divider,mortar+1,divider,mortar+6),fill=color(shade,.96))
                if rng.random() > .78:
                    d.rectangle((x + width * .27, y - 13, x + width * .59, y), fill=color(shade, .90))
                if rng.random() > .22:
                    window_x, window_y = x + width * .27, y + 8 + rng.uniform(0, 9)
                    d.rectangle((window_x, window_y, window_x + 4, window_y + 6), fill=(170, 94, 68))
                    lights.append((window_x + 2, window_y + 3, 1.5 + row * .18))
        if scene == 3:
            x, y, width = 599, 298, 63
            d.polygon([(x-5,y), (x+width*.45,y-21), (x+width+4,y), (x+width+4,y+53),
                       (x-5,y+53)], fill=(53, 82, 83))
            d.polygon([(x+8,y-1), (x+width*.45,y-16), (x+width-3,y-1)], fill=(92, 115, 107))
            d.rounded_rectangle((x+18,y+11,x+36,y+53), radius=9, fill=(225, 140, 74))
            lights.append((x + 27, y + 22, 7))
        return layer, lights

    def lintel(self, scene):
        layer = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(layer)
        if scene == 0:
            outer = (16, 23, 48, 255)
            d.rectangle((0, 0, W, H), fill=outer)
            d.polygon(arch_shape(480, -193, 766, 561), fill=(0, 0, 0, 0))
            for i in range(11):
                d.line((0, i*51, 130 + (i%2)*18, i*51), fill=(56, 52, 91, 163), width=2)
                d.line((791-(i%2)*17, i*51, W, i*51), fill=(55, 53, 92, 163), width=2)
            d.line(arch_shape(480, -208, 796, 557), fill=(66, 58, 101, 225), width=3)
        elif scene == 3:
            d.polygon([(0, 81), (105, 113), (138, 292), (97, H), (0, H)], fill=(15, 32, 46, 255))
            d.polygon([(W, 134), (920, 171), (871, 299), (893, H), (W, H)], fill=(15, 33, 46, 255))
            for row in range(11):
                y = 100 + row * 43
                d.line((0, y, 96, y+7), fill=(54, 79, 82, 166), width=2)
                d.line((895, y+9, W, y), fill=(52, 78, 84, 166), width=2)
        return layer

    def room(self):
        x, y = self.x, self.y
        radius = np.hypot((x - .66) * 1.6, y - .48)
        wall = lerp((25, 23, 43), (200, 119, 67), np.exp(-radius * 4.1) * .83)
        bricks = self.sample(x * 21, y * 15 + 12)
        mortar = np.exp(-((y * 13 % 1) / .036) ** 2) * .19
        wall = lerp(wall, (44, 27, 48), .21 * bricks + mortar)
        slab = self.sample(x * 18 / np.maximum(.08, y-.38), (1-y) * 18)
        wall = lerp(wall, lerp((22, 20, 39), (115, 66, 57), slab), ease(.68, .77, y) * .88)
        base = Image.fromarray(np.uint8(np.clip(wall * self.vignette[..., None] + self.grain, 0, 255)))
        d = ImageDraw.Draw(base)
        d.line(arch_shape(702, 76, 400, 391), fill=(111, 64, 54), width=2, joint="curve")
        d.polygon(arch_shape(702, 87, 372, 388), fill=(63, 42, 52))
        d.polygon(arch_shape(702, 107, 337, 387), fill=(40, 34, 49))
        d.polygon([(551,376), (840,376), (854,396), (535,396)], fill=(96, 56, 52))
        d.rounded_rectangle((649, 333, 795, 367), radius=12, fill=(119, 71, 65))
        # Figure and child are rendered as simple silhouettes illuminated by the lamps.
        d.polygon([(743,248), (764,278), (769,305), (800,349), (693,352), (707,307),
                   (718,269)], fill=(25, 31, 59))
        d.ellipse((727, 233, 752, 272), fill=(28, 34, 60))
        d.line([(729,237), (718,262), (713,286), (697,320)], fill=(104, 83, 107), width=3)
        d.ellipse((726, 249, 740, 270), fill=(126, 77, 65))
        d.ellipse((694, 283, 711, 300), fill=(171, 112, 78))
        d.polygon([(704,291), (729,305), (711,322), (687,303)], fill=(178, 128, 87))
        d.line([(732,294), (721,310), (705,306)], fill=(56, 51, 71), width=7)
        return base

    def render_stage(self, scene):
        base = self.room() if scene == 4 else self.topography(self.skies(scene), scene)
        foreground = self.lintel(scene)
        if scene in (2, 3):
            town, lights = self.town(scene)
        elif scene == 4:
            town, lights = None, [(586, 337, 8), (816, 333, 7)]
        else:
            town, lights = None, []
        # Low-cost local light sprites store soft falloff for towns, lamps, and candles.
        glow = Image.new("RGBA", (97, 97))
        d = ImageDraw.Draw(glow)
        for r in range(45, 0, -1):
            t = 1-r/46
            d.ellipse((48-r, 48-r, 48+r, 48+r), fill=(247, 135, 65, round(t*t*118)))
        return base, town, foreground, lights, glow

    def make_star(self):
        grid = np.linspace(-1, 1, 183)
        x, y = np.meshgrid(grid, grid)
        r = np.sqrt(x*x + y*y)
        warm = np.exp(-r*8)
        rays = np.exp(-(x*108)**2)*np.exp(-np.abs(y)*8) + np.exp(-(y*106)**2)*np.exp(-np.abs(x)*11)
        rays += .34 * np.exp(-((x-y)*59)**2)*np.exp(-r*12)
        rays += .34 * np.exp(-((x+y)*59)**2)*np.exp(-r*12)
        light = np.minimum(1, warm*.85 + rays)
        tint = np.empty((183, 183, 4), dtype=np.uint8)
        tint[..., :3] = (255, 217, 155)
        tint[..., 3] = np.uint8(255 * light)
        return Image.fromarray(tint, "RGBA")

    def caption_layer(self, scene):
        # Keep the on-screen text separate from the traveling camera and its parallax.
        panel = Image.new("RGBA", (W, 145))
        d = ImageDraw.Draw(panel)
        for y in range(145):
            d.line((0, y, W, y), fill=(8, 12, 29, round(193 * (y/145)**1.55)))
        name, reference = CAPTIONS[scene]
        if scene == 0:
            d.text((41, 74), "The Road Beneath", font=self.heading, anchor="ls", fill=(255, 236, 205))
            d.text((42, 129), "the Star", font=self.heading, anchor="ls", fill=(255, 236, 205))
            d.text((326, 117), reference, font=self.ref, fill=(242, 191, 148))
        else:
            d.text((42, 78), name, font=self.captions, anchor="ls", fill=(255, 238, 212))
            d.text((44, 95), reference, font=self.ref, fill=(243, 191, 144))
        return panel

    @staticmethod
    def camera(image, push, slide, pan):
        return image.transform((W, H), Image.Transform.AFFINE,
                               (1/push, 0, W/2*(1-1/push)+slide,
                                0, 1/push, H/2*(1-1/push)+pan), Image.Resampling.BILINEAR)

    @staticmethod
    def camel(draw, x, y, size, stride, facing):
        def points(values):
            return geometry([(facing*px, py) for px,py in values], x, y, size)

        body = (15, 17, 39, 255)
        for index, (lx, ly) in enumerate([(-15,-16), (-8,-14), (12,-16), (20,-17)]):
            move = math.sin(stride + index * 2.3) * (5.7 if index % 2 else 4.8)
            draw.line(points([(lx,ly), (lx+move*.48,-7), (lx+move,0)]),
                      fill=body, width=max(1, round(2.4*size)))
        draw.polygon(points([(-25,-18),(-22,-29),(-13,-32),(-6,-43),(1,-40),(6,-33),(15,-28),
                             (21,-27),(27,-39),(29,-47),(36,-49),(40,-46),(38,-41),(34,-41),
                             (32,-34),(27,-22),(25,-16),(14,-12),(-15,-13)]), fill=body)
        draw.line(points([(-23,-27),(-29,-17),(-31,-14)]), fill=body, width=max(1, round(size)))
        draw.polygon(points([(-8,-38),(6,-32),(11,-21),(-4,-20),(-13,-26)]), fill=(97, 49, 66))
        draw.polygon(points([(-5,-44),(0,-58),(10,-55),(15,-44),(11,-35),(-6,-38)]), fill=(31, 27, 52))
        left = x if facing > 0 else x-9*size
        draw.ellipse((left,y-65*size,left+9*size,y-56*size),fill=(18,20,42))
        draw.line(points([(-21,-26),(-15,-30),(-7,-35)]),fill=(100,57,73),width=max(1,round(size)))

    def actors(self, scene, t, draw):
        if scene in (1, 5):
            for index in range(4):
                if scene == 1:
                    x, y, scale, direction = 122 + index*114 + t*20, 473-index*24-t*1.6, 1.48-index*.17, 1
                else:
                    x, y, scale, direction = 788-index*81-t*15, 458+index*16+t*.9, .76+index*.13, -1
                with_step = math.sin(t*5.5 + index*2)
                draw.ellipse((x-29*scale,y-1,x+36*scale,y+5*scale), fill=(21,19,41,94))
                self.camel(draw, x, y+with_step*1.3, scale, t*5.1+index, direction)
        if scene == 3:
            for index in range(3):
                x, y = 400+index*39+t*(9-index), 475-index*19-t*2.5
                swing = math.sin(t*4.6+index)
                draw.polygon([(x-4,y-38),(x+6,y-35),(x+13,y-6),(x-11,y-5)], fill=(17,29,46))
                draw.ellipse((x-5,y-47,x+5,y-36), fill=(19,29,44))
                draw.line((x-3,y-10,x-5+swing*4,y), fill=(17,29,46), width=3)
                draw.line((x+4,y-10,x+7-swing*4,y), fill=(17,29,46), width=3)
        if scene == 4:
            for index, (x,y) in enumerate(((392,415),(466,383),(523,362))):
                bow = ease(1.7+index*.45, 4.9+index*.45, t)
                cloak = [(31,31,54),(49,29,49),(34,38,57)][index]
                head_x,head_y=x+14+bow*15,y-64+bow*22
                draw.polygon([(head_x-7,head_y+8),(head_x+10,head_y+14),(x+31,y-15),
                              (x+5,y),(x-29,y-2),(x-18,y-23),(x-6,y-40)], fill=cloak)
                draw.ellipse((head_x-8,head_y-9,head_x+10,head_y+10), fill=cloak)
                draw.line((head_x+3,head_y+15,x+35,y-21,x+51,y-24), fill=color(cloak,1.52), width=6)
                draw.rounded_rectangle((x+47,y-29,x+62,y-19), radius=2, fill=(172,111,64), outline=(224,168,96))

    def render(self, scene, t, caption=True):
        base, town, foreground, lights, glow = self.scenes[scene]
        phase = t/LENGTHS[scene]
        push = (1.04 + .11*phase, 1.13 - .07*phase, 1.18 - .09*phase,
                1.02 + .16*phase, 1.035 + .085*phase, 1.15 - .11*phase)[scene]
        slide = (phase*13, -phase*16, phase*23-11, phase*8, phase*8, -phase*7)[scene]
        pan = (0, -4*phase, phase*9, phase*10, phase*3, -phase*6)[scene]
        image = self.camera(base, push, slide, pan)
        paint = Image.new("RGBA", image.size)
        if town is not None:
            paint = self.camera(town, push+.017, slide*1.2, pan*1.2)
        for i,(x,y,radius) in enumerate(lights):
            flicker = .72+.26*math.sin(t*3+i*1.7)+.10*math.sin(t*7.7+i)
            s = round(radius*(20 if scene==4 else 16))
            tile = glow.resize((s,s), Image.Resampling.BILINEAR)
            if radius > 4:
                tile.putalpha(tile.getchannel("A").point(lambda a: int(min(255,a*flicker*1.3))))
            focus_x = (x-(W/2*(1-1/(push+.017))+slide*1.2))*(push+.017)
            focus_y = (y-(H/2*(1-1/(push+.017))+pan*1.2))*(push+.017)
            paint.alpha_composite(tile, (round(focus_x-s/2),round(focus_y-s/2)))
            if scene == 4:
                d = ImageDraw.Draw(paint)
                d.ellipse((focus_x-4,focus_y+3,focus_x+4,focus_y+6),fill=(102,58,45))
                d.ellipse((focus_x-2,focus_y-6*flicker,focus_x+2.3,focus_y+4),fill=(255,217,139))
        if scene in (0, 3):
            pulse = .83 + .16*math.sin(t*.85) + .09*math.sin(t*2.4)
            s = round((148 if scene==0 else 192)*pulse)
            light = self.star.resize((s,s), Image.Resampling.BILINEAR)
            x = (603+phase*20 if scene==0 else 618+phase*26)
            y = (150-phase*12 if scene==0 else 95+phase*9)
            paint.alpha_composite(light,(round(x-s/2),round(y-s/2)))
        d = ImageDraw.Draw(paint)
        if scene in (1,3,4,5):
            self.actors(scene,t,d)
        for sx,sy,speed,radius in self.sparkles[:(50 if scene==4 else 88)]:
            x = ((sx + t*(.009+speed*.022))%1)*W
            y = ((sy - t*(.003+speed*.012))%1)*H
            a = round((.55+.45*math.sin(t*1.7+sy*22))* (18+50*radius))
            if scene==4 and x < 470:
                continue
            if scene not in (0,4) and y<H*.45:
                continue
            d.ellipse((x,y,x+1.8*radius,y+1.8*radius),fill=(255,213,157,a))
        image.paste(paint, mask=paint.getchannel("A"))
        if scene in (0,3):
            edge = self.camera(foreground,push+.041,slide*1.7,pan*1.3)
            image.paste(edge,mask=edge.getchannel("A"))
        if caption:
            fade = min(ease(.44,1.48,t),ease(LENGTHS[scene]-.4,LENGTHS[scene]-1.8,t))
            alpha = self.caption_art[scene].getchannel("A").point(lambda a: round(a*fade))
            image.paste(self.caption_art[scene], (0,H-145), alpha)
        return image

    def frame(self, time, caption=True):
        index = min(len(LENGTHS)-1, int(np.searchsorted(CUTS[1:],time,side="right")))
        local = time-CUTS[index]
        image = self.render(index, local, caption)
        # Dissolve at the city arrival and the dream; match cut at the other beats.
        if index in (2,5) and local < .62:
            previous = self.render(index-1, LENGTHS[index-1]-.04+local, False)
            image = Image.blend(previous,image,float(ease(0,.62,local)))
        draw = ImageDraw.Draw(image)
        draw.text((W-20,H-21), ARTIST, font=self.signature, anchor="rd", fill=(255,235,203),
                  stroke_width=1, stroke_fill=(20,21,38))
        return image


def original_score(path):
    rate=48000
    sound=np.zeros((RUNTIME*rate,2),dtype=np.float64)
    chords=[
        (40,47,52,55),(36,43,50,55),(43,50,55,59),(38,45,50,57),
        (40,47,55,59),(36,43,48,55),(43,50,57,62),(45,52,57,60),
        (41,48,53,57),(43,50,55,59),(40,47,52,59),(36,43,48,55),
        (38,45,50,57),(43,50,55,62),
    ]
    phrases=[
        (2.0,64),(4.3,67),(6.6,71),(9.1,69),(11.0,67),(13.2,64),
        (17.2,62),(20.4,67),(22.4,69),(25.1,74),(28.3,71),(31.4,67),
        (34.2,64),(36.3,69),(38.3,72),(41.1,76),(43.7,74),
        (46.3,72),(49.2,71),(51.4,67),(54.2,64),(56.4,67),
        (58.8,69),(61.6,71),(64.4,74),(67.4,79),
    ]

    def note(start,duration,pitch,volume,pan,instrument):
        offset=round(start*rate)
        n=min(round(rate*duration),len(sound)-offset)
        t=np.arange(n)/rate
        angle=2*np.pi*440*2**((pitch-69)/12)*t
        if instrument=="strings":
            value=.65*np.sin(angle)+.15*np.sin(angle*2.002)+.09*np.sin(angle*3.001)
            value+=.24*np.sin(angle*.997+.16*np.sin(t*4.7))
            value*=ease(0,1.21,t)*ease(duration,duration-1.55,t)
        elif instrument=="bell":
            value=np.sin(angle)+.24*np.sin(angle*2.005)*np.exp(-t*2)
            value+=.075*np.sin(angle*3.17)*np.exp(-t*4)
            value*=ease(0,.021,t)*np.exp(-1.31*t)*ease(duration,duration-.28,t)
        else:
            value=np.sin(angle+.28*np.sin(angle*1.001)*np.exp(-t*1.7))
            value+=.22*np.sin(angle*2.009)*np.exp(-t*4)
            value*=ease(0,.014,t)*np.exp(-1.85*t)*ease(duration,duration-.3,t)
        sound[offset:offset+n]+=value[:,None]*volume*np.sqrt([1-pan,pan])

    for bar,chord in enumerate(chords):
        for index,pitch in enumerate(chord):
            note(bar*5+index*.17,7.4,pitch,.065-index*.011,.22+index*.19,"strings")
            if 1<bar<9 or bar>10:
                note(bar*5+.58+index*.73,4.1,pitch+12,.045-index*.004,.69-index*.108,"harp")
    for start,pitch in phrases:
        note(start,5.2,pitch,.106,.41,"bell")
        note(start+.32,4.0,pitch+12,.016,.72,"bell")
    for cut in CUTS[1:-1]:
        note(float(cut)-.8,2.9,43,.025,.49,"strings")
    dry=sound.copy()
    for delay,gain in ((.119,.22),(.247,.14),(.378,.11),(.516,.08),(.738,.043)):
        n=round(rate*delay)
        sound[n:]+=dry[:-n,::-1]*gain
    t=np.arange(len(sound))/rate
    sound*=(ease(0,1.05,t)*ease(RUNTIME,RUNTIME-3.4,t))[:,None]
    sound*=.62/np.max(np.abs(sound))
    with wave.open(str(path),"wb") as audio:
        audio.setparams((2,2,rate,0,"NONE","uncompressed"))
        audio.writeframes((sound*32767).astype("<i2").tobytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"media")
    parser.add_argument("--stills-only",action="store_true")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    film=Journey()
    cover=film.frame(39,caption=False).resize((1280,720),Image.Resampling.LANCZOS)
    cover.save(args.output/"the-road-beneath-the-star-poster.webp",quality=91)
    if args.stills_only:
        for index in range(6):
            film.frame(float(CUTS[index]+5)).save(args.output/f"shot-{index+1}.jpg",quality=94)
        return
    with tempfile.TemporaryDirectory() as directory:
        wav=Path(directory)/"score.wav"
        original_score(wav)
        command=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
                 "-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","-","-i",str(wav),"-vf","scale=1280:720:flags=lanczos",
                 "-c:v","libx264","-preset","veryfast","-crf","22","-maxrate","570k","-bufsize","1140k",
                 "-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",
                 "-metadata",f"title={TITLE}","-metadata",f"artist={ARTIST}","-metadata",f"copyright=© {YEAR} {ARTIST}",
                 "-shortest",str(args.output/"The-Road-Beneath-the-Star.mp4")]
        with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
            for frame in range(RUNTIME*FPS):
                encoder.stdin.write(film.frame(frame/FPS).tobytes())
                if frame%240==0:
                    print(f"Rendered {frame//FPS} / {RUNTIME} seconds",flush=True)
            encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("FFmpeg failed to encode the film.")


if __name__=="__main__":
    main()
