"""Private sector where OpenStreetMap has the lanes but not the houses.

The Rizdvyany (former Oleh Koshovy) lanes, the streets round Podilska and the
edges of Sotsmisto are rows of one-storey houses behind fences. OSM maps only
a few of them, so the district showed empty fields there. Plots are laid out
along each lane that is not among apartment blocks: a cottage set back behind
a fence with a gate, a shed at the back, fruit trees and bushes, and poles with
sagging wires along one side of the longer lanes.
"""
from itertools import pairwise
from math import atan2, dist, pi
from random import Random
from shapely import LineString, Point, Polygon, STRtree, box, orient_polygons
from .district import ROADS, BOUNDS
from .yard import frame
from .garages import _cottage, _fence
from .volzka import verge, wires

KINDS = ('residential', 'unclassified', 'living_street')


def sector(g):
    rng = Random(51909)
    area = box(*BOUNDS).buffer(-8)
    corridors = [LineString(r['pts']).buffer(r['width'] / 2 + .9, quad_segs=2)
                 for r in ROADS if len(r['pts']) > 1]
    blocks = list(g.footprints)
    obstacles = STRtree(blocks + corridors)
    big = [p for p in blocks if p.area > 380]
    big_index = STRtree(big)
    # Only where OSM already knows a few cottages: parks, squares and
    # the grounds of public buildings stay open.
    from .district import BUILDINGS
    # Sheds and porches next to a big building are not cottages.
    small = [q.centroid for q in (Polygon(b['pts']) for b in BUILDINGS
             if len(b['pts']) > 2 and (b.get('floors') or 0) <= 1)
             if q.area < 260 and not any(big[i].distance(q) < 15 for i in big_index.query(q.buffer(15)))]
    cottages = STRtree(small)
    grand = [p for p in big if p.area > 1500]
    placed = {}

    def clear(plot):
        for i in obstacles.query(plot):
            if obstacles.geometries[i].intersects(plot):
                return False
        # No cottages in the courtyards of the apartment blocks.
        for i in big_index.query(plot.buffer(28)):
            if big[i].distance(plot) < 28:
                return False
        # Palaces, schools and big blocks keep their squares and grounds.
        if any(q.distance(plot) < 55 for q in grand):
            return False
        cx, cy = plot.centroid.coords[0]
        for kx in range(int(cx // 60) - 1, int(cx // 60) + 2):
            for ky in range(int(cy // 60) - 1, int(cy // 60) + 2):
                if any(p.intersects(plot) for p in placed.get((kx, ky), ())):
                    return False
        return True

    houses = 0
    key = 960000000
    for road in ROADS:
        if road['kind'] not in KINDS:
            continue
        half = road['width'] / 2
        for a, b in pairwise(road['pts']):
            length = dist(a, b)
            if length < 24:
                continue
            theta = atan2(b[1] - a[1], b[0] - a[0])
            f = frame(a[0], a[1], theta)
            middle = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2).buffer(42)
            if len(big_index.query(middle, predicate='intersects')):
                continue
            built = False
            for side in (-1, 1):
                fence = side * (half + 2.4)
                u = rng.uniform(2, 8)
                while u < length - 10:
                    w = rng.uniform(12.5, 17.5)
                    if u + w > length - 2:
                        break
                    width = min(w - 4.2, rng.uniform(6.5, 10))
                    depth = rng.uniform(7, 10.5)
                    # Many houses stand on the street line, the gable or a
                    # blind wall forming part of the fence.
                    setback = .35 if rng.random() < .3 else rng.uniform(1.2, 4.5)
                    cu = u + rng.uniform(.38, .62) * w
                    y0 = fence + side * setback
                    y1 = y0 + side * depth
                    plot = Polygon([f(u, fence), f(u + w, fence),
                                    f(u + w, fence + side * (setback + depth + 4)),
                                    f(u, fence + side * (setback + depth + 4))])
                    known = cottages.query(plot.centroid.buffer(110))
                    if len(known) < 1:
                        u += w
                        continue
                    if not area.contains(plot) or not clear(plot):
                        u += 3
                        continue
                    house = orient_polygons(Polygon([f(cu - width / 2, y0), f(cu + width / 2, y0),
                                                     f(cu + width / 2, y1), f(cu - width / 2, y1)]))
                    cx, cy = house.centroid.coords[0]
                    # The ridge runs along the long side of the house.
                    turn = theta - pi / 2 if width >= depth else theta
                    _cottage(g, house, key, frame(cx, cy, turn))
                    g.footprints.append(house)
                    # A whitewashed or brick shed behind, with a tin roof.
                    su = cu + rng.uniform(-w * .3, w * .3)
                    sy = y1 + side * rng.uniform(1.2, 2.5)
                    shed = [f(su - 1.6, sy), f(su + 1.6, sy), f(su + 1.6, sy + side * 3),
                            f(su - 1.6, sy + side * 3), f(su - 1.6, sy)]
                    g.solid(shed, 0, rng.uniform(2, 2.5), rng.choice(['dgwhite', 'dgblock', 'dkraw']), 'dkzinc')
                    g.footprints.append(Polygon(shed))
                    # The yard in front of the shed: firewood, a churn, a barrow.
                    if hasattr(g, 'props'):
                        g.props.append(['yard', *[round(c, 2) for c in f(su, sy)], round(theta - side * pi / 2, 3)])
                    verge(g, f, u, u + w, fence, rng)
                    # The kitchen garden behind: side fences to the neighbours,
                    # beds of dug earth, fruit trees, now and then a greenhouse.
                    start = setback + depth + 4
                    for back in (24, 16, 9):
                        garden = Polygon([f(u, fence + side * start), f(u + w, fence + side * start),
                                          f(u + w, fence + side * (start + back)), f(u, fence + side * (start + back))])
                        if area.contains(garden) and clear(garden):
                            break
                    else:
                        garden = None
                    end = start + (back if garden is not None else 0)
                    for edge in (u, u + w):
                        side_frame = frame(*f(edge, fence), theta + side * pi / 2)
                        _fence(g, side_frame, .2, end - .2, 0, rng.choice(['dgwood', 'dkribs', 'dgwood', 'dgblock']),
                               rng.uniform(1.05, 1.5))
                    if garden is not None:
                        rear = frame(*f(u, fence + side * end), theta)
                        _fence(g, rear, .2, w - .2, 0, rng.choice(['dgwood', 'dkribs']), rng.uniform(1, 1.4))
                        for k in range(rng.randrange(2, 4)):
                            bu = u + 1.5 + rng.uniform(0, w - 7)
                            by = start + 1.5 + rng.uniform(0, max(.5, back - 6))
                            bed = Polygon([f(bu, fence + side * by), f(bu + 4.5, fence + side * by),
                                           f(bu + 4.5, fence + side * (by + rng.uniform(2.5, 4.5))),
                                           f(bu, fence + side * (by + 3))])
                            g.lid(bed, .045, 'dkearth', 2.0)
                        for k in range(rng.randrange(3, 8)):
                            tu, ty = rng.uniform(u + 1.5, u + w - 1.5), start + rng.uniform(1.5, back - 1.5)
                            g.trees.append((*f(tu, fence + side * ty), round(rng.uniform(3, 6), 2), rng.choice([1, 2, 4, 5])))
                        for k in range(rng.randrange(2, 6)):
                            tu, ty = rng.uniform(u + 1, u + w - 1), start + rng.uniform(.8, back - .8)
                            g.trees.append((*f(tu, fence + side * ty), round(rng.uniform(.7, 2.2), 2), rng.choice([0, 4, 5])))
                        plot = plot.union(garden)
                    placed.setdefault((int(plot.centroid.x // 60), int(plot.centroid.y // 60)), []).append(plot)
                    houses += 1
                    key += 1
                    built = True
                    u += w
            if built and length > 50:
                wires(g, f, 4, length - 4, rng.choice((-1, 1)) * (half + 1.3))
    print('Private sector:', houses, 'houses', flush=True)
