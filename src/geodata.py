"""Download a city from OpenStreetMap: buildings, roads, water, stops, trees.

    python -m src.geodata poltava-center

Writes cities/<folder>/map.json in local metres. The data stays under ODbL.
Names of military, police and other security sites are left out: they are
neither places to drive to nor something to publish.
"""
import json
from math import sqrt
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from shapely import LineString, Polygon, box, make_valid, orient_polygons
from shapely.ops import linemerge, polygonize, split, unary_union

from .city import City, CityError, ROOT

API = 'https://api.openstreetmap.org/api/0.6/map?bbox={:.6f},{:.6f},{:.6f},{:.6f}'
NOTICE = '© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright'
# Carriageway or path width in metres by the kind of a way.
W = dict(motorway=15, trunk=14, primary=14, secondary=12, tertiary=10, residential=8.4, unclassified=8.4,
         motorway_link=8.4, trunk_link=8.4, primary_link=8.4, secondary_link=8.4, tertiary_link=8.4,
         living_street=6, service=5, track=3, footway=2.4, path=1.6, pedestrian=3.5,
         cycleway=2, steps=2, tram=1.5)
SECURITY = re.compile(r'безпеки|\bсбу\b|військ|військом|комплектування|\bтцк\b|комісаріат|поліці|прокуратур|оборон|гвардії|прикордон|'
                      r'розслідуван|розвідк|\bштаб|полігон|арсенал|кадет|десант|\bгунп\b|\bовс\b|в/ч|слідч|ізолятор|колонія|'
                      r'надзвичайн|правопоряд|вогнепальн|military|police|security', re.I)
# Names that would tell a player nothing.
DULL = re.compile(r'корпус\b.*(№|\d)|гуртожиток|^будинок \d|склад|^гараж|кафедра|^тп[ -]?\d|стаціонар|приймальн|поліклініка|терапія|'
                  r'^автостоянк|^паркінг|трансформатор|стоматолог|пункт переливання', re.I)
# How well a place is known, by its tags. The first match counts.
KNOWN = [
    (4, 'leisure', {'park', 'stadium'}), (4, 'place', {'square'}), (4, 'amenity', {'theatre', 'townhall', 'marketplace'}),
    (4, 'tourism', {'museum', 'attraction', 'viewpoint', 'zoo'}), (4, 'historic', {'monument', 'castle', 'fort', 'building'}),
    (3, 'amenity', {'place_of_worship', 'arts_centre', 'cinema', 'university', 'bus_station', 'library'}),
    (3, 'railway', {'station', 'halt'}), (3, 'shop', {'mall', 'department_store', 'supermarket'}),
    (3, 'historic', {'memorial'}), (2, 'tourism', {'hotel', 'artwork', 'gallery'}),
    (2, 'amenity', {'school', 'college', 'hospital', 'post_office', 'cafe', 'restaurant'}),
    (2, 'highway', {'bus_stop'}), (2, 'leisure', {'sports_centre'})]


def planted(t):
    """Parks and woods, where trees stand close together."""
    return t.get('leisure') in ('park', 'garden') or t.get('landuse') == 'forest' or t.get('natural') == 'wood'


def guarded(t):
    """A military, police or other security site."""
    return 'military' in t or t.get('landuse') == 'military' or t.get('amenity') in ('police', 'prison') or \
        t.get('government') in ('prosecutor', 'police', 'military') or \
        any(SECURITY.search(v) for k, v in t.items() if k.split(':')[0] in ('name', 'official_name', 'old_name', 'operator'))


def rank(t):
    return next((points for points, key, values in KNOWN if t.get(key) in values), 0 if 'building' in t or 'shop' in t else -1)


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


def download(area, depth=0):
    """XML documents that cover (west, south, east, north). A dense area is
    more than the server gives at once, so it is asked for in quarters."""
    request = urllib.request.Request(API.format(*area), headers={'User-Agent': 'osm-map-import/1.0'})
    try:
        with urllib.request.urlopen(request, timeout=180) as answer:
            return [answer.read()]
    except urllib.error.HTTPError as error:
        if error.code != 400 or depth > 2:
            raise CityError(f'OpenStreetMap answered {error.code} {error.reason}. Try again later.') from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise CityError(f'OpenStreetMap is not available: {getattr(error, "reason", error)}') from None
    w, s, e, n = area
    x, y = (w+e)/2, (s+n)/2
    return [text for quarter in ((w, s, x, y), (x, s, e, y), (w, y, x, n), (x, y, e, n))
            for text in download(quarter, depth+1)]


def raw(city, refresh=False):
    """The downloaded files, kept in data/osm so that a rebuild needs no network."""
    x0, y0, x1, y1 = city.bounds
    (south, west), (north, east) = city.degrees(x0-60, y0-60), city.degrees(x1+60, y1+60)
    folder = ROOT/'data/osm'/city.slug
    # The name tells the area, so a changed centre or size is downloaded again.
    stem = f'{west:.5f}_{south:.5f}_{east:.5f}_{north:.5f}'
    files = sorted(folder.glob(stem+'_*.osm'))
    if refresh or not files:
        print('Downloading the map from OpenStreetMap...', flush=True)
        texts = download((west, south, east, north))
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob('*.osm'):
            old.unlink()
        files = [folder/f'{stem}_{i}.osm' for i in range(len(texts))]
        for path, text in zip(files, texts):
            path.write_bytes(text)
    return files


def solid(polygon):
    """Pieces without holes: a courtyard is cut open along a line through it."""
    if not polygon.interiors:
        return [polygon]
    hole = Polygon(polygon.interiors[0]).representative_point()
    x0, y0, x1, y1 = polygon.bounds
    line = LineString([(x0-1, hole.y), (x1+1, hole.y)]) if x1-x0 > y1-y0 else LineString([(hole.x, y0-1), (hole.x, y1+1)])
    return [q for piece in parts(split(polygon, line), 'Polygon') for q in solid(piece)]


def tags(item):
    return {t.get('k'): t.get('v') for t in item.iter('tag')}


def number(text, kind=float):
    try:
        return max(kind(0), kind(float(text.replace(' m', '').replace(',', '.'))))
    except ValueError:
        return kind(0)


def read(files, city):
    nodes, ways, relations, points = {}, {}, {}, {}
    for path in files:
        for item in ET.parse(path).getroot():
            key = int(item.get('id', 0))
            if item.tag == 'node':
                nodes[key] = city.local(float(item.get('lat')), float(item.get('lon')))
                t = tags(item)
                if t:
                    points[key] = t
            elif item.tag == 'way':
                ways[key] = ([int(n.get('ref')) for n in item.iter('nd')], tags(item))
            elif item.tag == 'relation':
                relations[key] = ([(int(m.get('ref')), m.get('role')) for m in item.iter('member')
                                   if m.get('type') == 'way'], tags(item))
    return nodes, ways, relations, points


def extract(city, refresh=False):
    nodes, ways, relations, points = read(raw(city, refresh), city)
    area = box(*city.bounds)
    lines = {key: [nodes[n] for n in refs if n in nodes] for key, (refs, _) in ways.items()}
    houses, paths, ponds, green, named = [], [], [], [], []

    def label(t):
        return '' if guarded(t) else t.get('name:uk', t.get('name', ''))

    def remember(x, y, t, size=0.):
        """A candidate for the first list of places, with its importance."""
        name = label(t).strip()
        if len(name) > 34:
            name = re.split(r' (?:імені|ім\.) |[(,]', name)[0].strip()
        level = rank(t)
        if name and level >= 0 and not DULL.search(name):
            named.append((x, y, name[0].upper()+name[1:], t.get('name:en', ''), level*10000+min(size, 9000), sqrt(size)/2,
                          t.get('leisure') or t.get('historic') or t.get('shop') or t.get('amenity') or ''))

    def outlines():
        """Areas: closed ways, and relations joined from several ways."""
        for key, (refs, t) in ways.items():
            if len(lines[key]) > 3 and refs[0] == refs[-1]:
                yield key, t, make_valid(Polygon(lines[key]))
        for key, (members, t) in relations.items():
            if t.get('type') != 'multipolygon' or not ('building' in t or t.get('natural') == 'water' or 'leisure' in t or planted(t)):
                continue
            shapes = []
            for wanted in ('outer', 'inner'):
                sides = [LineString(lines[ref]) for ref, role in members
                         if (role or 'outer') == wanted and len(lines.get(ref, ())) > 1]
                merged = linemerge(sides) if len(sides) > 1 else sides[0] if sides else LineString()
                shapes.append(unary_union(list(polygonize(merged))))
            yield key, t, make_valid(shapes[0].difference(shapes[1]))

    shapes = list(outlines())
    closed = unary_union([shape for _, t, shape in shapes if t.get('landuse') == 'military' or 'military' in t])
    for key, t, shape in shapes:
        if shape.intersects(closed) or guarded(t):
            t = {k: v for k, v in t.items() if k.split(':')[0] in ('building', 'natural', 'waterway', 'height', 'location')}
        if 'building' not in t and label(t) and rank(t) > 0 and shape.intersects(area):
            c = shape.intersection(area).representative_point()
            remember(c.x, c.y, t, shape.area)
        if t.get('natural') == 'water' or t.get('waterway') == 'riverbank':
            for p in parts(shape.intersection(area), 'Polygon'):
                ponds += [coords(orient_polygons(q).exterior) for q in solid(p)]
        if planted(t):
            for p in parts(shape.intersection(area), 'Polygon'):
                green += [coords(orient_polygons(q).exterior) for q in solid(p) if q.area > 60]
        if t.get('building', 'no') not in ('no', 'roof') and t.get('location') != 'underground':
            for p in parts(shape.intersection(area), 'Polygon'):
                if p.area < 4:
                    continue
                kind = t['building']
                if kind == 'yes':
                    # The use says more than the outline.
                    kind = {'school': 'school', 'kindergarten': 'kindergarten', 'hospital': 'hospital',
                            'university': 'university', 'college': 'college', 'theatre': 'theatre',
                            'place_of_worship': 'church', 'clinic': 'clinic'}.get(t.get('amenity'), kind)
                    if kind == 'yes' and 'shop' in t:
                        kind = 'retail'
                for q in solid(p):
                    houses.append(dict(id=key, pts=coords(orient_polygons(q).exterior), kind=kind, name=label(t),
                                       address=(t.get('addr:street', '')+' '+t.get('addr:housenumber', '')).strip(),
                                       height=number(t.get('height', '')), floors=number(t.get('building:levels', ''), int)))
                c = p.representative_point()
                remember(c.x, c.y, t, p.area)
    for key, (refs, t) in ways.items():
        kind = 'tram' if t.get('railway') == 'tram' else t.get('highway')
        if kind not in W or len(lines[key]) < 2 or t.get('area') == 'yes' or t.get('tunnel') == 'yes':
            continue
        for line in parts(LineString(lines[key]).intersection(area), 'LineString'):
            if line.length >= .5:
                paths.append(dict(id=key, pts=coords(line), name=label(t), old=t.get('old_name', ''), kind=kind, width=W[kind]))

    def spots(test):
        x0, y0, x1, y1 = city.bounds
        return [(round(x, 2), round(y, 2), t) for (x, y), t in ((nodes[k], t) for k, t in points.items() if test(t))
                if x0+4 < x < x1-4 and y0+4 < y < y1-4]

    result = dict(attribution=NOTICE, source='https://www.openstreetmap.org', origin=[city.latitude, city.longitude],
                  bounds=list(city.bounds), buildings=houses, roads=paths, water=ponds, green=green,
                  crossings=[[x, y] for x, y, _ in spots(lambda t: t.get('highway') == 'crossing')],
                  stops=[[x, y, label(t)] for x, y, t in spots(lambda t: t.get('highway') == 'bus_stop')],
                  trees=[[x, y] for x, y, _ in spots(lambda t: t.get('natural') == 'tree')])
    # One record per line keeps the differences readable.
    rows = ',\n'.join(f' {json.dumps(key)}: '+('[\n'+',\n'.join('  '+json.dumps(v, ensure_ascii=False) for v in value)+'\n ]'
                                              if key in ('buildings', 'roads', 'water', 'green') and value
                                              else json.dumps(value, ensure_ascii=False)) for key, value in result.items())
    (city.folder/'map.json').write_text('{\n'+rows+'\n}\n', encoding='utf8', newline='\n')
    print(f'{len(houses)} buildings, {len(paths)} ways, {len(result["stops"])} stops, {len(result["trees"])} mapped trees.')
    if not houses or not paths:
        raise CityError('The map has no buildings or roads here. Check "center" in city.json: latitude first, then longitude.')
    for x, y, t in spots(lambda t: rank(t) > 0 or t.keys() & {'shop', 'amenity'} and 'name' in t):
        remember(x, y, t)
    return result, named


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    extract(City(sys.argv[1]))
