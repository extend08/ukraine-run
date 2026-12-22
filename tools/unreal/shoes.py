"""Shoes for the MetaHuman passers-by (their default garment has none).

Each style is two meshes: Models/Shoes/<style>_heel.dmesh, attached to the
foot bone, and <style>_toe.dmesh, attached to the ball bone so the toe box
bends with the foot. Frames: +X along the foot to the toes, +Z up, origin
at the joint; the runtime scales X and Z to the measured foot (canonical
ankle height 8.5 cm, ankle-to-ball 14 cm, ball height 3 cm). One "white"
section with vertex colours. Run python -B tools/unreal/shoes.py.
"""
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from car_detail import DATA, Mesh, pod, sgnpow  # noqa: E402

ANKLE, BALL, BALL_Z = 8.5, 14., 3.

# style: sole colour, upper colour, trim colour, kind
STYLES = {
    'sneaker_dark': (0xe9e7e1, 0x1d1e22, 0xdcdcd8, 'sneaker'),
    'sneaker_white': (0xd8d4cc, 0xe6e4df, 0x2b4a7a, 'sneaker'),
    'shoe_brown': (0x2a211c, 0x4a3022, 0x2a1d16, 'shoe'),
    'sandal_light': (0x5a4a3c, 0xc9b79a, 0x8a7458, 'sandal'),
    'flat_black': (0x1a1a1a, 0x18181a, 0x2a2a2c, 'flat'),
}


def mat(c, rough=.7):
    return (c, 0, rough)


def footprint(x, y_scale=1.):
    """Half width of the sole at x (cm from the ankle)."""
    t = np.clip((x+7.)/(BALL+8.5+7.), 0, 1)
    w = 3.4+2.4*np.sin(np.pi*np.clip(t*1.25, 0, 1))**.8
    w *= np.where(t > .82, np.sqrt(np.clip((1-t)/.18, 0, 1))*.55+.45, 1.)
    return w*y_scale


def sole(m, c, x0, x1, z0, h, origin_x=0.):
    """A rubber sole from x0 to x1, loft of footprint sections."""
    xs = np.linspace(x0, x1, 18)
    rings = []
    for x in xs:
        w = footprint(x+origin_x)+.3
        ring = [(x, w*np.cos(a), z0+h/2+h/2*np.sin(a)) for a in np.linspace(-np.pi/2, 3*np.pi/2, 13)[:-1]]
        rings.append([(x, y, z) for x, y, z in ring])
    for i in range(len(rings)-1):
        for j in range(12):
            k = (j+1) % 12
            a, b, cc, d = rings[i][j], rings[i][k], rings[i+1][k], rings[i+1][j]
            mid = np.mean([a, b, cc, d], axis=0)
            m.face(mat(c, .85), [a, b, cc, d], (0, mid[1], mid[2]-(z0+h/2)))
    for ring, sgn in ((rings[0], -1), (rings[-1], 1)):
        m.face(mat(c, .85), ring, (sgn, 0, 0), [(0, 0)]*len(ring))


def upper_shell(m, c, x0, x1, z_sole, top, origin_x=0., open_back=False):
    """Upper of the shoe: sections from x0 to x1, each an arch over the
    footprint whose height follows top(x)."""
    xs = np.linspace(x0, x1, 16)
    rings = []
    for x in xs:
        w = footprint(x+origin_x)+.15
        h = top(x)
        ring = []
        for a in np.linspace(0, np.pi, 11):
            y = w*np.cos(a)
            z = z_sole+(h-z_sole)*sgnpow(np.sin(a), .55)
            ring.append((x, y, z))
        rings.append(ring)
    for i in range(len(rings)-1):
        for j in range(10):
            a, b, cc, d = rings[i][j], rings[i][j+1], rings[i+1][j+1], rings[i+1][j]
            mid = np.mean([a, b, cc, d], axis=0)
            m.face(mat(c, .6), [a, b, cc, d], (0, mid[1], mid[2]-z_sole+1))
    # Close the toe end; the heel end is closed unless open_back.
    m.face(mat(c, .6), rings[-1], (1, 0, 0), [(0, 0)]*len(rings[-1]))
    if not open_back:
        m.face(mat(c, .6), rings[0], (-1, 0, 0), [(0, 0)]*len(rings[0]))


def heel_part(style):
    sc, uc, tc, kind = STYLES[style]
    m = Mesh()
    zs = -ANKLE
    if kind == 'sandal':
        sole(m, sc, -7.5, BALL, zs-.2, 1.8)
        for x in (-4.5, 4., 10.):
            pts = [(x, -footprint(x)-.2, zs+1.6), (x, -footprint(x)*.6, zs+5.6), (x, 0, zs+7.4),
                   (x, footprint(x)*.6, zs+5.6), (x, footprint(x)+.2, zs+1.6)]
            for a, b in zip(pts, pts[1:]):
                pod(m, mat(uc, .55), np.mean([a, b], axis=0), (1., max(abs(a[1]-b[1]), 1.)*.6, 1.), 8, 4, 2.5)
        pod(m, mat(uc, .55), (-6.5, 0, zs+4.5), (1., 4., 3.), 10, 5, 2.5)
        return m
    sole(m, sc, -7.5, BALL, zs-.3, 2.6 if kind == 'sneaker' else 1.6)
    collar = 3.2 if kind == 'sneaker' else (1.0 if kind == 'flat' else 1.8)
    top = (lambda x: zs+np.interp(x, [-7.5, -3, 3, 9, BALL], [ANKLE+collar, ANKLE+collar-.3, ANKLE+1.8, 8., 7.2]))
    if kind == 'flat':
        top = (lambda x: zs+np.interp(x, [-7.5, -3, 3, 9, BALL], [5.6, 5.4, 6.4, 7.4, 6.9]))
    upper_shell(m, uc, -7.3, BALL+.5, zs+1.8, top)
    if kind == 'sneaker':
        # Stripe along the side, lace bars, the heel tab.
        for s in (-1, 1):
            for x in np.linspace(-2, 10, 6):
                pod(m, mat(tc, .5), (x, s*(footprint(x)+.25), zs+3.6+.12*x), (1.4, .3, .5), 8, 4, 2.5)
        for x in np.linspace(3.5, 11, 5):
            pod(m, mat(0xf0f0ec, .6), (x, 0, top(x)+.15), (.35, 2.3, .25), 8, 4, 2.5)
        pod(m, mat(tc, .5), (-7.6, 0, zs+ANKLE+1.5), (.5, 1.6, 2.), 8, 4, 2.5)
    elif kind == 'shoe':
        for x in np.linspace(4, 10, 4):
            pod(m, mat(0x1a1410, .5), (x, 0, top(x)+.15), (.3, 1.8, .2), 8, 4, 2.5)
    return m


def toe_part(style):
    sc, uc, tc, kind = STYLES[style]
    m = Mesh()
    zs = -BALL_Z
    if kind == 'sandal':
        sole(m, sc, -1., 8.5, zs-.2, 1.8, BALL)
        pts = [(2.5, -footprint(BALL+2.5)-.2, zs+1.6), (2.5, 0, zs+6.4), (2.5, footprint(BALL+2.5)+.2, zs+1.6)]
        for a, b in zip(pts, pts[1:]):
            pod(m, mat(uc, .55), np.mean([a, b], axis=0), (1.2, max(abs(a[1]-b[1]), 1.)*.6, 1.), 8, 4, 2.5)
        return m
    sole(m, sc, -1., 8.8, zs-.3, 2.6 if kind == 'sneaker' else 1.6, BALL)
    h = 7.0 if kind != 'flat' else 6.6
    top = (lambda x: zs+np.interp(x, [-1, 3, 6.5, 8.6], [h, h-.6, h-2.2, 2.6]))
    upper_shell(m, uc, -1.2, 8.7, zs+1.8, top, BALL, open_back=True)
    if kind == 'sneaker':
        pod(m, mat(sc, .7), (7.6, 0, zs+1.6), (1.4, footprint(BALL+7.6)+.4, 1.5), 10, 5, 2.5)
    return m


def write(name, m):
    v = m.finish()
    # Plain colours: the "white" section ignores the atlas UVs.
    v["uv"] = 0.
    blob = struct.pack("<4sI32sI", b"DRN1", 1, b"white", len(v))+v.tobytes()
    out = DATA/"Models/Shoes"/(name+".dmesh")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(blob)
    return len(v)//3


def main():
    for style in STYLES:
        a = write(style+'_heel', heel_part(style))
        b = write(style+'_toe', toe_part(style))
        print(style, a, b)


if __name__ == "__main__":
    main()
