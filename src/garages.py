"""The garage cooperative west of Dunaiska and the corner of the sixth lane.

OSM way 331646295 supplies the L-shaped footprint. Door spacing, condition
and individual gates are reconstructed from the supplied street views.
"""

from math import atan2, cos, dist, pi, sin, tau
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Point, Polygon

from .yard import beam, frame


# The long front runs from x=-375.7 to 0. The short return faces Dunaiska.
ANGLE = atan2(564.87-462.96, 1746.88-1385.28)
LANE = frame(1746.88, 564.87, ANGLE)
RETURN = frame(1746.88, 564.87, ANGLE+pi/2)
SIXTH = frame(1863.02, 249.30, .273)
HOUSES = {
    331638055, 331638065, 331638058, 331638054, 331638064, 331638062,
    614001955, 614001956, 614001957, 614001958, 614001960, 614001961,
    331638074, 331638075, 331638070, 331638060, 331638056, 331638050,
    331638053, 331638049, 331638066, 331638069, 331638059,
}
SIDESTREETS = {324348510,324348511,326453777,326453778,331646294}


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


def _rect(loc,u,v,w,d):
    return [loc(u+i*w/2,v+j*d/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1),(-1,-1))]


def _block(g,loc,u,v,w,d,lo,hi,mat,collision=False):
    pts=_rect(loc,u,v,w,d)
    g.solid(pts,lo,hi,mat)
    if collision:
        g.solids.append([list(p) for p in pts])
        g.obstacles.append(Polygon(pts))


def _local_bounds(p,loc):
    x,y=loc()
    dx,dy=loc(1,0)
    c,s=dx-x,dy-y
    corners=[((a-x)*c+(b-y)*s,(b-y)*c-(a-x)*s) for a,b in p.exterior.coords]
    xs,ys=zip(*corners)
    return min(xs),min(ys),max(xs),max(ys)


def _open_bay(g,x):
    """Garage 76. Retain the original collision line across the threshold."""
    q=frame(*LANE(x,0),ANGLE)
    _block(g,q,0,.08,3.63,.28,2.38,2.81,'dgwhite')
    _block(g,q,0,-.24,3.1,.55,2.39,2.45,'dkbalc')
    g.wall('dgvault',q(-1.54,5.83),q(1.54,5.83),.04,2.72)
    g.ground['dkroad'].append(Polygon(_rect(q,0,2.84,3.32,6.28)))
    g.quad('dgoil',q(-1.53,0,.12),q(1.53,0,.12),q(1.53,5.84,.12),q(-1.53,5.84,.12))
    g.quad('dgoil',q(-1.53,5.84,2.68),q(1.53,5.84,2.68),q(1.53,0,2.68),q(-1.53,0,2.68))
    for side in (-1,1):
        _block(g,q,side*1.65,.08,.35,.28,.03,2.4,'dgwhite')
        a,b=q(side*1.52,.03),q(side*1.52,5.84)
        g.wall('dgvault',*((a,b) if side<0 else (b,a)),.08,2.7,2,1)
        _block(g,q,side*1.38,.15,.15,.21,.12,2.42,'dkwood')
        beam(g,'dkwood',q(side*1.36,.14,1.66),q(side*.88,.14,2.42),.061)
        # Each battered leaf swings past 90 degrees. The left one folds back
        # almost flat, with a discarded wooden pallet propped on its inside.
        leaf=frame(*q(side*1.49,-.055),ANGLE+(-pi+.55 if side<0 else -1.04))
        _block(g,leaf,.744,0,1.49,.075,.13,2.36,'dgleaf',True)
        for z in (.18,1.13,2.29):
            _block(g,leaf,.744,0,1.484,.118,z,z+.046,'dkoxide')
        for u in (.04,1.45):
            _block(g,leaf,u,0,.044,.121,.15,2.34,'dkoxide')
        _block(g,leaf,1.38,0,.2,.18,1.19,1.25,'dkmetal')
        if side<0:
            for u in (.42,1.24):
                beam(g,'dkwood',leaf(u,.24,.1),leaf(u,.115,.94),.063)
            for i in range(6):
                _block(g,leaf,.83,.307-i*.024,1.08,.04,.116+.141*i,.228+.141*i,'dkstone')
    # Back bench, stacked planks, storage racks, paint tins, hanging bulb.
    _block(g,q,0,5.13,2.72,.93,.63,.77,'dkoxide')
    for u in (-1.21,1.21):
        _block(g,q,u,4.79,.13,.13,.12,.64,'dgoil')
    for u in (-.89,-.64,-.46):beam(g,'dkwood',q(u,3.56,.12),q(u-.18,4.21,2.46),.064)
    for v in (1.32,3.83):_block(g,q,.97,v,.052,.052,.12,2.24,'dkoxide')
    for i in range(4):
        z=.35+.48*i
        _block(g,q,1.22,2.56,.57,2.62,z,z+.06,'dkoxide')
        for j in range(4):
            _block(g,q,1.15,1.68+.47*j,.24,.36,z+.06,z+.21+(j+i)%3*.094,
                   ('dkmetal','dkrose','dgoil','dkstone','dkzinc')[(j+3*i)%5])
    beam(g,'dkmetal',q(0,1,2.66),q(0,1,2.31),.013)
    _block(g,q,0,1,.13,.13,2.21,2.35,'dkcream')


def _cooperative(g,p):
    rng=Random(419)
    g.lid(p,2.98,'dkfilth',4.1)
    # The two very long faces get their own complete row of doors and eaves.
    pts=list(p.exterior.coords)
    for a,b in zip(pts,pts[1:]):
        length=dist(a,b)
        if length>374 and a[0]<b[0]:continue
        g.wall('dgwhite',a,b,0,2.98,length/3.7,1)
    for loc,start,length,count in [(LANE,-375.69,375.69,103),(RETURN,0,32.16,9)]:
        w=length/count
        for j in range(count):
            x=start+j*w
            k=rng.choice([0,0,0,1,1,1,2,2,4,5,6,7,9,10])
            if j in (12,35,49,57,64,79,87):k=3
            if j in (23,55,72):k=8
            if j in (78,79,91,92,93):k=6+j%2
            if j in (81,83,99,101):k=4
            if loc is RETURN and j<5: k=(2,2,0,1,2)[j]
            h=2.76+rng.uniform(-.058,.071)
            # The masonry opening casts a shadow over the recessed doors.
            # Junk outside the doors: tyres, cans, an old radiator.
            if hasattr(g,'props') and not (loc is LANE and j==82):
                out=(ANGLE if loc is LANE else ANGLE+pi/2)-pi/2
                g.props.append(['garage',*[round(c,2) for c in loc(x+w/2,-.05)],round(out,3)])
            if loc is LANE and j==82:
                _open_bay(g,x+w/2)
            else:
                g.wall('dgbay'+str(k),loc(x,-.027),loc(x+w,-.027),.018,h)
                if j%5 in (1,3):
                    _block(g,loc,x+w/2,-.133,w-.37,.43,h*.84,h*.84+.058,'dkbalc')
            if loc is LANE and j%4!=1 and j!=102:
                u=.125*(j%8)+.027
                v=1-(1+j//8)/16+.002
                a,y,z=(x+w/2-.188,-.093,2.51) if j==82 else (x+.543,-.044,1.947)
                pts=[(*loc(a+dx,y,z+dz),u+du,v+dv) for dx,dz,du,dv in [
                    (0,0,0,0),(.376,0,.071,0),(.376,.171,.071,.058),(0,.171,0,.058)]]
                g.meshes['dgnums'].extend(((pts[0],pts[1],pts[2]),(pts[0],pts[2],pts[3])))
            _block(g,loc,x+.029,-.041,.084,.11,.02,h,'dgwhite')
            _block(g,loc,x+w/2,-.042,w,.166,h,2.98,'dkraw')
            g.quad('dkfilth',loc(x,.035,h),loc(x+w,.035,h),loc(x+w,-.126,h),loc(x,-.126,h))
            _block(g,loc,x+w/2,-.106,w,.245,2.965,3.068,'dkoxide')
            g.quad('dkfilth',loc(x,.014,2.965),loc(x+w,.014,2.965),loc(x+w,-.229,2.965),loc(x,-.229,2.965))
            if j%4==2:
                _block(g,loc,x+.92,.63,.149,.149,2.98,3.45,'dkzinc')
                _block(g,loc,x+.92,.63,.22,.22,3.452,3.51,'dkmetal')
            if j%3==0:
                _block(g,loc,x+w/2,-.085,.22,.111,1.086,1.127,'dkoxide')
                _block(g,loc,x+w/2,-.115,.083,.071,.991,1.086,'dkmetal')
            if j%5 in (0,3):
                h=rng.uniform(.49,1.26)
                if j!=83:g.trees.append((*loc(x+.08,-.26),h,4))
    # Rough stonework and water stains at the exposed end of the first bay.
    g.wall('dgblock',LANE(-3.64,-.05),LANE(0,-.05),.08,2.8,1.47,1.16)
    g.wall('dgbay2',LANE(-3.43,-.079),LANE(-.21,-.079),.072,2.75)


def _cottage(g,p,key,loc):
    x0,y0,x1,y1=_local_bounds(p,loc)
    # Place the ridge along the eaves' perpendicular, above the mapped walls.
    x=(x0+x1)/2
    half=min((x1-x0)/2,6.5)
    h=3.06+(key%4)*.112
    rise=min(3.09,half*.659)
    coat=('dgblock','dgwhite','dkeroded','dkpale')[key%4]
    trim=('dkgreen','dggate','dkblue','dkwood')[key%4]
    if key in (331638055,830408799):
        trim='dggate'
        coat='dgblock'
    pts=list(p.exterior.coords)
    for a,b in zip(pts,pts[1:]):
        length=dist(a,b)
        g.wall(coat,a,b,.41,h,length/3.1,1)
        g.wall('dkbase',a,b,.0,.41,length/2.86,.17)
        if length<4.5: continue
        f=frame(*a,atan2(b[1]-a[1],b[0]-a[0]))
        n=3 if length>10.1 else 2 if length>6 else 1
        for j in range(n):
            u=(j+1)*length/(n+1)
            _block(g,f,u,-.07,1.18,.175,.89,2.514,'dkivory')
            variant=(key+j)%12
            left=.25*(variant%4)+.002
            bottom=.25*(variant//4)+.002
            window=[(*f(u+du,-.175,z),left+vx,bottom+vy)
                    for du,z,vx,vy in [(-.497,.992,0,0),(.497,.992,.246,0),
                                       (.497,2.407,.246,.246),(-.497,2.407,0,.246)]]
            g.meshes['dkglass'].extend(((window[0],window[1],window[2]),(window[0],window[2],window[3])))
            _block(g,f,u,-.19,.048,.047,.99,2.413,'dkivory')
            _block(g,f,u,-.19,1.08,.05,1.902,1.955,'dkivory')
            _block(g,f,u,-.14,1.289,.266,.848,.931,'dkstone')
    g.lid(p,h,'dkraw')
    # Both gable triangles, contrasting attic hatches and projecting fascia.
    for v,side in [(y0,-1),(y1,1)]:
        a=loc(x+side*half,v,h)
        b=loc(x-side*half,v,h)
        c=loc(x,v,h+rise)
        g.meshes['dgwhite' if key!=331638055 else 'dgblock'].append(
            ((*a,0,0),(*b,half*.68,0),(*c,half*.34,rise/3.05)))
        _block(g,loc,x,v,.896,.166,h+.31,h+rise*.625,trim)
        _block(g,loc,x,v+side*.093,.706,.071,h+.389,h+rise*.57,
               'dggate' if key in (331638055,830408799) else 'dkteal')
        _block(g,loc,x,v,half*2,.2,h-.17,h+.073,'dkstone')
        for s in (-1,1):
            beam(g,trim,loc(x+s*(half+.32),v+side*.368,h-.124),
                 loc(x,v+side*.368,h+rise+.127),.092)
    for s in (-1,1):
        e=x+(half+.37)*s
        ends=[loc(x,y0-.36,h+rise+.09),loc(e,y0-.36,h-.112),
              loc(e,y1+.36,h-.112),loc(x,y1+.36,h+rise+.09)]
        if s<0: ends=ends[::-1]
        # Across the corrugations runs the length of the ridge.
        g.quad('dgslate',ends[1],ends[2],ends[3],ends[0],(y1-y0)/3.58,1.51)
        beam(g,'dkoxide',loc(e,y0-.388,h-.143),loc(e,y1+.388,h-.143),.068)
    beam(g,'dkzinc',loc(x,y0-.463,h+rise+.152),loc(x,y1+.463,h+rise+.152),.108)
    _block(g,loc,x-1.48,y0+.338*(y1-y0),.458,.54,h+rise-1.35,h+rise+.52,'dgblock')
    _block(g,loc,x-1.48,y0+.338*(y1-y0),.571,.63,h+rise+.52,h+rise+.663,'dkmetal')
    g.volumes.append((key,1,h+rise))


def custom_garage(g,b,p):
    key=b['id']
    if key==331646295:
        _cooperative(g,p)
        g.volumes.append((key,1,3.068))
    elif key in SIDESTREETS:
        # The adjoining garage rows are also single storey, despite their
        # large footprint. Each long wall is divided into workshop bays.
        g.lid(p,2.89,'dkfilth',4.12)
        pts=list(p.exterior.coords)
        for a,b in zip(pts,pts[1:]):
            length=dist(a,b)
            mat='dgwhite' if length<17 else 'dgbay'+str(key%3)
            g.wall(mat,a,b,.01,2.89,max(1,round(length/3.66)),1)
            beam(g,'dkoxide',(*a,2.893),(*b,2.893),.082)
        g.volumes.append((key,1,2.89))
    elif key in HOUSES:
        _cottage(g,p,key,RETURN if key in (331638055,331638074,331638075) else LANE)
    elif key in (830408799,830408795,830408792,830408790):
        _cottage(g,p,key,SIXTH)
    elif key in (331638071,614003821,830408798):
        g.lid(p,2.856,'dgslate',3.43)
        pts=list(p.exterior.coords)
        for a,c in zip(pts,pts[1:]):
            g.wall('dgblock',a,c,.01,2.856,dist(a,c)/3,1)
        x0,y0,x1,y1=_local_bounds(p,LANE)
        if key!=830408798:
            g.wall('dgwine',LANE(x1-.29,y1+.11),LANE(x0+.29,y1+.11),.02,2.39)
        g.volumes.append((key,1,2.856))
    else:
        return False
    return True


def _fence(g,loc,x1,x2,y,mat,h=1.52):
    """Fence with a narrow concrete plinth and fence posts at real intervals."""
    width=x2-x1
    if width<.15:
        return
    mid=(x1+x2)/2
    _block(g,loc,mid,y,width,.136,0,.19,'dkfilth',True)
    pitch=2.8 if mat=='dgblock' else 1.69
    for a,b in [(x1,x2),(x2,x1)]:
        edge=y+(.057 if a>b else -.057)
        g.wall(mat,loc(a,edge),loc(b,edge),.164,h,width/pitch,h/2.43 if mat=='dgblock' else 1)
    count=max(1,round(width/2.63))
    for i in range(count+1):
        _block(g,loc,x1+i*width/count,y,.132,.147,0,h+.061,'dkoxide' if mat!='dgblock' else 'dkraw')
    beam(g,'dkoxide' if mat!='dgblock' else 'dkstone',loc(x1,y,h),loc(x2,y,h),.043)


def _pole(g,loc,x,y,tilt=0,lamp=False):
    _block(g,loc,x,y,.247,.25,0,1.27,'dkfilth',True)
    beam(g,'dkstone',loc(x,y,.84),loc(x+tilt,y,7.88),.095)
    beam(g,'dkmetal',loc(x+tilt,y-.498,7.48),loc(x+tilt,y+.498,7.48),.053)
    for d in (-.42,.42):
        _block(g,loc,x+tilt,y+d,.081,.08,7.49,7.652,'dkivory')
    if lamp:
        side=1 if y < -2 else -1
        beam(g,'dkoxide',loc(x+tilt,y,6.492),loc(x+tilt,y+side*1.07,6.827),.035)
        _block(g,loc,x+tilt,y+side*1.156,.264,.498,6.764,6.899,'dkzinc')
        _block(g,loc,x+tilt,y+side*1.156,.234,.435,6.713,6.762,'dklamp')
    return x+tilt,y


def _wires(g,loc,a,b,sag=.58):
    for d in (-.42,.42):
        prev=loc(a[0],a[1]+d,7.612)
        for i in range(1,7):
            t=i/6
            p=loc(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t+d,7.612-4*sag*t*(1-t))
            beam(g,'dkmetal',prev,p,.009)
            prev=p


def _pit(g,loc,x,y,r,rng):
    # Ragged asphalt lip, darker broken edge and exposed gravel. These are
    # very thin decals at road level, deliberately absent from the walkmesh.
    ring=[]
    for i in range(13):
        theta=tau*i/13
        radius=r*rng.uniform(.62,1.24)
        ring.append((radius*cos(theta),radius*.72*sin(theta)))
    for scale,z,mat in ((1.0,.105,'dgchip'),(.925,.109,'dgravel')):
        for a,b in zip(ring,ring[1:]+ring[:1]):
            g.meshes[mat].append(tuple((*loc(x+u*scale,y+v*scale,z),.5+u*.45,.5+v*.45)
                                       for u,v in ((0,0),a,b)))


def _sixth_corner(g):
    """Green steel gate and adjoining wine-red garage at the former Hlinky cut."""
    f=SIXTH
    _block(g,f,-10.45,10.73,4.17,6.74,.012,2.836,'dgblock',True)
    _block(g,f,-10.45,10.71,4.49,7.13,2.828,2.952,'dgslate')
    _block(g,f,-10.49,7.311,2.978,.154,.064,2.594,'dgwine')
    _block(g,f,-10.49,7.229,.053,.03,.08,2.58,'dkoxide')
    for x in (-11.92,-9.07):
        for z in (.42,2.173):_block(g,f,x,7.211,.083,.047,z,z+.166,'dkzinc')
    for j in range(29):
        x=-12.661+j*.156
        beam(g,'dgslate',f(x,7.12,2.953),f(x,14.23,2.953),.024)
    _fence(g,f,-35,-17.79,7.68,'dgblock',1.674)
    _fence(g,f,-17.79,-14.24,7.68,'dggate',1.698)
    _fence(g,f,-14.24,-12.54,7.68,'dgblock',1.584)
    for x in (-17.85,-14.24,-13.52):
        _block(g,f,x,7.68,.342,.371,0,1.933,'dgblock')
        _block(g,f,x,7.68,.441,.468,1.933,2.026,'dkivory')
    # Scrolled ironwork above the gate.
    for k in range(7):
        x=-17.426+k*.47
        steps=[f(x+.228*cos(j*pi/6),7.66,1.68+.254*sin(j*pi/6))for j in range(7)]
        for a,b in zip(steps,steps[1:]): beam(g,'dkmetal',a,b,.011)
    _block(g,f,-16.03,7.605,.05,.052,.076,1.96,'dkmetal')
    for x in (-10.45,-16.02):
        g.lid(Polygon(_rect(f,x,5.929,3.16,3.44)),.093,'dkfilth',2.71)
    _fence(g,f,-34,-7.05,-7.18,'dgwood',1.237)
    p=_pole(g,f,-20.68,6.09,.083,True)
    for b in [(-41.1,6.03),(-7.23,-6.12)]:
        _wires(g,f,p,_pole(g,f,*b),.444)
    for x,y,h,k in [(-13.26,6.29,1.13,4),(-18.57,6.87,2.69,1),
                    (-20.73,6.68,4.44,4),(-21.65,9.82,7.21,1),(-24,8.54,8.22,4),
                    (-25,6.59,3.06,1),(-29,8.81,10.25,4),(-20.7,13.38,9.12,0),
                    (-18.72,-7.58,8.07,1),(-25,-8.41,11.61,4)]:
        g.trees.append((*f(x,y),h,k))


def _verges(g):
    f=LANE
    rng=Random(746)
    # Keep the garage drive between the mature fruit trees open for the truck.
    g.ground['dkpave'].append(Polygon(_rect(f,-27,-11.23,6.08,7.69)))
    for x,y,h in [(-.84,-8.46,4.91),(-6.21,-9.16,6.52),(-9.4,-9.65,4.4),
                  (-16.64,-9.31,7.17),(-34.45,-8.96,6.8),(-38.14,-10.02,4.8),
                  (-46.27,-8.51,7.5),(-49.85,-9.64,7.14),(-55.03,-9,6.5),
                  (-62.36,-9.28,8.26),(-71.9,-8.69,6.25),(-79.8,-8.41,5.12),
                  (-83.6,-8.87,5.85),(-113,-9.09,5.83),(-145.3,-9.14,4.36)]:
        g.trees.append((*f(x,y),h,rng.choice((0,1,4,5))))
    for a,b in [(-15,-11),(-39,-31),(-57,-42),(-70,-61),(-86,-73),(-106,-99),(-154,-144)]:
        for i in range(b-a):
            g.trees.append((*f(a+i,rng.uniform(-9.78,-8.42)),rng.uniform(1.34,3.03),
                            rng.choice((0,1,4,4,5))))
    # Clipped hedge approaching the second side street. Leave the school
    # driveway and its return fence to the separate school model.
    for i in range(57):
        x=-273.45+.683*i
        g.trees.append((*f(x,-8.49+rng.uniform(-.11,.11)),rng.uniform(1.32,1.58),5))
    for i in range(106):
        x=rng.uniform(-219,-175)
        y=rng.uniform(-9.82,-8.37)
        h=rng.uniform(.4,1.02)
        if i%3==0:g.trees.append((*f(x,y),h*.88,4))
        g.flora.append(('weed_tall' if h>.7 else 'bed_flower',*f(x,y),0.,rng.uniform(0,tau),h/(.45 if h>.7 else .3)))


def garages(g):
    """Install the lane furnishings after roads() and before tree scatter."""
    rng=Random(331646295)
    f=LANE
    strip=Polygon(_rect(f,-182.35,-3.81,391.7,14.74))
    # The garage lane is unmarked. Keep lines, armatures and crossings at
    # Dunaiska itself. Each lateral road stays open between fence sections.
    g.ground['dkline']=[p for p in g.ground['dkline'] if not strip.contains(p.centroid)]
    g.poles=[pole for pole in g.poles if pole[3]=='rail' or not strip.contains(Point(pole[:2]))]
    g.obstacles.append(Polygon(_rect(f,-145,-7,325,16)))
    g.ground['dkroad'].append(Polygon(_rect(f,-187,-3.51,377,9.06)))
    # Overlay segments are short, keeping the texture coordinates local for
    # both the 10 m Aurora batches and the full-size WebGL companion.
    for x in range(-375,1,15):
        b=min(x+15,1.25)
        g.quad('dglane',f(x,-8.01,.096),f(b,-8.01,.096),f(b,.93,.096),f(x,.93,.096),
               (b-x)/7.41,1.163)
    for _ in range(63):
        _pit(g,f,rng.uniform(-363,-1.25),rng.uniform(-7.15,-.78),rng.uniform(.09,.346),rng)
    for _ in range(7):
        _pit(g,f,rng.uniform(-108,-84),rng.uniform(-7.16,-.66),rng.uniform(.109,.256),rng)
    _verges(g)
    # Scatter outside both openings of the cooperative, never over the rails.
    for u in (6.53,10.49,14.16,18.14):
        for off in (-.77,.77):
            g.lid(Polygon(_rect(RETURN,u+off,-7.34,.427,14.63)),.07,'dkfilth',2.536)

    for i,(a,b,depth) in enumerate([
        (-272,-244,-11.08),(-244,-212,-11.21),(-212,-184,-10.73),(-184,-160,-11.15),
        (-160,-137,-11.07),(-121,-91,-11.75),(-91,-65,-11.21),(-65,-45,-11.08),
        (-45,-30.16,-11.68),(-23.85,-4,-11.47),(-4,16.58,-11.53),
    ]):
        mat=('dgwood','dggate','dgblock','dkplinth')[i%4]
        height=(1.12,1.455,1.334,1.56)[i%4]
        gate=a+4.26
        if hasattr(g,'props'):
            g.props.append(['gate',*[round(c,2) for c in f(gate+2.6,depth)],round(ANGLE+pi/2,3)])
        _fence(g,f,a,gate-1.72,depth,mat,height)
        _fence(g,f,gate-1.72,gate+1.72,depth,'dggate' if i%2 else 'dgwine',1.68)
        _fence(g,f,gate+1.72,b,depth,mat,height)
        g.lid(Polygon(_rect(f,gate,(depth-7.934)/2,3.416,-depth-7.934)),.066,'dkfilth',2.2)
        for x in (a+1.98,b-1.9):
            g.trees.append((*f(x,depth-.95),rng.uniform(4.29,7.53),rng.choice((1,4,4))))
        for _ in range(4):
            x=rng.uniform(gate+1.82,b-.83)
            g.trees.append((*f(x,depth+rng.uniform(.42,1.17)),rng.uniform(.76,2.8),rng.choice((0,1,4))))
    for j in range(59):
        g.trees.append((*f(-369+j*6.09,rng.uniform(7.92,12.52)),rng.uniform(8.26,13.62),
                        rng.choice((1,1,4,4,0))))
    # A mature windbreak along the north shoulder extends around the return.
    # Vary the row depth so adjacent crowns meet at different heights.
    for j in range(19):
        x=-10.63-j*2.26
        g.trees.append((*f(x,8.76+rng.random()*8.01),rng.uniform(9.05,15.14),
                        rng.choice((1,1,4,4,0))))
    for j in range(18):
        g.trees.append((*f(-9.65-rng.random()*6.1,12.33+2.69*j),rng.uniform(8.34,15.73),
                        rng.choice((1,1,4,0))))
    for j in range(11):
        g.trees.append((*f(-6.85+1.14*j,34.75+rng.random()*9.29),rng.uniform(6.4,11.82),4))
    for x,y,h in [(3.66,31.71,10.23),(8.31,30.06,8.47),(7.41,26.04,10.93),
                  (8.26,28.73,3.17),(10.53,27.56,2.83),(7.34,22.31,2.6),
                  (2.26,23.63,5.27),(1.92,16.41,2.34),(2.21,15.12,1.75),
                  (-3.82,-9.74,7.15),(-5.89,-10.59,5.81),(-8.66,-12.5,10.01),
                  (-1.83,-14.45,6.44),(-6.75,-16.99,9.49),(-6.67,-23.63,10.83),
                  (4.14,-28.85,10.27),(6.11,-31.04,7.26),(10.33,-30.5,8.64),
                  (13.61,-31.69,9.74),(16.8,-29.44,8.15),(17.19,-27.52,9.07),
                  (17.38,-32.99,10.42),(17.61,-40.32,7.29),(17.32,-45.96,9.29),
                  (1.63,-12.79,4.06),(15.71,-12.92,2.27),(17.12,-16.5,1.85)]:
        g.trees.append((*f(x,y),h,rng.choice((1,4,4,0))))
    for x,y,h,c in [(7,26.7,11.1,1),(4.6,22.7,8.9,4),(4,17.4,1.54,4),
                    (6,3.8,1.15,1),(9.25,-10.6,2.41,4),(14.63,-10.35,1.98,1),
                    (1.78,-10.1,4.71,4),(-87.93,-10.14,3.54,4),(-108,-12.45,2.7,4)]:
        g.trees.append((*f(x,y),h,c))
    # Cable drops and occasional poorly aligned concrete poles.
    first=_pole(g,f,12.56,6.04,.127)
    second=_pole(g,f,17.28,-11.71,-.02)
    _wires(g,f,first,second,.67)
    prev=second
    for i,x in enumerate((1.66,-30.71,-59.51,-87.21,-118.17,-138.88,-168.4,
                          -196.85,-232.37,-263.31)):
        left=_pole(g,f,x,-9.254,rng.uniform(-.511,.232),i%3==1)
        _wires(g,f,prev,left,rng.uniform(.395,.81))
        if i%2==1:
            right=_pole(g,f,x+3.026,-.347,-.042)
            _wires(g,f,left,right,.371)
        prev=left
    _sixth_corner(g)
