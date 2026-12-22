"""Procedural materials plus CC0 surfaces from Poly Haven."""
from .surfaces import extras
from .school import school_textures
from .school19 import school19_textures
from .wear import weathered_tiles
from .stop import stop_textures
from .lanes import lane_textures
from .church import church_textures
from .dunaiska import dunaiska_textures
from .garages import garage_textures
from .junction import corner_textures
from .nik36 import nik36_textures
from .nikyard import nikyard_textures
from .d43 import d43_textures
from .landmarks import landmark_textures
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageColor

COLORS = {
    'dkroad':'#585961', 'dkpath':'#aba69f', 'dkpave':'#d4c3a9', 'dkrail':'#554942',
    'dkgrass':'#c3c99c','dkline':'#f8efd7', 'dkyellow':'#f5b639',
    'dkwood':'#824729','dkmetal':'#2f3b3f','dklamp':'#fff7d0',
    'dkred':'#ac4c37', 'dkgreen':'#317a71','dkstone':'#a99883',
    'dkgold':'#fbb741', 'dkivory':'#fdf1d6','dkmint':'#a2d8c3',
    'dkroof':'#536473','dkrose':'#995044','dkblue':'#476a7a','dkzinc':'#748486',
    'dkleaf0':'#568649','dkleaf1':'#91a53b','dkleaf2':'#6a8037','dkleaf3':'#688431',
    'dkleaf4':'#708e37','dkleaf5':'#374e32','dkleaf6':'#afbc44',
    'dkbrick':'#984b32', 'dkdark':'#384448','dkcon':'#8a8780','dkwater':'#3e8e94',
    'dkbalc':'#e3dfce','dkteal':'#427d89','dksky':'#789eb1','dkcream':'#e0bd81'
}
FACADES = ['#e7c693','#cf8459','#eccd9a','#b87050','#cdb59b','#d59076',
           '#c8c6b0','#dfa674','#a7d4c6','#a04b32','#744536','#b99e7b',
           '#ddd9c8','#bcbab0','#dfddca','#c4d6d3','#a3abb0']
SIGNS = {
    'dk45': ('ДУНАЙСЬКА   45', '#124a72','#fffcee'),
    'dk39': ('ДУНАЙСЬКА   39', '#124a72','#fffcee'),
    'dk43': ('ДУНАЙСЬКА   43', '#124a72','#fffcee'),
    'dk36': ('НІКОПОЛЬСЬКА   36', '#124a72','#fffcee'),
    'dk14': ('ДУНАЙСЬКА   41-А', '#124a72','#fffcee'),
    'dk42': ('ШКОЛА   №42','#215b86','#fff6d2'),
    'dk19': ('ШКОЛА   №19','#195383','#ffe392'),
    'dkkid': ('СВІТЛЯЧОК   №29','#1c705c','#ffec8e'),
    'dkkut': ('К Ю Т','#1a5c83','#ffffee'),
    'dkdm': ('МУЗИЧНА ШКОЛА   №3','#743740','#ffeab1'),
    'dkatb': ('АТБ     МАРКЕТ','#ca2c29','#fdfdfd'),
    'dkhim': ('ПАЛАЦ КУЛЬТУРИ  «ХІМІК»','#895538','#fbeab5'),
    'dkfood': ('ПРОДУКТИ','#bc3025','#fffbe5'),
    'dkbread': ('СВІЖИЙ ХЛІБ','#d5ac62','#fffedd'),
    'dkkiosk': ('ПРЕСА','#2d6676','#f0eee3'),
    'dkson': ('С О Н Я Х','#efecd7','#924536'),
    'dkmarket': ('ОВОЧІ   •   ФРУКТИ','#306745','#ffefd4'),
    'dklombard': ('Л О М Б А Р Д','#2f8a3c','#ffffff'),
    'dkmobil': ('МОБІЛИ  •  ЗАПЧАСТИНИ','#c4241d','#ffffff'),
    'dkgold': ('ЗОЛОТО  •  ТЕХНІКА  •  КРЕДИТ','#f1efe2','#2f6f3a'),
    'dkmebli': ('МЕБЛІ  1600 м²','#f2d43a','#b8231c'),
    'dkzabava': ('З А Б А В А','#c1272d','#ffd43b'),
    'dkural': ('вул. УРАЛЬСЬКА','#155479','#ffffff'),
    'dktup': ('2    ТУПІК','#1c5263','#fff6da'),
    'dkbam': ('Б А М','#1c5263','#fff6da'),
    'dksoc': ('СОЦМІСТО','#1c5263','#fff6da'),
    'dkvodo': ('ВОДОЛІКАРНЯ','#2a6a86','#f4f7f2'),
    'dknlo': ('Н  Л  О','#1d4fa8','#ffffff'),
    'dkidal': ('ЇДАЛЬНЯ   №5','#1c5263','#fff6da'),
    'dk14s': ('СЕРЕДНЯ ШКОЛА   №14','#195383','#ffe392'),
}

def texture_set():
    rng=np.random.default_rng(1425)
    textures={}
    def noisy(im, n):
        a=np.array(im,dtype=float)
        noise=rng.normal(0,n,(a.shape[0],a.shape[1],1))
        return Image.fromarray(np.clip(a+noise,0,255).astype('uint8'))
    for k,c in COLORS.items():
        size=256 if k in ('dkroad','dkgrass','dkpath','dkpave','dkbrick') else 32
        im=Image.new('RGB',(size,size),c)
        d=ImageDraw.Draw(im)
        if k in ('dkpave','dkpath','dkbrick'):
            w,h=(64,32) if k=='dkbrick' else (32,16) if k=='dkpave' else (128,128)
            for y in range(0,256,h):
                for x in range(-(y//h%2)*(w//2 if k!='dkpath' else 0),256,w):
                    v=int(rng.integers(-11,12))
                    rgb=ImageColor.getrgb(c)
                    d.rectangle([x+1,y+1,x+w-1,y+h-1],fill=tuple(i+v for i in rgb))
                    d.line([x,y,x+w,y],fill=tuple(i-21 for i in rgb))
                    d.line([x,y,x,y+h],fill=tuple(i-21 for i in rgb))
        if k=='dkgrass':
            for _ in range(1700):
                x,y=map(int,rng.integers(0,256,2))
                d.line((x,y,x+2,y-4),fill=('#77843b','#9aa74a','#9ca95a')[_%3],width=2)
        textures[k]=noisy(im, 9 if size>32 else 2.2)
    for i,c in enumerate(FACADES):
        im=Image.new('RGB',(256,256),c)
        d=ImageDraw.Draw(im)
        dark=tuple(int(i*.82) for i in ImageColor.getrgb(c))
        for y in range(0,256,12 if i not in (8,6,4) else 32):
            d.line((0,y,255,y),fill=dark)
            if i not in (8,6,4):
                for x in range((y//12%2)*18,256,36):
                    d.line((x,y,x,y+12),fill=dark)
        trim='#ffedd0' if i!=10 else '#b98d6a'
        for x in [64,192]:
            d.rectangle((x-36,49,x+40,185),fill=dark)
            if i in (8,9,10):
                d.pieslice((x-36,20,x+36,100),180,360,fill=trim)
                d.pieslice((x-28,28,x+28,96),180,360,fill='#283e4d')
            d.rectangle((x-36,55,x+36,177),fill=trim)
            d.rectangle((x-30,60,x+30,170),fill='#253845')
            d.rectangle((x-28,65,x+27,167),fill=['#587283','#577081','#425b6c','#344a53'][(i+x//128)%4])
            d.polygon([(x-28,135),(x+27,102),(x+27,167),(x-28,167)],fill='#354650')
            d.rectangle((x-2,59,x+1,169),fill=trim)
            d.rectangle((x-30,88,x+29,91),fill=trim)
            d.rectangle((x-39,174,x+40,181),fill=trim)
            d.rectangle((x-38,182,x+42,187),fill='#766457')
            if i in [0,1,3,8,10]:
                d.rectangle((x-40,48,x+40,54),fill=trim)
        d.rectangle((0,0,255,6),fill=trim if i in (8,9,10) else dark)
        textures[f'dkfac{i}']=noisy(im,4.6)
    # White brickwork relief on the blank gables of 39 and 45 Dunaiska.
    im=Image.new('RGB',(512,1024),'#d8cfb9')
    d=ImageDraw.Draw(im)
    for j in range(256):
        for i in range(-1,43):
            x=i*12+6*(j%2)
            y=j*4
            relief=False
            if 48<x<262 and 48<y<978:
                dx=abs(x+6-155)/105
                dy=abs((y-48)%132-66)/66
                relief=(int((dx+dy)*8)%3==0 or 1.1<dx+dy<1.88) and j%2==0
            d.rectangle((x,y,x+10,y+2),fill='#897766' if relief else '#e7ddcc')
    d.rectangle((46,47,265,979),outline='#8e827a',width=3)
    d.rectangle((52,53,259,973),outline='#f5ede1',width=3)
    textures['dkend']=noisy(im,5)
    for k,(s,bg,fg) in SIGNS.items():
        im=Image.new('RGB',(512,96),bg)
        dr=ImageDraw.Draw(im)
        dr.rectangle((5,5,506,90),outline=fg,width=2)
        fontfile=Path('C:/Windows/Fonts/ARIALNB.TTF')
        for size in range(56,14,-1):
            f=ImageFont.truetype(str(fontfile) if fontfile.is_file() else 'DejaVuSans-Bold.ttf',size)
            if dr.textlength(s,font=f)<475: break
        dr.text((256,45),s,font=f,anchor='mm',fill=fg)
        textures[k]=im.resize((512,128),Image.Resampling.LANCZOS)
    textures.update(extras())
    textures.update(school_textures())
    textures.update(school19_textures())
    textures.update(weathered_tiles())
    textures.update(corner_textures())
    textures.update(garage_textures())
    textures.update(dunaiska_textures())
    textures.update(church_textures())
    textures.update(stop_textures())
    textures.update(lane_textures())
    textures.update(nik36_textures())
    textures.update(nikyard_textures())
    textures.update(d43_textures())
    textures.update(landmark_textures())
    return textures
