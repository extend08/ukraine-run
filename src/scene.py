"""Original geometry of the selected city.
All coordinates use local metres with Z up. Texture V runs bottom to top.
"""
from collections import defaultdict
import math as m
import random
from shapely import (LineString, Point, Polygon, box, STRtree, constrained_delaunay_triangles,
                     orient_polygons, union_all, make_valid)
from .district import BUILDINGS, LANDMARKS, MARKED, PASSAGES, CITY, ROADS, WAYS, INFO, SPAN, BOUNDS, hook, unmarked
from .geodata import parts
from .frontage import Elevation
from .kit import rect
from .sector import sector
from . import typical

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
        if hook('outline',self,b,p):return
        if key not in PASSAGES: # A covered walkway stays open at the ground.
            self.footprints.append(p)
        if hook('building',self,b,p):return
        if typical.building(self,b,p):return
        levels=b['floors'] or (1 if p.area<120 else 2 if p.area<380 else 3 if p.area<510 else 5)
        if b['kind']=='apartments' and not b['floors']: levels=5
        h=b['height'] or levels*3.1+.45
        mark=MARKED.get(key,{})
        fac=mark.get('facade',(key%8)if levels<5 else (12+key%3))
        sign=mark.get('sign')
        if key in LANDMARKS:
            _,levels,h,fac,sign=LANDMARKS[key]
        self.volumes.append((key,levels,h))
        roof=('dkroof','dkzinc','dkrose','dkblue')[key%4] if levels<4 else 'dkroof'
        roof=mark.get('roof',roof)
        self.lid(p,h,roof)
        if not mark.get('walls',True):return  # The details draw them.
        pts=list(p.exterior.coords)
        longest=max(m.dist(a,c)for a,c in zip(pts,pts[1:]))
        for a,c in zip(pts,pts[1:]):
            L=m.dist(a,c)
            if L<.01:continue
            u=(c[0]-a[0])/L; v=(c[1]-a[1])/L
            def at(s,d=0):
                return (a[0]+s*u+v*d,a[1]+s*v-u*d)
            if b['floors']>=5 or key<0 or mark.get('style'):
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
                    if mark.get('kiosk'):z=h-1.18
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
    def crossing(self,x,y,a,half=4):
        """Zebra stripes across a street, a is the direction of the street."""
        for i in range(-half,half+1):
            self.ground['dkline'].append(Polygon(rect(x+i*.95*m.sin(a),y-i*.95*m.cos(a),3.2,.53,a)))
    def shelter(self,x,y,a):
        """An original open-sided shelter by a platform."""
        for f in [-2.8,2.8]:
            self.solid(rect(x+f*m.cos(a),y+f*m.sin(a),.14,.14),0,2.8,'dkmetal')
        self.solid(rect(x,y,6.6,2.2,a),2.75,2.98,'dkteal')
        self.solid(rect(x,y,4.5,.55,a),.33,.54,'dkwood')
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
                    if WAYS.get(r['id'],{}).get('masts',True):
                        self.poles.append((pt.x,pt.y,a,'rail'))
                continue
            if w>=5:
                self.ground['dkroad'].append(line.buffer(w/2,quad_segs=3))
                self.ground['dkpath'].append(line.buffer(w/2+(2.15 if w>=8 else .55),quad_segs=3))
            else:self.ground['dkpave'].append(line.buffer(w/2,quad_segs=2))
            if w>=8:
                for i in range(4,int(line.length-4),9):
                    p=line.interpolate(i); q=line.interpolate(i+3.8)
                    if unmarked(r['id'],p.x,p.y):continue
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
        hook('ground',self)
        typical.ground(self)
        return seeds
    def make(self):
        for b in BUILDINGS:self.make_building(b)
        seeds=self.roads()
        hook('scene',self)
        typical.scene(self)
        sector(self)
        hook('after_houses',self)
        collision=STRtree(self.footprints+self.obstacles+[Polygon(p) for p in self.solids])
        rng=self.random
        X0,Y0,X1,Y1=BOUNDS
        area=(X1-X0)*(Y1-Y0)/SPAN**2
        seeds.extend((rng.uniform(X0+3,X1-3),rng.uniform(Y0+3,Y1-3))for _ in range(round(3800*area)))
        for shape in CITY.get('green',()):  # Parks and woods of the map.
            p=Polygon(shape).buffer(0); x0,y0,x1,y1=p.bounds
            spots=((rng.uniform(x0,x1),rng.uniform(y0,y1))for _ in range(round((x1-x0)*(y1-y0)/75)))
            seeds.extend(s for s in spots if p.covers(Point(s)))
        grid=set()
        open_ground=INFO.get('no_trees',())
        for x,y in seeds:
            g=int((x-X0)/5.5),int((y-Y0)/5.5)
            if g in grid or not (X0+4<x<X1-4 and Y0+4<y<Y1-4):continue
            if any(x0<x<x1 and y0<y<y1 for x0,y0,x1,y1 in open_ground):continue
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
        hook('relief',self)
        return self
