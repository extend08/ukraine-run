"""Typical buildings and street furniture for a city without details of its own.

OpenStreetMap often gives only an outline. The kind of a building and its area
decide the rest: how many floors, a cottage with a gable roof, a school front,
a church with a dome. A city turns this off with "typical": false in city.json.
"""
from math import atan2, cos, dist, hypot, pi, sin, tau
from random import Random

from shapely import LineString, Point, Polygon, STRtree

from .district import CITY, INFO, LANDMARKS, MARKED, ROADS
from .kit import beam, bench, cottage, frame, rect, refuse

ON = INFO.get('typical', True)
FLOORS = dict(apartments=5, dormitory=5, hotel=4, hospital=4, university=4, college=3, school=3, kindergarten=2,
              government=3, public=2, civic=2, office=3, clinic=2, theatre=3,
              retail=1, supermarket=1, commercial=1, kiosk=1, service=1, industrial=1, warehouse=1, shed=1,
              garage=1, garages=1, house=1, detached=1, semidetached_house=1, bungalow=1, cabin=1, roof=1,
              church=1, cathedral=1, chapel=1, transformer_tower=2, ruins=1, train_station=2)
HOUSES = {'yes', 'house', 'detached', 'semidetached_house', 'bungalow', 'cabin', 'residential'}
CHURCHES = {'church', 'cathedral', 'chapel', 'temple'}
FRONTS = {'school': 'school', 'kindergarten': 'school'}


def building(g, b, p):
    """True when the building is complete. Otherwise sets what the scene needs to draw it."""
    if not ON or b['id'] in LANDMARKS:
        return False
    kind = b['kind']
    if not b['floors']:
        if kind in FLOORS:
            b['floors'] = FLOORS[kind]
        else:
            b['floors'] = 1 if p.area < 140 else 2 if p.area < 420 else 3 if p.area < 1300 else 2
    if b['height'] and b['height'] < 2.2:
        b['height'] = 0
    if 'sign' in MARKED.get(b['id'], {}):
        return False
    if kind in CHURCHES:
        church(g, b, p)
        return True
    if kind in HOUSES and b['floors'] == 1 and 32 < p.area < 220 and len(p.exterior.coords) == 5:
        pts = list(p.exterior.coords)
        a, c = max(zip(pts, pts[1:]), key=lambda side: dist(*side))
        # The ridge follows the longest wall.
        cottage(g, p, b['id'], frame(*p.centroid.coords[0], atan2(c[1]-a[1], c[0]-a[0])-pi/2))
        return True
    if kind in FRONTS and p.area > 300:
        MARKED.setdefault(b['id'], {}).setdefault('style', FRONTS[kind])
    return False


def spun(g, x, y, rings, mat, n=12):
    """A solid of revolution from (radius, height) rings."""
    for (r0, z0), (r1, z1) in zip(rings, rings[1:]):
        for i in range(n):
            a, c = i*tau/n, (i+1)*tau/n
            g.quad(mat, (x+r0*cos(a), y+r0*sin(a), z0), (x+r0*cos(c), y+r0*sin(c), z0),
                   (x+r1*cos(c), y+r1*sin(c), z1), (x+r1*cos(a), y+r1*sin(a), z1), 1, 1)


def church(g, b, p):
    """Whitewashed walls, a green roof and a dome with a cross."""
    side = min(dist(*pair) for pair in zip(*[list(p.minimum_rotated_rectangle.exterior.coords)[k:3+k] for k in (0, 1)]))
    h = b['height'] or min(11, max(4.5, side*.62))
    pts = list(p.exterior.coords)
    for a, c in zip(pts, pts[1:]):
        length = dist(a, c)
        if length < .05:
            continue
        g.wall('dkstucco', a, c, .7, h, length/3, h/3)
        g.wall('dkbase', a, c, 0, .7, length/2.8, .25)
        ux, uy = (c[0]-a[0])/length, (c[1]-a[1])/length
        def at(u, d=0):
            return a[0]+ux*u+uy*d, a[1]+uy*u-ux*d
        g.wall('dkivory', at(0, .06), at(length, .06), h-.35, h+.05)
        for i in range(int(length//3.4)):
            u = (i+.5)*length/int(length//3.4)
            g.wall('dkivory', at(u-.62, .04), at(u+.62, .04), h*.28, h*.8)
            g.wall('dkdark', at(u-.44, .055), at(u+.44, .055), h*.31, h*.77)
    g.lid(p, h, 'dkgreen')
    x, y = p.representative_point().coords[0] if not p.contains(p.centroid) else p.centroid.coords[0]
    r = min(side*.3, 5.2)
    drum = h+r*.95
    spun(g, x, y, [(r*.82, h), (r*.82, drum)], 'dkstucco')
    spun(g, x, y, [(r*.93, drum-.2), (r*1.02, drum+r*.32), (r*.93, drum+r*.72), (r*.62, drum+r*1.16),
                   (r*.27, drum+r*1.47), (.1, drum+r*1.8)], 'dkgreen')
    top = drum+r*1.8
    beam(g, 'dkyellow', (x, y, top-.1), (x, y, top+r*.7), .07)
    beam(g, 'dkyellow', (x-r*.2, y, top+r*.45), (x+r*.2, y, top+r*.45), .07)
    g.volumes.append((b['id'], 1, h))


def _streets(least):
    return [(LineString(r['pts']), r['width']) for r in ROADS if r['width'] >= least and r['kind'] != 'tram']


def _nearest(streets, x, y, reach):
    """The street at a point: distance along it, its direction, its width."""
    p = Point(x, y)
    found = min(((line.distance(p), i) for i, (line, _) in enumerate(streets)), default=(1e9, 0))
    if found[0] > reach:
        return None
    line, width = streets[found[1]]
    t = line.project(p)
    a, c = line.interpolate(max(0, t-1)), line.interpolate(min(line.length, t+1))
    return line.interpolate(t), atan2(c.y-a.y, c.x-a.x), width


def ground(g):
    """Zebra crossings and stop shelters where the map has them."""
    if not ON:
        return
    wide, done = _streets(6), []
    for x, y in CITY.get('crossings', ()):
        found = _nearest(wide, x, y, 2)
        if found and all(dist((x, y), q) > 9 for q in done):
            p, a, width = found
            done.append((x, y))
            g.crossing(p.x, p.y, a, max(2, round((width/2-.35)/.95)))
    houses = STRtree(g.footprints)
    any_street = _streets(5)
    lanes = STRtree([line.buffer(width/2+.3) for line, width in any_street])
    shelters = []
    for x, y, *_ in CITY.get('stops', ()):
        found = _nearest(any_street, x, y, 14)
        if not found:
            continue
        p, a, width = found
        # The side of the street on which the stop is mapped.
        side = 1 if -(x-p.x)*sin(a)+(y-p.y)*cos(a) >= 0 else -1
        d = side*(width/2+3.1)
        cx, cy = p.x-d*sin(a), p.y+d*cos(a)
        place = Polygon(rect(cx, cy, 6.8, 2.3, a))
        if any(dist((cx, cy), q) < 25 for q in shelters) or len(houses.query(place, predicate='intersects')) \
                or len(lanes.query(place, predicate='intersects')):
            continue
        shelters.append((cx, cy))
        g.shelter(cx, cy, a)
        g.obstacles.append(place)


def scene(g):
    """Benches at the entrances, rubbish sites and the trees known to the map."""
    if not ON:
        return
    rng = Random(4711)
    blocked = STRtree(g.footprints+g.obstacles+[Polygon(p) for p in g.solids])
    added = []

    def free(shape):
        if len(blocked.query(shape, predicate='intersects')) or any(shape.intersects(q) for q in added):
            return False
        added.append(shape)
        return True

    homes = [p for p in g.footprints if p.area > 330]
    for i, p in enumerate(homes):
        pts = list(p.exterior.coords)
        a, c = max(zip(pts, pts[1:]), key=lambda side: dist(*side))
        length = dist(a, c)
        if length < 24:
            continue
        theta = atan2(c[1]-a[1], c[0]-a[0])
        f = frame(*a, theta)
        # The outline runs counter-clockwise: outside is on the right.
        for u in range(9, int(length)-6, 26):
            x, y = f(u, -2.7)
            if free(Polygon(rect(x, y, 4.6, 1.6, theta))):
                bench(g, x, y, theta)
        if i % 3 == 0:
            x, y = f(length+1.5, -9)
            if free(Polygon(rect(x, y, 6, 3.6, theta))):
                refuse(g, x, y, theta, 2, rng)
    known = STRtree(g.footprints+[line.buffer(width/2+.4) for line, width in _streets(1)])
    for x, y in CITY.get('trees', ()):
        if not len(known.query(Point(x, y).buffer(.7), predicate='intersects')):
            g.trees.append((x, y, round(rng.uniform(7, 14), 2), rng.choice([0, 1, 1, 2, 3, 4, 6])))
