"""Public transport for Ukraine Run, 2006-2012: marshrutka, midibus, Tatra T3SU.

Run python -B tools/unreal/transit_detail.py after car_detail.py: the bodies
use the ue_car paint/lamp/tyre atlas that script writes. Writes
Models/bus_a.dmesh (LAZ-695N, route 22A), bus_b.dmesh (Ikarus-260, 22B),
tram_a/tram_b.dmesh (Tatra T3SU, route 2), their boards
Textures/ue_bus_a.png ... ue_tram_b.png and the glass grime Textures/ue_glass.png.

+X is the front, +Y the door side (right), +Z up, cm, ground or rail top at 0.
Each mesh has three sections: ue_car (opaque body, interior, wheels),
ue_glass (translucent: vertex alpha is the opacity) and ue_<name> (route
boards, plates and painted numbers with an alpha cut-out). No maker's badges.
"""
from pathlib import Path
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from car_detail import (DATA, PI, VERTEX, Mesh, CHROME, LAMP, TURN, BRAKE,  # noqa: E402
                        lens, dome, ring, pod, sweep, rounded)

RUBBER = (0x161718, 0, .8)
DARK = (0x232425, 2, .75)
UNDER = (0x1b1a19, 2, .9)
ALU = (0xa9adb0, 7, .3)
FLOOR = (0x2c2b2a, 15, .85)
LINING = (0xc9c3b2, 0, .72)
CEILING = (0xe3ddcc, 0, .7)
POLE = (0xc5c8ca, 7, .22)
VINYL_RED = (0x7a2a22, 0, .55)
VINYL_BROWN = (0x5a3a26, 0, .55)
PANEL = (0x3a3b3a, 0, .7)
LAMPCOVER = (0xf2efe4, 0, .35)
GLASS_TINT = (0x2c3b40, 92)


def unit(v):
    v = np.asarray(v, float)
    return v/max(np.linalg.norm(v), 1e-9)


class Flat(Mesh):
    """A section with its own texture: uv as given, (rgb, alpha) materials."""

    def finish(self):
        p, hint, uv, mat = zip(*self.faces)
        verts = np.empty(len(p), dtype=VERTEX)
        verts["p"] = p
        verts["uv"] = np.array(uv, float)
        verts["col"] = np.array([(c >> 16 & 255, c >> 8 & 255, c & 255, a) for c, a in mat], dtype=np.uint8)
        q = verts['p'].reshape(-1, 3, 3)
        cross = np.cross(q[:, 2]-q[:, 0], q[:, 1]-q[:, 0])
        mag = np.linalg.norm(cross, axis=1)
        flip = (cross*np.array(hint)[::3]).sum(axis=1) < 0
        cross[flip] *= -1
        verts['n'] = np.repeat(cross/np.maximum(mag[:, None], 1e-8), 3, axis=0)
        tri = verts.reshape(-1, 3)
        tri[flip] = tri[flip, ::-1]
        return tri[mag > .001].reshape(-1)


# ---------------------------------------------------------------- primitives

def tube(m, mat, pts, r, n=8, closed=False, caps=True):
    """Round tube along a polyline, rings carried round the bends."""
    P = [np.asarray(p, float) for p in pts]
    k = len(P)
    if k < 2:
        return
    T = []
    for i in range(k):
        a = P[i-1] if (closed or i > 0) else P[i]
        b = P[(i+1) % k] if (closed or i < k-1) else P[i]
        T.append(unit(b-a))
    ref = np.array((0, 0, 1.)) if abs(T[0][2]) < .9 else np.array((1., 0, 0))
    u = unit(np.cross(T[0], ref))
    rings = []
    for i in range(k):
        u = unit(u-T[i]*np.dot(u, T[i]))
        v = np.cross(T[i], u)
        rings.append([P[i]+r*(math.cos(t)*u+math.sin(t)*v) for t in np.arange(n)*math.tau/n])
    for i in range(k if closed else k-1):
        j = (i+1) % k
        for q in range(n):
            w = (q+1) % n
            a, b, c, d = rings[i][q], rings[j][q], rings[j][w], rings[i][w]
            mid = (a+b+c+d)/4-(P[i]+P[j])/2
            m.face(mat, [tuple(a), tuple(b), tuple(c), tuple(d)], tuple(mid))
    if caps and not closed:
        m.face(mat, [tuple(p) for p in rings[0]], tuple(-T[0]), [(0, 0)]*n)
        m.face(mat, [tuple(p) for p in rings[-1]], tuple(T[-1]), [(0, 0)]*n)


def block(m, mat, c, size, axes=None):
    """Oriented box: centre, (l, w, h) along the given axes."""
    c = np.asarray(c, float)
    ax = [np.array((1., 0, 0)), np.array((0, 1., 0)), np.array((0, 0, 1.))] if axes is None else \
        [unit(a) for a in axes]
    h = [ax[i]*size[i]/2 for i in range(3)]
    q = {(sx, sy, sz): c+sx*h[0]+sy*h[1]+sz*h[2] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)}
    faces = [([(-1, -1, -1), (-1, 1, -1), (-1, 1, 1), (-1, -1, 1)], -ax[0]),
             ([(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)], ax[0]),
             ([(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)], -ax[1]),
             ([(-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)], ax[1]),
             ([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1)], -ax[2]),
             ([(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], ax[2])]
    for ids, n in faces:
        m.face(mat, [tuple(q[i]) for i in ids], tuple(n))


def bar(m, mat, a, b, up, w, t):
    """A flat bar from a to b, w wide along up, t thick."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b-a
    L = np.linalg.norm(d)
    if L < .01:
        return
    x = d/L
    z = unit(np.asarray(up, float)-x*np.dot(up, x))
    block(m, mat, (a+b)/2, (L, t, w), (x, np.cross(z, x), z))


def lathe(m, mat, c, axis, profile, n=36, rmax=None):
    """Surface of revolution. Profile points are (axial, radius) and travel
    with the outside on their left. mat(j) may return (material, 'polar')."""
    c = np.asarray(c, float)
    ax = unit(axis)
    e1 = unit(np.cross(ax, (0, 0, 1)) if abs(ax[2]) < .9 else np.cross(ax, (1, 0, 0)))
    e2 = np.cross(ax, e1)
    ang = np.arange(n)*math.tau/n
    rings = [[c+ax*a+r*(math.cos(t)*e1+math.sin(t)*e2) for t in ang] for a, r in profile]
    rmax = rmax or max(r for _, r in profile)
    for j in range(len(profile)-1):
        (a0, r0), (a1, r1) = profile[j], profile[j+1]
        if abs(r1-r0) < 1e-6 and abs(a1-a0) < 1e-6:
            continue
        got = mat(j) if callable(mat) else mat
        mode = None
        if isinstance(got[1], str):
            got, mode = got
        for i in range(n):
            k = (i+1) % n
            t = ang[i]+PI/n
            radial = math.cos(t)*e1+math.sin(t)*e2
            hint = ax*(-(r1-r0))+radial*(a1-a0)
            tex = None
            if mode == 'polar':
                tex = [(.5+.5*rr/rmax*math.cos(tt), .5-.5*rr/rmax*math.sin(tt))
                       for rr, tt in ((r0, ang[i]), (r0, ang[k]), (r1, ang[k]), (r1, ang[i]))]
            m.face(got, [tuple(rings[j][i]), tuple(rings[j][k]), tuple(rings[j+1][k]), tuple(rings[j+1][i])],
                   tuple(hint), tex)


def fillet(loop, r, k=4):
    """Round the corners of a closed 3D polyline."""
    P = [np.asarray(p, float) for p in loop]
    n = len(P)
    out = []
    for i in range(n):
        a, b, c = P[i-1], P[i], P[(i+1) % n]
        ab, bc = b-a, c-b
        la, lc = np.linalg.norm(ab), np.linalg.norm(bc)
        if la < 1e-6 or lc < 1e-6 or np.dot(ab, bc)/(la*lc) > .97:
            out.append(b)
            continue
        rr = min(r, la*.45, lc*.45)
        p0, p1 = b-ab/la*rr, b+bc/lc*rr
        for j in range(k+1):
            t = j/k
            out.append((1-t)**2*p0+2*(1-t)*t*b+t*t*p1)
    return out


# ---------------------------------------------------------------- the hull

class Hull:
    """A bus or tram body as a grid of plan rings stacked in height.

    A ring has straight sides at +-W(z) between fixed x stations and
    superellipse ends reaching xf(z) and xr(z). Openings are rectangles in
    (part, s, z): s is x on the sides (R, L), y on the ends (F, B)."""

    def __init__(self, spec):
        self.s = spec
        self.rows = sorted(set(round(z, 3) for z in spec['rows']))
        zr = spec['ref']
        Wr = self.W(zr)
        cols = [('R', x) for x in spec['stations']]
        for part, key in (('F', 'f'), ('B', 'r')):
            n = spec['n'+key]
            phis = set(np.round(np.linspace(0, PI, 2*spec.get('cap', 14)+1), 6))
            ys = list(np.arange(-Wr+4, Wr-3, 12.))+list(spec.get(key+'breaks', []))
            for y in ys:
                c = math.copysign((min(abs(y), Wr-1e-3)/Wr)**(n/2), y)*(1 if part == 'F' else -1)
                phis.add(round(math.acos(c), 6))
            # Keep the end-cap columns apart, or the windscreen grid collapses.
            ordered = []
            for p in sorted(phis):
                if not ordered or p-ordered[-1] > 1e-4:
                    ordered.append(p)
            cols += [(part, p) for p in ordered]
            if part == 'F':
                cols += [('L', x) for x in reversed(spec['stations'])]
        self.cols = cols
        self.sref = [v if p in 'RL' else self.point((p, v), zr)[1] for p, v in cols]
        self.P = np.array([[self.point(c, z) for c in cols] for z in self.rows])
        arch = spec.get('arch')
        if arch:
            for ci, (part, v) in enumerate(cols):
                if part in 'RL':
                    top = arch(v)
                    if top is not None:
                        self.P[:, ci, 2] = np.maximum(self.P[:, ci, 2], top)
        self.N = self.normals()

    def tab(self, key, z):
        return float(np.interp(z, *zip(*self.s[key])))

    def W(self, z):
        return self.tab('W', z)

    def point(self, col, z):
        part, v = col
        W = self.W(z)
        if part in 'RL':
            x = min(max(v, self.tab('xr', z)+self.tab('ar', z)), self.tab('xf', z)-self.tab('af', z))
            return (x, W if part == 'R' else -W, z)
        key = 'f' if part == 'F' else 'r'
        a = self.tab('a'+key, z)
        e = 2/self.s['n'+key]
        s, c = math.sin(v), math.cos(v)
        dx = a*abs(s)**e
        y = W*math.copysign(abs(c)**e, c)
        if part == 'F':
            return (self.tab('xf', z)-a+dx, y, z)
        return (self.tab('xr', z)+a-dx, -y, z)

    def capx(self, part, y, z):
        """x on an end of the body at height z, across position y."""
        key = 'f' if part == 'F' else 'r'
        a, W, n = self.tab('a'+key, z), self.W(z), self.s['n'+key]
        dx = a*max(1-min(abs(y)/W, 1)**n, 0)**(1/n)
        return self.tab('xf', z)-a+dx if part == 'F' else self.tab('xr', z)+a-dx

    def normals(self):
        P = self.P
        R, C = P.shape[:2]
        N = np.zeros_like(P)
        lo, hi = self.s['core']
        for r in range(R):
            for c in range(C):
                du = np.zeros(3)
                for step in range(1, 5):
                    du = P[r, (c+step) % C]-P[r, (c-step) % C]
                    if np.linalg.norm(du) > .5:
                        break
                dv = P[min(r+1, R-1), c]-P[max(r-1, 0), c]
                if np.linalg.norm(dv) < .2:
                    dv = np.array((0, 0, 1.))
                n = np.cross(dv, du)
                p = P[r, c]
                out = np.array((p[0]-np.clip(p[0], lo, hi), p[1], (p[2]-self.s['zc'])*.3))
                if np.dot(n, out) < 0:
                    n = -n
                N[r, c] = unit(n) if np.linalg.norm(n) > 1e-9 else unit(out)
        return N

    def row(self, z):
        return self.rows.index(round(z, 3))

    def span(self, part, s0, s1):
        idx = [i for i, (p, _) in enumerate(self.cols) if p == part and s0-.6 <= self.sref[i] <= s1+.6]
        assert idx, (part, s0, s1)
        return min(idx), max(idx)


def cell_uv(quad, mat):
    """World-keyed UV on the enamel and road-film tiles: dirt at the bottom."""
    if mat[1] == 2:
        return [((p[0] % 300)/300, min(max((150-p[2])/120, 0), 1)) for p in quad]
    if mat[1] == 1:
        return [((p[0] % 400)/400, min(max((330-p[2])/330, 0), 1)) for p in quad]
    return None


def skin(h, body, glass, openings, paint, wall, floor_z, ceil_z):
    """Shell cells, inner lining, reveals, glass, rubber seals and vents."""
    P, N = h.P, h.N
    R, C = P.shape[:2]
    owner = {}
    for o in openings:
        c0, c1 = h.span(o['part'], o['s0'], o['s1'])
        r0, r1 = h.row(o['z0']), h.row(o['z1'])
        o['c'], o['r'] = (c0, c1), (r0, r1)
        for r in range(r0, r1):
            for c in range(c0, c1):
                owner[(r, c)] = o
    inner = P-N*wall
    for r in range(R-1):
        for c in range(C):
            if (r, c) in owner:
                continue
            d = (c+1) % C
            quad = [P[r, c], P[r, d], P[r+1, d], P[r+1, c]]
            n = N[r, c]+N[r, d]+N[r+1, d]+N[r+1, c]
            zc = (P[r, c][2]+P[r+1, c][2])/2
            mid = sum(quad)/4
            mat = paint(mid, zc)
            body.face(mat, [tuple(p) for p in quad], tuple(n), cell_uv(quad, mat))
            if zc > floor_z-5:
                iq = [inner[r, c], inner[r, d], inner[r+1, d], inner[r+1, c]]
                body.face(LINING if zc < ceil_z else CEILING, [tuple(p) for p in iq], tuple(-n))
    for o in openings:
        (c0, c1), (r0, r1) = o['c'], o['r']
        kind = o['kind']
        loop = [(r0, c) for c in range(c0, c1+1)]+[(r, c1) for r in range(r0+1, r1+1)] + \
            [(r1, c) for c in range(c1-1, c0-1, -1)]+[(r, c0) for r in range(r1-1, r0, -1)]
        pts = [P[r, c] for r, c in loop]
        ins = [inner[r, c] for r, c in loop]
        centre = sum(pts)/len(pts)
        rev = RUBBER if kind == 'glass' else DARK
        for i in range(len(loop)):
            j = (i+1) % len(loop)
            if np.linalg.norm(pts[i]-pts[j]) < .05:
                continue
            body.face(rev, [tuple(pts[i]), tuple(pts[j]), tuple(ins[j]), tuple(ins[i])],
                      tuple(centre-(pts[i]+pts[j])/2))
        if kind in ('glass', 'board'):
            depth = o.get('depth', 2.2)
            for r in range(r0, r1):
                for c in range(c0, c1):
                    d = (c+1) % C
                    q = [P[r, c]-N[r, c]*depth, P[r, d]-N[r, d]*depth,
                         P[r+1, d]-N[r+1, d]*depth, P[r+1, c]-N[r+1, c]*depth]
                    uv = [((cc-c0)/max(c1-c0, 1), (h.rows[r1]-h.rows[rr])/max(h.rows[r1]-h.rows[r0], 1))
                          for rr, cc in ((r, c), (r, c+1), (r+1, c+1), (r+1, c))]
                    glass.face(o.get('tint', GLASS_TINT), [tuple(p) for p in q],
                               tuple(N[r, c]+N[r+1, d]), uv)
        if o.get('seal', kind in ('glass', 'board')):
            bead = []
            for (r, c) in loop:
                p = P[r, c]+N[r, c]*.4
                if not bead or np.linalg.norm(p-bead[-1]) > .3:
                    bead.append(p)
            tube(body, RUBBER, fillet(bead, o.get('round', 7.)), 1.7, 6, True)
        if o.get('vent'):
            vent(body, h, o)


def vent(body, h, o):
    """Sliding upper panes: a transom across, a centre bar above it."""
    (c0, c1), (r0, r1) = o['c'], o['r']
    z0, z1 = h.rows[r0], h.rows[r1]
    zt = z0+(z1-z0)*o['vent']
    P, N = h.P, h.N
    depth = o.get('depth', 2.2)-1.2
    a = P[r0, c0]-N[r0, c0]*depth
    b = P[r0, c1]-N[r0, c1]*depth
    a = np.array((a[0], a[1], zt))
    b = np.array((b[0], b[1], zt))
    n = N[r0, (c0+c1)//2]
    along = unit(b-a)
    frame = (0x8d9092, 7, .42)
    bar(body, frame, a, b, (0, 0, 1), 4.4, 2.)
    m = (a+b)/2
    bar(body, frame, m, m+np.array((0, 0, z1-zt)), along, 3.6, 1.8)
    block(body, ALU, m+n*1.5-np.array((0, 0, 3.5))+along*6, (4, 4, 2.5), (along, n, (0, 0, 1)))


# ---------------------------------------------------------------- parts

def bus_wheel(m, x, side, y_face, R, dual):
    """A truck tyre on a ten-stud steel disc; dual at the rear."""
    sign = 1 if side > 0 else -1
    ax = (0, sign, 0)
    w, rim = 26., .6*R

    def one(y_out, outer):
        c = (x, y_out*sign, R)
        tyre = [(-w, rim), (-w-1.2, rim+4), (-w-1.8, R*.8), (-w-1.2, R*.94), (-w+1.5, R*.99), (-w+5, R),
                (-5, R), (-1.5, R*.99), (.6, R*.94), (1.2, R*.8), (.6, rim+4), (0, rim)]

        def mat(j):
            if j == 5:
                return (0xf0f0f0, 8, .88)
            if j >= 8:
                return ((0xffffff, 11, .8), 'polar')
            return (0x2a2a2b, 0, .82)
        lathe(m, mat, c, ax, tyre, 44, R)
        if outer:
            disc = [(0, rim), (-1.5, rim*.97), (-2.5, rim*.86), (-6, rim*.6), (-7, rim*.38), (-6.5, rim*.2),
                    (-6.5, .1)]
            lathe(m, lambda j: ((0xffffff, 11, .5), 'polar'), c, ax, disc, 40, R)
            lathe(m, (0x6d6c69, 0, .45), np.array(c)+np.array(ax)*-6.5, ax,
                  [(0, 11), (3.5, 11), (8, 9.5), (9.5, 7), (10.5, .1)], 24)
            for k in range(10):
                t = math.tau*k/10
                pc = np.array((x+15.5*math.cos(t), sign*(y_out-6), R+15.5*math.sin(t)))
                lathe(m, (0x4c4a47, 0, .5), pc, ax, [(0, 2.1), (1.6, 2.1), (2.3, 1.2), (2.4, .1)], 6)

    one(y_face, True)
    if dual:
        one(y_face-29, False)


def mirror(m, root, tip, head):
    tube(m, (0x1c1c1d, 0, .55), [root, (root+tip)/2+np.array((0, 0, 6)), tip], 1.4, 8)
    tube(m, (0x1c1c1d, 0, .55), [tip, head], 1.2, 8)
    pod(m, (0x161616, 0, .5), head, (4, 11, 17), 16, 8, 3.2)
    m.face(CHROME, [tuple(head+np.array((-4.2, y, z))) for y, z in ((-9, -14), (9, -14), (9, 14), (-9, 14))],
           (-1, 0, 0))


def wiper(m, base, length, angle):
    d = np.array((0, math.cos(angle), math.sin(angle)))
    a = np.asarray(base, float)
    b = a+d*length
    tube(m, (0x121212, 0, .6), [a, b], .8, 5)
    bar(m, (0x101010, 0, .7), a+d*length*.15+np.array((1, 0, 0)), b+np.array((1, 0, 0)), (1, 0, 0), 1.6, 1.)
    pod(m, (0x121212, 0, .6), a, (2.5, 2.5, 2.5), 10, 6, 2)


def seat(m, x, y, floor, vinyl, h=44):
    """Bus seat facing +x: tubular frame, padded cushion, back, grab rail."""
    cz = floor+h
    m.cushion(vinyl, x, y, cz, 22, 21, 4.5)
    back = np.array((x-21, y, cz+30))
    pod(m, vinyl, back, (4.5, 21, 26), 20, 10, 3.4)
    pod(m, (0x2a2a2a, 0, .7), back-np.array((4, 0, 0)), (2.5, 20, 25), 16, 8, 3.4)
    tube(m, POLE, [back+np.array((0, -17, 24)), back+np.array((0, -17, 31)),
                   back+np.array((0, 17, 31)), back+np.array((0, 17, 24))], 1.3, 8)
    for dy in (-15, 15):
        tube(m, (0x6b6c6c, 7, .4), [(x+12, y+dy, floor), (x+10, y+dy, cz-4), (x-14, y+dy, cz-4),
                                    (x-16, y+dy, floor)], 1.4, 6)


def headlamp(m, x, y, z, r, sign=1):
    dome(m, LAMP, x, y, z, r, r, r*.22, sign, 28, 4)
    ring(m, CHROME, x-sign*.5, y, z, r+1.2, 1.3, sign, 32)


def lamp_box(m, mat, x, y, z, w, hh, sign=1, bulge=1.2):
    lens(m, mat, x, y, z, w, hh, min(w, hh)*.25, bulge, sign, 8, 4)
    block(m, (0x1b1b1b, 0, .6), (x-sign*1.5, y, z), (3, w+2.4, hh+2.4))


def door_leaves(m, glass, h, doors, z0, z1, leaves, frame, lower_panel):
    """Folding doors, closed: narrow leaves with rubber edges and glass."""
    for x0, x1 in doors:
        w = (x1-x0)/leaves
        y = h.W((z0+z1)/2)-3.
        for k in range(leaves):
            a, b = x0+k*w+.8, x0+(k+1)*w-.8
            zl = z0+2 if lower_panel is None else z0+lower_panel
            for zz in (z0+2, zl, z1-3):
                block(m, frame, ((a+b)/2, y, zz), (b-a, 2.6, 5))
            for xx in (a+2, b-2):
                block(m, frame, (xx, y, (z0+z1)/2), (4, 2.6, z1-z0-2))
            if lower_panel is not None:
                block(m, frame, ((a+b)/2, y, (z0+zl)/2), (b-a-4, 1.6, zl-z0-4))
            mid = (zl+z1)/2
            for p0, p1 in ((zl+2.5, mid-1.5), (mid+1.5, z1-5.5)):
                q = [(a+4, y+.2, p0), (b-4, y+.2, p0), (b-4, y+.2, p1), (a+4, y+.2, p1)]
                glass.face(GLASS_TINT, q, (0, 1, 0), [(0, 1), (1, 1), (1, 0), (0, 0)])
            block(m, frame, ((a+b)/2, y, mid), (b-a, 2.4, 3))
            block(m, RUBBER, (b+.4 if k % 2 == 0 else a-.4, y+.5, (z0+z1)/2), (2.2, 3.4, z1-z0-4))
            tube(m, POLE, [(a+8, y-3, mid-20), (a+8, y-3, mid+20)], 1., 6)


def housings(m, arches, W, depth):
    """Wheel housings behind the arches, with a rubber edge."""
    for kind, xc, a, b in arches:
        if kind == 'round':
            R, zc = a+1.5, b
            arc = [(xc+R*math.cos(t), zc+R*math.sin(t)) for t in np.linspace(0, PI, 24)]
        else:
            half, top = a, b
            arc = [(xc+half, 30), (xc+half, top-18)]
            arc += [(xc+half-18+18*math.cos(t), top-18+18*math.sin(t)) for t in np.linspace(0, PI/2, 5)[1:]]
            arc += [(xc-half+18+18*math.cos(t), top-18+18*math.sin(t)) for t in np.linspace(PI/2, PI, 5)[:-1]]
            arc += [(xc-half, top-18), (xc-half, 30)]
        for s in (-1, 1):
            y0, y1 = s*(W-1.5), s*(W-depth)
            for (x0, z0), (x1, z1) in zip(arc, arc[1:]):
                q = [(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)]
                cen = np.array((xc, s*W*.6, b if kind == 'round' else 40))
                m.face(UNDER, q, tuple(cen-np.mean(q, axis=0)))
            tube(m, RUBBER, [(x, s*(W+.6), z) for x, z in arc], 1.9, 6, False, False)


# ---------------------------------------------------------------- textures

def font(n):
    for f in ["arialbd.ttf", "C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(f, n)
        except OSError:
            pass
    return ImageFont.load_default()


class Boards:
    """A 1024 x 1024 RGBA sheet of route boards, plates and painted numbers,
    and the cut-out mesh section that shows them."""

    def __init__(self):
        self.im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.tiles = {}
        self.x = self.y = self.rowh = 0
        self.mesh = Flat()

    def tile(self, name, w, h):
        if self.x+w > 1024:
            self.x, self.y, self.rowh = 0, self.y+self.rowh+6, 0
        x, y = self.x, self.y
        self.tiles[name] = (x, y, w, h)
        self.x += w+6
        self.rowh = max(self.rowh, h)
        assert y+h <= 1024, name
        return x, y, w, h

    def board(self, name, w, h, lines, bg=(238, 234, 222, 255), fg=(22, 22, 22, 255), border=None):
        x, y, w, h = self.tile(name, w, h)
        self.d.rectangle((x, y, x+w-1, y+h-1), fill=bg)
        if border:
            self.d.rectangle((x+4, y+4, x+w-5, y+h-5), outline=border, width=4)
        for s, size, fy in lines:
            self.d.text((x+w/2, y+h*fy), s, font=font(size), fill=fg, anchor='mm')
        rng = np.random.default_rng(w*7+h)
        for _ in range(w*h//700):
            a, b = x+int(rng.integers(w)), y+int(rng.integers(h))
            self.d.point((a, b), fill=(int(bg[0]*.84), int(bg[1]*.83), int(bg[2]*.78), 255))

    def stencil(self, name, w, h, s, size, fill):
        x, y, w, h = self.tile(name, w, h)
        self.d.text((x+w/2, y+h/2), s, font=font(size), fill=fill, anchor='mm')

    def place(self, name, corners, normal):
        x, y, w, h = self.tiles[name]
        uv = [((x+1)/1024, (y+h-1)/1024), ((x+w-1)/1024, (y+h-1)/1024), ((x+w-1)/1024, (y+1)/1024),
              ((x+1)/1024, (y+1)/1024)]
        self.mesh.face((0xffffff, 255), [tuple(float(v) for v in p) for p in corners], tuple(normal), uv)

    def front(self, name, x, y, z, w, h, sign=1):
        """A board facing +x (sign 1) or -x, centred at (x, y, z)."""
        a, b = w/2, h/2
        if sign > 0:
            pts = [(x, y+a, z-b), (x, y-a, z-b), (x, y-a, z+b), (x, y+a, z+b)]
        else:
            pts = [(x, y-a, z-b), (x, y+a, z-b), (x, y+a, z+b), (x, y-a, z+b)]
        self.place(name, pts, (sign, 0, 0))

    def side(self, name, x, y, z, w, h, sign=1):
        """A board facing +y (sign 1) or -y."""
        a, b = w/2, h/2
        if sign > 0:
            pts = [(x-a, y, z-b), (x+a, y, z-b), (x+a, y, z+b), (x-a, y, z+b)]
        else:
            pts = [(x+a, y, z-b), (x-a, y, z-b), (x-a, y, z+b), (x+a, y, z+b)]
        self.place(name, pts, (0, sign, 0))


def glass_grime():
    """Dust along the lower edge and the corners, rain streaks, a film."""
    rng = np.random.default_rng(1985)
    T = 512
    y, x = np.mgrid[:T, :T]/T
    d = .04+.5*y**7+.2*np.exp(-(1-y)*8)*(.6+.4*np.sin(x*31+np.sin(x*7)*2))
    edge = np.minimum(np.minimum(x, 1-x), np.minimum(y, 1-y))
    d += .28*np.exp(-edge*30)
    cols = rng.random(64)
    streak = cols[(x*64).astype(int) % 64]
    d += .1*(streak > .8)*np.exp(-y*2.2)*(.5+.5*np.sin(y*40+streak*9))
    d += rng.normal(0, .015, d.shape)
    blot = np.asarray(Image.fromarray((rng.random((16, 16))*255).astype(np.uint8)).resize((T, T), Image.BICUBIC),
                      float)/255
    d += .07*blot
    v = np.clip(d, 0, 1)*255
    return Image.fromarray(np.stack([v, v, v], -1).astype(np.uint8))


# ---------------------------------------------------------------- vehicles

def stations(lo, hi, step, extra):
    xs = set(float(v) for v in np.round(np.linspace(lo, hi, int((hi-lo)/step)+1), 2))
    for x in extra:
        if lo-1e-6 <= x <= hi+1e-6:
            xs.add(round(float(x), 2))
    out = []
    for x in sorted(xs):
        if not out or x-out[-1] > .8:
            out.append(x)
    return out


def arch_fn(arches):
    def f(x):
        top = None
        for kind, xc, a, b in arches:
            if kind == 'round':
                R, zc = a, b
                if abs(x-xc) < R:
                    t = zc+math.sqrt(R*R-(x-xc)**2)
                    top = t if top is None else max(top, t)
            elif abs(x-xc) < a:
                r = 18.
                e = abs(x-xc)-(a-r)
                t = b if e <= 0 else b-r+math.sqrt(max(r*r-e*e, 0))
                top = t if top is None else max(top, t)
        return top
    return f


def arch_points(arches):
    out = []
    for kind, xc, a, b in arches:
        if kind == 'round':
            out += [xc+a*math.cos(t) for t in np.linspace(0, PI, 25)]
        else:
            out += [xc-a, xc+a]+[xc+s*(a-18+18*math.sin(t)) for s in (-1, 1) for t in np.linspace(0, PI/2, 6)]
            out += list(np.linspace(xc-a+20, xc+a-20, 8))
    return out


def laz():
    """LAZ-695N: 9.19 m, wheelbase 4.19 m, two doors ahead of the axles,
    rear engine under the roof air intake of the 695M/N."""
    L2 = 459.5
    arches = [('round', 249.5, 56., 48.), ('round', -169.5, 56., 48.)]
    doors = [(318., 428.), (-108., 12.)]
    wins_r = [(-432, -346), (-336, -236), (-226, -118), (22, 128), (138, 246), (256, 308)]
    wins_l = [(-432, -336), (-326, -224), (-214, -112), (-102, 0), (10, 112), (122, 224), (234, 336), (346, 426)]
    sill, head, eave, top = 138., 240., 262., 287.
    rows = [32, 40, 48, 60, 72, 84, 96, 104, 112, 118, 124, 128, 131, 134, sill, 150, 170, 190, 208, 218, 228, head,
            246, 251, 256, eave, 266, 270, 274, 278, 281, 283.5, 285.5, top]
    xs = [x for w in wins_r+wins_l for x in w]+[x for d in doors for x in d]+arch_points(arches)
    spec = dict(
        rows=rows, stations=stations(-436, 436, 22, xs), cap=16, ref=190., core=(-400, 400), zc=150.,
        W=[(0, 125), (eave, 125), (266, 124.4), (270, 123.2), (274, 121.2), (278, 118), (281, 114), (283.5, 108),
           (285.5, 98), (top, 80)],
        xf=[(0, L2), (118, L2), (124, L2-.6), (head, L2-11), (256, L2-12.5), (eave, L2-14), (274, L2-17),
            (281, L2-23), (top, L2-36)],
        xr=[(0, -L2), (eave, -L2), (274, -L2+3), (281, -L2+8), (top, -L2+20)],
        af=[(0, 20), (eave, 20), (top, 26)], ar=[(0, 18), (top, 24)], nf=3.2, nr=3.4,
        fbreaks=[-110, -2, 2, 110, -92, 92], rbreaks=[-72, 72],
        arch=arch_fn(arches))
    red, cream, roof = 0xb3362b, 0xeee5c9, 0xd8d6cf

    def paint(p, z):
        if z < 44:
            return (0x2b2b2b, 2, .8)
        if z < sill-4:
            return (red, 2 if z < 100 else 1, .46)
        if z < eave:
            return (cream, 1, .44)
        return (roof, 1, .55)
    opens = [dict(part='R', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.66) for a, b in wins_r]
    opens += [dict(part='L', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.66) for a, b in wins_l]
    opens += [dict(part='R', s0=a, s1=b, z0=40, z1=208, kind='door', seal=False) for a, b in doors]
    opens += [dict(part='F', s0=a, s1=b, z0=124, z1=head, kind='glass', round=5.) for a, b in ((-110, -2), (2, 110))]
    opens += [dict(part='F', s0=-92, s1=92, z0=246, z1=256, kind='board', depth=1.5, round=3., tint=(0x3a4448, 40)),
              dict(part='B', s0=-72, s1=72, z0=170, z1=228, kind='glass')]
    return dict(spec=spec, paint=paint, opens=opens, doors=doors, arches=arches, sill=sill, head=head, eave=eave,
                top=top, body=cream, door_z=(40, 208), lower_panel=70, floor=80., lamps_z=82, plate_z=62,
                garage=(-150, 116), dest=(251, 9.5, 180), side_board=(282, 44), hatches=[140, -60], laz=True)


def ikarus():
    """Ikarus-260: 11.0 m, wheelbase 5.4 m, three doors, engine under the floor."""
    L2 = 550.
    arches = [('round', 312., 57., 48.), ('round', -228., 57., 48.)]
    doors = [(380., 498.), (-8., 120.), (-432., -304.)]
    wins_r = [(-528, -442), (-294, -168), (-158, -18), (130, 248), (258, 370)]
    wins_l = [(-528, -410), (-400, -282), (-272, -154), (-144, -26), (-16, 102), (112, 230), (240, 358),
              (368, 486), (496, 528)]
    sill, head, eave, top = 132., 250., 276., 292.
    rows = [30, 38, 46, 55, 64, 76, 88, 98, 106, 112, 118, 124, 128, sill, 140, 160, 180, 200, 214, 222, 238, head,
            254, 262, 270, eave, 280, 283, 286, 288.5, 290.5, top]
    xs = [x for w in wins_r+wins_l for x in w]+[x for d in doors for x in d]+arch_points(arches)
    spec = dict(
        rows=rows, stations=stations(-534, 532, 24, xs), cap=16, ref=190., core=(-500, 500), zc=150.,
        W=[(0, 125), (eave, 125), (280, 124.6), (283, 123.8), (286, 122.2), (288.5, 119.5), (290.5, 114), (top, 102)],
        xf=[(0, L2), (112, L2), (118, L2-.4), (head, L2-8), (eave, L2-9), (283, L2-11), (288.5, L2-14), (top, L2-22)],
        xr=[(0, -L2), (eave, -L2), (283, -L2+2), (288.5, -L2+5), (top, -L2+14)],
        af=[(0, 14), (top, 18)], ar=[(0, 14), (top, 18)], nf=4.5, nr=4.5,
        fbreaks=[-108, -3, 3, 108, -100, 100], rbreaks=[-95, 95],
        arch=arch_fn(arches))
    yellow, stripe, roof = 0xe0b347, 0x96301f, 0xe6e3da

    def paint(p, z):
        if z < 46:
            return (stripe, 2, .55)
        if 98 <= z < 112:
            return (stripe, 1, .45)
        if z < eave:
            return (yellow, 2 if z < 98 else 1, .45)
        return (roof, 1, .55)
    opens = [dict(part='R', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.7) for a, b in wins_r]
    opens += [dict(part='L', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.7) for a, b in wins_l]
    opens += [dict(part='R', s0=a, s1=b, z0=38, z1=222, kind='door', seal=False) for a, b in doors]
    opens += [dict(part='F', s0=a, s1=b, z0=118, z1=head, kind='glass', round=4.) for a, b in ((-108, -3), (3, 108))]
    opens += [dict(part='F', s0=-100, s1=100, z0=254, z1=270, kind='board', depth=1.5, tint=(0x2e3538, 50)),
              dict(part='B', s0=-95, s1=95, z0=160, z1=238, kind='glass')]
    return dict(spec=spec, paint=paint, opens=opens, doors=doors, arches=arches, sill=sill, head=head, eave=eave,
                top=top, body=yellow, door_z=(38, 222), lower_panel=None, floor=84., lamps_z=80, plate_z=60,
                garage=(-120, 85), dest=(262, 15, 196), side_board=(314, 86), hatches=[260, 40, -200], laz=False)


def t3():
    """Tatra T3SU: 14.0 m, bogies 6.4 m apart, three four-leaf doors."""
    L2 = 700.
    bogies = [('box', 320., 150., 82.), ('box', -320., 150., 82.)]
    doors = [(468., 598.), (-65., 65.), (-640., -510.)]
    wins_r = [(-500, -385), (-375, -260), (-250, -160), (-150, -75), (75, 190), (200, 330), (340, 458)]
    wins_l = [(-640, -530), (-520, -410), (-400, -290), (-280, -170), (-160, -50), (-40, 70), (80, 190),
              (200, 310), (320, 430), (440, 550), (560, 630)]
    sill, head, eave, top = 150., 256., 280., 306.
    rows = [45, 52, 60, 70, 82, 88, 96, 104, 112, 122, 132, 140, 144, sill, 156, 170, 190, 210, 228, 244, 250, head,
            262, 266, 270, 275, eave, 284, 288, 292, 296, 299.5, 302.5, 304.5, top]
    xs = [x for w in wins_r+wins_l for x in w]+[x for d in doors for x in d]+arch_points(bogies)
    spec = dict(
        rows=rows, stations=stations(-644, 636, 24, xs), cap=18, ref=200., core=(-600, 600), zc=170.,
        W=[(0, 125), (60, 125), (sill, 124), (eave, 121.5), (284, 120.8), (288, 119.6), (292, 117.6), (296, 114.4),
           (299.5, 109.5), (302.5, 102.5), (304.5, 94), (top, 80)],
        xf=[(0, L2-6), (60, L2), (140, L2), (head, L2-9), (eave, L2-14), (288, L2-19), (296, L2-27), (302.5, L2-38),
            (top, L2-52)],
        xr=[(0, -L2+6), (60, -L2), (140, -L2), (eave, -L2+8), (288, -L2+12), (296, -L2+19), (302.5, -L2+30),
            (top, -L2+44)],
        af=[(0, 58), (140, 58), (head, 52), (top, 46)], ar=[(0, 50), (top, 42)], nf=2.5, nr=2.6,
        fbreaks=[-104, 104, -62, 62], rbreaks=[-80, 80, -50, 50],
        arch=arch_fn(bogies))
    red, cream, roof = 0xb3271f, 0xefe4c4, 0x9fa09c

    def paint(p, z):
        if z < 52:
            return (0x2a2626, 2, .8)
        if 88 <= z < 96:
            return (cream, 1, .45)
        if z < sill-6:
            return (red, 2 if z < 100 else 1, .44)
        if z < eave:
            return (cream, 1, .44)
        return (roof, 1, .6)
    opens = [dict(part='R', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.62) for a, b in wins_r]
    opens += [dict(part='L', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.62) for a, b in wins_l]
    opens += [dict(part='R', s0=a, s1=b, z0=52, z1=250, kind='door', seal=False) for a, b in doors]
    opens += [dict(part='F', s0=-104, s1=104, z0=140, z1=head, kind='glass', round=12.),
              dict(part='F', s0=-62, s1=62, z0=266, z1=288, kind='board', depth=1.5, tint=(0x30393c, 40), round=6.),
              dict(part='B', s0=-80, s1=80, z0=156, z1=244, kind='glass', round=10.),
              dict(part='B', s0=-50, s1=50, z0=266, z1=284, kind='board', depth=1.5, tint=(0x30393c, 40))]
    return dict(spec=spec, paint=paint, opens=opens, doors=doors, arches=bogies, sill=sill, head=head, eave=eave,
                top=top, body=cream, floor=88.)


def details_bus(m, glass, boards, h, v):
    W = v.get('width', 125.)
    kw = W/125.
    R = v.get('wheel_r', 48.)
    laz = v['laz']
    xf, xr = h.tab('xf', 100), h.tab('xr', 100)
    door_leaves(m, glass, h, v['doors'], v['door_z'][0], v['door_z'][1], 4, (v['body'], 1, .45), v['lower_panel'])
    housings(m, v['arches'], W, 64)
    for _, xa, _, _ in v['arches']:
        for s in (-1, 1):
            bus_wheel(m, xa, s, W-4, R, xa < 0)
        block(m, UNDER, (xa, 0, R), (10, 1.6*W, 10))
    block(m, UNDER, ((xf+xr)/2, 0, 36), (xf-xr-60, 1.88*W, 8))
    # Bumpers wrapping round the corners.
    zb = 46 if laz else 44
    for part, sign in (('F', 1), ('B', -1)):
        path = [(h.capx(part, y, zb)+sign*4, y, zb) for y in np.linspace(-W-2, W+2, 27)]
        sweep(m, (0x9a9da0, 7, .3) if laz else (0x2b2c2d, 0, .6), path, rounded(8, 16, 4))
    zl = v['lamps_z']
    xl = h.capx('F', 0, zl)
    block(m, (0x1d1d1e, 0, .6), (xl-1, 0, zl), (3, 1.8*W, 30))
    for s in (-1, 1):
        if v.get('square_lamps'):
            lamp_box(m, LAMP, xl+.8, s*88*kw, zl, 30, 16, 1, 1.)
        else:
            headlamp(m, xl+1, s*100*kw, zl, 9.5)
            headlamp(m, xl+1, s*76*kw, zl, 8.5)
        lamp_box(m, TURN, xl+.8, s*104*kw, zl+24, 14, 8)
        lamp_box(m, (0xffffff, 4, .2), xl+.8, s*56*kw, zl-3, 10, 7)
        xb = h.capx('B', s*104*kw, 110)
        lamp_box(m, BRAKE, xb-.8, s*102*kw, 100, 12, 18, -1)
        lamp_box(m, TURN, xb-.8, s*102*kw, 122, 12, 9, -1)
        lamp_box(m, (0xffffff, 4, .25), h.capx('B', s*84*kw, 100)-.8, s*84*kw, 100, 8, 8, -1)
        dome(m, (0xffffff, 5, .2), h.capx('F', s*92*kw, v['eave'])+1, s*92*kw, v['eave']-6, 3.5, 2.5, 1.5, 1, 12, 2)
        dome(m, (0xffffff, 6, .2), h.capx('B', s*92*kw, v['eave'])-1, s*92*kw, v['eave']-6, 3.5, 2.5, 1.5, -1, 12, 2)
        for xm in np.linspace(xr+80, xf-80, 4):
            block(m, (0xffffff, 5, .2), (xm, s*(W+.6), 52), (6, 1.4, 3))
    # Grille slats in the middle of the lamp panel.
    for k in range(6):
        block(m, (0x8f9396, 7, .28), (xl+.8, 0, zl-11+k*4.4), (1.4, 92*W/125., 1.6))
    # Wipers and mirrors.
    for s in (-1, 1):
        wiper(m, (h.capx('F', s*58*kw, 126)-2, s*58*kw, 126), 70*kw, PI/2-s*.35)
        root = np.array((xf-18, s*(W+1), v.get('mirror_z', 225 if laz else 235)))
        tip = root+np.array((34, s*22, -10))
        mirror(m, root, tip, tip+np.array((0, 0, -26)))
    # Route boards, plates and painted numbers.
    zd, hd, wd = v['dest']
    boards.front('dest', h.capx('F', 0, zd)-3.5, 0, zd, wd, hd)
    boards.front('num', h.capx('F', 66, 140)-6, 66, 140, 34, 26)
    xs_, ws_ = v['side_board']
    boards.side('side', xs_, W-5, v['sill']+18, ws_, 18)
    boards.front('num', h.capx('B', -50, 190)+6, -50, 190, 30, 23, -1)
    boards.front('plate', h.capx('F', 0, v['plate_z'])+.4, 0, v['plate_z'], 52, 11)
    boards.front('plate', h.capx('B', 0, 66)-.4, 0, 66, 52, 11, -1)
    gx, gz = v['garage']
    for s in (-1, 1):
        boards.side('garage', gx, s*(W+.15), gz, 46, 15, s)
    boards.side('enter', (v['doors'][0][0]+v['doors'][0][1])/2-20, W-1.7, v['door_z'][1]-16, 32, 10)
    boards.side('exit', (v['doors'][-1][0]+v['doors'][-1][1])/2-20, W-1.7, v['door_z'][1]-16, 32, 10)
    # Roof hatches; the LAZ air intake hump over the engine and its louvres.
    top = v['top']
    for x in v['hatches']:
        pod(m, (0xcfcbc0, 1, .5), (x, 0, top-1), (40, 34, 6), 20, 8, 3.)
        block(m, (0x2a2a2a, 0, .6), (x+36, 0, top+1.5), (3, 50, 3))
    if laz:
        pod(m, (v['body'], 1, .5), (-330, 0, top-3), (118, 62, 24), 28, 12, 3.4)
        for k in range(7):
            block(m, (0x262626, 0, .6), (-216, (k-3)*14, top+4), (4, 10, 14))
        for k in range(8):
            block(m, (0x2a2a2a, 0, .65), (h.capx('B', 0, 56+k*6.5)-.6, 0, 56+k*6.5), (1.4, 150, 2.6))
        for k in range(10):
            block(m, (0x2a2a2a, 0, .65), (-380+k*7, -(W+.6), 150), (2.6, 1.4, 60))
    else:
        for k in range(6):
            block(m, (0x2a2a2a, 0, .65), (h.capx('B', 0, 60+k*7)-.6, 0, 60+k*7), (1.4, 1.28*W, 3))
    block(m, (0x3a3a3a, 1, .5), (40 if laz else v.get('tank_x', 160), -(W+.4), 80), (34, 1.4, 26))
    tube(m, (0x111111, 0, .7), [(xr+30, -60, 30), (xr+6, -60, 26)], 4, 10)


def interior_bus(m, h, v):
    fz = v['floor']
    cz = v['eave']-14
    W = v.get('width', 125.)-5
    xf, xr = h.tab('xf', 100), h.tab('xr', 100)
    x0, x1 = xr+30, xf-30
    block(m, FLOOR, ((x0+x1)/2, 0, fz-1.5), (x1-x0, 2*W, 3))
    for x in np.arange(x0+20, x1-20, 9):
        block(m, (0x1d1c1b, 15, .9), (x, 0, fz+.15), (1.2, 2*W-24, .3))
    block(m, CEILING, ((x0+x1)/2, 0, cz+2), (x1-x0, 2*W-18, 2))
    for s in (-1, 1):
        block(m, LAMPCOVER, ((x0+x1)/2, s*(W-34), cz-1.5), (x1-x0-80, 14, 3))
        tube(m, POLE, [(x, s*(W-28), cz-16) for x in np.linspace(x0+40, x1-120, 9)], 1.5, 8)
        for x in np.linspace(x0+40, x1-120, 5):
            tube(m, POLE, [(x, s*(W-28), cz-16), (x, s*(W-28), cz)], 1.1, 6)
    vinyl = VINYL_RED if v['laz'] else VINYL_BROWN
    for x in np.arange(xr+70, xf-120, 72):
        if not any(a-36 < x < b+36 for a, b in v['doors']):
            seat(m, x, 82*W/120., fz, vinyl)
        seat(m, x, -82*W/120., fz, vinyl)
        seat(m, x, -40*W/120., fz, vinyl)
    for a, b in v['doors']:
        for x, y in (((a+b)/2, 40*W/120.), (a-6, 98*W/120.), (b+6, 98*W/120.)):
            tube(m, POLE, [(x, y, fz), (x, y, cz)], 1.7, 10)
        block(m, (0x2a2a2a, 2, .85), ((a+b)/2, W-14, fz-30), (b-a-4, 30, 4))
    # Driver: partition, seat, the big flat wheel, dashboard.
    xd = xf-75
    block(m, PANEL, (xd-40, -W*.35, fz+55), (3, W*.6, 110))
    seat(m, xd-15, -W*.55, fz+10, (0x2d2b29, 0, .6))
    wc = np.array((xf-48, -W*.55, fz+78))
    tilt = unit((math.cos(.85), 0, math.sin(.85)))
    lathe(m, (0x111111, 0, .55), wc, tilt, [(0, 24), (1.5, 25.5), (3, 24), (1.5, 22.5), (0, 24)], 32)
    side = unit(np.cross(tilt, (0, 1, 0)))
    for t in (0, 2.1, 4.2):
        dv = np.array((0, math.cos(t), 0))+side*math.sin(t)
        tube(m, (0x111111, 0, .55), [wc, wc+dv*23], 1.2, 5)
    tube(m, (0x222222, 0, .6), [wc, wc+np.array((22, 0, -40))], 3, 8)
    block(m, PANEL, (xf-30, -W*.3, fz+55), (40, W*1.1, 30))


def bogie(m, x, wheel_r=35.):
    """A Tatra bogie: two axles, side frames, coil springs, wheels."""
    gauge = 76.2
    for dx in (-95, 95):
        for s in (-1, 1):
            prof = [(-6, .1), (-6, wheel_r*.55), (-4, wheel_r*.9), (-4, wheel_r), (2, wheel_r), (3, wheel_r+3),
                    (5, wheel_r+3), (5.5, wheel_r*.85), (3, wheel_r*.6), (4, wheel_r*.25), (4, .1)]
            lathe(m, (0x3b3a38, 7, .45), (x+dx, s*gauge, wheel_r), (0, s, 0), prof, 32)
            block(m, (0x2c2c2c, 2, .7), (x+dx, s*(gauge+12), wheel_r), (26, 18, 24))
        tube(m, (0x2b2b2b, 0, .6), [(x+dx, -gauge-6, wheel_r), (x+dx, gauge+6, wheel_r)], 6, 10)
    for s in (-1, 1):
        y = s*(gauge+14)
        block(m, (0x262626, 2, .7), (x, y, wheel_r+14), (230, 10, 14))
        block(m, (0x262626, 2, .7), (x, y, wheel_r-4), (150, 8, 10))
        for dx in (-40, 40):
            coil = [(x+dx+7*math.cos(t), y+7*math.sin(t), wheel_r+22+t*1.1) for t in np.linspace(0, 6*PI, 48)]
            tube(m, (0x3a3a3a, 0, .55), coil, 1.4, 5, False, False)
        block(m, (0x1b1b1b, 2, .8), (x, s*gauge, 7), (90, 9, 8))
    block(m, (0x262626, 2, .7), (x, 0, wheel_r+30), (40, 2*gauge+36, 12))
    tube(m, (0x232323, 0, .6), [(x-60, 0, 30), (x+60, 0, 30)], 9, 12)


def pantograph(m, x, roof, contact):
    """Diamond pantograph raised to the contact wire."""
    base = roof+16
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe(m, (0x6c4a35, 0, .4), (x+sx*70, sy*45, roof), (0, 0, 1),
                  [(0, 6), (3, 6.4), (5, 4), (7, 6), (9, 4), (11, 6), (13, 4), (16, 3.5), (16, .1)], 12)
    for s in (-1, 1):
        block(m, (0x3d3f41, 7, .45), (x, s*45, base+2), (160, 5, 5))
        block(m, (0x3d3f41, 7, .45), (x+s*70, 0, base+2), (5, 95, 5))
    half = 62.
    knee = base+(contact-6-base)*.5
    for sy in (-1, 1):
        y = sy*42
        pts = [(x, y, base+4), (x+half, y, knee), (x, y, contact-8), (x-half, y, knee), (x, y, base+4)]
        tube(m, (0x4b4e50, 7, .35), pts[:3], 1.6, 8)
        tube(m, (0x4b4e50, 7, .35), pts[2:], 1.6, 8)
        for k in (1, 3):
            pod(m, (0x2e2e2e, 0, .5), pts[k], (3, 3, 3), 10, 6, 2)
    for xx, zz in ((x+half, knee), (x-half, knee), (x, contact-8)):
        tube(m, (0x4b4e50, 7, .35), [(xx, -42, zz), (xx, 42, zz)], 1.2, 6)
    for sx in (-1, 1):
        coil = [(x+sx*(20+t*1.6), 6*math.cos(t*2), base+10+6*math.sin(t*2)) for t in np.linspace(0, 20, 80)]
        tube(m, (0x2a2a2a, 0, .6), coil, .6, 4, False, False)
    shoe = [(x, -78, contact-12), (x, -68, contact-3), (x, -55, contact), (x, 55, contact), (x, 68, contact-3),
            (x, 78, contact-12)]
    tube(m, (0x6d6e6c, 7, .35), shoe, 2.2, 8)
    block(m, (0x2b2b2b, 0, .7), (x, 0, contact-1.2), (5, 110, 2.4))
    for y in (-40, 40):
        tube(m, (0x4b4e50, 7, .35), [(x, y, contact-8), (x, y, contact-2)], 1.4, 6)
    tube(m, (0x151515, 0, .7), [(x-20, 10, base+3), (x-60, 30, roof+3), (x-140, 30, roof+2)], 1.4, 6)


def details_tram(m, glass, boards, h, v, number):
    W = 125.
    xf, xr = h.tab('xf', 120), h.tab('xr', 120)
    door_leaves(m, glass, h, v['doors'], 52, 250, 4, (v['body'], 1, .45), None)
    housings(m, v['arches'], W, 40)
    for x in (320, -320):
        bogie(m, x)
    block(m, UNDER, (0, 0, 48), (1300, 230, 8))
    for part, sign in (('F', 1), ('B', -1)):
        x0 = h.capx(part, 0, 60)
        block(m, (0x2a2a2a, 0, .7), (x0-sign*10, 0, 50), (24, 46, 16))
        path = [(h.capx(part, y, 66)+sign*2.5, y, 66) for y in np.linspace(-.82*W, .82*W, 21)]
        sweep(m, (0x2d2d2d, 0, .6), path, rounded(6, 10, 3))
    for s in (-1, 1):
        headlamp(m, h.capx('F', s*72, 110)+1, s*72, 110, 10.5)
        lamp_box(m, TURN, h.capx('F', s*98, 112)-.5, s*98, 112, 9, 9)
        dome(m, BRAKE, h.capx('B', s*80, 112)-1, s*80, 112, 7, 7, 1.6, -1, 20, 3)
        lamp_box(m, TURN, h.capx('B', s*100, 112)+.5, s*100, 112, 8, 8, -1)
        wiper(m, (h.capx('F', s*40, 146)-3, s*40, 146), 70, PI/2-s*.4)
    root = np.array((xf-60, W+1, 212))
    tip = root+np.array((24, 20, -4))
    mirror(m, root, tip, tip+np.array((0, 0, -22)))
    top = v['top']
    for s in (-1, 1):
        tube(m, (0x7f817f, 7, .4), [(xr+60, s*122.2, v['eave']+1), (xf-60, s*122.2, v['eave']+1)], 1.2, 6)
    pantograph(m, 180, top, 556)
    pod(m, (0x7a7c78, 1, .55), (-270, 0, top+10), (240, 62, 14), 24, 8, 5)
    for k in range(18):
        block(m, (0x2f3030, 0, .7), (-490+k*26, 0, top+24), (3, 110, 2))
    for x in (450, -40, -560):
        pod(m, (0x8d8f8b, 1, .55), (x, 0, top-1), (34, 40, 7), 16, 8, 3)
    boards.front('dest', h.capx('F', 0, 277)-3.5, 0, 277, 118, 18)
    boards.front('num', h.capx('F', 70, 180)-7, 70, 180, 28, 28)
    boards.front('dest', h.capx('B', 0, 275)+3.5, 0, 275, 94, 15, -1)
    boards.side('side', 400, W-6, v['sill']+18, 100, 20)
    boards.front('fleet', h.capx('F', 0, 126)+.3, 0, 126, 40, 12)
    for s, x in ((1, 260), (-1, 0)):
        boards.side('fleet', x, s*(h.W(122)+.15), 122, 50, 15, s)
    boards.side('enter', -510+25, W-1.7, 236, 30, 9)
    boards.side('exit', 533-20, W-1.7, 236, 30, 9)


def interior_tram(m, v):
    fz, cz = v['floor'], 262.
    W = 116.
    block(m, FLOOR, (-20, 0, fz-1.5), (1260, 2*W, 3))
    for x in np.arange(-620, 600, 9):
        block(m, (0x1d1c1b, 15, .9), (x, 0, fz+.15), (1.2, 2*W-24, .3))
    block(m, CEILING, (0, 0, cz+4), (1280, 2*W-18, 2))
    for s in (-1, 1):
        block(m, LAMPCOVER, (0, s*48, cz+1.5), (1100, 12, 3))
        tube(m, POLE, [(x, s*(W-26), cz-18) for x in np.linspace(-620, 560, 10)], 1.5, 8)
        for x in np.linspace(-620, 560, 6):
            tube(m, POLE, [(x, s*(W-26), cz-18), (x, s*(W-26), cz+3)], 1.1, 6)
    for x0, x1 in v['doors']:
        for xx in (x0-6, x1+6):
            tube(m, POLE, [(xx, W-40, fz), (xx, W-40, cz)], 1.8, 10)
        for k in range(2):
            block(m, (0x2a2a2a, 2, .85), ((x0+x1)/2, W-8-k*16, 70+k*18), (x1-x0-4, 16, 3))
    for x in np.arange(-560, 440, 78):
        for s in (-1, 1):
            if s > 0 and any(a-40 < x < b+40 for a, b in v['doors']):
                continue
            seat(m, x, s*(W-30), fz, VINYL_BROWN)
    block(m, PANEL, (612, -40, fz+90), (3, 150, 180))
    block(m, PANEL, (612, 90, fz+150), (3, 60, 60))
    seat(m, 650, -10, fz+8, (0x2d2b29, 0, .6))
    block(m, PANEL, (676, -10, fz+70), (26, 120, 26))
    lathe(m, (0x1a1a1a, 0, .5), (668, -55, fz+95), (0, 0, 1), [(0, 9), (2, 9), (3, 5), (12, 2), (14, .1)], 16)


def bogdan():
    """A yellow Bogdan-type midibus of the 2000s: 7.0 m on a truck chassis,
    wheelbase 3.8 m, a front door ahead of the axle and one in the middle."""
    L2 = 350.
    arches = [('round', 215., 44., 38.), ('round', -166.5, 44., 38.)]
    doors = [(262., 330.), (-115., -20.)]
    wins_r = [(-334, -252), (-242, -125), (-10, 95), (105, 210), (218, 252)]
    wins_l = [(-334, -246), (-236, -148), (-138, -50), (-40, 48), (58, 146), (156, 244), (254, 330)]
    sill, head, eave, top = 120., 225., 250., 272.
    rows = [30, 36, 44, 52, 62, 74, 86, 96, 104, 112, sill, 132, 150, 170, 190, 205, 214, head,
            230, 237, 244, eave, 258, 263, 267, 270, top]
    xs = [x for w in wins_r+wins_l for x in w]+[x for d in doors for x in d]+arch_points(arches)
    spec = dict(
        rows=rows, stations=stations(-334, 334, 20, xs), cap=16, ref=170., core=(-300, 300), zc=140.,
        W=[(0, 115), (eave, 115), (258, 114.2), (263, 112.8), (267, 110.2), (270, 105), (top, 94)],
        xf=[(0, L2), (104, L2), (112, L2-.5), (head, L2-7), (eave, L2-9), (263, L2-12), (267, L2-15), (top, L2-24)],
        xr=[(0, -L2), (eave, -L2), (263, -L2+2), (267, -L2+5), (top, -L2+13)],
        af=[(0, 16), (top, 20)], ar=[(0, 13), (top, 17)], nf=4., nr=4.5,
        fbreaks=[-98, 98, -88, 88], rbreaks=[-88, 88],
        arch=arch_fn(arches))
    yellow, skirt, roof = 0xe9b62a, 0x2b2b2b, 0xe8e4d8

    def paint(p, z):
        if z < 52:
            return (skirt, 2, .7)
        if z < eave:
            return (yellow, 2 if z < 90 else 1, .42)
        return (roof, 1, .55)
    opens = [dict(part='R', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.68) for a, b in wins_r]
    opens += [dict(part='L', s0=a, s1=b, z0=sill, z1=head, kind='glass', vent=.68) for a, b in wins_l]
    opens += [dict(part='R', s0=a, s1=b, z0=36, z1=214, kind='door', seal=False) for a, b in doors]
    opens += [dict(part='F', s0=-98, s1=98, z0=112, z1=head, kind='glass', round=10.),
              dict(part='F', s0=-88, s1=88, z0=230, z1=244, kind='board', depth=1.5, tint=(0x2e3538, 50)),
              dict(part='B', s0=-88, s1=88, z0=150, z1=214, kind='glass')]
    return dict(spec=spec, paint=paint, opens=opens, doors=doors, arches=arches, sill=sill, head=head, eave=eave,
                top=top, body=yellow, door_z=(36, 214), lower_panel=None, floor=72., lamps_z=74, plate_z=58,
                garage=(-60, 78), dest=(237, 13, 170), side_board=(235, 30), hatches=[120, -120], laz=False,
                width=115., wheel_r=38., square_lamps=True, mirror_z=212, tank_x=60)


def sprinter():
    """A long, high-roofed van of the late 1990s and 2000s, fitted out as a
    marshrutka: 6.6 m, wheelbase 4.0 m, short sloping bonnet, sliding door."""
    L2 = 330.
    arches = [('round', 243., 40., 34.), ('round', -159.5, 40., 34.)]
    sill, head, top = 120., 180., 268.
    wins_r = [(30, 128), (-80, 20), (-190, -90), (-300, -200)]
    wins_l = [(30, 128), (-80, 20), (-190, -90), (-300, -200)]
    rows = [33, 40, 48, 56, 64, 72, 80, 88, 95, 100, 104, 108, 114, sill, 132, 146, 160, 172, head, 186, 192,
            200, 215, 230, 242, 250, 256, 260, 263.5, 266, top]
    xs = [x for w in wins_r+wins_l for x in w]+[150, 236, 140, 15]+arch_points(arches)
    spec = dict(
        rows=rows, stations=stations(-318, 306, 18, xs), cap=16, ref=150., core=(-280, 200), zc=140.,
        W=[(0, 96.5), (110, 96.5), (head, 94), (200, 93.4), (250, 92.6), (256, 91.4), (260, 89.6), (263.5, 86.5),
           (266, 82), (top, 74)],
        xf=[(0, L2-6), (40, L2), (60, L2), (72, L2-1), (95, L2-8), (100, L2-20), (104, L2-38), (108, L2-62),
            (head, L2-122), (190, L2-126), (200, L2-128), (242, L2-129), (256, L2-133), (263.5, L2-141),
            (top, L2-168)],
        xr=[(0, -L2+4), (40, -L2), (250, -L2), (260, -L2+3), (266, -L2+8), (top, -L2+16)],
        af=[(0, 22), (95, 24), (108, 18), (head, 16), (200, 20), (top, 30)], ar=[(0, 12), (top, 16)],
        nf=3., nr=5., fbreaks=[-86, 86, -74, 74], rbreaks=[-80, -6, 6, 80],
        arch=arch_fn(arches))
    white, orange, grey = 0xf1efe8, 0xe0611f, 0x3a3b3c

    def paint(p, z):
        if z < 44:
            return (grey, 2, .7)
        if p[0] > L2-150 and z < 112:
            return (orange, 2 if z < 90 else 1, .4)
        if 112 <= z < 117:
            return (orange, 1, .4)
        return (white, 2 if z < 90 else 1, .42)
    opens = [dict(part='R', s0=a, s1=b, z0=sill, z1=head, kind='glass', round=9.) for a, b in wins_r]
    opens += [dict(part='L', s0=a, s1=b, z0=sill, z1=head, kind='glass', round=9.) for a, b in wins_l]
    opens += [dict(part=p_, s0=150, s1=236, z0=sill, z1=head, kind='glass', round=6.) for p_ in 'RL']
    opens += [dict(part='F', s0=-86, s1=86, z0=108, z1=head, kind='glass', round=8.),
              dict(part='B', s0=-80, s1=-6, z0=sill, z1=head, kind='glass', round=6.),
              dict(part='B', s0=6, s1=80, z0=sill, z1=head, kind='glass', round=6.)]
    return dict(spec=spec, paint=paint, opens=opens, doors=[], arches=arches, sill=sill, head=head, eave=250.,
                top=top, body=white, floor=58., width=96.5, wheel_r=34., L2=L2)


def seam(m, pts, W_of, side, t=.5):
    """A dark panel gap drawn on the body side along (x, z) points."""
    P = [np.array((x, side*(W_of(z)+.15), z)) for x, z in pts]
    for a, b in zip(P, P[1:]):
        bar(m, (0x141414, 0, .8), a, b, (0, side, 0), t, .6)


def details_van(m, glass, boards, h, v):
    W, R, L2 = v['width'], v['wheel_r'], v['L2']
    xf, xr = h.tab('xf', 60), h.tab('xr', 100)
    housings(m, v['arches'], W, 34)
    for _, xa, _, _ in v['arches']:
        for s in (-1, 1):
            bus_wheel(m, xa, s, W-5, R, False)
        block(m, UNDER, (xa, 0, R), (8, 1.6*W, 8))
    block(m, UNDER, ((xf+xr)/2, 0, 36), (xf-xr-40, 1.85*W, 8))
    # Panel gaps: front doors, the sliding door and its rail, the rear doors.
    for s in (-1, 1):
        seam(m, [(152, 182), (152, 44), (232, 44), (240, 96), (244, 106)], h.W, s)
        block(m, (0x1c1c1c, 0, .5), (160, s*(h.W(120)+1.2), 112), (12, 2.4, 3.5))
    seam(m, [(140, 186), (140, 42), (15, 42), (15, 186), (140, 186)], h.W, 1)
    block(m, (0x1c1c1c, 0, .5), (25, h.W(120)+1.2, 112), (14, 2.4, 3.5))
    bar(m, (0x202020, 0, .7), (15, h.W(126)+.8, 126), (-300, h.W(126)+.8, 126), (0, 0, 1), 3, 1.6)
    xb = h.capx('B', 0, 120)-.2
    bar(m, (0x141414, 0, .8), (xb, 0, 42), (h.capx('B', 0, 248)-.2, 0, 248), (1, 0, 0), .6, .6)
    for y in (-6, 6):
        block(m, (0x1c1c1c, 0, .5), (xb-1, y*1.5, 112), (2.4, 10, 3.5))
    # Bumpers, the step under the rear doors.
    for part, sign, zb in (('F', 1, 47), ('B', -1, 45)):
        path = [(h.capx(part, y, zb)+sign*3, y, zb) for y in np.linspace(-W-1, W+1, 25)]
        sweep(m, (0x262728, 0, .65), path, rounded(9, 22, 4))
    block(m, (0x262728, 0, .65), (xb-10, 0, 33), (20, 1.4*W, 5))
    # Front panel: tall square lamps, the grille between them, indicators.
    zl = 81
    for s in (-1, 1):
        xx = h.capx('F', s*58, zl)
        lamp_box(m, LAMP, xx+.4, s*58, zl, 34, 19, 1, 1.4)
        lamp_box(m, TURN, h.capx('F', s*82, zl)+.2, s*82, zl, 10, 15, 1, .8)
        lamp_box(m, (0xffffff, 4, .2), h.capx('F', s*70, 50)+4.5, s*70, 50, 12, 7)
        xr_ = h.capx('B', s*90, 120)
        lamp_box(m, BRAKE, xr_-.4, s*90, 100, 9, 26, -1)
        lamp_box(m, TURN, xr_-.4, s*90, 124, 9, 10, -1)
        lamp_box(m, (0xffffff, 4, .25), xr_-.4, s*90, 82, 9, 9, -1)
        wiper(m, (h.capx('F', s*30, 110)-1, s*30, 110), 62, PI/2-s*.2)
        root = np.array((h.capx('F', W*.98, 128)-6, s*(W+.5), 128))
        tip = root+np.array((10, s*14, 6))
        mirror(m, root, tip, tip+np.array((0, s*4, 10)))
        # Lamp on the roof corner and side markers.
        dome(m, (0xffffff, 5, .2), h.capx('F', s*80, 250)+.5, s*80, 250, 3, 2.2, 1.2, 1, 12, 2)
        for xm in (180, 0, -200):
            block(m, (0xffffff, 5, .2), (xm, s*(W+.5), 50), (5, 1.2, 2.6))
    xg = h.capx('F', 0, 81)
    block(m, (0x1a1a1a, 0, .6), (xg-1, 0, 81), (3, 70, 22))
    for k in range(5):
        block(m, (0x2f3031, 0, .45), (xg+.6, 0, 73+k*4), (1.4, 66, 1.6))
    dome(m, CHROME, xg+.8, 0, 82, 7, 7, 1.4, 1, 24, 3)
    # Roof hatch.
    pod(m, (0xdedcd4, 1, .5), (40, 0, v['top']-1), (34, 30, 5), 16, 8, 3.)
    # Marshrutka signs behind the glass: destination along the top of the
    # windscreen, the yellow route card low on the right and in the back.
    boards.front('dest', h.capx('F', 0, 170)-5, 0, 170, 96, 13)
    boards.front('num', h.capx('F', 56, 122)-6, 56, 122, 30, 22)
    boards.front('num', h.capx('B', -40, 150)+5, -40, 150, 28, 21, -1)
    boards.side('side', 80, W-5, 150, 60, 20)
    boards.front('plate', h.capx('F', 0, 47)+7.2, 0, 47, 52, 11)
    boards.front('plate', h.capx('B', 0, 64)-.4, 0, 64, 52, 11, -1)


def interior_van(m, h, v):
    fz, cz, W = v['floor'], 250., v['width']-6
    block(m, FLOOR, (-60, 0, fz-1.5), (500, 2*W, 3))
    for x in np.arange(-300, 180, 9):
        block(m, (0x1d1c1b, 15, .9), (x, 0, fz+.15), (1.2, 2*W-20, .3))
    block(m, CEILING, (-60, 0, cz+2), (500, 2*W-14, 2))
    block(m, LAMPCOVER, (-60, 0, cz-1.5), (380, 12, 3))
    for x in np.arange(-230, 40, 68):
        seat(m, x, -W+26, fz, VINYL_BROWN, 42)
        seat(m, x, -W+66, fz, VINYL_BROWN, 42)
        if x < 0:
            seat(m, x, W-26, fz, VINYL_BROWN, 42)
    for y in (-W+26, -W+64, W-64, W-26):
        seat(m, -296, y, fz, VINYL_BROWN, 42)
    tube(m, POLE, [(12, W-34, fz), (12, W-34, cz)], 1.6, 10)
    tube(m, POLE, [(-250, W-30, cz-14), (130, W-30, cz-14)], 1.4, 8)
    tube(m, POLE, [(-250, -W+30, cz-14), (130, -W+30, cz-14)], 1.4, 8)
    block(m, (0x2a2a2a, 2, .85), (78, W-12, fz-26), (120, 24, 4))
    # Driver and the front bench, dashboard, wheel.
    seat(m, 190, -46, fz+12, (0x2d2b29, 0, .6))
    seat(m, 190, 42, fz+12, (0x2d2b29, 0, .6))
    block(m, PANEL, (262, 0, fz+62), (34, 2*W-10, 22))
    wc = np.array((236, -46, fz+86))
    tilt = unit((math.cos(.95), 0, math.sin(.95)))
    lathe(m, (0x111111, 0, .55), wc, tilt, [(0, 19), (1.4, 20.4), (2.8, 19), (1.4, 17.6), (0, 19)], 28)
    side = unit(np.cross(tilt, (0, 1, 0)))
    for t in (0, 2.1, 4.2):
        dv = np.array((0, math.cos(t), 0))+side*math.sin(t)
        tube(m, (0x111111, 0, .55), [wc, wc+dv*18], 1.1, 5)
    block(m, PANEL, (150, 0, fz+50), (3, 2*W-20, 26))



def build(maker, route, dest, plate, number):
    boards = Boards()
    body, glass = Mesh(), Flat()
    tram = maker is t3
    if tram:
        boards.board('dest', 600, 92, [(dest, 50, .52)], border=(30, 30, 30, 255))
        boards.board('num', 120, 120, [(route, 92, .52)], bg=(240, 236, 226, 255))
        boards.board('side', 600, 120, [(route+'   '+dest, 46, .5)], border=(30, 30, 30, 255))
        boards.stencil('fleet', 240, 72, number, 64, (240, 236, 220, 255))
    else:
        dark = maker is ikarus
        van = maker is sprinter
        boards.board('dest', 760, 76 if dark else 48, [(route+'   '+dest, 52 if dark else 38, .53)],
                     bg=(20, 20, 20, 255) if dark else (238, 234, 222, 255),
                     fg=(236, 232, 214, 255) if dark else (22, 22, 22, 255))
        boards.board('num', 150, 116, [(route, 80, .52)], bg=(238, 200, 46, 255) if van else (238, 234, 222, 255))
        boards.board('side', 420, 90, [(route, 50, .32), (dest, 30, .76)])
        # Ukrainian plate of 2004: blue band with the flag and UA on the left.
        boards.board('plate', 470, 100, [], bg=(236, 234, 228, 255), border=(20, 20, 20, 255))
        x, y, w, hh = boards.tiles['plate']
        boards.d.rectangle((x+8, y+8, x+58, y+hh-9), fill=(24, 64, 160, 255))
        boards.d.rectangle((x+19, y+18, x+47, y+33), fill=(40, 110, 210, 255))
        boards.d.rectangle((x+19, y+33, x+47, y+48), fill=(250, 210, 40, 255))
        boards.d.text((x+33, y+70), 'UA', font=font(22), fill=(255, 255, 255, 255), anchor='mm')
        boards.d.text((x+64+(w-72)/2, y+hh/2+2), plate, font=font(56), fill=(18, 18, 18, 255), anchor='mm')
        boards.stencil('garage', 220, 72, number, 60, (24, 24, 24, 255) if dark or maker is bogdan else (240, 236, 220, 255))
    boards.stencil('enter', 180, 56, 'ВХІД', 44, (240, 236, 220, 255))
    boards.stencil('exit', 180, 56, 'ВИХІД', 44, (240, 236, 220, 255))
    v = maker()
    h = Hull(v['spec'])
    skin(h, body, glass, v['opens'], v['paint'], 4., v['floor'], (262 if tram else v['eave']-14))
    top_ring = h.P[-1]
    cen = top_ring.mean(axis=0)+np.array((0, 0, 1.5))
    roof_mat = v['paint'](cen, v['top']+1)
    for c in range(len(top_ring)):
        d = (c+1) % len(top_ring)
        body.face(roof_mat, [tuple(top_ring[c]), tuple(top_ring[d]), tuple(cen)], (0, 0, 1))
    if tram:
        details_tram(body, glass, boards, h, v, number)
        interior_tram(body, v)
    elif maker is sprinter:
        details_van(body, glass, boards, h, v)
        interior_van(body, h, v)
    else:
        details_bus(body, glass, boards, h, v)
        interior_bus(body, h, v)
    return [(b"ue_car", body.finish()), (b"ue_glass", glass.finish()), (None, boards.mesh.finish())], boards


def validate(name, sections):
    for sec, verts in sections:
        assert len(verts) % 3 == 0 and len(verts) > 0, (name, sec)
        assert np.isfinite(verts["p"]).all() and np.isfinite(verts["uv"]).all(), (name, sec)
        assert np.allclose(np.linalg.norm(verts["n"], axis=1), 1, atol=1e-4), (name, sec)
    lo = min(v["p"][:, 2].min() for _, v in sections)
    assert lo > -4, (name, lo)


def main():
    # 2006-2012, as in the August 2010 panoramas: a white high-roof
    # marshrutka on route 22 and a yellow Bogdan-type midibus; the Tatra
    # T3SU trams still ran. (laz() and ikarus() are the 0.11 buses.)
    jobs = [('bus_a', sprinter, '22', 'БАМ — ДМК', 'АЕ 2247 АА', '247'),
            ('bus_b', bogdan, '22А', 'БАМ — Соцмісто', 'АЕ 3108 АВ', '118'),
            ('tram_a', t3, '2', 'ДМК — вул. Дунайська', None, '1043'),
            ('tram_b', t3, '2', 'вул. Дунайська — ДМК', None, '1057')]
    glass_grime().save(DATA/"Textures/ue_glass.png")
    for name, maker, route, dest, plate, number in jobs:
        sections, boards = build(maker, route, dest, plate, number)
        sections = [(sec or ("ue_"+name).encode(), verts) for sec, verts in sections]
        validate(name, sections)
        blob = struct.pack("<4sI", b"DRN1", len(sections))
        for sec, verts in sections:
            blob += struct.pack("<32sI", sec, len(verts))+verts.tobytes()
        (DATA/f"Models/{name}.dmesh").write_bytes(blob)
        boards.im.save(DATA/f"Textures/ue_{name}.png")
        print(name, ' '.join(f"{s.decode()}={len(v)//3}" for s, v in sections),
              'size', np.round(np.ptp(np.concatenate([v["p"] for _, v in sections]), axis=0)).tolist())


if __name__ == "__main__":
    main()
