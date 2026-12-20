"""Render the Scripture in Motion expanded edition of Peace, Be Still."""
import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import butter, sosfilt

HERE = Path(__file__).resolve().parent
ARTIST = "Dr. Josh ‘JT’ Thomas"
TITLE = "Peace, Be Still"
FPS, WIDTH, HEIGHT = 24, 960, 540


@dataclass(frozen=True)
class Shot:
    name: str
    seconds: int
    caption: str
    verse: str
    camera: tuple
    weather: str
    intensity: float


SHOTS = (
    Shot("galilee", 12, "", "Mark 4:35–41", (1.13, 1.03, -.32, .35, -.20, .10), "water", .46),
    Shot("shore", 12, "Evening fell. The crowd stayed on the shore.", "Mark 4:35–36",
         (1.04, 1.15, -.42, .25, .08, -.14), "wind", .28),
    Shot("crossing", 12, "“Let us go over unto the other side.”", "Mark 4:35",
         (1.02, 1.14, .28, -.24, .12, -.08), "wind", .17),
    Shot("rope", 10, "They pushed off while there was still light.", "Mark 4:36",
         (1.12, 1.04, .25, -.20, -.36, .22), "water", .44),
    Shot("voyage", 12, "Other boats sailed with them.", "Mark 4:36",
         (1.04, 1.14, -.48, .40, .15, -.24), "water", .57),
    Shot("lookout", 12, "The wind began to rise.", "Mark 4:37",
         (1.02, 1.16, .38, -.18, -.16, .14), "wind", .72),
    Shot("sleep", 12, "In the stern, Jesus slept on a cushion.", "Mark 4:38",
         (1.04, 1.15, -.14, .26, -.10, .08), "wind", .23),
    Shot("storm", 12, "A squall swept down across the lake.", "Mark 4:37",
         (1.06, 1.15, .16, -.28, -.16, .18), "storm", .93),
    Shot("wave", 12, "Waves broke into the boat.", "Mark 4:37",
         (1.15, 1.10, -.25, .23, .14, -.27), "storm", 1.0),
    Shot("wake", 11, "They woke him. “Master, carest thou not that we perish?”", "Mark 4:38",
         (1.06, 1.15, -.32, .14, -.19, .10), "rain", .67),
    Shot("command", 12, "“Peace, be still.”", "Mark 4:39",
         (1.04, 1.15, .16, -.08, .08, -.17), "calming", .82),
    Shot("hush", 13, "The wind ceased. The water grew still.", "Mark 4:39",
         (1.11, 1.025, .16, -.26, -.05, .17), "water", .32),
    Shot("drops", 12, "“Why are ye so fearful? How is it that ye have no faith?”", "Mark 4:40",
         (1.025, 1.13, -.16, .20, -.15, .08), "drops", .20),
    Shot("amazement", 12, "“What manner of man is this?”", "Mark 4:41",
         (1.04, 1.15, .06, -.22, .11, -.12), "wind", .14),
    Shot("rest", 13, "Even the wind and the sea obeyed him.", "Mark 4:41",
         (1.13, 1.04, .08, -.24, -.09, .14), "water", .29),
    Shot("dawn", 13, "Peace, Be Still", "Mark 4:35–41",
         (1.14, 1.025, .11, -.16, .12, -.06), "water", .37),
)
DURATION = sum(shot.seconds for shot in SHOTS)
CUTS = np.cumsum([0, *(shot.seconds for shot in SHOTS)])
MILESTONES = {4, 7, 10, 11, 12, 15}


def smooth(a, b, value):
    if a == b:
        return float(value >= b)
    z = np.clip((value-a)/(b-a), 0, 1)
    return z*z*(3-2*z)


def curve(a, b, amount):
    return a + (b-a)*amount


def font(name, size):
    for folder in (HERE/"fonts", HERE.parent/"fonts", HERE.parents[2]/"fonts"):
        path = folder/name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.truetype("DejaVuSerif.ttf", size)


class Film:
    def __init__(self, plates):
        self.plates = []
        self.signature = font("Caveat_400Regular.ttf", 27)
        self.title = font("CormorantGaramond_400Regular.ttf", 67)
        self.text = font("CormorantGaramond_400Regular.ttf", 39)
        self.serif_small = font("CormorantGaramond_400Regular.ttf", 21)
        self.small = ImageFont.truetype("DejaVuSans.ttf", 14)
        for shot in SHOTS:
            path = plates/(shot.name+".webp")
            with Image.open(path) as image:
                self.plates.append(image.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
        self.rain = np.random.default_rng(4413).random((300, 6))
        self.water = np.random.default_rng(4411).random((96, 5))
        self.dust = np.random.default_rng(4414).random((45, 5))
        self.black = Image.new("RGB", (WIDTH, HEIGHT), (5, 12, 21))
        self.flash = Image.new("RGB", (WIDTH, HEIGHT), (191, 223, 252))
        self.gold = Image.new("RGB", (WIDTH, HEIGHT), (226, 168, 102))
        self.credit = self.credit_layer()
        self.captions = [self.caption_layer(i) for i in range(len(SHOTS))]
        self.waterline = 333
        self.water_mask = Image.new("L", (WIDTH, HEIGHT-self.waterline))
        water_mask_draw = ImageDraw.Draw(self.water_mask)
        for y in range(self.water_mask.height):
            water_mask_draw.line((0,y,WIDTH,y), fill=round(235*smooth(0,54,y)))

    def credit_layer(self):
        mark = Image.new("RGBA", (WIDTH, 68))
        d = ImageDraw.Draw(mark)
        d.text((WIDTH-28, 52), ARTIST, font=self.signature, anchor="rb",
               fill=(255, 242, 219, 255), stroke_width=2, stroke_fill=(11, 16, 26, 238))
        return mark

    def caption_layer(self, index):
        layer = Image.new("RGBA", (WIDTH, 157))
        d = ImageDraw.Draw(layer)
        for y in range(layer.height):
            alpha = round(169*(y/layer.height)**1.35)
            d.line((0, y, WIDTH, y), fill=(5, 11, 20, alpha))
        shot = SHOTS[index]
        if index == 0:
            d.line((56, 35, 128, 35), fill=(235, 181, 124, 218), width=1)
            d.text((54, 90), TITLE, font=self.title, anchor="ls", fill=(255, 241, 216))
            d.text((57, 118), "MARK 4:35–41  /  GALILEE", font=self.small,
                   fill=(231, 188, 138), anchor="ls")
        elif index == len(SHOTS)-1:
            d.text((54, 91), shot.caption, font=self.title, anchor="ls", fill=(255, 237, 208))
            d.text((57, 121), "MARK 4:35–41  /  SCRIPTURE IN MOTION", font=self.small,
                   fill=(237, 192, 137), anchor="ls")
        else:
            d.text((46, 102), shot.caption, font=self.text, anchor="ls",
                   fill=(255, 239, 218), stroke_width=1, stroke_fill=(5, 11, 20, 208))
            d.text((49, 128), shot.verse.upper(), font=self.small, fill=(239, 194, 142), anchor="ls")
        return layer

    def camera(self, image, shot, t, intensity):
        p = float(smooth(0, shot.seconds, t))
        magnify = curve(shot.camera[0], shot.camera[1], p)
        if shot.weather in {"storm", "rain", "calming"}:
            rocking = 1.1*intensity*math.sin(t*3.1 + .4) + .87*intensity*math.sin(t*4.7)
            magnify = max(1.09, magnify)
        else:
            rocking = .35*math.sin(t*1.2)
        margin_x = (WIDTH-WIDTH/magnify)*.48
        margin_y = (HEIGHT-HEIGHT/magnify)*.47
        x = curve(shot.camera[2], shot.camera[3], p)*margin_x
        y = curve(shot.camera[4], shot.camera[5], p)*margin_y
        a = math.cos(math.radians(rocking))/magnify
        b = math.sin(math.radians(rocking))/magnify
        return image.transform((WIDTH, HEIGHT), Image.Transform.AFFINE,
                               (a, b, WIDTH*.5*(1-a)-HEIGHT*.5*b+x,
                                -b, a, HEIGHT*.5*(1-a)+WIDTH*.5*b+y),
                               resample=Image.Resampling.BILINEAR)

    def surface(self, image, t, strength):
        """Move the foreground reflection in bands of different wave frequencies."""
        y0 = self.waterline
        band = image.crop((0, y0, WIDTH, HEIGHT))
        span = band.height
        mesh = []
        edge = 5
        for lo in range(0,span,13):
            hi = min(span,lo+13)
            a = strength*(2.3*math.sin(lo*.15+t*3.7)+1.2*math.sin(lo*.07-t*1.9))
            b = strength*(2.3*math.sin(hi*.15+t*3.7)+1.2*math.sin(hi*.07-t*1.9))
            mesh.append(((0,lo,WIDTH,hi),
                         (edge+a,lo,edge+b,hi,WIDTH-edge+b,hi,WIDTH-edge+a,lo)))
        ripple = band.transform(band.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
        image.paste(ripple,(0,y0),self.water_mask)

    def weather(self, image, shot, t, index, strength):
        d = ImageDraw.Draw(image, "RGBA")
        if shot.weather in {"storm", "rain", "calming"}:
            for sx, sy, speed, length, lum, wide in self.rain[:round(strength*245)]:
                x = (sx*WIDTH - t*(102+speed*190)) % (WIDTH+140)
                y = (sy*HEIGHT + t*(180+speed*300)) % (HEIGHT+100)
                stretch = (8 + length*31)*(1 + speed*.4)
                d.line((x, y, x-stretch*.48, y+stretch), fill=(199,221,231,round((13+43*lum)*strength)),
                       width=2 if wide>.91 else 1)
            for fx, fy, size, speed, phase in self.water[:round(strength*54)]:
                x = (fx*WIDTH+t*(speed*16-7))%WIDTH
                y = HEIGHT*(.59+.45*fy)
                alpha = round(55*strength*(.5+.5*math.sin(t*6+phase*math.tau)))
                d.line((x, y, x+2+size*12, y+.5), fill=(222,242,248,alpha))
        if shot.weather in {"water", "drops"}:
            for sx, sy, size, speed, phase in self.water:
                # Reflections stay near the waterline and migrate with the illustrated wake.
                x = (sx*WIDTH + t*(speed*13-7)) % WIDTH
                y = HEIGHT*(.67+.31*sy) + math.sin(t*1.9+phase*math.tau)*(2+size*3)
                gleam = max(0,math.sin(t*(1+phase*.6) + sx*61))**3
                opacity = round(gleam*strength*(35+26*size))
                if opacity:
                    d.line((x, y, x+3+size*(10+sy*14), y+.32*size), fill=(233,223,193,opacity))
        if shot.weather in {"wind", "drops", "calming"}:
            for sx,sy,speed,radius,phase in self.dust:
                x = (sx*WIDTH+t*(4+18*speed)) % WIDTH
                y = (sy*HEIGHT+.52*t+math.sin(phase*8+t*.71)*17)%HEIGHT
                opacity = round((.5+.5*math.sin(t*1.3 + sx*13))*strength*49)
                radius *= 2
                if opacity:
                    d.ellipse((x,y,x+radius,y+radius), fill=(230,202,164,opacity))
        if shot.weather == "drops":
            dy = (t*67) % 62
            d.ellipse((413,265+dy,416,272+dy), fill=(229,245,253,97))
            for shift in (0, .21, .43):
                p = (t*.67 + shift) % 1
                r = 4+p*18
                d.ellipse((414-r,352-r*.25,414+r,352+r*.25),
                          outline=(210,238,247,round((1-p)*69)))

    def shot(self, index, t, lettering=True):
        shot = SHOTS[index]
        strength = shot.intensity
        if shot.weather == "calming":
            strength *= 1-.92*smooth(5.0,10.3,t)
        scene = self.camera(self.plates[index], shot, t, strength)
        if shot.weather == "storm":
            flashes = (.9, 4.8, 8.2) if index == 7 else (2.9, 7.8)
            pulse = sum(math.exp(-((t-at)/.14)**2) + .42*math.exp(-((t-at-.26)/.17)**2) for at in flashes)
            scene = Image.blend(scene, self.flash, min(.38, .34*pulse))
        if shot.weather == "calming":
            scene = Image.blend(scene, self.gold, float(.10*smooth(5,11,t)))
        if index in (0,4,7,11,12,15):
            self.surface(scene,t,.16+strength*(1.2 if index==7 else .56))
        self.weather(scene, shot, t, index, strength)
        if lettering:
            if index == 0:
                show = smooth(.57,2.33,t)*smooth(10.9,9.7,t)
            elif index == len(SHOTS)-1:
                show = smooth(3.5,5.1,t)
            else:
                show = smooth(1.4,2.9,t)*smooth(shot.seconds-.6,shot.seconds-2.1,t)
            if show > 0:
                caption = self.captions[index]
                alpha = caption.getchannel("A").point(lambda a: round(a*show))
                scene.paste(caption, (0,HEIGHT-caption.height), alpha)
        return scene

    def frame(self, time):
        index = min(len(SHOTS)-1, int(np.searchsorted(CUTS[1:],time,side="right")))
        t = time-CUTS[index]
        frame = self.shot(index, t)
        if index in MILESTONES and t < .7:
            old = self.shot(index-1, SHOTS[index-1].seconds-.05, False)
            frame = Image.blend(old, frame, float(smooth(0,.7,t)))
        if index == 0:
            frame = Image.blend(self.black,frame,float(.38+.62*smooth(0,1.14,t)))
        if index == len(SHOTS)-1 and t > 10.8:
            frame = Image.blend(frame,self.black,float(.79*smooth(10.8,13,t)))
        frame.paste(self.credit, (0, HEIGHT-68), self.credit.getchannel("A"))
        return frame

    def poster(self):
        shot = self.shot(11, 4.8, False)
        d = ImageDraw.Draw(shot,"RGBA")
        for y in range(160):
            d.line((0, HEIGHT-160+y, WIDTH, HEIGHT-160+y),
                   fill=(4,13,24,round(187*(y/160)**1.51)))
        d.text((WIDTH-29, HEIGHT-27), ARTIST, font=self.signature, anchor="rs",
               fill=(255,244,222), stroke_width=2, stroke_fill=(11,16,26))
        return shot.resize((1280,720),Image.Resampling.LANCZOS)


def score(path):
    """Synthesize a continuously developing score and scene-matched shore and storm beds."""
    rate = 44100
    n = DURATION*rate
    audio = np.zeros((n,2), dtype=np.float32)
    chords = [
        (45,52,57,64), (41,48,53,60), (48,55,60,64), (43,50,57,62),
        (45,52,55,64), (47,54,59,62), (41,48,52,60), (36,43,48,55),
        (38,45,50,53), (40,47,52,55), (35,42,47,50), (33,40,45,52),
        (36,43,48,52), (41,48,53,57), (45,52,57,60), (43,50,55,62),
        (48,55,60,64), (41,48,53,60), (43,50,55,59), (45,52,57,64),
        (48,55,60,64), (41,48,57,60), (43,50,55,62), (48,55,60,67),
    ]
    motif = (69, 72, 76, 74, 72, 69, 67, 64, 67, 69, 72, 74, 76, 79)

    def note(start, duration, midi, gain, pan, instrument):
        begin = round(start*rate)
        size = min(round(duration*rate), n-begin)
        if size <= 0:
            return
        t = np.arange(size,dtype=np.float32)/rate
        p = t*(2*np.pi*440*2**((midi-69)/12))
        if instrument == "felt":
            amp = smooth(0,.024,t)*np.exp(-t*1.08)*smooth(duration,duration-.37,t)
            wavelet = (np.sin(p)+.20*np.sin(p*2.005)*np.exp(-t*2.3) +
                       .075*np.sin(p*3.014)*np.exp(-t*4.4))
        elif instrument == "bow":
            amp = smooth(0,1.9,t)*smooth(duration,duration-2.1,t)
            wavelet = (.62*np.sin(p)+.28*np.sin(p*.996+.26*np.sin(t*4.1))+
                       .11*np.sin(p*1.998)+.064*np.sin(p*3.004))
        else:
            amp = smooth(0,.019,t)*np.exp(-t*1.27)*smooth(duration,duration-.46,t)
            wavelet = np.sin(p)+.16*np.sin(p*2.014)*np.exp(-1.9*t)+.04*np.sin(p*3.157)
        audio[begin:begin+size] += np.asarray((amp*wavelet*gain)[:,None]*np.sqrt([1-pan,pan]), dtype=np.float32)

    bar = DURATION/len(chords)
    for i, chord in enumerate(chords):
        start = i*bar
        agitation = 1.24 if 10<=i<=13 else .94
        for j,pitch in enumerate(chord):
            note(start+j*.23,bar+4.1,pitch,(.049-.004*j)*agitation,.19+.19*j,"bow")
            if i not in (11,12,13):
                for k in range(2 if i in (8,9,10) else 1):
                    note(start+.6+j*.71+k*2.97,5.5,pitch+(12 if j<2 else 0),.092-k*.026,.29+.14*j,"felt")
        if i % 2 == 0 or i >= 16:
            pitch = motif[(i*3+i//2)%len(motif)]
            note(start+2.73,5.8,pitch,.097 if i >= 16 else .075,.46,"felt")
            if i>=18 or i<4:
                note(start+4.32,4.8,pitch+7,.045,.69,"bell")
    dry = audio.copy()
    for seconds,gain in ((.119,.22),(.257,.15),(.452,.09),(.69,.061)):
        shift = round(seconds*rate)
        audio[shift:] += dry[:-shift,::-1]*gain
    del dry
    rng = np.random.default_rng(4041)
    time = np.arange(n,dtype=np.float32)/rate
    white = rng.standard_normal(n).astype(np.float32)
    wind = sosfilt(butter(2,(54,764), btype="bandpass",fs=rate,output="sos"),white).astype(np.float32)
    sand = sosfilt(butter(2,(440,3410),btype="bandpass",fs=rate,output="sos"),white).astype(np.float32)
    surge = smooth(60,87,time)*smooth(132,113,time)
    swell = (.5+.5*np.sin(time*1.57 + .36*np.sin(time*.61)))**2
    effects = wind*(.014+.076*surge)*(1+.31*np.sin(time*.94))+sand*(.008+.021*surge)*swell
    for moment in (84.9,88.8,92.2,98.9,103.8,111.2):
        t = time-moment
        thunder = np.sin(2*np.pi*(29*t+4.4*np.sin(.72*t)))
        effects += thunder*.044*smooth(0,.43,t)*smooth(3.5,.5,t)
    audio[:,0] += effects
    audio[:,1] += np.roll(effects, 511)*.92
    audio *= (smooth(0,1.4,time)*smooth(DURATION,DURATION-4.9,time))[:,None]
    audio *= .72/max(.001,np.abs(audio).max())
    with wave.open(str(path),"wb") as handle:
        handle.setparams((2,2,rate,0,"NONE","uncompressed"))
        handle.writeframes((audio*32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates",type=Path,default=HERE/"plates")
    parser.add_argument("--output",type=Path,default=HERE.parent)
    parser.add_argument("--stills", action="store_true", help="Write one proof per shot and exit")
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    film=Film(args.plates)
    film.poster().save(args.output/"peace-be-still-expanded-poster.webp",quality=92)
    if args.stills:
        for index,shot in enumerate(SHOTS):
            film.frame(CUTS[index]+shot.seconds*.53).save(args.output/f"{index+1:02}-{shot.name}.webp",quality=92)
        return
    with tempfile.TemporaryDirectory() as folder:
        wav=Path(folder)/"original-score.wav"
        score(wav)
        output=args.output/"Peace-Be-Still-Expanded.mp4"
        command=["ffmpeg","-hide_banner","-loglevel","error","-y",
                 "-f","rawvideo","-pixel_format","rgb24","-video_size",f"{WIDTH}x{HEIGHT}",
                 "-framerate",str(FPS),"-i","-","-i",str(wav),
                 "-vf","scale=1280:720:flags=lanczos","-c:v","libx264","-preset","veryfast",
                 "-crf","21","-threads","2","-maxrate","285k","-bufsize","570k","-g","72",
                 "-pix_fmt","yuv420p","-c:a","aac","-b:a","88k","-movflags","+faststart",
                 "-metadata",f"title={TITLE} — Expanded Edition","-metadata",f"artist={ARTIST}",
                 "-metadata",f"copyright=© 2026 {ARTIST}","-shortest",str(output)]
        with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
            for index in range(DURATION*FPS):
                if index%FPS==0 and index//FPS in CUTS:
                    print(f"Rendering {index//FPS}/{DURATION}s",flush=True)
                encoder.stdin.write(film.frame(index/FPS).tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("ffmpeg failed to encode the film")
        print(f"Rendered {DURATION}s to {output}",flush=True)


if __name__=="__main__":
    main()
