"""First version of a city's files: city.json from a few answers, then the
start and places.json from what the downloaded map names.
"""
from collections import Counter
import json
from math import atan2, degrees, dist
import re

from shapely import LineString, Point, Polygon, STRtree

from .city import CITIES, City, CityError

WANTED = 14             # places in the first list
APART = 90              # metres between them


def create(slug, name, town, center, size, author):
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', slug) or len(slug) > 40:
        raise CityError('The folder name may have small Latin letters, digits and hyphens, for example poltava-center')
    latitude, longitude = center
    if not (44 < latitude < 53 and 22 < longitude < 41):
        raise CityError(f'{latitude}, {longitude} is not in Ukraine. Latitude goes first, for example 49.5894, 34.5514')
    info = dict(name=name, city=town, authors=[author], center=[latitude, longitude], size=size)
    City.check(slug, info)
    folder = CITIES/slug
    folder.mkdir(parents=True)
    save(folder/'city.json', info)
    return folder


def save(path, data):
    """One line for each entry, and for each item of a list of places."""
    rows = []
    for key, value in data.items():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            items = ',\n'.join('    '+json.dumps(v, ensure_ascii=False) for v in value)
            rows.append(f'  {json.dumps(key)}: [\n{items}\n  ]')
        else:
            rows.append(f'  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}')
    path.write_text('{\n'+',\n'.join(rows)+'\n}\n', encoding='utf8', newline='\n')


class Streets:
    """Spots at the right-hand edge of the streets, clear of buildings."""

    def __init__(self, city, world):
        self.city = city
        self.lines = [(LineString(r['pts']), r['width']) for r in world['roads']
                      if 5 <= r['width'] and r['kind'] != 'tram' and len(r['pts']) > 1]
        shapes = [Polygon(p).buffer(1.2) for p in [b['pts'] for b in world['buildings']]+world['water'] if len(p) > 2]
        self.walls = STRtree(shapes)

    def spot(self, x, y, reach, least=5):
        """The nearest free spot: x, y and the direction of travel, degrees from east."""
        p = Point(x, y)
        x0, y0, x1, y1 = self.city.bounds
        near = sorted((line.distance(p), i) for i, (line, width) in enumerate(self.lines) if width >= least)
        for away, i in near[:12]:
            if away > reach:
                return None
            line, width = self.lines[i]
            for shift in (0, 6, -6, 14, -14, 25, -25):
                t = line.project(p)+shift
                if not 2 <= t <= line.length-2:
                    continue
                a, c = line.interpolate(t-1), line.interpolate(t+1)
                length = dist((a.x, a.y), (c.x, c.y)) or 1
                ux, uy = (c.x-a.x)/length, (c.y-a.y)/length
                off = max(0, width/2-1.3)
                q = Point((a.x+c.x)/2+uy*off, (a.y+c.y)/2-ux*off)
                if x0+25 < q.x < x1-25 and y0+25 < q.y < y1-25 and not len(self.walls.query(q, predicate='intersects')):
                    return q.x, q.y, degrees(atan2(uy, ux))
        return None


def entry(city, x, y):
    return [round(v, 6) for v in city.degrees(x, y)]


def start(city, world):
    x0, y0, x1, y1 = city.bounds
    streets = Streets(city, world)
    spot = streets.spot((x0+x1)/2, (y0+y1)/2, 1e9, 8) or streets.spot((x0+x1)/2, (y0+y1)/2, 1e9)
    if not spot:
        raise CityError('No street to start on was found. Choose another "center" in city.json.')
    x, y, angle = spot
    return {'at': entry(city, x, y), 'heading': round((90-angle) % 360)}


def places(city, world, named):
    """The biggest named buildings, monuments and stops, spread over the map."""
    streets, chosen, seen, kinds = Streets(city, world), [], set(), Counter()
    for apart in (APART, APART/2):
        for x, y, name, latin, _, reach, kind in sorted(named, key=lambda n: -n[4]):
            if len(chosen) >= WANTED:
                break
            if name.casefold() in seen or len(name) > 40 or kind and kinds[kind] >= 4:
                continue
            spot = streets.spot(x, y, 110+reach)
            if not spot or any(dist(spot[:2], p[:2]) < apart for p in chosen):
                continue
            seen.add(name.casefold())
            kinds[kind] += 1
            chosen.append((*spot[:2], name, latin))
    if len(chosen) < 4:
        # A quiet district: corners of the longest streets.
        for road in sorted(world['roads'], key=lambda r: -LineString(r['pts']).length):
            if len(chosen) >= 8:
                break
            middle = LineString(road['pts']).interpolate(.5, normalized=True)
            spot = streets.spot(middle.x, middle.y, 20)
            if road['name'] and road['name'].casefold() not in seen and spot and \
                    all(dist(spot[:2], p[:2]) >= APART for p in chosen):
                seen.add(road['name'].casefold())
                chosen.append((*spot[:2], road['name'], ''))
    if not chosen:
        raise CityError('The map names nothing here. Write places.json by hand, see cities/README.md')
    rows = []
    for x, y, name, latin in chosen:
        row = dict(name=name)
        if latin:
            row['en'] = latin
        rows.append(dict(**row, at=entry(city, x, y)))
    return dict(places=rows)


def complete(city, world, named):
    """Write what is missing. Nothing that a person wrote is replaced."""
    if 'start' not in city.info:
        city.info['start'] = start(city, world)
        save(city.folder/'city.json', city.info)
        print('Start: the street nearest to the centre, "start" in city.json.')
    path = city.folder/'places.json'
    if not path.is_file():
        data = places(city, world, named)
        save(path, data)
        print(f'{len(data["places"])} places from the map: places.json. Replace them with your own.')
