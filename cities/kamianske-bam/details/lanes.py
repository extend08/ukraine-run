"""The lanes opposite School 19. Infill plots are estimates from the street views."""
from math import sin, pi, dist
from random import Random

from PIL import Image, ImageDraw
from shapely import Polygon

from src.kit import (beam, frame, block as _block, cottage as _cottage, local_rect as _rect,
                     plank_fence as _fence)
from src.wear import font


A = .276
P = frame(1359.95, 334.33, A)       # Podolska × Volzka
Q = frame(1477.72, 485.63, A)       # Nevska × second lane
WEST = frame(*P(-9.26, 0), A+pi/2)


def lane_textures():
    out = {}
    children = Image.new('RGB', (256,256), '#faf9e9')
    d = ImageDraw.Draw(children)
    d.polygon([(128,0),(256,256),(0,256)], '#bb2928')
    d.polygon([(128,42),(224,232),(32,232)], '#fffef0')
    for x,y,s in [(143,102,1),(90,133,.77)]:
        def at(u,v):return (x+u*s,y+v*s)
        ink='#21252b'
        d.ellipse((at(-11,-11),at(11,11)),ink)
        for line,w in [([(4,14),(19,58)],20),([(-21,57),(-11,26),(7,25),(30,39),(45,31)],10),
                       ([(17,56),(43,72),(40,111)],14),([(16,54),(2,83),(-25,103)],13)]:
            d.line([at(*p) for p in line],ink,max(1,int(w*s)),joint='curve')
    out['dlkids']=children
    arrow=Image.new('RGB',(128,128),'#235491')
    d=ImageDraw.Draw(arrow)
    d.rectangle([1,1,126,126],outline='#e8ebec',width=4)
    d.polygon([(47,111),(47,53),(29,53),(64,16),(99,53),(81,53),(81,111)],'#f9f6ed')
    out['dlstraight']=arrow
    # Aged cast panels with pressed ribs, exposed aggregate and a dirty foot.
    rng=Random(536)
    tile=Image.new('RGB',(256,192),'#adaea8')
    d=ImageDraw.Draw(tile)
    for y in range(192):
        tone=178-int(48*(y/192)**4)+rng.randint(-5,5)
        d.line((0,y,255,y),(tone+2,tone,tone-7))
    for y in [0,28,56,84,168]:
        d.line((0,y,255,y),'#777771',3)
        d.line((0,y+2,255,y+2),'#d4d0bd',3)
    for i in range(4100):
        x,y=rng.randrange(256),rng.randrange(192)
        v=175-int(48*(y/192)**4)+rng.randrange(-41,42)
        d.line((x,y,x+rng.randrange(4),y),(v,v-1,v-6))
    out['dlslabs']=tile
    for name,title in [('dlstreet','ПОДІЛЬСЬКА'),('dlname','НЕВСЬКА')]:
        img=Image.new('RGB',(256,64),'#285478')
        d=ImageDraw.Draw(img)
        d.rectangle([3,3,252,60],outline='#eeece8',width=2)
        d.text((128,31),title,font=font(37),anchor='mm',fill='#eeece8')
        out[name]=img
    return out


def custom_lane(g,b,p):
    key=b['id']
    if key==946531435:
        # A small rear extension is offset from the main clay-plastered gable.
        f=frame(*P(-15.88,-17.25),A)
        main=Polygon(_rect(f,0,0,13.36,12.2))
        _cottage(g,main,key,f)
        _block(g,f,0,6.13,.86,.2,3.37,5.36,'dkteal')
        for side in (-1,1):
            x=side*1.21
            _block(g,f,x,6.13,.61,.18,3.91,4.81,'dkteal')
            _block(g,f,x,6.23,.47,.027,3.99,4.73,'dkdark')
            _block(g,f,x,6.25,.038,.03,3.99,4.73,'dkmint')
            _block(g,f,x,6.25,.49,.03,4.49,4.53,'dkmint')
        _block(g,f,0,6.44,2.12,.81,3.19,3.34,'dkoxide')
        for z in (3.53,3.91):beam(g,'dkmetal',f(-1,6.83,z),f(1,6.83,z),.023)
        for j in range(7):beam(g,'dkmetal',f(j/3-1,6.83,3.29),f(j/3-1,6.83,3.92),.021)
        beam(g,'dkmetal',f(-.32,0,6.25),f(-.32,0,7.98),.023)
        for h in (7.66,7.92):beam(g,'dkmetal',f(-.82,0,h),f(.18,0,h),.014)
    elif key==946237613:
        # The near white cottage presents the long corrugated roof to Volzka.
        _cottage(g,p,key,frame(*p.centroid.coords[0],A+pi/2))
    elif key in (946531436,946531437,1450792033,1450792034):
        _cottage(g,p,key,frame(*p.centroid.coords[0],A))
    else:
        return False
    return True


def children_sign(g,base,turn,arrow=False):
    f=frame(*base,turn)
    if arrow:
        _block(g,f,0,0,.214,.214,0,9.45,'dkfilth')
        for z in (7.49,8.14,8.71):
            beam(g,'dkmetal',f(-.79,0,z),f(.79,0,z),.039)
            for x in (-.73,-.38,.38,.73):
                _block(g,f,x,0,.071,.063,z,z+.157,'dkbalc')
        _block(g,f,0,-.13,.763,.071,2.4,3.157,'dkzinc')
        g.wall('dlstraight',f(-.375,-.174),f(.375,-.174),2.41,3.15)
        h=3.21
    else:
        _block(g,f,0,0,.117,.133,0,3.32,'dkraw')
        h=2.22
    _block(g,f,0,0,.225 if arrow else .134,.23 if arrow else .15,0,.91,'dkbalc')
    for z in (h+.2,h+.52):
        _block(g,f,0,0,.247,.287,z,z+.052,'dkzinc')
    pts=((-.532,h,0,0),(.532,h,1,0),(0,h+.933,.5,1))
    for mat,y,order in [('dlkids',-.166,pts),('dkzinc',-.155,pts[::-1])]:
        g.meshes[mat].append(tuple((*f(x,y,z),u,v) for x,z,u,v in order))


def corner(g):
    # The squat silicate-brick outbuilding closes one gap in the school fence.
    wall=_rect(Q,-14.5,-13,7,6)
    g.solids.append(wall)
    for a,b in zip(wall,wall[1:]):
        g.wall('dgwhite',a,b,.31,3.43,dist(a,b)/3.1,1.22)
        g.wall('dkwornbase',a,b,0,.31,dist(a,b)/2.8,.17)
    _block(g,Q,-14.5,-13,7.05,6.05,3.43,3.54,'dkbase')
    _block(g,Q,-14.5,-13,6.85,5.85,3.54,3.57,'dkfilth')
    _block(g,Q,-14.12,-13,.39,.63,3.54,3.92,'dkraw')
    _block(g,Q,-14.12,-13,.48,.72,3.92,4,'dkoxide')
    _block(g,Q,-10.99,-14.13,.074,1.33,.12,2.43,'dgwine')
    _block(g,Q,-10.94,-14.43,.06,.08,.94,1.22,'dkmetal')
    _block(g,Q,-10.9,-14.08,.39,1.59,2.44,2.54,'dkoxide')
    g.wall('dlname',Q(-12.03,-9.975),Q(-13.21,-9.975),2.08,2.37)
    for x,y,h in [(-10,-8.9,13.1),(-16.8,-8.65,11.82)]:
        g.trees.append((*Q(x,y),h,7))
    children_sign(g,Q(-9.44,-8.66),A+pi*.84)
    rng=Random(41)
    for i in range(13):
        g.trees.append((*Q(-9.2+rng.random(),-11.3-i*1.45),rng.uniform(.55,1.38),rng.choice((0,1,4))))
    # The hedge along Nevska turns down the opposite side of the lane.
    hedge=frame(*Q(8.1,0),A-pi/2)
    for a,b in [(10.4,23.2),(27.1,40.2)]:
        _fence(g,hedge,a,b,0,'dgwood',1.39)
        for i in range(18):
            g.trees.append((*hedge(a+.73*i,-.54),rng.uniform(1.38,2.13),rng.choice((4,5,5))))
    for i in (13.5,34.52):g.trees.append((*hedge(i,-.86),6.72,0))


def lane_wall(g,f,start,end,h):
    n=max(1,round((end-start)/2.69))
    _block(g,f,(start+end)/2,0,end-start,.14,0,.21,'dkfilth',True)
    for i in range(n+1):
        u=start+i*(end-start)/n
        _block(g,f,u,0,.145,.215,.02,h+.047,'dkraw')
        if not i:continue
        a=u-(end-start)/n
        g.wall('dlslabs',f(a,-.063),f(u,-.063),.175,h)
        g.wall('dlslabs',f(u,.063),f(a,.063),.175,h)
    beam(g,'dkbase',f(start,0,h),f(end,0,h),.055)


def creeper(g,f,u,rng):
    # Thin winding stems and folded leaves hang over the top course.
    x=u
    for j in range(9):
        y=.31+j*.193
        p=x+rng.uniform(-.19,.19)
        beam(g,'dkwood',f(x,-.116,y),f(p,-.12,y+.2),.012)
        for k in range(7):
            xx=x+rng.uniform(-.18,.18)*(.61+j*.096)
            z=y+rng.uniform(-.174,.193)
            t=-rng.uniform(.12,.24)
            r=rng.uniform(.06,.132)
            g.quad('dkleaf'+str(rng.choice((0,4,5,5,1))),f(xx,t,z-r),f(xx+r,t,z),
                   f(xx,t-.029,z+r*.7),f(xx-r,t-.034,z+.019))
        x=p


def lanes(g):
    rng=Random(135995)
    corner(g)
    children_sign(g,P(13.09,-6.81),A-pi*.688,True)
    # Private plots west of Podolska. Ridge direction varies from yard to yard.
    g.obstacles.append(Polygon(_rect(P,-18,57.5,21,101)))
    for i,(x,y,w,d,r) in enumerate([(-19.1,16,10.6,11.3,0),(-17.5,36,8.54,10,1),
            (-17.6,58.61,9.87,12.4,0),(-19.5,78.86,9,13.31,1),(-17.8,97,9.3,12.6,0)]):
        f=frame(*P(x,y),A+r*pi/2)
        pts=_rect(f,0,0,w,d)
        g.solids.append(pts)
        _cottage(g,Polygon(pts),-481-i,f)
        _block(g,P,-26.6,y-4.4,4.35,6.23,.02,2.62,'dgblock',True)
        _block(g,P,-26.6,y-4.4,4.79,6.61,2.62,2.76,'dgslate')
    for i,(a,b,gate) in enumerate([(8.8,27.7,24.8),(27.7,47.7,32.9),(47.7,68.3,52.5),
                                   (68.3,88.5,81.2),(88.5,107.3,92.3)]):
        for u,v in [(a,gate-1.77),(gate+1.77,b)]:
            lane_wall(g,WEST,u,v,1.52+(i%3)*.148)
        _fence(g,WEST,gate-1.77,gate+1.77,0,['dggate','dgwood','dkribs','dkpatina','dgwine'][i],1.84)
        _block(g,WEST,gate,-1.87,3.63,3.65,.012,.074,'dkfilth')
        for j in range(13):
            u=rng.uniform(a,b)
            if abs(u-gate)<2.03:continue
            g.trees.append((*WEST(u,-rng.uniform(.32,1.13)),rng.uniform(.57,2.11),rng.choice((0,1,4,5))))
        for u in [a+1.28,b-1.28]:
            if abs(u-gate)>1.97:creeper(g,WEST,u,rng)
        g.trees.append((*WEST(a+2.21,1.41),rng.uniform(6.12,9.6),rng.choice((0,1,4))))
    # Open lattice cap on the low fence at the Volzka bend.
    for j in range(13):
        u=8.8+j*.59
        for side in (-1,1):
            beam(g,'dkbalc',WEST(u,-.04,1.67+side*.134),WEST(u+.59,-.04,1.67-side*.134),.03)
    beam(g,'dkbalc',WEST(8.8,-.04,1.82),WEST(16.47,-.04,1.82),.033)
    g.wall('dlstreet',WEST(17,-.124),WEST(18.25,-.124),1.08,1.39)
    south=frame(*P(-9.26,8.82),A)
    lane_wall(g,south,-27.6,0,1.62)
    # Continuation of Podolska between houses on the far side of Volzka.
    for side in (-1,1):
        f=frame(*P(2.66+side*8.12,-9.1),A-pi/2)
        for i in range(3):
            q=i*18.61
            _fence(g,f,q,q+5.83,0,'dgblock',1.48)
            _fence(g,f,q+5.83,q+9.17,0,'dggate',1.61)
            _fence(g,f,q+9.17,q+18.61,0,'dkribs',1.52)
            for j in range(7):
                g.trees.append((*f(q+10.1+1.08*j,rng.uniform(-.8,.7)),rng.uniform(1.5,4.1),rng.choice((1,4,5))))
            g.trees.append((*f(q+1.72,-side*1.26),rng.uniform(4.6,7.71),4))
    lane_wall(g,frame(*P(-5.46,-8.73),A+pi),0,34,1.62)
    for u in [-6.47,-10.1,-17.3,-22.6]:
        g.trees.append((*P(u,-7.39),rng.uniform(3.54,6.8),rng.choice((0,4,5))))
    # Old service line on the residential verge. Keep the track unobstructed.
    last=None
    for y in [9.61,36.91,68.14,101.11]:
        f=WEST
        _block(g,f,y,-2.04,.21,.21,0,8.33,'dkfilth')
        _block(g,f,y,-2.04,.218,.219,0,1.05,'dkbalc')
        for z in [7.11,7.74]:
            beam(g,'dkmetal',f(y,-2.63,z),f(y,-1.45,z),.033)
            if last is not None:
                for offset in [-2.52,-1.56]:
                    def wire(t):return f(last+t*(y-last),offset,z+.08-.54*sin(t*pi))
                    for j in range(5):beam(g,'dkmetal',wire(j/5),wire((j+1)/5),.012)
        last=y
