"""CC0 game materials and hand-built atlas for varied window assemblies."""
from pathlib import Path
import hashlib
import json
import math
import random
from PIL import Image, ImageDraw
from .district import ROOT

LIBRARY=ROOT/'data/surfaces'
SOURCES={
    'dkmason':'whitewashed_brick', 'dkrusset':'brick_wall_09',
    'dkroad':'asphalt_02', 'dkpath':'concrete_pavement_02',
    'dkgrass':'leafy_grass', 'dkraw':'grey_plaster_02',
    'dkpatina':'painted_concrete','dkribs':'corrugated_iron_02',
    'dkcreamtiles':'long_white_tiles','dkfaded':'blue_plaster_weathered',
    'dkstucco':'white_stucco','dkbase':'concrete_floor_worn_001',
    'dkfilth':'dirty_concrete','dkrubble':'rubble','dkrust':'rusty_painted_metal',
    'dkflaked':'weathered_peeling_timber','dkoxide':'rusty_metal_02','dkshutter':'rusted_shutter',
    'dkbroken':'damaged_plaster','dkeroded':'rough_plaster_brick_04','dkcourt':'asphalt_03',
    'dkearth':'brown_mud_leaves_01'
}

def source_files():
    meta=json.loads((LIBRARY/'origin.json').read_text())
    assert set(SOURCES.values())==set(meta)
    for key,slug in SOURCES.items():
        f=LIBRARY/(slug+'.jpg')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=meta[slug]['sha256']:
            raise ValueError(f"Material checksum mismatch: {slug}")
        yield key,f

def credits():
    lines=['Ukraine Run    /    Poly Haven materials','',
           'Source assets under Creative Commons Zero 1.0 Universal',
           'https://polyhaven.com/license','https://creativecommons.org/publicdomain/zero/1.0/','']
    for key,path in source_files():
        lines.append(f'{key:16s} https://polyhaven.com/a/{path.stem}')
    return '\n'.join(lines)+'\n'

def glazing():
    # 16 independent tiles. Light falls from outside into the window recess.
    rng=random.Random(1245)
    a=Image.new('RGB',(1024,1024),'#3d464a')
    for k in range(16):
        tile=Image.new('RGB',(256,256),'#544e43')
        d=ImageDraw.Draw(tile)
        trim=['#e3e1d5','#ddd7c8','#f1efe2','#b3a48b','#694b38','#ddd6c5','#e6e3d8','#c4c1ac',
              '#e0dfd7','#e8e6dd','#e9e4d4','#9f825e','#caccc9','#745c45','#445660','#e3e3d9'][k]
        d.rectangle((1,0,255,254),fill='#bdb6a6')
        d.rectangle((4,3,251,248),fill='#48453f')
        d.rectangle((7,8,248,246),fill=trim)
        d.line((8,8,248,8),fill='#fffaeb',width=2)
        panes=([14,92,242],[14,117,242],[14,89,170,242],[14,71,185,242])[k%4]
        if k>=12:panes=[11,68,127,187,245]
        for j,(x,x1) in enumerate(zip(panes,panes[1:])):
            l,r=x+1,x1-5
            t,b=16,236
            d.rectangle((l-2,t-3,r+1,b+2),fill='#343432')
            c=rng.randrange(-19,15)
            for y in range(t,b+1):
                h=(b-y)/(b-t)
                d.line((l,y,r,y),fill=(int(42+33*h+c),int(54+44*h+c),int(66+56*h+c)))
            # Reflected silhouettes and light on the glazing.
            for xx in range(l,r+1,9):
                top=int(134+22*math.sin(.042*xx+k)+rng.randrange(-8,7))
                d.rectangle((xx,top,min(xx+8,r),b),fill=(37+c,49+c,55+c))
            if k in (1,6,8,12,15) or (k+j)%6==0:
                end=r if k in (6,12) else int(l+(r-l)*.52)
                for xx in range(l,end+1):
                    u=math.sin(xx*.42)
                    d.line((xx,t+4,xx,b-4),fill=(round(148+19*u),round(153+17*u),round(151+21*u)))
            if k in (3,9,10,14) and j!=0:
                end_y=80+(k*30+j*21)%115
                d.rectangle((l,t+1,r,end_y),fill='#b1ada2')
                for y in range(t+4,end_y,5):d.line((l,y,r,y),fill='#838888')
            if k in (2,4,5,7,13,15) and j==0:
                d.rectangle((l,t,r,66),fill='#1c2629')
                d.rectangle((l,66,r,73),fill=trim)
                d.line((l,74,r,74),fill='#393733',width=2)
            if k in (0,5,6,13) and j==1:
                d.rectangle((l+4,214,l+24,234),fill='#8c5941')
                for q in range(17):
                    xx=rng.randint(l,min(l+32,r)); y=rng.randint(194,218)
                    d.ellipse((xx,y,xx+6,y+8),fill='#3b5839')
            if k in (7,13):d.rectangle((l,190,r,209),fill='#784e40')
            d.line((l,t,l,b),fill='#272f32',width=3)
            d.line((l,t,r,t),fill='#343c40',width=4)
            d.line((l,b-1,r,b-1),fill='#a1a4a0',width=2)
        d.rectangle((1,245,254,251),fill='#e5ddc9')
        d.rectangle((1,252,254,255),fill='#6b685e')
        a.paste(tile,(k%4*256,k//4*256))
    return a

def extras():
    maps={key:Image.open(file) for key,file in source_files()}
    maps['dkglass']=glazing()
    for key,base in [('dkrosepanel',(198,165,164)),('dkyeltile',(208,202,178)),
                     ('dkbasetile',(105,65,56))]:
        t=Image.new('RGB',(512,512))
        d=ImageDraw.Draw(t)
        rng=random.Random(300)
        for y in range(0,512,16):
            for x in range(0,512,16):
                n=rng.randint(-10,10)
                d.rectangle((x,y,x+16,y+16),fill=tuple(v+n-30 for v in base))
                d.rectangle((x+1,y+1,x+15,y+15),fill=tuple(v+n for v in base))
        maps[key]=t
    ac=Image.new('RGB',(256,180),'#d6d4c9')
    d=ImageDraw.Draw(ac)
    d.ellipse((14,12,167,165),fill='#565b5c')
    for i in range(4,76,5):d.ellipse((91-i,89-i,91+i,89+i),outline='#c5c7c4',width=2)
    for i in range(0,360,30):
        a=math.radians(i)
        d.line((91,89,91+74*math.cos(a),89+74*math.sin(a)),fill='#d4d2ca',width=2)
    d.ellipse((79,77,103,101),fill='#dadad8')
    d.rectangle((189,25,239,37),fill='#527392')
    for i in range(48,147,7):d.line((187,i,240,i),fill='#bdbbad',width=2)
    maps['dkunit']=ac.resize((256,128))
    return maps
