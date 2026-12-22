"""Build the city for Unreal: build/world.js, map data and material credits.

    python -m src.build [--city poltava-center]
    python tools/unreal/export_world.py

The second command turns build/world.js into the meshes the game loads.
"""
from __future__ import annotations
import argparse
import base64
import gzip
from io import BytesIO
import json
import shutil
import struct
from .city import DEFAULT, ROOT, choose

BUILD=ROOT/'build'
DATA=ROOT/'Unreal/UkraineRun/Content/DniproData'

def encode(buf):
    return base64.b64encode(buf).decode('ascii')

def write_world(scene,tex,path):
    from .district import SPAN, BOUNDS, START, POIS, CITY, ROADS, TRAM, buses, hook
    from .game import describe
    from .surfaces import source_files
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
    extra=hook('world',default={})
    obj=dict(start=START,places=POIS,span=SPAN,bounds=list(BOUNDS),materials=lookup,batches=batches,
             xyz=encode(gzip.compress(data,compresslevel=5,mtime=0)),
             trees=scene.trees,lights=scene.poles,
             flora=[[k,round(x,2),round(y,2),round(z,3),round(a,2),round(s,2)] for k,x,y,z,a,s in scene.flora],
             benches=scene.benches,props=scene.props+extra.get('props',[]),buildings=[list(p.exterior.coords) for p in scene.footprints],
             stadium=extra.get('stadium',[]),solids=scene.solids,cameraWalls=scene.camera_walls,
             water=CITY['water'],roads=ROADS,tram=TRAM,buses=buses(),
             credits=CITY['attribution'],holes=extra.get('holes',[]),city=describe())
    path.write_text('const WORLD='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf8')

def write_map_data(folder):
    """The adapted OpenStreetMap database that ODbL asks to ship with the game."""
    from .district import HERE, START, POIS, LANDMARKS, TRAM, buses, hook
    folder.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(HERE.folder/'map.json',folder/'city.json')
    north,east=HERE.scale
    (folder/'district.json').write_text(json.dumps(dict(
        attribution='© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
        projection=f'Local east/north metres. X = 1120 + (longitude - {HERE.longitude})*{east}. Y = 1120 + (latitude - {HERE.latitude})*{north}.',
        notes='Clipped ways in city.json. Estimated structures have negative IDs. Transit lines are short simulated loops. Landmarks specify display name, levels, height, facade index, sign ID. POIs specify X, Y, label, Ukrainian label, radius.',
        start=START,places=POIS,landmarks=LANDMARKS,**hook('map_data',default={}),
        tram=TRAM,buses=buses()),ensure_ascii=False,indent=2),encoding='utf8')

def output(slug):
    """Files of the first city stay in build/, the others have a folder there."""
    return BUILD if slug==DEFAULT else BUILD/slug

def main():
    parser=argparse.ArgumentParser(description='Build a city for the game.')
    parser.add_argument('--city',default=DEFAULT,help='a folder in cities/')
    city=choose(parser.parse_args().city)
    from .materials import texture_set
    from .scene import Scene
    from .surfaces import credits
    folder=output(city.slug)
    folder.mkdir(parents=True,exist_ok=True)
    DATA.mkdir(parents=True,exist_ok=True)
    (DATA/'Materials-CC0.txt').write_text(credits(),encoding='utf8',newline='\n')
    world=Scene().make()
    materials=texture_set()
    assert set(world.meshes)<=materials.keys(),set(world.meshes)-materials.keys()
    write_world(world,materials,folder/'world.js')
    # Last: it replaces outlines in the shared building records.
    write_map_data(folder/'map-data')
    print('Done:',(folder/'world.js').relative_to(ROOT).as_posix())

if __name__=='__main__':
    main()
