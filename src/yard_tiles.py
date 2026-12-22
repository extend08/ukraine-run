"""Tiles for private houses, garages and fences, drawn without photographs."""
from pathlib import Path
from math import cos, sin, tau
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def garage_textures():
    """Draw tiled concrete, old painted doors and roofing without photo crops."""
    rng = Random(2945)
    noise = np.random.default_rng(571)

    def weather(img, grains=6, stains=11, base=0):
        w,h=img.size
        a=np.array(img,dtype=np.float32)
        y=np.linspace(0,1,h,dtype=np.float32)[:,None]
        shade=noise.normal(0,grains,(h,w))
        for scale,power in ((8,.65),(34,.4),(97,.24)):
            field=noise.normal(0,stains,(scale,scale)).astype('f')
            shade += power*np.asarray(Image.fromarray(field).resize((w,h),Image.Resampling.BICUBIC))
        shade-=base*(y**6+.75*(1-y)**17)
        return Image.fromarray(np.clip(a+shade[...,None],0,255).astype('uint8'))

    def blocks(base, rows, cols, mortar):
        tile=Image.new('RGB',(512,512),mortar)
        d=ImageDraw.Draw(tile)
        for j in range(rows):
            w,h=512/cols,512/rows
            for i in range(-1,cols):
                x=(i+.5*(j%2))*w
                shift=rng.randint(-12,11)
                c=tuple(v+shift for v in base)
                d.rectangle((x+1,h*j+1,x+w-1,h*(j+1)-1),fill=c)
                d.line((x+2,h*j+2,x+w-3,h*j+2),fill=tuple(v+17 for v in c))
        return tile

    out={'dgblock':weather(blocks((191,181,160),12,6,'#766a5a')),
         'dgwhite':weather(blocks((218,218,204),20,9,'#aca292'),5,14)}
    colors=((209,213,214),(175,182,187),(211,206,196),(157,65,55),
            (135,147,153),(174,163,146),(145,155,159),(191,190,185),
            (113,137,66),(167,181,178),(138,139,139))
    for k,base in enumerate(colors):
        panel=blocks((237,238,237),22,13,'#c7c9c9')
        d=ImageDraw.Draw(panel)
        for _ in range(165):
            x,y=rng.randrange(512),rng.randrange(512)
            r=rng.uniform(2,26)
            d.ellipse((x-r*1.5,y-r,x+r*1.5,y+r),fill=rng.choice(('#ecebe8','#e8e6e5','#eeede8')))
        d.rectangle((0,0,511,16),fill='#746e61')
        d.rectangle((42,79,468,511),fill='#5b554e')
        d.rectangle((46,88,464,511),fill=base)
        d.rectangle((45,84,465,98),fill=tuple(c-36 for c in base))
        d.line((48,100,464,100),fill='#ece6d6',width=2)
        # Pitting starts at seams, hinges and the bottom edge of the door.
        for _ in range(620):
            x=rng.randrange(49,461)
            y=508-int(338*rng.random()**4)
            d.line((x,y,x+rng.randrange(-2,3),y+rng.randrange(1,9)),
                   fill=rng.choice(('#806147','#9a7761','#b19981','#716960')),width=rng.choice((1,1,2)))
        for side in [46,257,460]:
            d.line((side,92,side,510),fill='#49443e',width=3)
            d.line((side+2,100,side+2,509),fill='#d6d1c5',width=2)
        for x in [49,455]:
            for y in [141,280,439]:
                d.rectangle((x-5,y-13,x+6,y+13),fill='#62594e')
                d.rectangle((x-3,y-12,x,y+12),fill='#aea89e')
                for _ in range(8):
                    u=x+rng.randrange(-6,7)
                    d.line((u,y+12,u,y+rng.randint(14,59)),fill='#966d54')
        if k%2==0:
            d.rectangle((279,152,432,505),outline='#786f60',width=2)
        if k not in (2,4,8,10):
            d.line((50,301,461,301),fill='#64594e',width=4)
            d.line((50,298,461,298),fill='#ded8c9',width=2)
        if k in (6,7):
            for x in (48,460):
                for y in (92,506):
                    d.line((x,y,255,300),fill='#686761',width=10)
                    d.line((x,y-2,255,298),fill=base,width=7)
                    d.line((x,y-5,255,295),fill='#d4d6d5',width=2)
        d.rectangle((239,292,276,302),fill='#35322d')
        d.rectangle((252,307,266,322),fill='#494436')
        d.rectangle((356,48,406,60),fill='#454541')
        for i in range(5): d.line((360+i*9,47,360+i*9,60),fill='#abaaa3',width=3)
        out['dgbay'+str(k)]=weather(panel,5,12,37)

    # A single sheet for the stencilled garage numbers. No street-view crops.
    nums=Image.new('RGB',(1024,512),'#aaada9')
    d=ImageDraw.Draw(nums)
    path=Path('C:/Windows/Fonts/ARIALBD.TTF')
    font=ImageFont.truetype(str(path) if path.exists() else 'DejaVuSans-Bold.ttf',30)
    for i in range(112):
        x,y=(i%8)*128,(i//8)*32
        d.rectangle((x,y,x+127,y+31),fill=colors[4] if i==83 else '#c2c4c0')
        d.text((x+64,y+15),str(158-i),font=font,anchor='mm',fill='#24211d')
    out['dgnums']=weather(nums,5,8)
    out['dgvault']=weather(blocks((36,35,33),16,8,'#171715'),6,11,17)
    out['dgoil']=weather(Image.new('RGB',(256,256),'#282626'),3,12,20)
    steel=Image.new('RGB',(256,256),'#9d9f97')
    d=ImageDraw.Draw(steel)
    for x in range(8,256,32):
        d.line((x,0,x,256),fill='#70706b')
        d.line((x+1,0,x+1,256),fill='#c4c2b9')
    for i in range(750):
        x,y=rng.randrange(256),rng.randrange(256)
        r=rng.uniform(.75,4)
        if i<495:y=256-int(156*rng.random()**3)
        d.ellipse((x-r,y-r,x+r,y+r),fill=rng.choice(('#b6bbb4','#7b5f4e','#acaba4','#637e75')))
    out['dgleaf']=weather(steel,8,23,44)

    for name,base,n in [('dgslate',(102,100,90),23),('dgwine',(155,40,54),24),
                        ('dggate',(41,132,107),21),('dgwood',(56,102,79),13)]:
        img=Image.new('RGB',(256,256))
        d=ImageDraw.Draw(img)
        for i in range(256):
            f=i*n/256%1
            delta=19*cos(tau*f) if name=='dgslate' else (-19 if f<.19 else 24 if f<.24 else 1)
            d.line((i,0,i,255),fill=tuple(max(1,int(c+delta)) for c in base))
        if name=='dgwood':
            for y in [48,192]: d.line((0,y,255,y),fill='#3c5031',width=2)
        out[name]=weather(img,5,8,13)
    asphalt=Image.new('RGB',(512,512),'#aea599')
    d=ImageDraw.Draw(asphalt)
    for j in range(15):
        x,y=rng.randrange(512),rng.randrange(512)
        angle=rng.uniform(0,tau)
        for i in range(rng.randint(4,19)):
            u,v=x+9*cos(angle),y+9*sin(angle)
            d.line((x,y,u,v),fill=rng.choice(('#7c766e','#979188','#847e73')),width=1)
            angle+=rng.uniform(-.69,.69)
            x,y=u,v
    out['dglane']=weather(asphalt,12,8)
    out['dgravel']=weather(Image.new('RGB',(128,128),'#aa9f93'),21,11)
    out['dgchip']=weather(Image.new('RGB',(128,128),'#93887d'),13,9)
    return out
