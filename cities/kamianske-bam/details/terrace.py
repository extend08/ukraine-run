"""The sunken forecourt of the ATB on Dunaiska.

The street and the tram stop stand higher than the shop: along the pavement
a hedge grows on a low concrete parapet, and behind it the ground drops by
about a metre to the market stalls in front of the shop (owner's account,
December 2026; the 2010 panoramas show only the hedge from the street).
The rest of the map is level, so the drop is made here: every triangle the
scene has placed over the forecourt is clipped to the terrace and lowered,
then retaining walls and steps are added. Coordinates are local metres in
the frame of the shop's street front (u along it, d outward from it).
"""
from functools import lru_cache
from math import atan2, dist

from shapely import Point, Polygon, constrained_delaunay_triangles, orient_polygons, union_all

from src.district import BUILDINGS
from src.kit import beam, rect

DEPTH = 1.5
FAR = 24.15              # foot of the hedge parapet, outward from the shop front
BACK = -38.8             # two metres behind the shop's rear wall
NORTH, SOUTH = -4.0, 42.3  # ends of the level floor along the front
RAMP_N = 8.0             # the north end slopes up over its whole width
DRIVE = (3.0, 13.0)      # the south end climbs only along the front drive
RAMP_S = 6.0
STAIRS = 1.5             # half width of the steps through the hedge gap


@lru_cache(maxsize=None)
def frame():
    shop = next(b for b in BUILDINGS if b['id'] == -1)
    start, end = shop['pts'][3], shop['pts'][4]
    width = dist(start, end)
    dx, dy = [(end[i]-start[i])/width for i in (0, 1)]
    def at(u, d):
        return (start[0]+dx*u+dy*d, start[1]+dy*u-dx*d)
    def local(x, y):
        rx, ry = x-start[0], y-start[1]
        return rx*dx+ry*dy, rx*dy-ry*dx
    return at, local, width


@lru_cache(maxsize=None)
def zones():
    """Pieces over which the depth is linear: the floor and two ramps."""
    at, local, W = frame()
    def quad(u0, u1, d0, d1):
        return orient_polygons(Polygon([at(u0, d0), at(u1, d0), at(u1, d1), at(u0, d1)]))
    return (quad(NORTH, SOUTH, BACK, FAR),
            quad(NORTH-RAMP_N, NORTH, BACK, FAR),
            quad(SOUTH, SOUTH+RAMP_S, *DRIVE))


def depth(x, y):
    at, local, W = frame()
    u, d = local(x, y)
    e = 1e-6
    if NORTH-e <= u <= SOUTH+e and BACK-e <= d <= FAR+e:
        return DEPTH
    if NORTH-RAMP_N-e <= u < NORTH and BACK-e <= d <= FAR+e:
        return DEPTH*(u-(NORTH-RAMP_N))/RAMP_N
    if SOUTH < u <= SOUTH+RAMP_S+e and DRIVE[0]-e <= d <= DRIVE[1]+e:
        return DEPTH*(SOUTH+RAMP_S-u)/RAMP_S
    return 0.


@lru_cache(maxsize=None)
def outline():
    return union_all(zones())


def _lerp(tri, x, y):
    """z, u, v of the original triangle at (x, y), by barycentric weights."""
    (x1, y1, *r1), (x2, y2, *r2), (x3, y3, *r3) = tri
    det = (y2-y3)*(x1-x3)+(x3-x2)*(y1-y3)
    if abs(det) < 1e-12:
        return r1
    l1 = ((y2-y3)*(x-x3)+(x3-x2)*(y-y3))/det
    l2 = ((y3-y1)*(x-x3)+(x1-x3)*(y-y3))/det
    l3 = 1-l1-l2
    return [l1*p+l2*q+l3*s for p, q, s in zip(r1, r2, r3)]


def sink(g):
    """Lower everything already built over the forecourt."""
    parts = zones()
    whole = outline()
    x0, y0, x1, y1 = whole.bounds
    moved = 0
    for mat in list(g.meshes):
        tris = g.meshes[mat]
        out = []
        for tri in tris:
            xs = (tri[0][0], tri[1][0], tri[2][0])
            ys = (tri[0][1], tri[1][1], tri[2][1])
            if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
                out.append(tri)
                continue
            (ax, ay, az, *_), (bx, by, bz, *_), (cx, cy, cz, *_) = tri
            nz = (bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
            ux, uy, uz = bx-ax, by-ay, bz-az
            vx, vy, vz = cx-ax, cy-ay, cz-az
            nx, ny = uy*vz-uz*vy, uz*vx-ux*vz
            flat = abs(nz) >= .85*((nx*nx+ny*ny+nz*nz) ** .5) and abs(nz) > 1e-9
            shape = Polygon([(ax, ay), (bx, by), (cx, cy)]) if flat else None
            if not flat or not shape.is_valid or shape.area < 1e-9:
                if any(whole.covers(Point(p[0], p[1])) for p in tri):
                    out.append(tuple((p[0], p[1], p[2]-depth(p[0], p[1]), *p[3:]) for p in tri))
                    moved += 1
                else:
                    out.append(tri)
                continue
            if not shape.intersects(whole) or shape.touches(whole):
                out.append(tri)
                continue
            up = nz > 0
            pieces = [(shape.difference(whole), False)]+[(shape.intersection(p), True) for p in parts]
            for piece, inside in pieces:
                for poly in getattr(piece, 'geoms', [piece]):
                    if poly.geom_type != 'Polygon' or poly.area < 1e-7:
                        continue
                    for t in constrained_delaunay_triangles(poly).geoms:
                        pts = list(orient_polygons(t).exterior.coords)[:3]
                        if not up:
                            pts = pts[::-1]
                        new = []
                        for x, y in pts:
                            z, *uv = _lerp(tri, x, y)
                            new.append((x, y, z-(depth(x, y) if inside else 0.), *uv))
                        out.append(tuple(new))
            moved += 1
        g.meshes[mat] = out
    return moved


def finish(g):
    """Retaining walls round the forecourt and the steps down by the stop."""
    at, local, W = frame()
    ring = list(orient_polygons(outline()).exterior.coords)
    gap = at(W/2, FAR)
    for p, q in zip(ring, ring[1:]):
        length = dist(p, q)
        if length < 1e-3:
            continue
        tx, ty = (q[0]-p[0])/length, (q[1]-p[1])/length
        n = max(1, round(length))
        for k in range(n):
            a = (p[0]+tx*length*k/n, p[1]+ty*length*k/n)
            b = (p[0]+tx*length*(k+1)/n, p[1]+ty*length*(k+1)/n)
            mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
            if dist(mid, gap) < STAIRS:
                continue
            # The floor is on the left of a counter-clockwise ring.
            za = -depth(a[0]-ty*.05, a[1]+tx*.05)
            zb = -depth(b[0]-ty*.05, b[1]+tx*.05)
            if za > -1e-3 and zb > -1e-3:
                continue
            g.quad('dkfilth', (*b, zb), (*a, za), (*a, 0.), (*b, 0.), dist(a, b)/2.4, 1/2.4)
            # Nobody walks or drives off (or up) the wall.
            g.solids.append(rect(*mid, dist(a, b)+.05, .14, atan2(ty, tx)))
    # Steps from the pavement through the gap in the hedge, with cheek walls.
    steps = round(DEPTH/.25)
    for k in range(steps-1):
        d0 = FAR-.3*(k+1)
        g.solid(rect(*at(W/2, d0+.15), 2*STAIRS-.1, .3, _angle(at)), -DEPTH, -.25*(k+1), 'dkcon', 'dkcon')
    run = .3*(steps-1)
    # A middle handrail splits the flight; it also keeps cars off the steps.
    beam(g, 'dkmetal', (*at(W/2, FAR+.3), .95), (*at(W/2, FAR-run), -DEPTH+.95), .03)
    for d in (FAR+.3, FAR-run):
        z = .95 if d > FAR else -DEPTH+.95
        beam(g, 'dkmetal', (*at(W/2, d), z-.95), (*at(W/2, d), z), .03)
    g.solids.append(rect(*at(W/2, FAR-run/2), .12, run+.6, _angle(at)))
    for s in (-1, 1):
        p, q = at(W/2+s*STAIRS, FAR+.4), at(W/2+s*STAIRS, FAR-run)
        g.wall('dkcon', p, q, -DEPTH, .3)
        g.wall('dkcon', q, p, -DEPTH, .3)
        g.solids.append(rect(*at(W/2+s*STAIRS, FAR-run/2+.2), .12, run+.4, _angle(at)))


def floor(g):
    """Grass over the whole forecourt at street level, lowered by sink()."""
    g.lid(outline(), .0005, 'dkgrass', 6)


def _angle(at):
    p, q = at(0, 0), at(1, 0)
    return atan2(q[1]-p[1], q[0]-p[0])


def hole():
    return [list(outline().exterior.coords)]
