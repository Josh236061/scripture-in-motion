"""Render After the Fire from the editable timeline, atmosphere, score and plates."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont

from atmosphere import Atmosphere, smooth, W, H
from score import render_score

ROOT = Path(__file__).resolve().parent
SHOTS = json.loads((ROOT/"timeline.json").read_text())
FPS = 24
CREATOR = "Dr. Josh ‘JT’ Thomas"
CREDIT = "© 2026 " + CREATOR
TITLE = "After the Fire"
SERIF = "CormorantGaramond_400Regular.ttf"
SANS = "DMSans_400Regular.ttf"
SCRIPT = "Z003-MediumItalic.otf"


def font(name, weight):
    return ImageFont.truetype(str(ROOT / name), weight)


def encode(*args):
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*args],check=True)


def signature():
    sign=Image.new("RGBA",(401,62))
    ImageDraw.Draw(sign).text((393,41),CREATOR,anchor="rb",font=font(SCRIPT,37),
                             fill="#faeaca",stroke_width=2,stroke_fill="#241a19")
    return sign


def burn_signature(frame, sign):
    frame.paste(sign,(W-sign.width-24,H-sign.height-17),sign)


def title_text(layer, poster=False):
    d=ImageDraw.Draw(layer)
    for x in range(W):
        alpha=round(211*(1-x/W)**1.95)
        d.line((x,0,x,H),fill=(13,15,27,alpha))
    x,y=(79,192 if poster else 255)
    d.text((x,y),"SCRIPTURE IN MOTION",font=font(SANS,21),fill="#f4d79d")
    d.line((x,y+48,x+103,y+48),fill="#deb780",width=2)
    if poster:
        d.text((x-3,y+57),"After",font=font(SERIF,119),fill="#fff0d5")
        d.text((x-3,y+157),"the Fire",font=font(SERIF,119),fill="#fff0d5")
        d.text((x,y+303),"1 KINGS 19:1–18",font=font(SANS,22),fill="#ecd7b4")
    else:
        d.text((x-5,y+53),TITLE,font=font(SERIF,108),fill="#fff0d5",
               stroke_width=1,stroke_fill="#45382c")
        d.text((x,y+184),"1 KINGS 19:1–18",font=font(SANS,22),fill="#ecd7b4")


def titles(s):
    layer=Image.new("RGBA",(W,H))
    d=ImageDraw.Draw(layer)
    tag,caption,verse=s[2],s[5],s[6]
    if tag=="title":
        title_text(layer)
    elif tag=="end":
        d.rectangle((0,0,W,H),fill=(13,16,24,124))
        d.text((W//2,258),TITLE,anchor="mm",font=font(SERIF,91),fill="#fff0d5")
        d.text((W//2,356),"1 Kings 19:1–18",anchor="mm",font=font(SERIF,42),fill="#f7dbab")
        d.text((W//2,453),CREDIT,anchor="mm",font=font(SANS,21),fill="#ecd6b1")
    elif caption:
        for y in range(431,H):
            alpha=round(219*((y-431)/(H-431))**1.12)
            d.line((0,y,W,y),fill=(13,15,23,alpha))
        d.text((65,539),verse,font=font(SANS,17),fill="#f3d59f",
               stroke_width=1,stroke_fill="#2e2525")
        d.line((65,573,110,573),fill="#e8b978",width=2)
        d.multiline_text((65,588),caption,font=font(SANS,26),fill="#fff1dd",spacing=7,
                         stroke_width=1,stroke_fill="#241e20")
    return layer


class Scene:
    def __init__(self,i):
        self.index=i
        self.s=SHOTS[i]
        self.duration=self.s[1]
        self.mode=self.s[3]
        self.plate=Image.open(ROOT/"plates"/f"{self.s[0]:02}.jpg").convert("RGB")
        self.w,self.h=self.plate.size
        self.overlay=titles(self.s)
        self.alpha=self.overlay.getchannel("A")
        self.fx=Atmosphere(i,self.mode)
        self.tiles=[(x,y,x+128,y+90) for y in range(0,H,90) for x in range(0,W,128)]

    def composite(self,t):
        a,b,c,d=self.s[4]
        move=smooth(t/self.duration)
        zoom=0.893+(.065*move if self.index%4==2 else -.028*move)
        if self.mode in {"wind","quake"}:
            zoom*=.966
        xj,yj=self.fx.wind_camera(t)
        centerx=self.w*(.5+.074*(a+(c-a)*move))+xj
        centery=self.h*(.5+.068*(b+(d-b)*move))+yj
        m=self.mode

        def sample(x,y):
            u,v=x/W,y/H
            nx,ny=u-.5,v-.5
            depth=(move-.44)*ny*abs(ny)*26
            dx,dy=depth*(c-a),depth*(d-b)
            if m in {"cloth","breathe","brush","wind"}:
                if m=="brush":
                    region=smooth((u-.33)*2.8)*smooth((.82-v)*3)
                    gain=5
                elif m=="wind":
                    region=smooth((v-.31)*2.4)*smooth((.6-u)*4)
                    gain=8.6
                else:
                    region=smooth((v-.46)*3.1)*smooth((.94-v)*4)
                    gain=2.7 if m=="breathe" else 4.6
                dx+=gain*region*math.sin(t*(3.9 if m=="wind" else 1.73)+v*9+u*4)
                dy+=region*(gain*.53)*math.cos(t*1.67-u*7)
            if m in {"spring","water","fire","coals"}:
                center=(.59 if m!="coals" else .43)
                region=math.exp(-((v-center)/.14)**4)
                dx+=2.6*region*math.sin(24*v-t*3.3+11*u)
                dy+=1.28*region*math.cos(17*u+t*2.7+36*v)
            return (min(self.w-1,max(1,centerx+nx*self.w*zoom+dx)),
                    min(self.h-1,max(1,centery+ny*self.h*zoom+dy)))

        coordinates = {(x,y):sample(x,y) for x in range(0,W+1,128) for y in range(0,H+1,90)}
        mesh=[(tile,coordinates[(x,y)]+coordinates[(x,y1)]+coordinates[(x1,y1)]+coordinates[(x1,y)])
              for tile in self.tiles for x,y,x1,y1 in (tile,)]
        image=self.plate.transform((W,H),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
        self.fx.apply(image,t)
        return image

    def frame(self,t):
        im=self.composite(t)
        if self.s[2]=="title":
            alpha=smooth((t-.55)/1.85)
        elif self.s[2]=="end":
            alpha=smooth((t-.5)/1.65)
        else:
            delay=3.2 if self.mode=="still" else .65
            alpha=smooth((t-delay)/1.23)
        if alpha and (self.s[2] or self.s[5]):
            mask=self.alpha if alpha==1 else self.alpha.point([round(v*alpha) for v in range(256)])
            im.paste(self.overlay,(0,0),mask)
        return im


def render_scene(i, work):
    scene=Scene(i)
    onward=Scene(i+1) if i+1<len(SHOTS) else None
    overlap=scene.s[-1]
    arrival=SHOTS[i-1][-1] if i else 0
    out=work/f"scene-{i:02}.mp4"
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-filter_threads","1",
         "-f","rawvideo","-pixel_format","rgb24","-video_size",f"{W}x{H}","-framerate",str(FPS),
         "-i","-","-an","-threads","2","-c:v","libx264","-preset","veryfast","-crf","21",
         "-pix_fmt","yuv420p",str(out)]
    black=Image.new("RGB",(W,H),(12,14,22))
    sign=signature()
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as process:
        for frame in range(scene.duration*FPS):
            t=frame/FPS
            current=scene.frame(t+arrival)
            if onward and overlap and t>=scene.duration-overlap:
                phase=t-(scene.duration-overlap)
                current=Image.blend(current,onward.frame(phase),smooth(phase/overlap))
            if i==0 and t<1.2:
                current=Image.blend(black,current,smooth(t/1.2))
            if onward is None and t>scene.duration-2.0:
                current=Image.blend(current,black,smooth((t-scene.duration+2)/2))
            burn_signature(current,sign)
            process.stdin.write(current.tobytes())
        process.stdin.close()
        if process.wait():
            raise RuntimeError(f"Could not render shot {i+1}")
    print(f"Shot {i+1}/{len(SHOTS)} complete",flush=True)
    return out


def poster(output):
    scene=Scene(0)
    bg=scene.composite(3)
    overlay=Image.new("RGBA",(W,H))
    title_text(overlay,poster=True)
    bg.paste(overlay,(0,0),overlay)
    burn_signature(bg,signature())
    bg.save(output,format="WEBP",quality=92,method=6)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=ROOT/"release")
    p.add_argument("--work",type=Path,default=ROOT/"build")
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--poster-only",action="store_true")
    args=p.parse_args()
    work,out=args.work.resolve(),args.output.resolve()
    work.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    poster(out/"After-the-Fire.webp")
    if args.poster_only:
        return
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending=[pool.submit(render_scene,i,work) for i in range(len(SHOTS))]
        score=work/"score.wav"
        render_score(SHOTS,score)
        paths=[future.result() for future in pending]
    concat=work/"sequence.txt"
    concat.write_text("".join(f"file '{path.name}'\n" for path in paths))
    encode("-f","concat","-safe","0","-i",str(concat),"-i",str(score),"-map","0:v:0","-map","1:a:0",
           "-map_metadata","-1","-c:v","copy","-c:a","aac","-b:a","144k",
           "-movflags","+faststart+use_metadata_tags","-metadata",f"title={TITLE}",
           "-metadata",f"artist={CREATOR}","-metadata",f"author={CREATOR}",
           "-metadata",f"copyright={CREDIT}","-metadata","date=2026-12-23",
           "-metadata","album=Scripture in Motion",
           "-metadata","description=1 Kings 19:1–18 | Original cinematic layered animation and score",
           str(out/"After-the-Fire.mp4"))


if __name__=="__main__":
    main()
