"""Regenerate the original, UE-only street dressing layer.

Coordinates are EN metres. Street fixtures stay outside the playable road
network, and thin details follow the heights used by src/scene.py.
Run with python -B tools/unreal/street_detail.py after exporting world.json.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import pairwise
import json
from math import atan2, cos, dist, hypot, pi, radians, sin, tau
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Point, Polygon, STRtree

from export_world import DEFAULT_OUTPUT as DATA, HEADER, SECTION, VERTEX, encode


W = (255, 255, 255)
IRON = (52, 61, 61)
RUST = (115, 73, 48)
SILVER = (166, 170, 163)
TIRE = (39, 39, 38)
PINE = (51, 102, 87)
PAPER = (229, 217, 188)
BLUE = (46, 101, 149)
RED = (170, 59, 37)
GOLD = (227, 152, 45)
MESH = DATA / "Models/street_detail.dmesh"
atlas = DATA / "Textures/detail_print.jpg"


def artwork():
    """Original visual language for municipal plates, cast iron and shop notices."""
    img = Image.new('RGB', (1024, 1024), '#decfa6')
    rng = Random(4391)
    font = Path('C:/Windows/Fonts/arialbd.ttf')
    for n in range(4):
        t = Image.new('RGB', (512, 512), ['#615b53', '#e3dbc4', '#213831', '#dcceac'][n])
        d = ImageDraw.Draw(t)

        def title(x, y, s, size, colour):
            face = ImageFont.truetype(str(font) if font.exists() else 'DejaVuSans-Bold.ttf', size)
            d.text((x, y), s, font=face, anchor='mm', fill=colour)

        if not n:
            for r in (253, 242, 223, 184, 145, 104):
                for ofs, col, w in [(3, '#362e27', 8), (0, '#948978', 6), (-2, '#6b6257', 3)]:
                    d.ellipse((256-r, 256-r+ofs, 256+r, 256+r+ofs), outline=col, width=w)
            for j in range(24):
                a = j*tau/24
                for r in [112, 152, 192]:
                    x, y = 256+r*cos(a), 256+r*sin(a)
                    for ofs, col in [(3, '#36332f'), (0, '#87786a')]:
                        d.line((x, y+ofs, x+19*cos(a+.4), y+19*sin(a+.4)+ofs), fill=col, width=6)
            title(256, 263, 'К', 148, '#302d29')
            title(256, 258, 'К', 148, '#998b7b')
            for x in (41, 470):
                d.ellipse((x-8, 241, x+8, 270), fill='#302d28')
        if n == 1:
            d.rectangle((0, 0, 511, 91), fill='#225781')
            title(256, 47, 'ОГОЛОШЕННЯ', 52, '#f9f7eb')
            for j, label in enumerate(['КВІТИ', 'ШИЮ', 'ВІКНА', 'ВІДДАМ', 'РЕМОНТ', 'КАВА', 'ГАРАЖ', 'КУПЛЮ', 'ДВЕРІ']):
                x, y = 14+163*(j%3)+rng.randrange(7), 99+133*(j//3)+rng.randrange(7)
                d.rectangle((x-2, y+3, x+151, y+123), fill='#7f796c')
                d.rectangle((x, y, x+150, y+117), fill=rng.choice(['#e8bd65', '#eddcce', '#c6d9d7', '#f8f4e9']))
                title(x+74, y+22, label, 25, '#24353b')
                for k in range(7):
                    d.line((x+10, y+41+7*k, x+rng.randrange(78, 140), y+41+7*k), fill='#74695a', width=3)
                for k in range(9):
                    d.line((x+9+16*k, y+95, x+9+16*k, y+117), fill='#797675', width=1)
        if n == 2:
            cream = '#f2eac9'
            d.rounded_rectangle((15, 14, 496, 495), 12, outline=cream, width=4)
            title(256, 73, 'ХОЛОДНИЙ', 51, cream)
            title(256, 190, 'КВАС', 147, '#eeb452')
            d.line((61, 280, 458, 277), fill=cream, width=5)
            title(256, 341, 'ЛИМОНАД', 59, '#dee7a6')
            title(256, 427, 'МОРОЗИВО', 53, cream)
        if n == 3:
            d.rectangle((2, 2, 509, 509), outline='#414844', width=9)
            d.polygon([(256, 36), (73, 335), (439, 335)], fill='#323532')
            d.polygon([(256, 74), (108, 314), (404, 314)], fill='#e6b841')
            d.polygon([(240, 129), (295, 129), (254, 210), (294, 190), (218, 289),
                       (240, 225), (212, 237)], fill='#22241f')
            title(256, 382, 'НАПРУГА', 48, '#2a3130')
            title(256, 456, '380 В', 60, '#9f372f')
        img.paste(t, ((n%2)*512, (n//2)*512))
    tex = np.asarray(img).astype(float)
    noise = np.random.default_rng(103)
    tex += noise.normal(0, 10, (*tex.shape[:2], 1))
    tex *= 1.0 - noise.exponential(.03, (1, 1024, 1))
    Image.fromarray(np.clip(tex, 0, 255).astype('u1')).save(atlas, quality=94, subsampling=0)


class Frame:
    def __init__(self, x, y, a, z=0):
        self.x, self.y, self.a, self.z = x, y, a, z
        self.c, self.s = cos(a), sin(a)

    def __call__(self, u=0, v=0, h=None):
        xy = self.x+u*self.c-v*self.s, self.y+u*self.s+v*self.c
        return xy if h is None else (*xy, self.z+h)

    def shift(self, x, y, a=0, z=0):
        return Frame(*self(x, y), self.a+a, self.z+z)

    def base(self, width, depth):
        return Polygon([self(i*width/2, j*depth/2) for i, j in [(-1,-1),(1,-1),(1,1),(-1,1)]])


def road_frame(line, t):
    a, b = line.interpolate(t-.01), line.interpolate(t+.01)
    return Frame(*line.interpolate(t).coords[0], atan2(b.y-a.y, b.x-a.x))


def patch_uv(slot):
    x, y = slot % 2, slot // 2
    return [((x+a)*.5, 1.-(y+b)*.5) for a, b in [(.003,.997),(.997,.997),(.997,.003),(.003,.003)]]


class Mesh:
    def __init__(self):
        self.groups = defaultdict(list)
        self.r = Random(1907)
        self.stats = Counter()

    def quad(self, col, a, b, c, d, mat='white', uv=None):
        if uv is None:
            uv = ((0,0), (1,0), (1,1), (0,1))
        pts = [(*p, *st) for p, st in zip([a,b,c,d], uv)]
        self.groups[mat, col].extend([(pts[0], pts[1], pts[2]), (pts[0], pts[2], pts[3])])

    def tri(self, col, a, b, c, mat='white', uv=((0,0),(1,0),(.5,1))):
        self.groups[mat, col].append(tuple((*p, *v) for p, v in zip((a,b,c), uv)))

    def card(self, f, x, y, z, w, h, mat, slot=None, tilt=0):
        self.quad(W, f(x-w/2,y,z), f(x+w/2,y,z), f(x+w/2,y+tilt,z+h), f(x-w/2,y+tilt,z+h),
                  mat, patch_uv(slot) if slot is not None else None)

    def box(self, f, x, y, z, w, d, h, col, mat='white', no_bottom=True):
        base = [(x+i*w/2,y+j*d/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        high = [f(*pt,z+h) for pt in base]
        low = [f(*pt,z) for pt in base]
        self.quad(col, *high, mat)
        if not no_bottom:
            self.quad(col, *low[::-1], mat)
        for i in range(4):
            self.quad(col, low[i-1], low[i], high[i], high[i-1], mat)

    def tube(self, col, a, b, r, sides=12, close=False):
        axis = np.subtract(b,a)
        axis /= np.linalg.norm(axis)
        u = np.cross(axis, [0,0,1] if abs(axis[2]) < .93 else [1,0,0])
        u *= r/np.linalg.norm(u)
        v = np.cross(axis,u)
        ring = [cos(k*tau/sides)*u+sin(k*tau/sides)*v for k in range(sides)]
        for i in range(sides):
            p, q = ring[i-1], ring[i]
            self.quad(col, p+a,q+a,q+b,p+b)
            if close and i > 1:
                self.tri(col, ring[0]+b, p+b, q+b)
                self.tri(col, ring[0]+a, q+a, p+a)

    def spin(self, f, profile, sides=32):
        """Lathed profile. Material on each step covers the preceding band."""
        for (r0,h0,_),(r1,h1,col) in pairwise(profile):
            for j in range(sides):
                t, s = j*tau/sides, (j+1)*tau/sides
                a, b = f(r0*cos(t), r0*sin(t), h0), f(r0*cos(s), r0*sin(s), h0)
                c, d = f(r1*cos(s), r1*sin(s), h1), f(r1*cos(t), r1*sin(t), h1)
                if r1 == 0:
                    self.tri(col,a,b,c)
                else:
                    self.quad(col,a,b,c,d)

    def slat(self, f, x, y, z, w, d, h, col, mat='white', c=None):
        """A box along x with chamfered long edges, for slats and rails."""
        c = min(d, h) * .22 if c is None else c
        ring = [(d/2, c), (d/2, h-c), (d/2-c, h), (-d/2+c, h), (-d/2, h-c), (-d/2, c), (-d/2+c, 0), (d/2-c, 0)]
        for i in range(8):
            (y0, z0), (y1, z1) = ring[i-1], ring[i]
            self.quad(col, f(x-w/2, y+y0, z+z0), f(x+w/2, y+y0, z+z0), f(x+w/2, y+y1, z+z1), f(x-w/2, y+y1, z+z1), mat)
        for sx in (-1, 1):
            pts = [f(x+sx*w/2, y+yy, z+zz) for yy, zz in ring]
            for i in range(1, 7):
                if sx > 0:
                    self.tri(col, pts[0], pts[i], pts[i+1], mat)
                else:
                    self.tri(col, pts[0], pts[i+1], pts[i], mat)

    def write(self):
        sections = defaultdict(list)
        for (mat,col), tris in self.groups.items():
            assert mat=='white' or (DATA/'Textures'/f'{mat}.jpg').is_file(), mat
            buf = np.frombuffer(encode(np.array(tris, dtype=float)), dtype=VERTEX).copy()
            assert len(buf)==len(tris)*3, (mat,col,len(tris),len(buf))
            buf['rgb'][:,:3] = col
            sections[mat].append(buf.tobytes())
        with MESH.open('wb') as out:
            out.write(HEADER.pack(b'DRN1', len(sections)))
            for mat, blobs in sections.items():
                count = sum(map(len,blobs))//36
                out.write(SECTION.pack(mat.encode(), count))
                out.writelines(blobs)
        print('Street props:', dict(self.stats))
        with MESH.open('rb') as inp:
            magic, n = HEADER.unpack(inp.read(HEADER.size))
            assert magic==b'DRN1' and n == len(sections)
            total = 0
            for i in range(n):
                name, count = SECTION.unpack(inp.read(SECTION.size))
                raw = inp.read(count*36)
                assert len(raw)==count*36 and count%3==0
                v = np.frombuffer(raw, dtype=VERTEX)
                assert all(np.isfinite(v[k]).all() for k in ('p','uv','n'))
                assert np.allclose(np.linalg.norm(v['n'],axis=1),1,atol=1e-5)
                assert v['p'][:,2].min()>=-12 and v['p'][:,2].max()<850
                total += count//3
            assert not inp.read()
        print(f'Validated {total:,} triangles in {n} sections ({MESH.stat().st_size:,} bytes).')

def cover(m,f):
    m.stats['iron covers']+=1
    m.spin(f,[(.438,.087,None),(.395,.091,(85,77,67)),(.361,.096,(45,42,39)),
              (.337,.098,(98,83,70)),(.316,.096,(44,41,38))],32)
    for i in range(16):
        a, b = i*tau/16, (i+1)*tau/16
        def xy(t):return f(.318*cos(t),.318*sin(t),.1)
        def uv(t):return .25+.246*cos(t),.75+.246*sin(t)
        m.tri(W,xy(a),xy(b),f(0,0,.1),'detail_print',(uv(a),uv(b),(.25,.75)))


def grate(m,f):
    m.stats['drains']+=1
    m.box(f,0,0,.086,.67,.40,.011,(95,72,63))
    m.quad((32,31,28),*(f(i*.30,j*.155,.098) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]))
    for j in range(11):
        x = -.297+j*.055
        m.quad(m.r.choice([IRON,(84,75,66),(89,80,72)]),f(x,-.16,.104),f(x+.033,-.16,.104),
               f(x+.033,.16,.104),f(x,.16,.104))
        m.quad((56,46,42),f(x+.033,-.16,.104),f(x+.033,-.16,.096),f(x+.033,.16,.096),f(x+.033,.16,.104))
    m.box(f,0,0,.099,.615,.032,.009,(95,80,67))


def asphalt(m,f):
    # Hand-laid repairs with irregular margins and small chips of old aggregate.
    m.stats['patches']+=1
    r=m.r
    rx, ry = r.uniform(.33,1.06),r.uniform(.27,.62)
    pts=[]
    for k in range(16):
        t=k*tau/16
        radius=r.uniform(.81,1.1)
        pts.append((rx*radius*cos(t),ry*radius*sin(t)))
    for a,b in pairwise(pts+pts[:1]):
        m.tri((152,144,137),f(0,0,.092),f(*a,.092),f(*b,.092),'dkcourt',
              ((.5,.5),(.5+a[0]*.37,.5+a[1]*.37),(.5+b[0]*.37,.5+b[1]*.37)))
        m.quad((175,164,138),f(*a,.093),f(a[0]*1.08,a[1]*1.08,.091),
               f(b[0]*1.08,b[1]*1.08,.091),f(*b,.093),'dgravel')


def curb(m,f):
    m.stats['whitewashed lengths']+=1
    r=m.r
    # The existing kerb sits at z=.179. Leave expansion joints and chipped gaps.
    for j in range(6):
        x = j-3+.018
        w = r.uniform(.9,.97)
        tone=r.randrange(181,247)
        color=(tone,tone,tone-8)
        m.quad(color, f(x,.015,.184),f(x+w,.015,.184),f(x+w,.17,.184),f(x,.17,.184),'dkraw')
        m.quad(color, f(x,-.012,.088),f(x+w,-.012,.088),f(x+w,-.012,.181),f(x,-.012,.181),'dkraw')
        for i in range(r.randrange(2,5)):
            p = f.shift(x+r.random()*.86,-r.uniform(.049,.35),r.random()*tau)
            leaf = r.choice([(115,100,46),(108,79,44),(80,93,49),(165,118,62)])
            m.tri(leaf,p(-.046,0,.095),p(0,-.019,.095),p(.046,0,.103))
            m.tri(leaf,p(-.046,0,.095),p(.046,0,.103),p(.004,.021,.091))
        if r.random()<.46:
            for _ in range(9):
                p=f.shift(x-.015,r.uniform(-.069,-.016),r.random()*pi)
                m.tri(r.choice([(77,97,39),(118,131,56),(123,106,53)]),p(-.01,0,.09),p(.01,0,.09),
                      p(r.uniform(-.062,.062),.021,r.uniform(.13,.25)))


def pot(m,f):
    shade=m.r.choice([PINE,(171,99,72),(140,141,129),PAPER])
    m.stats['planters']+=1
    m.spin(f,[(.291,-.04,None),(.304,.089,(128,120,108)),(.35,.115,(184,165,139)),
              (.44,.43,shade),(.466,.46,(168,154,139)),(.459,.505,PAPER),
              (.415,.505,PAPER),(.38,.451,(93,78,62)),(0,.45,(72,52,43))],32)
    r = m.r
    tint = r.choice([(196,45,43),(241,148,32),(191,52,98)])
    for k in range(19):
        p=f.shift(.33*cos(k*2.4)*k/19,.33*sin(k*2.4)*k/19,k*2.4)
        h=r.uniform(.64,.87)
        m.tri(PINE,p(-.012,0,.44),p(.01,0,.44),p(.055,0,h))
        for j in (-1,1):
            m.quad(r.choice([(65,106,44),(74,96,39),(95,133,51)]),
                   p(0,0,.46),p(.03,-.064,.54),p(j*.216,0,h-.113),p(.045,.082,.551))
        c=r.choice((tint,tint,(252,225,157)))
        for i in range(5):
            a=i*tau/5
            m.tri(c,p(.055,0,h),p(.055+.073*cos(a),.073*sin(a),h+.042),
                  p(.055+.073*cos(a+1.15),.073*sin(a+1.15),h+.023))


def bin_basket(m,f):
    m.stats['bins']+=1
    # The dark lip and inset refuse make a real cavity.
    m.spin(f,[(.169,.142,None),(.202,.673,PINE),(.218,.675,RUST),(.218,.724,PINE),
              (.185,.724,(104,124,95)),(.167,.567,(36,48,42)),(0,.566,TIRE)],28)
    for s in [-1,1]:
        m.box(f,s*.235,0,-.018,.078,.135,.746,IRON)
        m.box(f,s*.236,0,.719,.101,.163,.032,RUST)
        m.box(f,s*.235,0,-.043,.134,.33,.098,SILVER,'dkraw')
    for i in range(3):
        m.box(f, .017*(-1)**i,i*.061-.061,.566,.168,.052,m.r.uniform(.03,.089),m.r.choice([PAPER,BLUE,RED]))


def bench(m,f):
    m.stats['benches']+=1
    m.box(f,0,0,-.067,2.29,.913,.111,(205,204,186),'dkraw')
    for side in (-1,1):
        x=side*.803
        for v in (-.185,.19):
            m.box(f,x,v,.029,.105,.08,.402,PINE)
        m.box(f,x,0,.383,.122,.565,.062,IRON)
        m.tube(PINE,f(x,.18,.36),f(x,.355,.94),.037,12,True)
        for a,b in pairwise([(-.203,.41),(-.216,.61),(-.163,.663),(.252,.663),(.281,.615)]):
            m.tube(IRON,f(x,*a),f(x,*b),.024)
    for k in range(4):
        tint=[(203,150,114),(178,134,99),(227,179,135)][k%3]
        m.slat(f,0,-.21+.132*k,.443,2.068,.113,.049,tint,'dkflaked')
        if k<3:
            h=.584+k*.123
            y=.18+.038*k
            m.slat(f,0,y,h,2.06,.047,.099,tint,'dkflaked')
            for s in [-1,1]:
                m.box(f,s*.803,y-.027,h+.038,.022,.012,.024,SILVER)
    bin_basket(m,f.shift(1.46,0))


def power_box(m,f):
    m.stats['cabinets']+=1
    m.box(f,0,0,-.045,1.17,.662,.26,(219,207,189),'dkraw')
    m.box(f,0,0,.201,1.054,.529,1.26,(188,202,198),'dkpatina')
    m.box(f,0,0,1.434,1.167,.649,.077,(130,147,138),'dkpatina')
    for x in [-.251,.251]:
        m.box(f,x,-.274,.284,.476,.041,1.065,(118,145,140))
        for j in range(4):
            m.box(f,x,-.306,.349+j*.048,.39,.028,.023,IRON)
        for z in [.49,1.17]:
            m.box(f,x*1.87,-.31,z,.026,.044,.104,RUST)
        m.box(f,x*.205,-.311,.795,.037,.062,.11,IRON)
    m.card(f,-.255,-.297,.874,.278,.29,'detail_print',3)
    m.card(f,.259,-.297,.867,.326,.387,'detail_print',1)
    m.card(f,.246,-.297,.577,.307,.216,'dkads1')


def bicycle(m,f):
    m.stats['parked bicycles']+=1
    paint=m.r.choice([BLUE,RED,(62,132,128)])
    def tube(c,a,b,r=.017,n=8):
        m.tube(c,f(*a),f(*b),r,n)
    for cx in [-.529,.515]:
        def rim(i,r):
            t=tau*i/48
            return cx+r*cos(t),0,.341+r*sin(t)
        for i in range(48):
            tube(TIRE,rim(i,.317),rim(i+1,.317),.027,10)
            tube(SILVER,rim(i,.29),rim(i+1,.29),.01,6)
            if i%4==1:
                tube(SILVER,(cx,-.028,.341),rim(i,.29),.0047,3)
        tube(IRON,(cx,-.072,.341),(cx,.072,.341),.032)
    rear=(-.529,0,.341)
    front=(.515,0,.341)
    crank=(-.067,0,.295)
    stem=(.319,0,.823)
    saddle=(-.204,0,.836)
    for a,b in [(rear,crank),(crank,stem),(stem,saddle),(saddle,rear),(crank,saddle),(front,stem)]:
        tube(paint,a,b,.021,10)
    tube(IRON,crank,(-.107,-.121,.119),.014)
    m.box(f,-.108,-.162,.129,.131,.086,.022,TIRE)
    tube(SILVER,stem,(.32,0,1.027))
    tube(SILVER,saddle,(-.219,0,.935))
    tube(SILVER,(.32,-.25,1.027),(.32,.25,1.027))
    tube(IRON,crank,(-.214,.191,.006),.011)
    for s in [-1,1]:
        tube(TIRE,(.323,s*.244,1.027),(.232,s*.30,1.027),.023)
    m.box(f,-.21,0,.93,.244,.164,.058,TIRE)
    m.box(f,-.527,0,.70,.34,.19,.025,IRON)
    tube(SILVER,rear,(-.672,0,.70),.01)
    tube(SILVER,rear,(-.39,0,.70),.01)

def addons(m,world):
    # Wrap the existing concrete utility poles in worn notices.
    for x,y,a,n in [(1847,322.7,1.857,4),(1827,392,1.857,2),(638,868,1.85,2),(1811,490,1.85,5)]:
        for i in range(n+1):
            pole=Frame(x,y,a).shift(i*18.6,0)
            for k in range(4):
                p=pole.shift(0,0,k*pi/2)
                m.card(p,0,-.094,1.23,.178,.35,'dkads'+str((i+k)%3))
                m.card(p,0,-.094,1.55,.166,.167,'detail_print',1)
            for h in [1.168,1.744,5.74]:
                m.box(pole,0,0,h,.197,.197,.033,IRON)
            m.stats['posted poles']+=1
    # Short hanging lines along the narrow lane; anchor on the actual lamp posts.
    line=LineString(next(a['pts'] for a in world['roads'] if a['id']==474754267))
    lamps=[]
    for x,y,a,k in world['lights']:
        if k=='lamp' and 1498<x<1576 and 168<y<339 and abs(line.distance(Point(x,y))-5.5)<.23:
            lamps.append((x,y,a))
    for x,y,a in sorted(lamps):
        f=Frame(x,y,a)
        for k in range(7):
            t=k*tau/7
            p=f.shift(0,0,t)
            m.card(p,0,-.132,1.27,.128,.286,'dkads'+str(k%3))
        m.stats['posted lamps']+=1
    # ATB renovation. The posts, ads and counter occupy the existing footprint.
    q=Frame(1806.78,595.71,.28).shift(-10.36,-24.49,-pi/2)
    for y in [-1.79,1.52]:
        m.card(q,-y,3.178,.34,.84,.553,'dkgoods' if y>0 else 'dkbread')
    m.card(q,-.211,2.368,3.038,2.276,.506,'dkwaters')
    k=q.shift(-3.531,1.038)
    for x in [-.28,.28]:
        for s in [-1,1]:
            m.tube(RUST,k(x,s*.255,.128),k(x,0,1.294),.031,5,True)
    for s in [-1,1]:
        t=k.shift(0,0,0 if s<0 else pi)
        m.card(t,0,-.239,.277,.57,.943,'detail_print',2,.209)
    m.stats['summer boards']+=1
    # A pair of light-coloured stripe towels, sandals, and a carry bag under the parasols.
    a=atan2(760.27-698.42,2194.63-2209.69)
    bank=Frame((2209.69+2194.63)/2,(698.42+760.27)/2,a)
    for i in (0,3,5,7,9):
        p=bank.shift(-23.4+3.84*i+.655,9.81,m.r.uniform(-.25,.25),.045)
        stripe=[BLUE,(29,131,127),RED][i%3]
        for k in range(12):
            y=-.84+.141*k
            h=.012+m.r.random()*.005
            m.quad(stripe if k%3 else PAPER,p(-.372,y,.014),p(.372,y,.014),p(.372,y+.141,h),p(-.372,y+.141,h))
        bag=p.shift(.02,1.042)
        m.box(bag,0,0,0,.407,.201,.273,GOLD)
        m.box(bag,0,0,.259,.411,.207,.033,stripe)
        m.box(bag,0,0,.29,.366,.155,.005,IRON)
        for side in [-1,1]:
            for j in range(7):
                def edge(i):
                    return bag(.126*cos(i*pi/7),side*.093,.282+.145*sin(i*pi/7))
                m.tube((100,79,53),edge(j),edge(j+1),.014,4)
            s=p.shift(-.523+.096*side,-.588,m.r.uniform(-.2,.2))
            m.box(s,0,0,.003,.104,.267,.019,stripe)
            m.box(s,0,.057,.02,.109,.066,.043,PAPER)
        m.stats['beach sets']+=1
    # Waterline markers sit in the pond, clear of the swim ladder.
    for u in range(-23,24,4):
        f=bank.shift(u,-19.4+.42*sin(u*.17))
        m.spin(f,[(.087,-.027,None),(.152,.063,RED),(.132,.151,RED),(.081,.194,PAPER),(0,.212,RED)],24)
        m.stats['buoys']+=1


def place(m, movable=None):
    def info(file):return json.loads((DATA/file).read_text(encoding='utf-8'))
    world=info('world.json')
    beach=info('Models/beach.json')
    street=info('Models/lanes_detail.json')
    roads={s['id']:(LineString(s['pts']),s['width'],s['kind']) for s in world['roads']}
    blocked=[Polygon(p) for p in world['buildings']+world['water']+world['solids']+street['solids']+beach['solids']]
    blocked.extend(Point(x,y).buffer(.37 if h>3.25 else .76,quad_segs=3)
                   for x,y,h,_ in world['trees']+beach['trees'])
    blocked.extend(Point(x,y).buffer(.25) for x,y,*_ in world['lights'])
    blocked.extend(Point(x,y).buffer(1.8) for x,y,*_ in world['places'])
    for v in info('fleet.json')['cars']:
        blocked.append(Frame(v['x'],v['y'],pi/2-v['yaw']).base(v['length']+.28,v['width']+.28))
    for line,w,kind in roads.values():
        blocked.append(line.buffer(2.1 if kind=='tram' else w/2+(1.52 if w>=5 else .13),quad_segs=3))
    for x,y,a,n in [(1847,322.7,1.857,4),(1827,392,1.857,2),(638,868,1.85,2),(1811,490,1.85,5)]:
        blocked.extend(Point(Frame(x,y,a)(j*18.6,0)).buffer(.265) for j in range(n+1))
    # The covered row with the wave roof on the lane in front of No. 45 (src/dunaiska.py).
    blocked.append(Polygon([(1847.72,325.46),(1855.35,299.56),(1861.3,301.32),(1853.67,327.22)]).buffer(.3))
    # Sunken ground (the ATB forecourt, src/terrace.py) sits below these
    # street-level fixtures: keep them off it.
    sunk=[Polygon(r).buffer(1.) for r in world.get('holes',[])]
    blocked.extend(sunk)
    limits=STRtree(blocked)
    placed=[]
    def fit(shape,p):
        w,d,x={bench:(3.18,1.,.381),bicycle:(1.9,.68,0),bin_basket:(.62,.55,0),
               power_box:(1.21,.72,0),pot:(1.,1.,0)}[shape]
        footprint=p.shift(x,0).base(w,d).buffer(.07)
        if len(limits.query(footprint,predicate='intersects')) or any(e.intersects(footprint) for e in placed):
            return False
        placed.append(footprint)
        if movable is None:
            shape(m,p)
        else:
            movable.add(m,shape,p)
        return True

    # Sightlines are survey positions from the game; v points camera right.
    for x,y,b,props in [
        # North of the covered row; the impact test drives a car into this group.
        (1838.75,341.58,106.3,[(bench,3.68,4.04,0),(power_box,15.55,4.25,0),(bin_basket,9.,-9.1,1),
                           (bicycle,15.91,5.51,0),(pot,5.79,4.,0)]),
        (1917.5,666,286,[(pot,6.91,-2.07,1),(pot,6.97,-3.19,1),(bicycle,7.58,-4.51,1)]),
        (2027,660,147,[(power_box,10.39,3.43,1),(bench,9.,-.28,1),(bicycle,16.,7.24,0)]),
        (1925.64,383.49,42,[(bicycle,9.74,10.23,0),(pot,6.,7.98,0)]),
        (1931.2,364.7,113.5,[(pot,9.73,-4.67,1),(pot,9.73,-5.76,1),(bench,13.43,7.38,0),(power_box,14.25,-4.33,1)]),
        (1535.12,280.51,324,[(bin_basket,5.43,-3.22,0),(bicycle,8.,-1.1,0)])
    ]:
        view=Frame(x,y,radians(b))
        for shape,u,v,front in props:
            for offset in (0,.63,-.63,1.24,-1.24,2.3,-2.3):
                # A bench extends toward the bin at its +u end. Keep that
                # entire footprint outside the walking strip even when mirrored.
                a=-pi/2 if front else pi
                end=.762 if front and shape is bench else 0.
                if fit(shape,view.shift(u+offset,-v+end,a)):
                    break

    # Road repairs and worn concrete around the stops and across both main districts.
    points=[(1846.5,316),(1917.5,666),(2027,660),(1925.64,383.49),(1931.2,364.7),
            (1535.12,280.51),(1802.02,563.13),(1451,376),(1802.7,455),(1643,531),(1785,590),
            (746,1034),(620,848),(400,1804),(478,1825),(1402,347),(1714,440),(1807,423)]
    used=[]
    for j,pt in enumerate(points):
        line,w,_=min((road for road in roads.values() if road[1]>=5),key=lambda road:road[0].distance(Point(pt)))
        if j==3:
            line,w,_=roads[368825659]  # The long side of the T at building 43.
        near=line.project(Point(pt))
        for k in range(-2,4):
            t=near+(-6 if j==5 else 4)+k*22.8
            if t<3 or t>line.length-3:continue
            f=road_frame(line,t)
            if any(dist(f(),q)<13 for q in used):continue
            if any(h.contains(Point(f())) for h in sunk):continue
            used.append(f())
            s=1 if k%2 else -1
            cover(m,f.shift(0,(1.27 if w>6 else .81)*s,m.r.uniform(-pi,pi)))
            asphalt(m,f.shift(-1.695,-.698*s,.121))
            if k%2 or (k==0 and j in (0,3,5,6)):
                grate(m,f.shift(-1.98,s*(w/2-.271)))
                edge=f.shift(0,s*w/2,0 if s==1 else pi)
                visible=True
                for i in range(-3,4):
                    spot=Point(edge(i,.115))
                    if any(other.distance(spot)<width/2+.062 for other,width,kind in roads.values() if kind!='tram'):
                        visible=False
                        break
                if visible:curb(m,edge)
            if k and (j%2==0 or k==-2):
                shape = m.r.choice([power_box,bench,bin_basket,pot])
                for side in [s,-s]:
                    if fit(shape,f.shift(2,side*(w/2+2.29),0 if side>0 else pi)):
                        break
    if movable is not None:
        # Occasional freestanding bins at the outer edge of the walkway.
        # Test against the same yards and footpaths as the primary groups.
        for line,w,kind in roads.values():
            if w<5 or kind=='tram' or line.length<52:continue
            for t in range(30,int(line.length)-10,87):
                side=1 if (t+int(line.length))%2 else -1
                if len(placed)>=150:break
                fit(bin_basket,road_frame(line,t).shift(0,side*(w/2+2.04)))
    addons(m,world)
    print('Free-standing groups outside vehicle lanes and walking offsets:',len(placed))


if __name__ == '__main__':
    from street_bodies import Movable
    artwork()
    mesh=Mesh()
    movable=Movable()
    place(mesh,movable)
    movable.write()
    mesh.write()

