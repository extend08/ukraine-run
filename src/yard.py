"""Street furniture, worn edges, BAM courtyard details and Gymnasium 17's playing field."""
import math as m
from random import Random
from shapely import Polygon, LineString
from .district import rect

# OSM way 379076145, local metres. The surface, bare steel frames and retaining
# wall are based on the 2023 photos published by Nash Reporter.
FIELD=[(2024.25,571.57),(2010.25,624.67),(2007.03,630.98),(2001.63,635.58),
       (1994.89,637.77),(1987.81,637.21),(1981.49,634.01),(1976.87,628.63),
       (1974.67,621.9),(1975.22,614.85),(1989.23,561.74),(1992.45,555.44),
       (1997.84,550.85),(2004.59,548.65),(2011.66,549.2),(2017.99,552.4),
       (2022.6,557.78),(2024.8,564.51),(2024.25,571.57)]

def frame(x,y,a):
    co,si=m.cos(a),m.sin(a)
    def local(u=0,v=0,z=None):
        xy=x+u*co-v*si,y+u*si+v*co
        return xy if z is None else (*xy,z)
    return local

def beam(g,mat,a,b,r=.05):
    """Closed square section in an arbitrary direction, suitable for box tubing."""
    x,y,z=(b[i]-a[i] for i in range(3))
    length=m.hypot(x,y,z)
    if length<.001:return
    s=m.hypot(x,y)
    u=(-y/s,x/s,0) if s>.0001 else (1,0,0)
    v=(-z*u[1]/length,z*u[0]/length,(x*u[1]-y*u[0])/length)
    rings=[]
    for p in (a,b):
        rings.append([tuple(p[i]+r*(j*u[i]+k*v[i]) for i in range(3))
                   for j,k in [(1,1),(-1,1),(-1,-1),(1,-1)]])
    for j in range(4):
        k=(j+1)%4
        g.quad(mat,rings[0][j],rings[0][k],rings[1][k],rings[1][j],.22,max(1,length/2))
    g.quad(mat,*rings[0][::-1]);g.quad(mat,*rings[1])

def field(g):
    loc=frame(1999.75,593.50,.258)
    rng=Random(171942)
    fill=Polygon(FIELD)
    g.obstacles.append(fill.buffer(1.8))
    g.lid(fill,.065,'dkearth',5.8)
    g.lid(fill.buffer(-.72),.07,'dkfilth',5)
    g.lid(fill.buffer(-2.6),.076,'dkearth',5)
    def strip(mat,x1,x2,y1,y2,z,scale):
        g.quad(mat,loc(x1,y1,z),loc(x2,y1,z),loc(x2,y2,z),loc(x1,y2,z),(x2-x1)/scale,(y2-y1)/scale)
    strip('dkcourt',-14,14,-30.9,30.9,.088,4.4)
    # Broken slab lines and grass that is reclaiming the hardcourt.
    def mark(points,thick,mat,h):
        poly=LineString([loc(x,y)for x,y in points]).buffer(thick,join_style=2,cap_style=2)
        g.lid(poly,h,mat,1.8)
    for j in range(14):
        length=rng.uniform(6,27)
        x,y=rng.uniform(-15,-3),rng.uniform(-29,29)
        path=[]
        for k in range(int(length*2)):
            x+=.48;y+=rng.uniform(-.29,.29)
            if x>14:break
            path.append((x,y))
            if rng.random()<.17:
                X,Y=loc(x,y)
                g.flora.append(('weed',X,Y,.094,rng.uniform(0,6.28),rng.uniform(.4,.7)))
        mark(path,rng.uniform(.015,.049),'dkmetal',.095)
    for end in (-1,1):
        # The lateral goals are small steel frames without nets.
        y=end*26.7
        for sign in (-1,1):
            x=sign*2.04
            beam(g,'dkivory',loc(x,y,.07),loc(x,y,2.45),.058)
            beam(g,'dkoxide',loc(x,y,2.41),loc(x,y+end*1.02,.16),.031)
        beam(g,'dkbalc',loc(-2.08,y,2.45),loc(2.08,y,2.45),.059)
        mark([(-12,end*26.7),(12,end*26.7)],.045,'dkstone',.096)
        mark([(-5,y),(-5,end*21.9),(5,end*21.9),(5,y)],.033,'dkstone',.097)
        mark([(end*12,-26.7),(end*12,26.7)],.038,'dkstone',.098)
    mark([(-12,0),(12,0)],.042,'dkcon',.096)
    mark([(3.9*m.cos(t*.1),3.9*m.sin(t*.1))for t in range(64)],.048,'dkstone',.097)
    # Old court across the width, whitewashed uprights and corroded hoops.
    for side in (-1,1):
        for y in (-12,12):
            x=13.7*side
            beam(g,'dkbalc',loc(x,y,.08),loc(x,y,3.63),.082)
            beam(g,'dkoxide',loc(x,y,3.33),loc(x-side*.66,y,3.33),.055)
            x-=side*.62
            a,b=loc(x,y-.9),loc(x,y+.9)
            g.wall('dkboard',a,b,2.91,4.11);g.wall('dkboard',b,a,2.91,4.11)
            for i in range(12):
                def rim(k):return loc(x-side*.30+.227*m.cos(k*m.pi/6),y+.227*m.sin(k*m.pi/6),3.11)
                beam(g,'dkred',rim(i),rim(i+1),.019)
    for q in range(13):
        y1=q*3.62-21.5;y2=y1+3.62
        a,b=loc(-18.6,y1),loc(-18.6,y2)
        g.wall(['dkstuccowear','dkeroded','dkbroken','dkfilth'][q%4],a,b,0,2.1,1.4,1)
        g.wall('dkraw',b,a,.0,2.1)
        g.solid(rect(*a,.39,.29,.258),0,2.19,'dkbase')
        beam(g,'dkcon',loc(-18.6,y1,2.1),loc(-18.6,y2,2.1),.116)
        if q%3==1:g.wall('dktags',loc(-18.57,y1+.3),loc(-18.57,y2-.4),.21,1.52)
    # Breaks in the back wall at the stair approaches.
    for v in (-24,28):
        for n in range(7):
            g.solid(rect(*loc(-18.5-.34*n,v),.35,3,.258),0,.22*(n+1),'dkraw')
        for d in [-1.38,1.38]:
            beam(g,'dkoxide',loc(-18.38,v+d,.89),loc(-20.57,v+d,2.27),.047)
            for i in (0,6):
                beam(g,'dkmetal',loc(-18.38-.36*i,v+d,.18*i),loc(-18.38-.36*i,v+d,.89+.23*i),.044)
    for u,v in [(-22,5),(-22,-3),(-13,36),(14,33),(13,-34),(22,6),(23,-16),(-16,-36)]:
        g.trees.append((*loc(u,v),rng.uniform(5.4,8.9),rng.choice([0,1,4,5])))

def bag(g,x,y,z,r,rng):
    mat=rng.choice(['dkmetal','dkbase','dkdark','dkblue'])
    rings=[]
    for level,rr in [(0,.77),(.34,1),(.75,.82),(1,.15),(1.15,.35)]:
        rings.append([(x+rr*r*m.cos(i*m.pi/4),y+rr*r*m.sin(i*m.pi/4),z+level*r*1.86+rng.random()*.034)
                      for i in range(8)])
    for r1,r2 in zip(rings,rings[1:]):
        for i in range(8):g.quad(mat,r1[i-1],r1[i],r2[i],r2[i-1])
    for i in range(8):
        g.meshes[mat].append(((*rings[-1][i-1],0,0),(*rings[-1][i],.95,0),(x,y,z+2*r,.5,1)))

def refuse(g,x,y,a,count,rng):
    l=frame(x,y,a)
    w=1.75*count+.85
    g.solid(rect(x,y,w,2.58,a),0,.108,'dkfilth')
    for j in range(count):
        cx=1.75*(j-(count-1)/2)
        paint=['dkpatina','dkfaded','dkrust'][j%3]
        base=rect(*l(cx,0),1.12,.89,a)
        lip=rect(*l(cx,0),1.49,1.13,a)
        g.solids.append(base)
        for k in range(4):
            g.quad(paint,(*base[k],.22),(*base[k+1],.22),(*lip[k+1],1.19),(*lip[k],1.19))
            beam(g,'dkoxide',(*lip[k],1.195),(*lip[k+1],1.195),.043)
            g.solid(rect(*base[k],.12,.16,a),.11,.27,'dkdark')
        g.quad('dkrubble',*((*p,1.07)for p in lip[:4]))
        for k in range(5):
            bag(g,*l(cx+rng.uniform(-.42,.42),rng.uniform(-.29,.29)),.96,rng.uniform(.16,.30),rng)
        if j==1:
            g.quad('dkpatina',l(cx-.76,.5,1.19),l(cx+.76,.5,1.19),l(cx+.76,.92,2.05),l(cx-.76,.92,2.05))
        for k in range(3):bag(g,*l(cx+rng.uniform(-.70,.77),-.9-rng.uniform(-.06,.16)),.115,rng.uniform(.14,.275),rng)
    # A broken pallet and a flattened carton.
    for i in range(7):
        g.solid(rect(*l(-w/2+.17,.72+.037*i),.65,.06,a),.12+i*.141,.223+i*.141,'dkflaked')
    g.solid(rect(*l(w/2-.42,-.84),.55,.58,a-.23),.12,.31,'dkbox')
    for i in range(18):
        px,py=l(rng.uniform(-w*.55,w*.55),rng.uniform(-1.84,-.65))
        g.solid(rect(px,py,rng.uniform(.05,.19),rng.uniform(.06,.22),rng.random()*m.pi),.063,.13,
                rng.choice(['dkivory','dkcream','dkred','dkbox','dkblue']))

def bench(g,x,y,a):
    # The game seats passers-by here: centre, heading of the slats, the
    # backrest on local +v (they face -v).
    if hasattr(g,'benches'):
        g.benches.append([round(x,2),round(y,2),round(a,3)])
    l=frame(x,y,a)
    for s in (-1,1):
        for t in (-1,1):
            beam(g,'dkpatina',l(.91*s,.2*t,.03),l(.91*s,.21*t,.442),.048)
        beam(g,'dkpatina',l(.91*s,-.22,.414),l(.91*s,.22,.414),.041)
        beam(g,'dkoxide',l(.91*s,.215,.415),l(.91*s,.32,1.025),.027)
    for i in range(4):
        g.solid(rect(*l(0,-.211+.137*i),2.57,.118,a),.437,.489,'dkflaked')
    for j in range(3):
        g.solid(rect(*l(0,.245+.026*j),2.57,.057,a),.577+.14*j,.698+.14*j,'dkflaked')
    cx,cy=l(1.67,-.02)
    g.solid(rect(cx,cy,.43,.43,a),0,.662,'dkpatina','dkdark')
    g.solid(rect(cx,cy,.445,.445,a),.66,.71,'dkoxide','dkdark')
    g.solid(rect(cx-.06,cy,.19,.16,a-.36),.65,.75,'dkcream')

def details(g):
    rng=Random(45)
    field(g)
    # Locations are set dressing, set back from carriageways and route pins.
    for x,y,a,n in [(1851.9,332.9,1.857,2),(1840.6,375.7,1.857,3),
                    (1886.8,336.9,1.857,2),(1898,653.0,.285,2),
                    (1954.8,680.9,.285,3),(1827,598,.28,2),(1829.5,517.6,.28,2),
                    (614,857,.22,2),(450,1848,.28,2),(775,1010,.28,2),
                    (1830.2,475.3,1.84,2),(1849,686,.29,1)]:
        refuse(g,x,y,a,n,rng)
    for x,y,a in [(1844,356,1.857),(1846,349,1.857),
                  (1813,465,1.84),(1898,545,.285),(1857,683,.285),
                  (1885.8,326,1.85),(1987,656,.28),(1798,547,1.85)]:
        bench(g,x,y,a)
    # Utility poles, overhead service drops and local handrails on Dunaiska.
    for x,y,angle,n in [(1847,322.7,1.857,4),(1827,392,1.857,2),(638,868,1.85,2),(1811,490,1.85,5)]:
        l=frame(x,y,angle)
        for i in range(n+1):
            u=i*18.6
            g.solid(rect(*l(u,0),.18,.18,angle),0,7.55,'dkfilth')
            g.solid(rect(*l(u,0),.19,.19,angle),0,1.13,'dkivory')
            beam(g,'dkmetal',l(u,-.62,7.31),l(u,.62,7.31),.051)
            if i:
                for dv in (-.5,.48):
                    for j in range(6):
                        def wire(k):return l(u-18.6+18.6*k/6,dv,7.4-.65*m.sin(m.pi*k/6))
                        beam(g,'dkmetal',wire(j),wire(j+1),.014)
    for x,y,angle,n in [(627,870,1.84,11)]:
        l=frame(x,y,angle)
        for i in range(n+1):
            beam(g,'dkteal',l(i*1.98,0,.02),l(i*1.98,0,1.09),.047)
            if not i:continue
            for h in (.35,1.0):
                beam(g,'dkteal',l((i-1)*1.98,0,h),l(i*1.98,0,h),.032)
                beam(g,'dkteal',l((i-1)*1.98,0,h),l(i*1.98,0,1.35-h),.021)
