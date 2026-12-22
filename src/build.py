"""Build the city for Unreal: build/world.js, map data and material credits.

    python -m src.build
    python tools/unreal/export_world.py

The second command turns build/world.js into the meshes the game loads.
"""
from __future__ import annotations
import base64
import gzip
from io import BytesIO
import json
import math
import shutil
import struct
from shapely import Polygon
from . import terrace
from .district import (ROOT, SPAN, BOUNDS, START, POIS, CITY, ROADS, BUILDINGS, LANDMARKS,
                       TRAM, buses, extra_buildings)
from .dunaiska import dunaiska_footprints
from .fences import GARDEN
from .materials import texture_set
from .scene import Scene
from .school import missing_school
from .surfaces import source_files,credits
from .yard import FIELD

BUILD=ROOT/'build'
DATA=ROOT/'Unreal/UkraineRun/Content/DniproData'

def encode(buf):
    return base64.b64encode(buf).decode('ascii')

def stall_spots():
    """The ATB market stalls (district.extra_buildings ids -5..-9) face the
    forecourt and the shop: their fronts look along +u of their .28 frame."""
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


def write_world(scene,tex):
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

def write_map_data(folder):
    """The adapted OpenStreetMap database that ODbL asks to ship with the game."""
    folder.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'data/city.json',folder/'city.json')
    structures=list(extra_buildings())+missing_school()
    for structure in structures:
        if structure['id']==-100:
            footprint=dunaiska_footprints(structure,None)[0]
            structure['pts']=list(footprint.exterior.coords)
    (folder/'district.json').write_text(json.dumps(dict(
        attribution='© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
        projection='Local east/north metres. X = 1120 + (longitude - 34.6762)*73950. Y = 1120 + (latitude - 48.47092)*111200.',
        notes='Clipped ways in city.json. Estimated structures have negative IDs. Transit lines are short simulated loops. Landmarks specify display name, levels, height, facade index, sign ID. POIs specify X, Y, label, Ukrainian label, radius.',
        start=START,places=POIS,structures=structures,landmarks=LANDMARKS,
        stadium42=FIELD,kindergarten29=GARDEN,
        tram=TRAM,buses=buses()),ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    BUILD.mkdir(exist_ok=True)
    DATA.mkdir(parents=True,exist_ok=True)
    (DATA/'Materials-CC0.txt').write_text(credits(),encoding='utf8',newline='\n')
    world=Scene().make()
    materials=texture_set()
    assert set(world.meshes)<=materials.keys(),set(world.meshes)-materials.keys()
    write_world(world,materials)
    # Last: it replaces outlines in the shared building records.
    write_map_data(BUILD/'map-data')
    print('Done: build/world.js')
