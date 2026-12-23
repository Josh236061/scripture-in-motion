"""Procedural compositing for the wilderness, the signs, and the aftermath."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W,H = 1280,720
sin, cos, pi = math.sin, math.cos, math.pi
DUST = {
    "air": (20,22,7,56), "brush": (25,34,8,79), "cloth": (20,27,7,54),
    "spring": (12,12,4,52), "breathe": (14,13,4,55), "traveler": (19,25,5,55),
    "cave": (22,10,5,71), "water": (12,22,8,47), "coals": (9,11,5,44),
    "wind": (110,260,32,131), "quake": (85,89,37,122), "fire": (81,95,36,114),
    "still": (8,9,4,44),
}


def smooth(n):
    n = min(1, max(0,n))
    return n*n*(3-2*n)


class Atmosphere:
    def __init__(self, index, mode):
        self.mode = mode
        self.index = index
        rng = np.random.default_rng(19180+index)
        self.specks = rng.random((120,6))
        self.rock = rng.random((22,6))
        self.fx_x, self.fx_y = np.meshgrid(np.linspace(0,1,320), np.linspace(0,1,180))
        self.wind_shapes = []
        if mode in {"spring","air","brush","cave","traveler","wind","quake","fire","still","coals"}:
            for n in range(5):
                fog=Image.new("L",(224,70 if mode=="wind" else 108))
                d=ImageDraw.Draw(fog)
                for alpha in (64,104,137):
                    x,y,r,h=rng.integers([38,27,36,12],[175,53,67,25])
                    d.ellipse((int(x-r),int(y-h),int(x+r),int(y+h)),fill=alpha)
                fog=fog.filter(ImageFilter.GaussianBlur(15))
                self.wind_shapes.append(fog.resize((448,112),Image.Resampling.BICUBIC))

    def wind_camera(self,t):
        e = smooth(t/.65)*smooth((11-t)/2)
        if self.mode=="wind":
            return 2.9*e*sin(t*9.6)+2.2*sin(t*1.8), 1.4*e*sin(t*6.2)
        if self.mode=="quake":
            pulse = sum(math.exp(-((t-c)/w)**2) for c,w in ((1.1,.53),(2.6,.8),(4.55,.79),(5.7,1.3)))
            return 12*pulse*sin(t*27),8*pulse*sin(t*32.7)
        return 0,0

    def screen_fog(self, image, t):
        if self.mode in {"cloth","breathe","water"}:
            return
        if self.mode=="wind":
            speed,lum,height = 206,83,.53
        elif self.mode=="quake":
            speed,lum,height = 69,65,.68
        elif self.mode=="fire":
            speed,lum,height = 53,67,.43
        elif self.mode=="coals":
            speed,lum,height = 17,32,.65
        elif self.mode=="cave":
            speed,lum,height = 16,30,.48
        else:
            speed,lum,height = 23,34,.43 if self.mode=="traveler" else .33
        for i, mask in enumerate(self.wind_shapes):
            base=i/len(self.wind_shapes)
            x=(base*(W+600)+speed*t*(.88+i*.093))%(W+600)-460
            y=int(H*(height+(i-2)*.057)+sin(t*.66 + i*2.3)*18)
            density = lum*(.74+.26*cos(t*.71+i))
            shade=(218,183,145) if self.mode in {"wind","quake","fire","coals"} else (178,188,207)
            image.paste(shade,(int(x),y,int(x)+mask.width,y+mask.height),
                        mask.point([int(v*density/255) for v in range(256)]))

    def firelight(self, im, t):
        x,y=self.fx_x,self.fx_y
        flame_base=.71+.031*sin(t*.7)+.096*np.sin(x*3.8+.4)
        heat=(.51+.49*np.sin(17*x-1.1*t+4*y+1.8*np.sin(9*x+t*.9)))**2
        tongues=(.55+.45*np.sin(32*x-3*t+14*y+np.sin(8*x+t)))**2
        center=.57 if self.mode=="fire" else .46
        heat *= np.exp(-((x-center)/(.42 if self.mode=="fire" else .26))**4)
        flicker=np.exp(-((y-flame_base+.024*tongues)/(.095 if self.mode=="fire" else .048))**2)
        color_alpha = np.clip(flicker*heat*(.16+.34*tongues),0,.39)
        layer=np.empty((180,320,4),np.uint8)
        layer[:,:,0]=254
        layer[:,:,1]=np.uint8(104+101*tongues)
        layer[:,:,2]=np.uint8(32+55*tongues)
        layer[:,:,3]=np.uint8(color_alpha*255)
        over=Image.fromarray(layer).resize((W,H),Image.Resampling.BILINEAR)
        im.paste(over,(0,0),over)

    def walker(self, image, t):
        # Rear-facing rig. Camera is high and the traveler is far down the trail.
        progress=smooth((t+.6)/12.2)
        x=692-86*progress
        y=583-121*progress+11*sin(pi*progress)
        s=1.13-.45*progress
        p=t*2*pi*1.32
        bob=1.3*cos(p*2)
        d=ImageDraw.Draw(image,"RGBA")
        foot=3.4*sin(p)
        d.ellipse((x-6*s,y-1,x+24*s,y+3.2*s),fill=(21,19,22,104))
        for sign in (-1,1):
            leg_x=x+sign*3.5*s
            foot_y=y-max(0,sign*foot)*s
            d.line((leg_x,y-12*s,leg_x+sign*foot*s,foot_y), fill=(37,31,29,246),width=max(2,int(3*s)))
        tilt=sin(p*.52+t*.5)
        d.polygon([(x-7*s,y-28*s+bob),(x+5*s,y-31*s+bob),
                   (x+(8+3*tilt)*s,y-10*s+bob),(x+1*s,y-13*s+bob),
                   (x-(9+4*tilt)*s,y-9*s+bob)], fill=(71,45,37,255))
        d.line((x-4*s,y-27*s+bob,x-5*s,y-12*s+bob),fill=(121,75,49,245),width=max(1,int(s*2)))
        d.ellipse((x-4*s,y-35*s+bob,x+4*s,y-27*s+bob),fill=(52,46,47,255))

    def debris(self, draw, t):
        for x,y,speed,size,phase,shade in self.rock:
            local = ((t+phase*6) % (3.4+speed*2.4))
            pulse = sin(min(1,local/3.2)*pi)**.7
            if self.mode=="wind":
                px=(x*620+273+local*(70+speed*160))%W
                py=H*(.31+.32*y) - (26+40*speed)*local + 13*local**2
            else:
                px=W*(.18+.68*x)+local*(size-.53)*80
                py=H*(.30+.37*y)-(97+speed*90)*local+75*local**2
            r=(4+13*size)*pulse
            points=[(px+r*cos(n+8*local),py+r*sin(n+8*local)*.77) for n in (0,1.1,2.1,3.7,4.5,5.7)]
            draw.polygon(points,fill=(int(86+38*shade),int(68+34*shade),int(58+29*shade),int(180*pulse)))

    def apply(self,image,t):
        if self.mode in {"fire","coals"}:
            self.firelight(image,t)
        self.screen_fog(image,t)
        if self.mode=="traveler":
            self.walker(image,t)
        draw=ImageDraw.Draw(image,"RGBA")
        count,dx,dy,max_opacity=DUST[self.mode]
        for x,y,speed,size,phase,hue in self.specks[:count]:
            elapsed=(phase + t*(.061+.07*speed)) % 1
            px=(x*(W+40)+t*(.4+speed)*dx)%(W+40)-20
            py=(y*H+H*.42-t*(.4+phase)*dy+sin(t*.9+x*9)*8)%H
            r=.55+size*(2.5 if self.mode=="wind" else 1.50)
            alpha=int(max_opacity*sin(pi*elapsed)**2*(.46+.54*hue))
            if self.mode in {"fire","coals"}:
                py=(H*(.43+.40*y)-t*(36+63*speed))%(H*.84)+42
                color=(255,138+int(98*hue),61,alpha)
                r *= .70
            elif self.mode=="water":
                color=(211,223,236,alpha)
            else:
                color=(229,201,169,alpha)
            if self.mode=="wind":
                draw.line((px-r*5,py+r,px+r*3,py), fill=color,width=max(1,int(r)))
            else:
                draw.ellipse((px-r,py-r,px+r,py+r*.7),fill=color)
        if self.mode in {"wind","quake"}:
            self.debris(draw,t)
