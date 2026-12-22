"""Street furniture, worn edges, BAM courtyard details and Gymnasium 17's playing field."""
import math as m
from random import Random
from shapely import Polygon, LineString
from src.kit import beam, bench, frame, rect, refuse

# OSM way 379076145, local metres. The surface, bare steel frames and retaining
# wall are based on the 2023 photos published by Nash Reporter.
FIELD=[(2024.25,571.57),(2010.25,624.67),(2007.03,630.98),(2001.63,635.58),
       (1994.89,637.77),(1987.81,637.21),(1981.49,634.01),(1976.87,628.63),
       (1974.67,621.9),(1975.22,614.85),(1989.23,561.74),(1992.45,555.44),
       (1997.84,550.85),(2004.59,548.65),(2011.66,549.2),(2017.99,552.4),
       (2022.6,557.78),(2024.8,564.51),(2024.25,571.57)]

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
