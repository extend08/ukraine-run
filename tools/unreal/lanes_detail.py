"""UE-only street details. Run with python -B tools/unreal/lanes_detail.py.

The private houses are on mapped footprints on 2nd Vechirnii Lane, south
of the existing src.lanes corner. The finishes are a composite of houses
in the BAM walks, not an address-by-address identification. The ATB stair
and work area are set between the market drive and the existing shop canopy.
Only original geometry and the district's own textures are used.

Visual references: youtube.com/watch?v=Opa4-qecfas (04:24, 12:04, 28:24),
youtube.com/watch?v=bmnvWzYhcmE (05:50) and
tiktok.com/@dimas_mir1/video/7286492255051861254 (ATB refurbishment).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from math import atan2, cos, dist, pi, sin, tau
from pathlib import Path
from random import Random

import numpy as np
from shapely import LineString, Point, Polygon, orient_polygons

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.district import BUILDINGS
from src.kit import beam, block as _block, frame, local_rect as _rect, rect
from src.scene import Scene
from city_details.junction import L  # cities/kamianske-bam/details
from city_details.lanes import A, Q
from tools.unreal.export_world import DEFAULT_OUTPUT, HEADER, SECTION, VERTEX, encode

DATA = DEFAULT_OUTPUT
STREET = LineString([Q(-.79, -113.9), Q(-.4, -335.6)])
PINS = [(1535.12, 280.51, 286, 324), (1802.02, 563.13, 106, 60)]
TINTS = {
    'peach': ('dkstucco', (255, 185, 141)),
    'bluewash': ('dkstucco', (164, 210, 228)),
    'terracotta': ('dgslate', (255, 136, 93)),
    'umber': ('dkribs', (202, 147, 128)),
}


def triangle(g, material, a, b, c):
    g.meshes[material].append(((*a, 0, 0), (*b, 1, 0), (*c, .5, 1)))


def antenna(g, f, u, z):
    """Small pale dish on a triangular wall bracket with an offset feed arm."""
    dish = []
    for i in range(20):
        t = i*tau/20
        dish.append(f(u+.405*cos(t), -.59+.157*sin(t), z+.389*sin(t)))
    for start, end in zip(dish, dish[1:]+dish[:1]):
        triangle(g, 'dkivory', f(u, -.486, z), start, end)
        beam(g, 'dkzinc', start, end, .009)
    for h in [z, z-.42]:
        beam(g, 'dkmetal', f(u, -.062, h), f(u, -.476, z), .024)
    beam(g, 'dkmetal', dish[15], f(u, -1.01, z+.09), .014)
    _block(g, f, u, -1.0, .108, .145, z+.05, z+.154, 'dkdark')
    beam(g, 'dkmetal', f(u, -.058, z), f(u-.05, -.058, z-.73), .011)


def side_windows(g, a, b, coat, trim, index):
    """Re-clad the visible returns in the same plaster as the street gable."""
    f=frame(*a,atan2(b[1]-a[1],b[0]-a[0]))
    length=dist(a,b)
    g.wall(coat,f(0,-.042),f(length,-.042),.345,3.56,length/3,1)
    g.wall('dkfilth',f(0,-.057),f(length,-.057),.005,.345,length/2.7,.19)
    _block(g,f,length*.5,-.083,length,.078,3.389,3.565,trim)
    for j in range(2):
        x=length*(.262+.409*j)
        _block(g,f,x,-.127,1.516,.155,1.052,2.64,'dkivory')
        v=.25*((index+j)%3)
        pane=[(*f(x+u,-.221,z),s,v+t) for u,z,s,t in [
            (-.684,1.132,.005,.003),(.684,1.132,.246,.003),(.684,2.552,.246,.247),(-.684,2.552,.005,.247)]]
        g.meshes['dkglass'].extend(((pane[0],pane[1],pane[2]),(pane[0],pane[2],pane[3])))
        _block(g,f,x,-.236,.055,.031,1.105,2.56,'dkivory')
        _block(g,f,x,-.177,1.685,.297,.991,1.082,'dkzinc')


def frontage(g, b, i, coat, trim):
    p = orient_polygons(Polygon(b['pts']).simplify(.12))
    assert len(p.exterior.coords) == 5 and p.area < 120 and not b['floors']
    pts = list(p.exterior.coords)
    a, c = min(zip(pts, pts[1:]), key=lambda pair: STREET.distance(LineString(pair).centroid))
    angle = atan2(c[1]-a[1], c[0]-a[0])
    f = frame(*a, angle)
    length = dist(a, c)
    half = length/2
    depth = max((v-a[1])*cos(angle)-(u-a[0])*sin(angle) for u,v in pts)
    # These are low flat-roof boxes in the original world. Cover only their
    # street face. All ridge and roof work sits above the old 3.55 m roof.
    eave, ridge = 3.57, 3.57+half*(.49,.62,.57,.54)[i%4]
    roof = 'terracotta' if i%3==1 else 'dgslate'
    front=pts.index(a)
    side_windows(g,pts[(front-1)%4],a,coat,trim,i)
    side_windows(g,c,pts[(front+2)%4],coat,trim,i+1)
    g.wall(coat, f(0,-.035), f(length,-.035), .34, eave, length/3, 1.1)
    g.wall('dkfilth', f(0,-.044), f(length,-.044), .008, .34, length/2.7, .19)
    for v,side in [(-.035,-1),(depth,1)]:
        ends=[f(0,v,eave), f(length,v,eave)]
        if side>0:ends.reverse()
        triangle(g,coat,*ends,f(half,v,ridge))
        _block(g,f,half,v,length+.13,.184,eave-.139,eave+.084,trim)
    for side in (-1,1):
        x=half+side*(half+.394)
        a1,a2=f(x,-.42,eave+.016),f(x,depth+.42,eave+.016)
        p1,p2=f(half,-.42,ridge+.22),f(half,depth+.42,ridge+.22)
        face=[a1,a2,p2,p1]
        g.quad(roof,*(face if side>0 else face[::-1]),depth/3.83,1.62)
        beam(g,trim,a1,p1,.071)
        beam(g,trim,a2,p2,.071)
        beam(g,'dkzinc',a1,a2,.045)
        beam(g,'dkzinc',a1,f(half+side*(half+.059),-.117,eave-.21),.042)
        _block(g,f,half+side*(half+.057),-.119,.088,.085,.21,eave-.21,'dkzinc')
    beam(g,'dkoxide',f(half,-.51,ridge+.24),f(half,depth+.49,ridge+.24),.089)
    _block(g,f,half-1.79,depth*.68,.54,.61,ridge-.6,ridge+.62,'dgblock')
    _block(g,f,half-1.79,depth*.68,.68,.74,ridge+.62,ridge+.74,'dkbase')
    _block(g,f,half,-.083,1.02,.12,4.02,5.22,'dkivory')
    _block(g,f,half,-.157,.81,.057,4.125,5.127,'dkdark')
    for h in [4.37,4.53,4.69,4.85]:
        _block(g,f,half,-.219,.81,.06,h,h+.098,trim)
    for j in range(3):
        u=half+(j-1)*length*.293
        _block(g,f,u,-.083,1.38,.084,1.01,2.71,trim)
        _block(g,f,u,-.133,1.21,.051,1.08,2.65,'dkivory')
        left=.25*((i+j)%4)
        pane=[(*f(u+offset,-.173,z),left+du,.25*(i%3)+dv) for offset,z,du,dv in [
            (-.534,1.15,.003,.003),(.534,1.15,.247,.003),(.534,2.59,.247,.247),(-.534,2.59,.003,.247)]]
        g.meshes['dkglass'].extend(((pane[0],pane[1],pane[2]),(pane[0],pane[2],pane[3])))
        _block(g,f,u,-.187,.054,.032,1.135,2.615,'dkivory')
        _block(g,f,u,-.187,1.092,.034,2.14,2.201,'dkivory')
        _block(g,f,u,-.183,1.51,.252,.977,1.044,'dkzinc')
        _block(g,f,u,-.136,1.5,.184,2.697,2.804,trim)
        if i%3!=1:
            triangle(g,trim,f(u-.732,-.17,2.79),f(u+.732,-.17,2.79),f(u,-.17,3.044))
            for k in (-1,1):
                _block(g,f,u+k*.764,-.104,.18,.064,1.081,2.612,trim)
    if i%3!=2:
        antenna(g,f,half+1.62,4.285)


def plot(g,f,left,end,variant):
    """Split the front into cast panels and an offset pair of metal gates."""
    gate=left+4.2 if variant%2 else end-4.3
    paint=('dggate','umber','dgwine','dkteal')[variant%4]
    masonry=('dgwhite','dlslabs','dgblock','dlslabs')[variant%4]
    h=1.24+.12*(variant%3)
    _block(g,f,(left+end)*.5,0,end-left,.165,.02,.212,'dkfilth')
    g.solids.append(_rect(f,(left+end)*.5,0,end-left,.33))
    for lo,hi in [(left,gate-1.96),(gate+1.96,end)]:
        count=max(1,round((hi-lo)/2.5))
        pitch=(hi-lo)/count
        for j in range(count):
            a=lo+pitch*j
            b=a+pitch
            g.wall(masonry,f(a,-.071),f(b,-.071),.212,h)
            g.wall(masonry,f(b,.071),f(a,.071),.212,h)
            _block(g,f,(a+b)/2,0,pitch,.163,h,h+.055,'dkstone')
            if j or a==left:_block(g,f,a,0,.171,.248,.01,h+.09,'dkraw')
            if variant%3==0:
                for k in range(4):_block(g,f,a+(2*k+1)*pitch/8,-.087,.208,.037,.445,.548,'dkbase')
            if variant%3!=1:
                for k in range(2):
                    x=a+pitch*(.25+.5*k)
                    arc=[f(x+pitch*.244*cos(t*pi/8),0,h+.052+.423*sin(t*pi/8)) for t in range(9)]
                    for p,q in zip(arc,arc[1:]):beam(g,'dkstone',p,q,.044)
        if hi==end:_block(g,f,end,0,.171,.248,.01,h+.09,'dkraw')
    for side in [-1,1]:
        u=gate+side*1.956
        _block(g,f,u,0,.336,.311,0,2.034,'dgblock')
        _block(g,f,u,0,.408,.385,2.034,2.146,'dkzinc')
        x=gate+side*.88
        _block(g,f,x,0,1.739,.16,.208,1.947,paint)
        for z in [.216,1.873]:_block(g,f,x,-.094,1.74,.045,z,z+.062,'dkmetal')
        for j in range(9):_block(g,f,x-.793+j*.198,-.091,.022,.024,.29,1.868,paint)
        _block(g,f,x+side*.81,-.139,.06,.09,.788,.995,'dkzinc')
    _block(g,f,gate-.131,-.136,.049,.058,.857,1.242,'dkmetal')
    _block(g,f,gate+2.483,-.099,.408,.107,.78,1.174,paint)
    _block(g,f,gate+2.483,-.166,.33,.044,1.041,1.077,'dkdark')
    # Flowers at the wall foot, with the pavement clear of stems.
    rng=Random(321+variant)
    u=left+9 if gate<left+6 else left+3
    for _ in range(21):
        x,y=u+rng.uniform(-1.61,1.61),rng.uniform(-.34,-.18)
        z=rng.uniform(.21,.63)
        quad=f(x,y,z)
        for sign in (-1,1):
            g.quad('dkleaf4',f(x-.083,y-sign*.071,.043),f(x+.074,y+sign*.061,.043),
                   f(x+.054,y+sign*.064,z*.76),quad)
        _block(g,f,x,y,.093,.095,z-.039,z+.032,rng.choice(('dkgold','dkivory','dkrose')))


def houses(g):
    # These OSM ways all retain the generic single-storey extrusion in the
    # source scene. Do not re-cover the pitched roofs along Andriivska.
    finishes=[
        (946750389,'dgwhite','dkblue'),(946750388,'peach','dkrose'),
        (946750387,'dkcream','dkwood'),(946750384,'bluewash','dkivory'),
        (946745941,'dgwhite','dkteal'),(1450792038,'dkcream','dkivory'),
        (1450792039,'dgblock','dkpatina'),(1450792040,'peach','dk19red'),
        (1450792041,'dkstucco','dkblue'),(1450792042,'bluewash','dksky'),
        (1450792043,'dkcream','dkwood')]
    buildings={b['id']:b for b in BUILDINGS}
    for i,(key,coat,trim) in enumerate(finishes):
        frontage(g,buildings[key],i,coat,trim)
    east=frame(*Q(6.54,-170.61),A-pi/2)
    for i in range(6):plot(g,east,i*20.4+.089,(i+1)*20.4-.089,i)
    west=frame(*Q(-7.61,-231.86),A+pi/2)
    for i in range(3):plot(g,west,i*20.12+.089,(i+1)*20.12-.089,7+i)
    west=frame(*Q(-7.61,-294.13),A+pi/2)
    for i in range(2):plot(g,west,i*20.54+.089,(i+1)*20.54-.089,10+i)


def market(g):
    # Local u runs toward the store, v parallel to the existing shop wall.
    # Stay clear of the ATB canopy and the parked cars at both ends.
    def f(u,v,z=None):return L(u-10.36,v-24.49,z)
    g.solids.append(_rect(f,1.752,0,3.512,8.23))
    _block(g,f,1.762,0,3.518,8.22,.001,.124,'dkpave')
    _block(g,f,.382,.197,.75,5.51,.124,.816,'dk19brick')
    _block(g,f,.382,.197,.75,5.51,.816,.873,'dkraw')
    for i in range(5):
        x=.92+.332*i
        z=.724-i*.119
        _block(g,f,x,.197,.332,5.29,.124,z,'dkcon')
        _block(g,f,x+.151,.197,.047,5.29,z,z+.007,'dkivory')
    for y in [-2.54,2.94]:
        _block(g,f,1.242,y,2.484,.173,.124,.864,'dgblock')
        _block(g,f,1.242,y,2.484,.197,.864,.907,'dkzinc')
    for y in [-2.36,.3,2.753]:
        posts=[(.16,.873),(.721,.873),(1.53,.526),(2.42,.243),(2.87,.125)]
        for x,z in posts:beam(g,'dkmetal',f(x,y,z),f(x,y,z+.984),.03)
        for p,q in zip(posts,posts[1:]):
            beam(g,'dkmetal',f(p[0],y,p[1]+.979),f(q[0],y,q[1]+.979),.048)
    # Brick piers, smoked storefront, narrow black ribs on the canopy fascia.
    _block(g,f,3.421,.28,.205,5.688,.124,3.873,'dkbase')
    for y in (-2.448,2.973):_block(g,f,3.28,y,.393,.369,.124,3.04,'dgblock')
    for i in range(4):
        y=-2.183+i*1.216
        _block(g,f,3.306,y+.595,.072,1.194,.194,2.701,'dkdark')
        left=(i%4)*.25
        pane=[(*f(3.254,y+offset,z),left+du,dv) for offset,z,du,dv in [
            (.056,1.066,.242,.754),(1.182,1.066,.009,.754),(1.182,2.633,.009,.99),(.056,2.633,.242,.99)]]
        g.meshes['dkglass'].extend(((pane[0],pane[2],pane[1]),(pane[0],pane[3],pane[2])))
        _block(g,f,3.263,y+.585,.04,1.16,.219,1.0,'dkblue')
        for z in [.14,1.003,2.641]:_block(g,f,3.22,y+.596,.047,1.23,z,z+.068,'dkmetal')
        _block(g,f,3.204,y,.054,.068,.139,2.729,'dkmetal')
    for y in [.115,.361]:beam(g,'dkzinc',f(3.123,y,1.057),f(3.123,y,1.562),.024)
    _block(g,f,2.981,.278,1.01,5.786,2.884,3.927,'dkmetal')
    for k in range(52):_block(g,f,2.433,-2.519+k*.11,.091,.046,2.919,3.933,'dkdark')
    # A stack of pavers still on the delivery pallet.
    for u in (.84,2.302):
        for k in (-1,0,1):_block(g,f,u+.45*k,-3.514,.088,.812,.124,.256,'dkwood')
        for j in range(6):_block(g,f,u,-3.872+j*.143,1.194,.115,.25,.281,'dkwood')
        for k in range(5):
            _block(g,f,u,-3.512,1.12,.763,.282+k*.108,.384+k*.108,'dkpale')
        for k in (-1,1):
            x=u+.29*k
            _block(g,f,x,-3.51,.028,.81,.819,.843,'dkgreen')
            for y in [-3.906,-3.116]:_block(g,f,x,y,.028,.021,.28,.828,'dkgreen')


def validate(g):
    world=json.loads((DATA/'world.json').read_text(encoding='utf8'))
    fleet=json.loads((DATA/'fleet.json').read_text(encoding='utf8'))
    houses=[Polygon(p) for p in world['buildings']]
    fences=[Polygon(p) for p in world['solids']]
    buildings=houses+fences
    roads=[LineString(r['pts']).buffer(r['width']/2) for r in world['roads'] if len(r['pts'])>1]
    cars=[Polygon(rect(c['x'],c['y'],c['length'],c['width'],pi/2-c['yaw'])) for c in fleet['cars']]
    extra=[Polygon(p) for p in g.solids]
    # The side fences of the mapped yards end at the new street fences.
    joint=max(p.intersection(other).area for p in extra for other in fences)
    print(f'Largest overlap with a fence: {joint:.3f} m2')
    assert joint<.1
    for name,things in [('walls',houses),('roads',roads),('cars',cars)]:
        gap=min(p.distance(other) for p in extra for other in things)
        print(f'Closest new solid to {name}: {gap:.2f} m')
        assert gap>.04
    for x,y,drive,look in PINS:
        gap=min(Point(x,y).distance(other) for other in buildings+extra+cars)
        print(f'{x}, {y}: drive {drive}, look {look}, free margin {gap:.2f} m')
        assert gap>1.6


def export():
    g=Scene()
    houses(g)
    market(g)
    validate(g)
    result=defaultdict(list)
    for name,tris in g.meshes.items():
        material,tint=TINTS.get(name,(name,None))
        assert (DATA/'Textures'/(material+'.jpg')).is_file(), material
        blob=encode(np.asarray(tris,dtype=float))
        vertices=np.frombuffer(blob,dtype=VERTEX).copy()
        assert all(np.isfinite(vertices[field]).all() for field in ['p','n','uv'])
        if tint:vertices['rgb'][:,:3]=tint
        result[material].append(vertices.tobytes())
    output=DATA/'Models'/'lanes_detail.dmesh'
    output.parent.mkdir(exist_ok=True)
    total=0
    with output.open('wb') as stream:
        stream.write(HEADER.pack(b'DRN1',len(result)))
        for slug,blobs in result.items():
            binary=b''.join(blobs)
            n=len(binary)//VERTEX.itemsize
            assert n and not n%3
            total+=n//3
            stream.write(SECTION.pack(slug.encode('ascii'),n))
            stream.write(binary)
    output.with_suffix('.json').write_text(json.dumps({'solids':g.solids}),encoding='utf8')
    print(f'{total:,} triangles, {len(result)} sections, {len(g.solids)} solids')


if __name__=='__main__':
    export()
