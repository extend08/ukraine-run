"""Extract an ODbL street/building snapshot, with local coordinates in metres."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import urlretrieve
from shapely import LineString, Polygon, box, orient_polygons, make_valid

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://api.openstreetmap.org/api/0.6/map?bbox=34.6470,48.4540,34.7020,48.4880'
# West to the Sotsmisto market, north past Rozarii to the Pivdenna stop.
# The original 2240 m square keeps its coordinates; only the edges move.
BOUNDS = (-560, 0, 2240, 2800)
DISTRICT = box(*BOUNDS)
W = dict(primary=14, secondary=12, tertiary=10, residential=8.4, unclassified=8.4,
         living_street=6, service=5, track=3, footway=2.4, path=1.6, pedestrian=3.5,
         cycleway=2, steps=2, tram=1.5)


def parts(geom, kind):
    if geom.is_empty:
        return
    if geom.geom_type == kind:
        yield geom
    elif hasattr(geom, 'geoms'):
        for g in geom.geoms:
            yield from parts(g, kind)


def coords(line):
    return [[round(x, 2), round(y, 2)] for x, y in line.coords]


def extract():
    raw = ROOT / 'data/south.osm'
    if not raw.exists():
        urlretrieve(URL, raw)
    root = ET.parse(raw)
    nodes = {n.get('id'): ((float(n.get('lon')) - 34.6762) * 73950 + 1120,
                           (float(n.get('lat')) - 48.47092) * 111200 + 1120)
             for n in root.iter('node')}
    houses, paths, ponds = [], [], []
    for way in root.iter('way'):
        t = {i.get('k'): i.get('v') for i in way.iter('tag')}
        ps = [nodes[i.get('ref')] for i in way.iter('nd')]
        wid = int(way.get('id'))
        label = t.get('name:uk', t.get('name', ''))
        if t.get('natural')=='water' and len(ps)>3:
            for p in parts(make_valid(Polygon(ps)).intersection(DISTRICT), 'Polygon'):
                ponds.append(coords(orient_polygons(p).exterior))
        if t.get('building') not in [None,'no','roof'] and len(ps) >= 4 and ps[0]==ps[-1]:
            poly = make_valid(Polygon(ps))
            for p in parts(poly.intersection(DISTRICT), 'Polygon'):
                if p.area < 4:
                    continue
                height, floors = t.get('height', '').replace(' m', ''), t.get('building:levels','')
                houses.append(dict(id=wid, pts=coords(orient_polygons(p).exterior),
                                   kind=t['building'], name=label,
                                   address=(t.get('addr:street','')+' '+t.get('addr:housenumber','')).strip(),
                                   height=float(height) if height.replace('.','').isdigit() else 0,
                                   floors=int(floors) if floors.isdecimal() else 0))
        elif len(ps)>1:
            k = 'tram' if t.get('railway')=='tram' else t.get('highway')
            if k not in W or t.get('area')=='yes' or t.get('tunnel')=='yes':
                continue
            for ln in parts(LineString(ps).intersection(DISTRICT), 'LineString'):
                if ln.length < 0.5:
                    continue
                paths.append(dict(id=wid, pts=coords(ln), name=label, old=t.get('old_name',''), kind=k, width=W[k]))
    result=dict(attribution='© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
                source=URL, origin=[48.47092,34.6762], extent=2240, bounds=list(BOUNDS), buildings=houses, roads=paths, water=ponds)
    (ROOT / 'data/city.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf8')
    print(len(houses), 'buildings,', len(paths), 'ways,',
          len({r['name'] for r in paths if r['name'] and r['width']>=5}), 'named streets.')


if __name__ == '__main__':
    extract()
