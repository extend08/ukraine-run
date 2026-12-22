"""Shared original geometry for the Aurora tiles and the offline driving preview.
All coordinates use local metres with Z up. Texture V runs bottom to top.
"""
from collections import defaultdict
import math as m
import random
from shapely import (LineString, Point, Polygon, box, STRtree, constrained_delaunay_triangles,
                     orient_polygons, union_all, make_valid)
from .district import BUILDINGS, LANDMARKS, CITY, ROADS, SPAN, BOUNDS, rect
from .geodata import parts
from .frontage import Elevation, SCHOOLS
from .school import custom_school
from .school19 import custom_school19
from .yard import details
from .stop import stop
from .church import custom_church
from .volzka import home,volzka
from .sector import sector
from .idalnia import idalnia
from .landmarks import custom_landmark
from .lanes import lanes,custom_lane
from .garages import garages, custom_garage
from .dunaiska import custom_dunaiska
from .fences import yards
from .junction import junction, corner_building, zabava
from .nik36 import nik36
from .nikyard import PANEL_BLOCKS, nikyard, water_tank
from . import terrace
from .d43 import d43, yard43

def triangles(p):
    if p.is_empty: return
    for t in constrained_delaunay_triangles(p).geoms:
        yield list(orient_polygons(t).exterior.coords)[:3]

class Scene:
    def __init__(self):
        self.meshes=defaultdict(list)
        self.ground=defaultdict(list)
        self.trees=[]
        # Ready-made plants placed by the engine (scans.json kinds):
        # (kind, x, y, z, yaw, scale).
        self.flora=[]
        self.benches=[]
        # Spots the game dresses with scanned props: [group, x, y, out], out
        # the heading (radians, from +x) away from the wall or fence.
        self.props=[]
        self.poles=[]
        self.footprints=[]
        self.random=random.Random(42019)
        self.roadlines=[]
        self.obstacles=[]
        self.solids=[]
        self.camera_walls=[]
        self.volumes=[]
        self.water=[]
    def quad(self,mat,a,b,c,d,w=1,h=1):
        p=(*a,0.,0.); q=(*b,w,0.); r=(*c,w,h); s=(*d,0.,h)
        self.meshes[mat].extend(((p,q,r),(p,r,s)))
    def wall(self,mat,a,b,z0,z1,u=1,v=1):
        self.quad(mat,(*a,z0),(*b,z0),(*b,z1),(*a,z1),u,v)
    def lid(self,p,z,mat,step=8):
        for tri in triangles(p):
            self.meshes[mat].append(tuple((x,y,z,x/step,y/step)for x,y in tri))
    def solid(self,pts,z0,z1,mat,roof=None):
        for a,b in zip(pts,pts[1:]):
            self.wall(mat,a,b,z0,z1)
        if len(pts)==5:
            self.quad(roof or mat,*[(*a,z1)for a in pts[:4]])
        else:
            self.lid(Polygon(pts),z1,roof or mat)
    def make_building(self,b):
        key=b['id']
        p=orient_polygons(Polygon(b['pts']).buffer(0).simplify(.12))
        if p.geom_type!='Polygon' or p.is_empty:return
        if custom_dunaiska(self,b,p):return
        if key!=331648733: # The covered walkway spans a service road at a height of five metres.
            self.footprints.append(p)
        if key==1450785218:return water_tank(self,b,p)
        if key==324333738:return zabava(self,b,p)
        if key==44280553:return nik36(self,b,p)
        if key==44280546:return d43(self,b,p)
        if custom_landmark(self,b,p):return
        if custom_garage(self,b,p):return
        if custom_church(self,b,p):return
        if custom_lane(self,b,p):return
        if home(self,b,p):return
        if custom_school(self,b,p):return
        if custom_school19(self,b,p):return
        if corner_building(self,b,p):return
        levels=b['floors'] or (1 if p.area<120 else 2 if p.area<380 else 3 if p.area<510 else 5)
        if b['kind']=='apartments' and not b['floors']: levels=5
        h=b['height'] or levels*3.1+.45
        fac=(key%8)if levels<5 else (12+key%3)
        sign=None
        if key in LANDMARKS:
            _,levels,h,fac,sign=LANDMARKS[key]
        self.volumes.append((key,levels,h))
        roof=('dkroof','dkzinc','dkrose','dkblue')[key%4] if levels<4 else 'dkroof'
        if key<0: roof='dkgreen' if key!=-1 else 'dkred'
        if key==41359678: roof='dkblue'  # The club's blue sheet roof, 2010 panorama.
        if key==324330163: roof='dkroof'  # Flat bitumen roof behind a parapet.
        self.lid(p,h,roof)
        if key in PANEL_BLOCKS:return  # All four walls are detailed in nikyard.panel_block.
        pts=list(p.exterior.coords)
        longest=max(m.dist(a,c)for a,c in zip(pts,pts[1:]))
        for a,c in zip(pts,pts[1:]):
            L=m.dist(a,c)
            if L<.01:continue
            u=(c[0]-a[0])/L; v=(c[1]-a[1])/L
            def at(s,d=0):
                return (a[0]+s*u+v*d,a[1]+s*v-u*d)
            if b['floors']>=5 or key in SCHOOLS or key<0 or key==34208088:
                Elevation(self,at,L,key,h,levels,sign).render()
                continue
            if b['kind'] in ('garage','garages'):
                self.wall('dkraw',a,c,0,h,L/2.6,h/2.6)
                if L>2.8:
                    bays=max(1,round(L/3.7))
                    for j in range(bays):
                        self.wall('dkribs' if (key+j)%4 else 'dkpatina',at(j*L/bays+.2,.07),at((j+1)*L/bays-.2,.07),.06,min(2.47,h-.1))
                continue
            self.wall('dkfac'+str(fac) if L>2.5 else 'dkstone',a,c,0,h,max(1,round(L/6.6)),levels)
            if L>=5 and (levels>=2 or sign):
                self.wall('dkcon',at(0,.03),at(L,.03),0,.62)
                self.wall('dkivory',at(0,.045),at(L,.045),h-.4,h+.04)
                if L>8:
                    for d in range(5,int(L-2),24 if levels>=4 else 33):
                        self.wall('dkdark',at(d-1,.08),at(d+1,.08),.04,2.55)
                        if key>0:
                            self.solid([at(d-1.55,1.5),at(d+1.55,1.5),at(d+1.55,.06),
                                        at(d-1.55,.06),at(d-1.55,1.5)],2.6,2.83,'dkstone')
                        if sign and key>0:
                            self.wall('dkteal',at(d-.88,.105),at(d+.88,.105),.25,2.39)
                            self.wall('dkdark',at(d-.04,.117),at(d+.04,.117),.25,2.39)
                            self.wall('dkivory',at(d-.5,.123),at(d-.1,.123),1.56,1.82)
                            for j in range(3):
                                r=1.25-j*.35
                                self.solid([at(d-1.4,r),at(d+1.4,r),at(d+1.4,.1),
                                            at(d-1.4,.1),at(d-1.4,r)],.11*j,.11*(j+1),'dkcon','dkstone')
            if L>=10 and levels>=5:
                # Projecting balcony stacks and end-wall panels on high-rises.
                for j in range(round(L/13.0)):
                    k=(j+.5)*L/round(L/13.0)
                    w=1.75 if levels==14 else 2.05
                    p0,p1=at(k-w,1.02),at(k+w,1.02)
                    self.wall('dkbalc',at(k-w),p0,h/levels,h-.3)
                    self.wall('dkbalc',p1,at(k+w),h/levels,h-.3)
                    self.wall('dkfac13',p0,p1,h/levels,h-.3,1,levels-1)
                    for fl in range(1,levels):
                        z=h*fl/levels
                        clr=['dkbalc','dkteal','dkbalc','dkcream','dksky','dkbalc'][(j+fl+key)%6]
                        self.wall(clr,at(k-w,1.055),at(k+w,1.055),z,z+1.06)
                        self.wall('dkcon',at(k-w,1.065),at(k+w,1.065),z,z+.14)
                    self.quad(roof,(*p0,h),(*p1,h),(*at(k+w),h),(*at(k-w),h))
            if sign and (L>=min(8,.8*longest) or (key<0 and L>=4)):
                width=min(9.4 if sign=='dkatb' else 6.7,.83*L)
                for d in ([i*L/max(1,round(L/55)) + L/(2*max(1,round(L/55))) for i in range(max(1,round(L/55)))]):
                    z=min(h-1.42,4.1 if levels>2 else 3.2)
                    off=1.13 if levels>=5 else .11
                    if key<0 and key!=-1:z=h-1.18
                    self.wall(sign,at(d-width/2,off),at(d+width/2,off),z,z+width*.205)
        if levels>=5 and p.area>=110:
            x,y=p.representative_point().coords[0]
            self.solid(rect(x,y,4,4),h,h+1.55,'dkstone','dkzinc')
    def sign(self,pos,mat,angle):
        x,y=pos
        self.solid(rect(x,y,.16,.16),0,3.9,'dkmetal')
        dx,dy=1.8*m.cos(angle),1.8*m.sin(angle)
        ux,uy=.11*m.sin(angle),-.11*m.cos(angle)
        self.wall(mat,(x-dx+ux,y-dy+uy),(x+dx+ux,y+dy+uy),2.78,3.6)
        self.wall(mat,(x+dx-ux,y+dy-uy),(x-dx-ux,y-dy-uy),2.78,3.6)
    def roads(self):
        seeds=[]
        for r in ROADS:
            line=LineString(r['pts']).simplify(.15)
            rail=r['kind']=='tram'
            w=r['width']
            self.roadlines.append(line)
            self.obstacles.append(line.buffer((w/2+1.95) if not rail else 2.0,quad_segs=2))
            if rail:
                for off in (-.76,.76):
                    metal=line.offset_curve(off,quad_segs=2).buffer(.075,quad_segs=1)
                    self.ground['dkrail'].append(metal)
                for pos in range(10,int(line.length),39):
                    pt=line.interpolate(pos)
                    q=line.interpolate(pos+1)
                    a=m.atan2(q.y-pt.y,q.x-pt.x)
                    if r['id'] not in [338143915,338143916]:
                        self.poles.append((pt.x,pt.y,a,'rail'))
                continue
            if w>=5:
                self.ground['dkroad'].append(line.buffer(w/2,quad_segs=3))
                self.ground['dkpath'].append(line.buffer(w/2+(2.15 if w>=8 else .55),quad_segs=3))
            else:self.ground['dkpave'].append(line.buffer(w/2,quad_segs=2))
            if w>=8:
                for i in range(4,int(line.length-4),9):
                    p=line.interpolate(i); q=line.interpolate(i+3.8)
                    if r['id'] in (27107514,27158204,27158205,27158202,27158203,1367996956,27277581,474754267,150536241,150536249,150536255,150536257):continue
                    if 1747<p.x<1781 and 561<p.y<610:continue
                    self.ground['dkline'].append(LineString([p,q]).buffer(.071,cap_style=2))
                for i in range(12,int(line.length-5),30):
                    p=line.interpolate(i); q=line.interpolate(i+1)
                    dx,dy=q.x-p.x,q.y-p.y
                    ang=m.atan2(dy,dx)
                    self.poles.append((p.x+dy*(w/2+1.3),p.y-dx*(w/2+1.3),ang,'lamp'))
                for k in (-1,1):
                    for i in range(6,int(line.length),9):
                        p=line.interpolate(i); q=line.interpolate(i+1)
                        d=k*(w/2+self.random.uniform(3.7,6.1))
                        seeds.append((p.x+(q.y-p.y)*d,p.y-(q.x-p.x)*d))
        for shape in CITY['water']:
            w=Polygon(shape).buffer(0)
            self.water.append(w); self.obstacles.append(w)
            self.ground['dkwater'].append(w)
        for x,y,w,d,a in [(1829,562,49,64,.282),(537,1860,130,44,.28),(385,1883,64,123,.28),
                          (597,842,33,41,.28),(1938,549,99,108,.28)]:
            self.ground['dkpave'].append(Polygon(rect(x,y,w,d,a)))
        for x,y in [(1872,621),(1884,625),(1906,631),(1942,642),(1952,644),(1978,654),(1991,655)]:
            self.trees.append((x,y,7+(x%4)*.66,(1,4,2,0)[x%4]))
        for x,y,a in [(411,1807,.28),(649,1332,1.85),
                      (345,1788,.28),(1253,701,1.85),(1847.7,302,1.85)]:
            for i in range(-4,5):
                self.ground['dkline'].append(Polygon(rect(x+i*.95*m.sin(a),y-i*.95*m.cos(a),3.2,.53,a)))
        for x,y,mat in [(1810,496,'dkbam'),(602,851,'dktup'),(486,1836,'dksoc'),(416,1816,'dkural')]:
            self.sign((x,y),mat,.28)
        # Original open-sided shelters by the platforms.
        for x,y,a in [(626,886,1.84),(1422,365,.29),(399,1815,.28)]:
            for f in [-2.8,2.8]:
                self.solid(rect(x+f*m.cos(a),y+f*m.sin(a),.14,.14),0,2.8,'dkmetal')
            self.solid(rect(x,y,6.6,2.2,a),2.75,2.98,'dkteal')
            self.solid(rect(x,y,4.5,.55,a),.33,.54,'dkwood')
        # Steel sunflowers at the BAM market. Folded yellow blades, dark discs, green stems.
        for x,y,z,r,theta in [(1811.9,539,3.55,1.04,.18),(1810.9,542.4,4.14,1.21,.25)]:
            self.solid(rect(x+.42,y,.16,.16),0,z,'dkgreen')
            self.solid(rect(x+.34,y,.44,.17),z-.08,z+.08,'dkgreen')
            for side in [-1,1]:
                q=[(x+.42,y,2.2),(x+.29,y+side*.74,2.72),(x+.15,y+side*1.25,1.77),
                   (x+.30,y+side*.6,1.89)]
                self.quad('dkgreen',*q);self.quad('dkgreen',*q[::-1])
            def petal(a,d,t):
                return (x-t-m.sin(theta)*d*m.cos(a),y+m.cos(theta)*d*m.cos(a),z+d*m.sin(a))
            for i in range(22):
                a=i*m.tau/22
                edge=[petal(a+j*m.tau/22,r,0)for j in [0,1]]
                rear=[petal(a+j*m.tau/22,r*.97,-.28)for j in [0,1]]
                self.meshes['dkbase'].append(((*edge[0],.5+.5*m.cos(a),.5+.5*m.sin(a)),(x-.07,y,z,.5,.5),(*edge[1],.5+.5*m.cos(a+m.tau/22),.5+.5*m.sin(a+m.tau/22))))
                self.meshes['dkgreen'].append(((*rear[1],1,1),(x+.28,y,z,.5,.5),(*rear[0],0,0)))
                self.quad('dkgreen',edge[0],edge[1],rear[1],rear[0])
                q=[edge[0],petal(a+.105,r*1.4,.29),petal(a+.19,r*1.27,.3),edge[1]]
                self.quad('dkyellow',*q);self.quad('dkyellow',*q[::-1])
        for x,y,h,c in [(1851,332,8.7,2),(1846,352,7.5,1),(1844,366,8.5,4),
                        (1859,305,9.6,0),(1822,440,7,2)]:
            self.trees.append((x,y,h,c))
        return seeds
    def make(self):
        for b in BUILDINGS:self.make_building(b)
        seeds=self.roads()
        details(self)
        yards(self)
        junction(self)
        garages(self)
        lanes(self)
        volzka(self)
        stop(self)
        nikyard(self)
        yard43(self)
        sector(self)
        idalnia(self)
        self.poles=[p for p in self.poles if m.dist(p[:2],(1817.17,425.8))>2]
        collision=STRtree(self.footprints+self.obstacles+[Polygon(p) for p in self.solids])
        rng=self.random
        X0,Y0,X1,Y1=BOUNDS
        area=(X1-X0)*(Y1-Y0)/SPAN**2
        seeds.extend((rng.uniform(X0+3,X1-3),rng.uniform(Y0+3,Y1-3))for _ in range(round(3800*area)))
        grid=set()
        for x,y in seeds:
            g=int((x-X0)/5.5),int((y-Y0)/5.5)
            if g in grid or not (X0+4<x<X1-4 and Y0+4<y<Y1-4):continue
            if 1755<x<1868 and 558<y<625:continue
            if 1830<x<1880 and 280<y<372:continue
            if len(collision.query(Point(x,y),predicate='dwithin',distance=1.75)):continue
            grid.add(g)
            self.trees.append((round(x,2),round(y,2),round(rng.uniform(6,15),2),rng.choice([0,1,1,2,3,4,4,6])))
        # Merge ground layers once so all junctions share the same surface and UV grid.
        for mat,depth,step in [('dkwater',.022,10),('dkpath',.035,2.8),('dkpave',.05,3.5),
                               ('dkroad',.085,4.4),('dkline',.103,4),('dkrail',.118,2)]:
            if mat not in self.ground:continue
            surface=union_all(self.ground[mat],grid_size=.005).intersection(box(*BOUNDS))
            self.ground[mat]=surface
            self.lid(surface,depth,mat,step)
            if mat=='dkroad':
                # A small raised kerb follows the outside of the merged carriageways.
                # Intersections stay open, including access to the courtyards.
                apron=surface.buffer(.185,quad_segs=1).difference(surface)
                self.lid(apron,.179,'dkraw',2.13)
                for poly in parts(apron,'Polygon'):
                    for ring in [poly.exterior,*poly.interiors]:
                        pts=list(ring.coords)
                        for a,b in zip(pts,pts[1:]):
                            if m.dist(a,b)<.01:continue
                            self.wall('dkbase',b,a,.023,.179,m.dist(a,b)/2,.08)
        # The ATB forecourt lies a metre below the street (src/terrace.py).
        terrace.floor(self)
        terrace.sink(self)
        terrace.finish(self)
        return self
