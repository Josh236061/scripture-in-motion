"""Render the motion-photo master and poster from the editable scene timeline."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from score import render_score

ROOT = Path(__file__).resolve().parent
SHOTS = json.loads((ROOT / "scenes.json").read_text())
W, H, FPS = 1280, 720, 24
AUTHOR = "Dr. Josh ‘JT’ Thomas"
SANS = ROOT / "DMSans_400Regular.ttf"
SERIF = ROOT / "CormorantGaramond_400Regular.ttf"
SCRIPT = ROOT / "Z003-MediumItalic.otf"

def run(args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)

def smooth(n):
    n = min(1, max(0, n))
    return n*n*(3 - 2*n)

def font(path, size):
    return ImageFont.truetype(str(path), size)

def signature():
    im = Image.new("RGBA", (380, 69))
    d = ImageDraw.Draw(im)
    d.text((368, 39), AUTHOR, anchor="rb", font=font(SCRIPT, 38), fill="#fff0d3",
           stroke_width=2, stroke_fill="#241b16")
    return im

def text_layer(s):
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    if "title" in s:
        if s["caption"] == "Twelve Stones":
            for x in range(W):
                alpha = round(162 * (1-x/W)**2)
                d.line((x,0,x,H), fill=(15,13,14,alpha))
            d.text((85,256), s["title"], font=font(SANS,21), fill="#f6d99c")
            d.line((85,298,185,298), fill="#dfbb79", width=2)
            d.text((77,302), s["caption"], font=font(SERIF,112), fill="#fff2da",
                   stroke_width=1, stroke_fill="#423125")
            d.text((85,422), s["verse"], font=font(SANS,22), fill="#f0d9b3")
        else:
            d.rectangle((0,0,W,H), fill=(11,14,24,84))
            d.text((W//2,286), s["title"], anchor="mm", font=font(SERIF,88), fill="#fff2da")
            d.text((W//2,369), s["caption"], anchor="mm", font=font(SERIF,40), fill="#fae0b3")
            d.text((W//2,457), s["verse"], anchor="mm", font=font(SANS,19), fill="#f6deb5")
    elif "caption" in s:
        for y in range(440,H):
            opacity = round(218 * ((y-440)/(H-440))**.87)
            d.line((0,y,W,y), fill=(12,13,15,opacity))
        d.text((64,541),s["verse"],font=font(SANS,17),fill="#ecd29d")
        d.line((64,577,103,577),fill="#dfbb79",width=2)
        d.multiline_text((64,592),s["caption"],font=font(SANS,26),fill="#fff4df",
                         spacing=5,stroke_width=1,stroke_fill=(25,22,19,190))
    return im

class Shot:
    def __init__(self, index):
        self.s = SHOTS[index]
        self.im = Image.open(ROOT / "plates" / (self.s["image"]+".jpg")).convert("RGB")
        self.text = text_layer(self.s)
        self.w, self.h = self.im.size
        rng = np.random.default_rng(660+index)
        self.dust = rng.uniform(0,1,(38,5))
        self.index = index
        self.signature = signature()
        self.tiles = [(x,y,min(x+128,W),min(y+90,H))
                      for y in range(0,H,90) for x in range(0,W,128)]

    def background(self, seconds):
        s, w, h = self.s, self.w, self.h
        u = smooth(seconds/s["seconds"])
        a,b,c,d = s["move"]
        cx = w*(.5+(.083*(a+(c-a)*u)))
        cy = h*(.5+(.075*(b+(d-b)*u)))
        shot_zoom = .91 + (.027*u if self.index%2 else -.027*u)
        scale_x, scale_y = w*shot_zoom, h*shot_zoom
        if self.index == 0:
            scale_x *= .95
            scale_y *= .95
        t = seconds
        fx = s["fx"]

        def project(x, y):
            px,py = x/W,y/H
            norm_x, norm_y = px-.5, py-.5
            depth = norm_y*abs(norm_y) * (u-.42)
            dx = depth * 14 * (c-a)
            dy = depth * 9 * (d-b)
            if fx in ("flood","edge","recede","rush","twilight"):
                bands = {
                    "flood":(.36,.77,.76,.22,.85),"edge":(.40,.80,.31,.35,.86),
                    "recede":(.27,.68,.49,.20,.65),"rush":(.27,.96,.63,.33,1.45),
                    "twilight":(.38,.94,.48,.13,.65),
                }
                lo,hi,centre,width,speed = bands[fx]
                region = smooth((py-lo)*15)*smooth((hi-py)*18)
                region *= math.exp(-((px-centre)/width)**4)
                if fx == "edge":
                    region *= smooth((px-.51)*9)
                wave = t*speed*(1.05-.54*py)-12*py-2*px
                dx += region*(2.7*math.sin(wave*2.25)+1.5*math.sin(wave*3.7+21*px))
                dy += region*(1.6*math.cos(wave*3.8)+.8*math.sin(26*px+t*speed*2))
            if fx in ("reeds","flood"):
                left = smooth((.26-px)*5)
                right = smooth((px-.85)*6) if self.index in (0,16) else 0
                sway = left+right
                if self.index == 10:
                    sway += smooth((px-.83)*5)
                if self.index == 3:
                    sway *= smooth((.73-py)*4)
                dx += sway * 3.5 * math.sin(t*1.5-py*7)
                dy += sway * 1.4 * math.cos(t*1.29+py*6)
            return (max(1,min(w-2,cx+norm_x*scale_x+dx)),
                    max(1,min(h-2,cy+norm_y*scale_y+dy)))

        grid = {(x,y):project(x,y) for y in range(0,H+1,90) for x in range(0,W+1,128)}
        mesh = [(tile,grid[(x,y)]+grid[(x,y1)]+grid[(x1,y1)]+grid[(x1,y)])
                for tile in self.tiles for x,y,x1,y1 in (tile,)]
        out = self.im.transform((W,H),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
        draw = ImageDraw.Draw(out,"RGBA")
        if fx in ("dust","reeds","air"):
            for x,y,speed,size,phase in self.dust[:34 if fx=="dust" else 19]:
                life = (phase + seconds*(.046+.067*speed))%1
                alpha = round(math.sin(life*math.pi)**2 * (105 if fx=="dust" else 64))
                dx = (x*W+seconds*(14+23*speed)) % W
                dy = H*(.28+.71*y)-seconds*(2.4+3.8*speed)+math.sin(seconds*.7+phase*7)*8
                radius = .6+size*1.4
                draw.ellipse((dx,dy,dx+radius*2,dy+radius*1.6), fill=(252,215,165,alpha))
        return out

    def frame(self, t):
        im = self.background(t)
        if "title" in self.s:
            weight = smooth(t/1.65)
        else:
            weight = smooth((t-.7)/1.32)
        if weight:
            mask = self.text.getchannel("A")
            if weight < 1:
                mask = mask.point([round(i*weight) for i in range(256)])
            im.paste(self.text,(0,0),mask)
        return im

def add_signature(im, sign):
    im.paste(sign,(W-sign.width-24,H-sign.height-9),sign)

def segment(index, work):
    shot = Shot(index)
    next_shot = Shot(index+1) if index+1 < len(SHOTS) else None
    seconds = shot.s["seconds"]
    previous_fade = SHOTS[index-1]["fade"] if index else 0
    fade = shot.s["fade"]
    path = work / f"part-{index:02}.mp4"
    cmd = ["ffmpeg","-hide_banner","-loglevel","error","-y","-filter_threads","1",
           "-f","rawvideo","-pix_fmt","rgb24","-video_size",f"{W}x{H}","-framerate",str(FPS),
           "-i","-","-an","-threads","2","-c:v","libx264","-preset","veryfast","-crf","21",
           "-pix_fmt","yuv420p",str(path)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        black = Image.new("RGB",(W,H),(10,12,18))
        for frame in range(seconds*FPS):
            t = frame/FPS
            current = shot.frame(t+previous_fade)
            if next_shot and fade and t >= seconds-fade:
                overlap = t-seconds+fade
                current = Image.blend(current,next_shot.frame(overlap),smooth(overlap/fade))
            if index == 0 and t < 1.2:
                current = Image.blend(black,current,smooth(t/1.2))
            if not next_shot and t > seconds-2.0:
                current = Image.blend(current,black,smooth((t-seconds+2.0)/2.0))
            add_signature(current,shot.signature)
            proc.stdin.write(current.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(f"Encoding shot {index} failed.")
    print(f"Completed shot {index+1:02}/{len(SHOTS)}",flush=True)
    return path

def poster(out):
    shot = Shot(16)
    im = shot.background(6)
    ramp = Image.new("RGBA",(W,H))
    d = ImageDraw.Draw(ramp)
    for x in range(W):
        opacity = round(192*(1-x/W)**2)
        d.line((x,0,x,H),fill=(11,12,21,opacity))
    im.paste(ramp,(0,0),ramp)
    d = ImageDraw.Draw(im)
    d.text((80,180),"SCRIPTURE IN MOTION",font=font(SANS,23),fill="#f5d9aa")
    d.line((81,229,168,229),fill="#e1ba7e",width=2)
    d.text((73,240),"Twelve",font=font(SERIF,116),fill="#fff0d8",stroke_width=1,stroke_fill="#39302e")
    d.text((73,338),"Stones",font=font(SERIF,116),fill="#fff0d8",stroke_width=1,stroke_fill="#39302e")
    d.text((81,470),"JOSHUA 3–4",font=font(SANS,23),fill="#f5d9aa")
    add_signature(im,shot.signature)
    im.save(out,format="WEBP",quality=91,method=6)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=ROOT/"release")
    p.add_argument("--work",type=Path,default=ROOT/"build")
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--poster-only",action="store_true")
    args = p.parse_args()
    out,work = args.output.resolve(),args.work.resolve()
    out.mkdir(parents=True,exist_ok=True)
    work.mkdir(parents=True,exist_ok=True)
    poster(out/"Twelve-Stones.webp")
    if args.poster_only:
        return
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        tasks = [pool.submit(segment,i,work) for i in range(len(SHOTS))]
        wav = work/"score.wav"
        render_score(SHOTS,wav)
        parts = [task.result() for task in tasks]
    sequence = work/"sequence.txt"
    sequence.write_text("".join(f"file '{part.name}'\n" for part in parts))
    run(["-f","concat","-safe","0","-i",str(sequence),"-i",str(wav),"-map","0:v:0",
         "-map","1:a:0","-map_metadata","-1","-c:v","copy","-c:a","aac","-b:a","144k",
         "-movflags","+faststart+use_metadata_tags","-metadata","title=Twelve Stones",
         "-metadata",f"artist={AUTHOR}","-metadata",f"author={AUTHOR}",
         "-metadata",f"copyright=© 2026 {AUTHOR}","-metadata","date=2026-12-21",
         "-metadata","album=Scripture in Motion",
         "-metadata","description=Joshua 3–4 | Original motion-photo short and score",
         str(out/"Twelve-Stones.mp4")])

if __name__ == "__main__":
    main()
