"""The selected city as the generators use it (metres east, north).

IDs are OpenStreetMap ways, except the negative ones of added buildings.
"""
from shapely import LineString, Polygon

from . import transit
from .city import ROOT, bearing, current
from .kit import rect

HERE=current()
INFO=HERE.info
BOUNDS=HERE.bounds
SPAN=2240               # the frame of the local coordinates, the same for every city
CITY=HERE.map()
PLACES=HERE.places()
_start=INFO['start']
START=(*HERE.point(_start),bearing(_start['heading']))
# East, north, Latin label, Ukrainian label, radius of an objective.
POIS=[(*HERE.point(p),p.get('en',p['name']),p['name'],p.get('radius',12)) for p in PLACES['places']]
# What the map lacks, by OSM id: name, levels, height, facade, sign.
MARKED={int(k):dict(v) for k,v in INFO.get('buildings',{}).items()}
for _key,_mark in MARKED.items():
    if isinstance(_mark.get('sign'),list):  # Text, background, letters, written in place.
        INFO.setdefault('signs',{})[f'dksign{abs(_key)}']=_mark['sign']
        _mark['sign']=f'dksign{abs(_key)}'
LANDMARKS={k:(v.get('name',''),v['levels'],v['height'],v.get('facade',k%8),v.get('sign'))
           for k,v in MARKED.items() if 'levels' in v and 'height' in v}
PASSAGES=set(INFO.get('passages',()))
WAYS={int(k):v for k,v in INFO.get('roads',{}).items()}
ROADS=CITY['roads']
# Details may import the names above. They can add buildings and landmarks.
BUILDINGS=list(CITY['buildings'])
DETAILS=HERE.details()

def hook(name,*args,default=None):
    """Call an optional function of the city's details package."""
    call=getattr(DETAILS,name,None)
    return call(*args) if call else default

BUILDINGS+=hook('buildings',default=[])
for _b in BUILDINGS:
    if _b['id'] in MARKED and _b['id'] not in LANDMARKS:
        _mark=MARKED[_b['id']]
        _b['floors']=_mark.get('levels',_b['floors'])
        _b['height']=_mark.get('height',0 if 'levels' in _mark else _b['height'])

def _private_lanes():
    """Narrow the lanes of the private sector: no centre line, no pavement,
    no street lamps, as on the Rizdvyany lanes. A lane is a residential way
    that mostly runs more than 45 m from any block of flats or school."""
    from shapely import STRtree
    # Anything bigger than a cottage: the two-storey Stalin blocks of
    # Sotsmisto keep their pavements and lamps too.
    blocks=[q for q in (Polygon(b['pts']).buffer(0) for b in BUILDINGS if len(b['pts'])>2 and
            ((b.get('floors') or 0)>=2 or b.get('kind') in ('apartments','school','kindergarten')
             or Polygon(b['pts']).area>320)) if not q.is_empty]
    index=STRtree(blocks)
    for r in ROADS:
        if r['kind'] not in ('residential','unclassified','living_street') or r['width']<8:continue
        line=LineString(r['pts'])
        n=max(2,int(line.length/15))
        far=0
        for i in range(n+1):
            p=line.interpolate(i/n,normalized=True)
            if not any(blocks[j].distance(p)<45 for j in index.query(p.buffer(45))):far+=1
        if far/(n+1)>.7:
            r['width']=6.0
            r['lane']=True
_private_lanes()
for _r in ROADS:
    for _key in ('width','lane'):
        if _key in WAYS.get(_r['id'],{}):_r[_key]=WAYS[_r['id']][_key]

def unmarked(way,x,y):
    """No painted centre line here."""
    return not WAYS.get(way,{}).get('line',True) or \
        any(x0<x<x1 and y0<y<y1 for x0,y0,x1,y1 in INFO.get('unmarked',()))

TRACK={r['id']:r['pts'] for r in ROADS if r['kind']=='tram'}
TRAM=hook('tram',TRACK) or transit.tram_loop(TRACK)

def buses():
    """Closed circuits on the roads, on the right side of the carriageway."""
    if 'buses' in INFO:
        ways={r['id']:[tuple(p) for p in r['pts']] for r in ROADS}
        return [transit.circuit(ways,ids) for ids in INFO['buses']]
    return transit.find_circuits(ROADS,BOUNDS)
