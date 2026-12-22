"""Closed routes for buses and trams on the mapped streets."""
from collections import defaultdict
import heapq
from math import ceil, dist

from shapely import LineString

SEGMENT = 115           # longest straight leg of a route, metres
ASIDE = 1.45            # distance of a bus from the centre line


def keep_right(points):
    """Shift a closed route to the right lane and cut it into short legs."""
    lane = []
    for a, b, c in zip(points[-2:-1] + points[:-2], points[:-1], points[1:]):
        tx, ty = (c[0] - a[0]) / dist(a, c), (c[1] - a[1]) / dist(a, c)
        lane.append((b[0] + ASIDE * ty, b[1] - ASIDE * tx))
    result = []
    for a, b in zip(lane, lane[1:] + lane[:1]):
        count = ceil(dist(a, b) / SEGMENT)
        for k in range(count):
            result.append(tuple(round(p + (q - p) * k / count, 2) for p,q in zip(a,b)))
    return result


def circuit(ways, ids):
    """A route along the listed OSM ways, in order, back to the first one."""
    # Clip each way at its junctions with the previous and the next road.
    # Some ways run in the opposite direction to the vehicle.
    paths = [ways[i] for i in ids]
    junctions = []
    for before, after in zip(paths[-1:] + paths[:-1], paths):
        shared = set(before).intersection(after)
        if len(shared) != 1:
            raise ValueError(f"Expected exactly one shared bus junction, got {shared}")
        junctions.append(shared.pop())
    route = []
    for path, a, b in zip(paths, junctions, junctions[1:] + junctions[:1]):
        i, j = path.index(a), path.index(b)
        step = 1 if i < j else -1
        route.extend(path[k] for k in range(i, j, step))
    points = list(LineString(route + [route[0]]).simplify(1.45, preserve_topology=False).coords)
    return keep_right(points)


# Buses prefer the main streets.
COST = dict(primary=1., secondary=1., tertiary=1.05, unclassified=1.6, residential=1.6)


def _streets(roads):
    links = defaultdict(dict)
    for road in roads:
        if road['kind'] not in COST:
            continue
        for a, b in zip(road['pts'], road['pts'][1:]):
            a, b = tuple(a), tuple(b)
            if a != b:
                links[a][b] = links[b][a] = dist(a, b) * COST[road['kind']] * (1.4 if road.get('lane') else 1)
    # Only the largest connected part of the network.
    best, seen = [], set()
    for start in links:
        if start in seen:
            continue
        group, stack = [], [start]
        seen.add(start)
        while stack:
            p = stack.pop()
            group.append(p)
            for q in links[p]:
                if q not in seen:
                    seen.add(q)
                    stack.append(q)
        if len(group) > len(best):
            best = group
    return links, best


def _route(links, start, end, used):
    """Shortest path; streets already on the circuit cost much more."""
    costs, back, queue = {start: 0.}, {}, [(0., start)]
    while queue:
        cost, p = heapq.heappop(queue)
        if p == end:
            path = [p]
            while p in back:
                p = back[p]
                path.append(p)
            return path[::-1]
        if cost > costs[p]:
            continue
        for q, length in links[p].items():
            new = cost + length * (6 if frozenset((p, q)) in used else 1)
            if new < costs.get(q, 1e18):
                costs[q], back[q] = new, p
                heapq.heappush(queue, (new, q))
    return []


def _prune(route):
    """Remove dead ends, where the vehicle would have to turn on the spot."""
    route = list(route)
    changed = True
    while changed and len(route) > 3:
        changed = False
        for i in range(len(route)):
            a, c = route[i-1], route[(i+1) % len(route)]
            if a == c or route[i] == c:
                for j in sorted({i, (i+1) % len(route)} if a == c else {i}, reverse=True):
                    del route[j]
                changed = True
                break
    return route


def find_circuits(roads, bounds, count=2):
    """Circuits through the four quarters of the map, for a city that lists none."""
    links, nodes = _streets(roads)
    x0, y0, x1, y1 = bounds
    found = []
    for share in (.36, .24, .16):
        corners = [((x0+x1)/2 + sx*share*(x1-x0), (y0+y1)/2 + sy*share*(y1-y0))
                   for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if not nodes:
            break
        stops = [min(nodes, key=lambda n: dist(n, c)) for c in corners]
        route, used = [], set()
        for a, b in zip(stops, stops[1:] + stops[:1]):
            if a == b:
                continue
            leg = _route(links, a, b, used)
            used.update(frozenset(pair) for pair in zip(leg, leg[1:]))
            route += leg[:-1]
        route = _prune(route)
        if len(route) < 4 or LineString(route + route[:1]).length < 500:
            continue
        points = list(LineString(route + route[:1]).simplify(1.45, preserve_topology=False).coords)
        # Simplifying may bring a corner of a narrow loop back onto itself.
        points = _prune(points[:-1])
        if len(points) < 4:
            continue
        found.append(keep_right(points + points[:1]))
        if len(found) == count:
            break
    return found


def tram_loop(tracks):
    """The longest line of the mapped tracks, out on one track and back on the
    other. Empty without a tram."""
    links = defaultdict(dict)
    for points in tracks.values():
        for a, b in zip(points, points[1:]):
            a, b = tuple(a), tuple(b)
            if a != b:
                links[a][b] = links[b][a] = dist(a, b)

    def longest(blocked):
        best = []
        ends = [p for p in links if p not in blocked and len([q for q in links[p] if q not in blocked]) == 1]
        for start in ends[:40]:
            costs, back, stack = {start: 0.}, {}, [(0., start)]
            far = start
            while stack:
                cost, p = heapq.heappop(stack)
                if cost > costs[p]:
                    continue
                if cost > costs[far]:
                    far = p
                for q, length in links[p].items():
                    if q not in blocked and cost + length < costs.get(q, 1e18):
                        costs[q], back[q] = cost + length, p
                        heapq.heappush(stack, (cost + length, q))
            path = [far]
            while path[-1] in back:
                path.append(back[path[-1]])
            if len(path) > 1 and (len(best) < 2 or LineString(path).length > LineString(best).length):
                best = path[::-1]
        return best

    out = longest(set())
    if len(out) < 2 or LineString(out).length < 250:
        return []
    line = LineString(out)
    back = longest(set(out))
    # The return track of a double line runs beside the first one.
    if len(back) > 1 and LineString(back).length > .6*line.length and \
            all(line.distance(LineString(back).interpolate(t, normalized=True)) < 25 for t in (.1, .3, .5, .7, .9)):
        if dist(back[0], out[-1]) > dist(back[-1], out[-1]):
            back = back[::-1]
        loop = out + back
    else:
        loop = out + out[-2:0:-1]
    return [list(p) for p in loop + loop[:1]]
