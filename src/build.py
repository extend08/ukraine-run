"""Build the 32x32 Aurora district and its offline, 1:1 WebGL companion."""
from __future__ import annotations
import argparse
import base64
from collections import defaultdict
import gzip
from io import BytesIO
import json
import math
from pathlib import Path
import struct
from shapely import box, STRtree, union_all, set_precision, Point, Polygon, LineString
from . import aurora, module, terrace
from .district import (ROOT, SIZE, SCALE, SPAN, BOUNDS, START, POIS, CITY, ROADS, BUILDINGS,
                       TRAM, buses, tram_route, rect)
from .scene import Scene, triangles
from .yard import FIELD
from .sedan import write_sedans
from .materials import texture_set
from .surfaces import source_files,credits
from .scripts import compile_scripts

BUILD=ROOT/'build'
OUT=ROOT/'package'
STEP=10*SCALE

def clip(verts,axis,limit,above):
    # Interpolate XYZ and UV at every cut to avoid seams across adjacent tiles.
    if not verts:return []
    v=verts[-1]
    keep=(v[axis]>=limit) if above else (v[axis]<=limit)
    out=[]
    for w in verts:
        inside=(w[axis]>=limit) if above else (w[axis]<=limit)
        if keep!=inside:
            t=(limit-v[axis])/(w[axis]-v[axis])
            out.append(tuple(i+(j-i)*t for i,j in zip(v,w)))
        if inside:out.append(w)
        v,keep=w,inside
    return out

def partition(meshes):
    result=[defaultdict(list) for _ in range(SIZE*SIZE)]
    def tile_idx(x):return max(0,min(SIZE-1,int(x//STEP)))
    for mat,tris in meshes.items():
        for tri in tris:
            x0,x1,y0,y1=(tile_idx(f(v[i] for v in tri))for i in (0,1)for f in (min,max))
            for j in range(y0,y1+1):
                for i in range(x0,x1+1):
                    v=tri
                    if x0!=x1 or y0!=y1 or i in (0,SIZE-1) or j in (0,SIZE-1):
                        for k,pos in enumerate((i,j)):
                            v=clip(clip(v,k,pos*STEP,True),k,(pos+1)*STEP,False)
                    if len(v)<3:continue
                    q=[(x/SCALE-i*10-5,y/SCALE-j*10-5,z/SCALE,u,t)for x,y,z,u,t in v]
                    for h in range(2,len(q)):
                        result[i+SIZE*j][mat].append((q[0],q[h-1],q[h]))
    return result

def decor(scene):
    # Compact low-poly versions for the engine's tile batches.
    for x,y,h,c in scene.trees:
        scene.solid(rect(x,y,.4,.4),0,h*.64,'dkwood')
        mid=h*.62
        ring=[(x+math.cos(k*math.tau/5)*h*.32,y+math.sin(k*math.tau/5)*h*.32,mid)for k in range(5)]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            scene.meshes[f'dkleaf{c}'].append(((*a,0,0),(*b,1,0),(x,y,h,.5,1)))
            scene.meshes['dkleaf5'].append(((*b,0,1),(*a,1,1),(x,y,h*.32,.5,0)))
    for x,y,a,k in scene.poles:
        if k=='rail':continue
        scene.solid(rect(x,y,.18,.18),0,7.5,'dkmetal')
        scene.solid(rect(x-.5*math.sin(a),y+.5*math.cos(a),.5,1.5,a),7.45,7.8,'dklamp')

def build_tiles(scene,tex):
    out=BUILD/'hak'
    out.mkdir(parents=True,exist_ok=True)
    for k,im in tex.items():
        im.convert('RGB').save(out/(k+'.tga'))
    decor(scene)
    print('Partitioning',sum(map(len,scene.meshes.values())),'triangles...',flush=True)
    tiles=partition(scene.meshes)
    obstacles=scene.footprints+scene.water+[Polygon(p) for p in scene.solids]
    index=STRtree(obstacles)
    roads=[LineString(r['pts']).buffer(r['width']/2,quad_segs=1) for r in ROADS if r['width']>=5]
    roadindex=STRtree(roads)
    maxfaces=0
    for n,tile in enumerate(tiles):
        i=n%SIZE;j=n//SIZE
        x=i*STEP;y=j*STEP
        boundary=box(x,y,x+STEP,y+STEP)
        # Use a common centimetre grid on both sides of tile boundaries.
        b=union_all([obstacles[l]for l in index.query(boundary)],grid_size=.01)
        b=b.intersection(boundary,grid_size=.01).buffer(0)
        street=union_all([roads[l]for l in roadindex.query(boundary)],grid_size=.01).buffer(0)
        free=boundary.difference(b,grid_size=.01)
        faces=[]
        for p,mat in [(b,7),(free.intersection(street,grid_size=.01),4),(free.difference(street,grid_size=.01),3)]:
            for tri in triangles(p):
                faces.append((tuple(((vx-x)/SCALE-5,(vy-y)/SCALE-5,0.) for vx,vy in tri),mat))
        maxfaces=max(maxfaces,len(faces))
        a,b1,c,d=[(u,v,0,u+5,v+5)for u,v in [(-5,-5),(5,-5),(5,5),(-5,5)]]
        tile['dkgrass']=[(a,b1,c),(a,c,d)]
        aurora.write_tile(out,n,tile,faces)
        if n%256==255: print(n+1,'/1024 tiles',flush=True)
    print('Walkmesh max faces',maxfaces,flush=True)
    aurora.write_set(out,SIZE)
    aurora.write_cars(out)
    write_sedans(out)
    (out/'dkcitypalstd.itp').write_bytes(module.tileset_palette())
    (OUT/'hak').mkdir(exist_ok=True)
    module.write_erf(OUT/'hak/dkcity.hak',out)

def module_build():
    points=[(x/SCALE,y/SCALE,n)for x,y,n,*_ in POIS]
    start=START[0]/SCALE,START[1]/SCALE,START[2]
    def scaled(seq):return [(x/SCALE,y/SCALE)for x,y in seq]
    hooks=dict(Mod_OnClientEntr='km_enter',Mod_OnPlrChat='km_chat',Mod_OnClientLeav='km_leave')
    files=module.module_resources(SIZE,start,hooks,points)
    stage=BUILD/'mod'
    stage.mkdir(parents=True,exist_ok=True)
    for k,v in files.items():(stage/k).write_bytes(v)
    compile_scripts(stage,start,points,scaled(tram_route()),[scaled(r)for r in buses()])
    (OUT/'modules').mkdir(exist_ok=True)
    module.write_erf(OUT/'modules/Ukraine Run.mod',stage)

def encode(buf):
    return base64.b64encode(buf).decode('ascii')

def stall_spots():
    """The ATB market stalls (district.extra_buildings ids -5..-9) face the
    forecourt and the shop: their fronts look along +u of their .28 frame."""
    from .district import BUILDINGS
    spots=[]
    ux,uy=math.cos(.28),math.sin(.28)
    for b in BUILDINGS:
        if b['id'] in (-5,-6,-7,-8,-9):
            p=Polygon(b['pts'])
            cx,cy=p.centroid.x,p.centroid.y
            # The front edge: as far along +u as the stall reaches.
            reach=max((x-cx)*ux+(y-cy)*uy for x,y in p.exterior.coords)
            spots.append(['stall',round(cx+ux*reach,2),round(cy+uy*reach,2),.28])
    return spots


def web_data(scene,tex):
    lookup={}
    original=dict(source_files())
    for key,im in tex.items():
        if key in original:
            lookup[key]='data:image/jpeg;base64,'+encode(original[key].read_bytes())
            continue
        buf=BytesIO()
        im.save(buf,format='JPEG',quality=91,subsampling=0)
        lookup[key]='data:image/jpeg;base64,'+encode(buf.getvalue())
    # Groups are stored using Z-up map coordinates as five little-endian floats.
    # Browsers rotate them onto a Y-up scene. Roads and facades share the game source.
    data=bytearray()
    batches={}
    fmt=struct.Struct('<fffff')
    for mat,ts in scene.meshes.items():
        batches[mat]=len(ts)*3
        for tri in ts:
            for p in tri:data.extend(fmt.pack(*p))
    obj=dict(start=START,places=POIS,span=SPAN,bounds=list(BOUNDS),materials=lookup,batches=batches,
             xyz=encode(gzip.compress(data,compresslevel=5,mtime=0)),
             trees=scene.trees,lights=scene.poles,
             flora=[[k,round(x,2),round(y,2),round(z,3),round(a,2),round(s,2)] for k,x,y,z,a,s in scene.flora],
             benches=scene.benches,props=scene.props+stall_spots(),buildings=[list(p.exterior.coords) for p in scene.footprints],
             stadium=FIELD,solids=scene.solids,cameraWalls=scene.camera_walls,
             water=CITY['water'],roads=ROADS,tram=TRAM,buses=buses(),
             credits=CITY['attribution'],holes=terrace.hole())
    (BUILD/'world.js').write_text('const WORLD='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8')

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--only',choices=['module','hak','web','all'],default='all')
    only=args.parse_args().only
    BUILD.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    (OUT/'Materials-CC0.txt').write_text(credits(),encoding='utf8')
    if only!='module':
        world=Scene().make()
        materials=texture_set()
        assert set(world.meshes)<=materials.keys(),set(world.meshes)-materials.keys()
        if only in ('web','all'):web_data(world,materials)
        if only in ('hak','all'):build_tiles(world,materials)
    if only in ('module','all'):module_build()
    print('Done:',only)
