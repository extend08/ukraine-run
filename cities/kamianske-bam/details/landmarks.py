"""DK «Khimik», school No. 14 (Podilska 89) and music school No. 3.

Massing follows the OpenStreetMap footprints; facades, heights and details
follow the Yandex street panoramas of August 2010 and the oblique Google
satellite view. All textures, including the stage-tower mosaic, are drawn
here: an original composition in the manner of the period, not a copy.
"""
from itertools import pairwise
from math import atan2, cos, dist, pi, sin, tau
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon, STRtree, orient_polygons

from src.kit import beam
from .school import Facade

KHIMIK, SCHOOL14, DMSH = 34208087, 232124351, 44003852


def landmark_textures():
    rng = np.random.default_rng(1966)
    rnd = Random(1966)

    def grain(im, sigma):
        a = np.asarray(im, dtype=np.float32)
        a = a + rng.normal(0, sigma, (im.height, im.width, 1))
        return Image.fromarray(a.clip(0, 255).astype('uint8'))

    out = {}
    # Small square facing tiles of the palace, 48 to a metre-square cell.
    im = Image.new('RGB', (512, 512), '#8d877b')
    d = ImageDraw.Draw(im)
    for j in range(32):
        for i in range(32):
            v = rnd.randrange(-14, 12)
            c = (196 + v, 190 + v, 176 + v)
            if rnd.random() < .015:
                c = (120 + v, 112 + v, 100 + v)  # a missing tile shows the mortar bed
            d.rectangle((i * 16 + 1, j * 16 + 1, i * 16 + 14, j * 16 + 14), c)
    out['dkhimtile'] = grain(im, 5)
    im = Image.new('RGB', (256, 256), '#d9d6cc')
    out['dkhimwhite'] = grain(im, 7)

    # The stage-tower mosaic: workers and a chemist in a field of flame,
    # a benzene ring and an atom, on white smalt.
    W, H = 1024, 512
    im = Image.new('RGB', (W, H), '#e6e2d6')
    d = ImageDraw.Draw(im)
    pal = {'red': '#b2352b', 'ochre': '#d39a32', 'blue': '#2b5f97', 'sky': '#6c9bc4',
           'dark': '#2c2a2c', 'green': '#3f7d5d', 'white': '#efece2', 'flesh': '#c98a61', 'gold': '#e2bf4a'}
    # Flames sweeping up behind the figures.
    for k in range(9):
        x0 = 140 + k * 80
        d.polygon([(x0, 470), (x0 + 60, 470), (x0 + 50 + rnd.randrange(-20, 20), 120 + rnd.randrange(0, 80)),
                   (x0 + 15, 250)], fill=pal['red'] if k % 2 else pal['ochre'])
    # Sun with rays at the upper left.
    d.ellipse((60, 40, 220, 200), fill=pal['gold'])
    for k in range(14):
        a = k * tau / 14
        d.polygon([(140 + 70 * cos(a), 120 + 70 * sin(a)), (140 + 150 * cos(a + .07), 120 + 150 * sin(a + .07)),
                   (140 + 150 * cos(a - .07), 120 + 150 * sin(a - .07))], fill=pal['ochre'])
    # Benzene ring and an atom at the right.
    cx, cy, r = 850, 150, 70
    ring = [(cx + r * cos(k * tau / 6 + pi / 6), cy + r * sin(k * tau / 6 + pi / 6)) for k in range(6)]
    d.polygon(ring, outline=pal['blue'], width=14)
    d.ellipse((cx - 35, cy - 35, cx + 35, cy + 35), outline=pal['sky'], width=10)
    for k in range(3):
        a = k * pi / 3
        pts = [(880 + 110 * cos(t) * cos(a) - 40 * sin(t) * sin(a), 360 + 110 * cos(t) * sin(a) + 40 * sin(t) * cos(a))
               for t in np.linspace(0, tau, 40)]
        d.line(pts + [pts[0]], fill=pal['blue'], width=9)
    d.ellipse((866, 346, 894, 374), fill=pal['red'])

    def figure(x, y, s, arms, robe):
        d.ellipse((x - 22 * s, y - 210 * s, x + 22 * s, y - 165 * s), fill=pal['flesh'])
        d.polygon([(x - 45 * s, y - 160 * s), (x + 45 * s, y - 160 * s), (x + 60 * s, y), (x - 60 * s, y)], fill=robe)
        for side in (-1, 1):
            hx, hy = arms(side)
            d.line([(x + side * 40 * s, y - 150 * s), (x + hx * s, y + hy * s)], fill=robe, width=int(26 * s))
            d.ellipse((x + hx * s - 12 * s, y + hy * s - 12 * s, x + hx * s + 12 * s, y + hy * s + 12 * s), fill=pal['flesh'])

    figure(330, 500, 1.6, lambda s: (s * 120, -330), pal['blue'])
    figure(560, 500, 1.75, lambda s: (s * 60 if s < 0 else 150, -360 if s < 0 else -120), pal['dark'])
    figure(760, 500, 1.5, lambda s: (s * 90, -300), pal['green'])
    # A flask held up between them.
    d.polygon([(600, 60), (630, 60), (630, 110), (680, 190), (550, 190), (600, 110)], fill=pal['sky'], outline=pal['white'])
    # Break everything into tesserae with joints and a few lost pieces.
    a = np.asarray(im).copy()
    t = 8
    for y in range(0, H, t):
        for x in range(0, W, t):
            c = a[y:y + t, x:x + t].reshape(-1, 3).mean(0) + rng.normal(0, 9, 3)
            if rng.random() < .025:
                c = np.array([150, 146, 138]) + rng.normal(0, 6, 3)  # fallen smalt
            a[y:y + t, x:x + t] = c.clip(0, 255)
            a[y:y + t, x + t - 1:x + t] = (120, 116, 110)
            a[y + t - 1:y + t, x:x + t] = (120, 116, 110)
    out['dkhimmosaic'] = Image.fromarray(a)

    # Dry fountain basin: blue and white mosaic diamonds.
    im = Image.new('RGB', (256, 256), '#e8e6de')
    d = ImageDraw.Draw(im)
    for j in range(-1, 5):
        for i in range(-1, 5):
            x, y = i * 64 + (32 if j % 2 else 0), j * 64
            d.polygon([(x, y - 30), (x + 30, y), (x, y + 30), (x - 30, y)], fill='#2f6aa3' if (i + j) % 3 else '#73a4cf')
    out['dkhimpool'] = grain(im, 10)

    # White sand-lime brick of school No. 14.
    im = Image.new('RGB', (512, 512), '#9c998f')
    d = ImageDraw.Draw(im)
    for row in range(64):
        for col in range(-1, 17):
            x, y = col * 32 + 16 * (row % 2), row * 8
            v = rnd.randrange(-10, 10)
            d.rectangle((x, y, x + 30, y + 6), (206 + v, 204 + v, 196 + v))
    out['dk14brick'] = grain(im, 6)
    # Glass blocks of the gym, set in cement.
    im = Image.new('RGB', (256, 256), '#7e8483')
    d = ImageDraw.Draw(im)
    for j in range(8):
        for i in range(8):
            v = rnd.randrange(-18, 18)
            d.rectangle((i * 32 + 2, j * 32 + 2, i * 32 + 29, j * 32 + 29), (92 + v, 118 + v, 132 + v))
            d.line((i * 32 + 5, j * 32 + 6, i * 32 + 26, j * 32 + 24), (150 + v, 170 + v, 176 + v), 2)
            if rnd.random() < .05:
                d.rectangle((i * 32 + 2, j * 32 + 2, i * 32 + 29, j * 32 + 29), (60, 62, 60))
    out['dkglassblock'] = grain(im, 4)
    # Cast concrete school fence with arched openings.
    im = Image.new('RGB', (512, 256), '#e5e3dc')
    d = ImageDraw.Draw(im)
    for k in range(4):
        x = 24 + k * 122
        d.rectangle((x, 70, x + 98, 200), '#4e5a46')
        d.ellipse((x, 22, x + 98, 120), '#4e5a46')
        d.rectangle((x + 46, 22, x + 52, 200), '#e5e3dc')
    d.rectangle((0, 210, 512, 256), '#d6d3ca')
    out['dk14fence'] = grain(im, 6)
    # Corrugated asbestos slate and the music school's yellow plaster.
    im = Image.new('RGB', (256, 256), '#7d7d77')
    a = np.asarray(im, dtype=np.float32).copy()
    x = np.arange(256)
    a += (18 * np.sin(x / 256 * tau * 8))[None, :, None]
    a += rng.normal(0, 7, (256, 256, 1))
    out['dkslate'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    im = Image.new('RGB', (256, 256), '#d1b98a')
    d = ImageDraw.Draw(im)
    for _ in range(40):
        x, y = rnd.randrange(256), rnd.randrange(256)
        d.ellipse((x, y, x + rnd.randrange(8, 40), y + rnd.randrange(5, 22)), '#b9b2a4')
    out['dkdmwall'] = grain(im, 8)
    return out


def _skin(f, mat, h, repeat=4.0, plinth='dkcon'):
    f.face(mat, 0, f.width, 0, h, 0, max(1, round(f.width / repeat)), max(1, round(h / repeat)))
    f.face(plinth, 0, f.width, 0, .55, .03, max(1, round(f.width / 3)), 1)
    f.slab('dkcon', 0, f.width, h - .12, h + .12, .12, -.05, 'dkzinc')


def _frame(g, f, s0, s1, z0, z1, d, cols, rows, frame='dkred', glass='dk42glass', variant=0):
    """Glazing with painted frames and a grid of mullions."""
    p, q = f.at(s0, d), f.at(s1, d)
    if glass == 'dkglassblock':
        g.wall(glass, p, q, z0, z1, max(1, round((s1 - s0) / 2)), max(1, round((z1 - z0) / 2)))
    else:
        u, v = (variant % 4) / 4 + .001, (1 - (variant // 4) % 2) / 2 + .002
        g.meshes[glass].extend([((*p, z0, u, v), (*q, z0, u + .248, v), (*q, z1, u + .248, v + .496)),
                                ((*p, z0, u, v), (*q, z1, u + .248, v + .496), (*p, z1, u, v + .496))])
    t = .07
    f.face(frame, s0 - t, s1 + t, z0 - t, z0, d + .02)
    f.face(frame, s0 - t, s1 + t, z1, z1 + t, d + .02)
    for k in range(cols + 1):
        s = s0 + (s1 - s0) * k / cols
        f.face(frame, s - t / 2, s + t / 2, z0, z1, d + .02)
    for k in range(1, rows):
        z = z0 + (z1 - z0) * k / rows
        f.face(frame, s0, s1, z - t / 2, z + t / 2, d + .02)
    f.slab('dkcon', s0 - .1, s1 + .1, z0 - .12, z0 - .02, d + .25, d - .02)


# --------------------------------------------------------------------------
# DK «Khimik»: glazed foyer behind a colonnade, a tiled three-storey body and
# the stage tower with its mosaic on both faces.

def khimik(g, b, p):
    sw, se, ne, nw = (576.5, 1914.5), (668.1, 1941.0), (658.6, 1973.7), (566.9, 1947.2)
    F = Facade(g, sw, se)  # the foyer front faces the square to the south
    L, H = F.width, 11.0
    rng = Random(KHIMIK)
    g.volumes.append((KHIMIK, 3, 23))
    g.lid(p, H, 'dkroof', 6)
    # Colonnade: slender square piers carrying the deep fascia over the foyer.
    n = 22
    for k in range(n + 1):
        s = 5.6 + (L - 11.2) * k / n
        F.slab('dkcon', s - .24, s + .24, .45, H - .8, .35, -.45, 'dkcon')
    F.slab('dkcon', 0, L, H - .8, H + .15, .6, -2.8, 'dkcon')
    F.face('dkhimwhite', 0, L, H - .8, H + .15, .61, 12, 1)
    # Solid tiled end bays of the front.
    for a, c in ((0, 5.6), (L - 5.6, L)):
        F.slab('dkhimtile', a, c, 0, H, .3, -2.8, 'dkcon')
    # Two-storey curtain wall set back behind the piers.
    for s0 in np.arange(5.6, L - 5.6 - .1, 2.9):
        s1 = min(s0 + 2.9, L - 5.6)
        _frame(g, F, s0 + .05, s1 - .05, .6, 4.35, -2.75, 2, 2, 'dkmetal', variant=rng.randrange(8))
        _frame(g, F, s0 + .05, s1 - .05, 5.05, 9.9, -2.75, 2, 3, 'dkmetal', variant=rng.randrange(8))
    F.face('dkdark', 5.6, L - 5.6, 4.35, 5.05, -2.72)
    F.face('dkcon', 5.6, L - 5.6, 0, .6, -2.7, 20, 1)
    # Raised gallery floor and three steps along the front.
    F.slab('dkpave', 5.4, L - 5.4, 0, .45, .4, -2.8, 'dkpave')
    for j, d in enumerate((1.2, 2.0, 2.8)):
        F.slab('dkcon', 5.0, L - 5.0, 0, .45 - .15 * (j + 1) + .15, d, d - .8, 'dkpave')
    # Central entrance: projecting flat canopy on two thin columns.
    e = 35.0
    F.slab('dkcon', e - 6.5, e + 6.5, 4.0, 4.4, 6.8, -.4, 'dkcon')
    for s in (e - 5.8, e + 5.8):
        F.slab('dkmetal', s - .12, s + .12, .45, 4.0, 6.3, 6.06)
    F.face('dkhim', e - 10, e + 10, H - .72, H - .05, .63)
    for s in (e - 3.6, e - 1.2, e + 1.2, e + 3.6):
        F.face('dkdark', s - 1.0, s + 1.0, .5, 2.9, -2.6)
        F.face('dkmetal', s - .05, s + .05, .5, 2.9, -2.55)
    # Tiled body: east and west ends and the rear, three storeys.
    rows = (1.1, 4.7, 8.2)
    for a, c, kind in ((se, ne, 'east'), (ne, nw, 'north'), (nw, sw, 'west')):
        f = Facade(g, a, c)
        _skin(f, 'dkhimtile', H, 1.6)
        w = f.width
        if kind == 'east':
            # Brown stair window strip and the side door with a canopy.
            f.face('dkrusset', w * .38, w * .38 + 1.6, 3.4, H - 1.2, .04)
            for z in (4.0, 7.6):
                _frame(g, f, w * .38 + .2, w * .38 + 1.4, z, z + 2.2, .06, 1, 2, 'dkmetal', variant=3)
            f.face('dkdark', w * .38 + .1, w * .38 + 1.5, .5, 2.6, .05)
            f.slab('dkcon', w * .38 - .6, w * .38 + 2.2, 2.75, 2.95, 1.4, 0)
            for k, s in enumerate((2.2, 5.0, 7.8, 17.5, 20.3, 23.1, 27.0, 30.0)):
                for z in rows:
                    if rng.random() < .85:
                        _frame(g, f, s - .65, s + .65, z, z + 1.75, .05, 2, 1, 'dkivory', variant=rng.randrange(8))
            f.face('dkunit', 5.6, 6.4, 5.0, 5.55, .25)
        elif kind == 'north':
            for s in np.arange(4.0, w - 3, 3.4):
                if 17 < s < 46:
                    continue  # blind wall under the stage tower
                for z in rows:
                    if rng.random() < .62:
                        _frame(g, f, s - .6, s + .6, z, z + 1.7, .05, 2, 1, 'dkivory', variant=rng.randrange(8))
            for s in (14.0, 61.0):
                f.face('dkdark', s - .9, s + .9, .4, 2.6, .05)
                f.slab('dkcon', s - 1.4, s + 1.4, 2.7, 2.88, 1.2, 0)
                for j in range(3):
                    f.slab('dkivory', s - 1.2, s + 1.2, j * .14, j * .14 + .14, 1.2 - j * .35, 0)
        else:
            for s in (8.0, 11.0, 23.0, 26.0):
                for z in rows[1:]:
                    _frame(g, f, s - .6, s + .6, z, z + 1.7, .05, 2, 1, 'dkivory', variant=rng.randrange(8))
    # Stage tower with the mosaic on both long faces, and the boiler stack.
    T = Facade(g, F.at(51, -9), F.at(77, -9))
    T.slab('dkhimwhite', 0, 26, H, 23.2, 0, -21, 'dkroof')
    T.face('dkhimmosaic', 1.2, 24.8, 12.4, 22.2, .03)
    back = Facade(g, F.at(77, -30), F.at(51, -30))
    back.face('dkhimmosaic', 1.2, 24.8, 12.4, 22.2, .03)
    T.slab('dkcon', -.15, 26.15, 23.2, 23.5, .15, -21.15, 'dkzinc')
    T.face('dkfilth', 0, 26, 11.0, 12.2, .02, 6, 1)
    S = Facade(g, F.at(46.2, -12.5), F.at(48.8, -12.5))
    S.slab('dkhimwhite', 0, 2.6, H, 24.6, 0, -2.6, 'dkdark')
    # The square: paving, three flights of steps, beds of roses gone to seed,
    # blue spruces, and the dry mosaic fountain at the south-west.
    plaza = Polygon([F.at(-14, 2.9), F.at(L + 4, 2.9), F.at(L + 4, 44), F.at(-14, 44)])
    g.ground['dkpave'].append(plaza)
    for s in (60, 66, 72):
        F.slab('dkcon', s - 2.6, s + 2.6, 0, .32, 14 + (s - 60) * .8, 12 + (s - 60) * .8, 'dkpave')
    for s0, s1, d0, d1 in ((44, 58, 10, 18), (66, 88, 8, 22), (6, 24, 12, 20)):
        bed = Polygon([F.at(s0, d0), F.at(s1, d0), F.at(s1, d1), F.at(s0, d1)])
        g.lid(bed, .22, 'dkearth', 2)
        for side in (Facade(g, F.at(s0, d0), F.at(s1, d0)), Facade(g, F.at(s1, d1), F.at(s0, d1))):
            side.slab('dkcon', 0, side.width, 0, .3, .08, -.08, 'dkcon')
        for _ in range(int((s1 - s0) * (d1 - d0) / 9)):
            g.trees.append((*F.at(rng.uniform(s0 + .5, s1 - .5), rng.uniform(d0 + .5, d1 - .5)),
                            rng.uniform(.5, 1.3), rng.choice((0, 4, 5))))
    for s, d in ((2, 14), (92, 12), (30, 28), (84, 30), (-8, 40), (98, 26)):
        g.trees.append((*F.at(s, d), rng.uniform(7, 11), 4))
    basin = Facade(g, F.at(-30, 30), F.at(-16, 30))
    pool = Polygon([basin.at(0, 0), basin.at(14, 0), basin.at(14, -12), basin.at(0, -12)])
    g.lid(pool, .05, 'dkhimpool', 3)
    for a, c in ((basin.at(0, 0), basin.at(14, 0)), (basin.at(14, 0), basin.at(14, -12)),
                 (basin.at(14, -12), basin.at(0, -12)), (basin.at(0, -12), basin.at(0, 0))):
        Facade(g, a, c).slab('dkcon', 0, dist(a, c), 0, .55, .2, -.2, 'dkcon')
    g.solids.append([basin.at(-.2, .2), basin.at(14.2, .2), basin.at(14.2, -12.2), basin.at(-.2, -12.2)])
    g.ground['dkpave'].append(Polygon([basin.at(-3, 3), basin.at(17, 3), basin.at(17, -15), basin.at(-3, -15)]))
    return True


# --------------------------------------------------------------------------
# School No. 14: three-storey sand-lime brick block, workshops and the gym on
# the lane behind, a link between, white arched concrete fence round the plot.

SB = [(1195.1, 961.4), (1277.8, 985.4), (1273.8, 999.1), (1191.1, 975.1)]
LINK = [(1246.1, 991.1), (1259.0, 994.8), (1252.3, 1017.9), (1239.3, 1014.5)]
WORK = [(1212.2, 1006.6), (1258.4, 1020.0), (1254.9, 1032.0), (1208.7, 1018.4)]
GYM = [(1260.3, 1015.4), (1296.7, 1025.9), (1291.3, 1044.5), (1255.6, 1034.1)]


def school14(g, b, p):
    rng = Random(SCHOOL14)
    g.volumes.append((SCHOOL14, 3, 11.4))
    parts = ((SB, 11.4, 'main'), (LINK, 7.8, 'link'), (WORK, 7.6, 'work'), (GYM, 8.4, 'gym'))
    for pts, h, kind in parts:
        poly = orient_polygons(Polygon(pts))
        g.lid(poly, h, 'dkroof', 6)
        ring = list(poly.exterior.coords)
        for a, c in pairwise(ring):
            f = Facade(g, a, c)
            w = f.width
            # Skip faces buried against the next block.
            mid = Point(f.at(w / 2, -.6))
            if kind != 'main' and Polygon(SB).buffer(.3).contains(Point(f.at(w / 2, .6))):
                continue
            if kind == 'link' and (Polygon(WORK).buffer(.5).contains(Point(f.at(w / 2, .6))) or
                                   Polygon(GYM).buffer(.5).contains(Point(f.at(w / 2, .6)))):
                continue
            if kind == 'main':
                _skin(f, 'dk14brick', h, 2.1)
                if w < 20:
                    # Blind gable; the west one carries the steel fire ladder.
                    if f.at(w / 2, 1)[0] < 1230:
                        x = w * .3
                        for s in (x - .3, x + .3):
                            beam(g, 'dkrust', (*f.at(s, .45), 2.4), (*f.at(s, .45), h + 1.0), .025)
                        for z in np.arange(2.6, h + .9, .3):
                            beam(g, 'dkrust', (*f.at(x - .3, .45), z), (*f.at(x + .3, .45), z), .012)
                        for z in np.arange(4.0, h + .9, .9):
                            for s0, s1, d0, d1 in ((x - .4, x - .4, .1, 1.1), (x - .4, x + .4, 1.1, 1.1), (x + .4, x + .4, 1.1, .1)):
                                beam(g, 'dkrust', (*f.at(s0, d0), z), (*f.at(s1, d1), z), .012)
                    continue
                for s in np.arange(3.2, w - 2.5, 3.45):
                    for fl in range(3):
                        z = .95 + fl * 3.55
                        if fl == 0 and abs(s - w / 2) < 3.5:
                            continue
                        f.window(s, z, 2.3, 1.95, rng.randrange(8))
                if w > 60:
                    # Main entrance on the long side, porch and canopy.
                    c = w / 2
                    f.face('dkdark', c - 1.6, c + 1.6, .45, 2.9, .05)
                    f.face('dk14s', c - 3.2, c + 3.2, 3.35, 4.05, .06)
                    f.face('dkmetal', c - .05, c + .05, .45, 2.9, .07)
                    f.slab('dkcon', c - 2.6, c + 2.6, 3.0, 3.25, 2.0, 0)
                    for j in range(3):
                        f.slab('dkcon', c - 2.3, c + 2.3, j * .15, j * .15 + .15, 2.0 - j * .45, 0)
            elif kind == 'link':
                _skin(f, 'dk14brick', h, 2.1)
                for s in np.arange(2.5, w - 1.5, 3.3):
                    for fl in range(2):
                        f.window(s, .95 + fl * 3.55, 2.1, 1.9, rng.randrange(8))
            else:
                # Whitewashed brick base, buff brick above, big frames in red.
                band = 2.7 if kind == 'work' else 3.0
                _skin(f, 'dk14brick', h, 2.1, 'dkivory')
                f.face('dkivory', 0, w, 0, band, .02, max(1, round(w / 3)), 1)
                bays = max(1, round(w / 6.2))
                pitch = w / bays
                for k in range(bays):
                    s0, s1 = k * pitch + .55, (k + 1) * pitch - .55
                    f.slab('dk14brick', k * pitch - .3, k * pitch + .3, band, h - .2, .22, 0)
                    if s1 - s0 < 2:
                        continue
                    if kind == 'gym':
                        _frame(g, f, s0, s1, band + .7, h - .8, .04, 2, 1, 'dkred', 'dkglassblock')
                    else:
                        _frame(g, f, s0 + .2, s1 - .2, band + .5, h - .9, .05, 3, 3, 'dkred', variant=rng.randrange(8))
                        for j in range(3):
                            s = s0 + .3 + j * (s1 - s0 - .6) / 2
                            _frame(g, f, s - .45, s + .45, .9, 1.9, .05, 1, 2, 'dkred', variant=rng.randrange(8))
            if kind == 'work' and w > 40 and f.at(w / 2, 1)[1] > 1020:
                # Side door under a red half-round awning.
                c = w * .62
                f.face('dkoxide', c - .9, c + .9, .1, 2.4, .05)
                for k in range(8):
                    t0, t1 = pi * k / 8, pi * (k + 1) / 8
                    g.quad('dkred', (*f.at(c - 1.1 * cos(t0), 1.1 * sin(t0)), 2.5 + .25 * sin(t0)),
                           (*f.at(c - 1.1 * cos(t1), 1.1 * sin(t1)), 2.5 + .25 * sin(t1)),
                           (*f.at(c - 1.1 * cos(t1), 0), 3.4), (*f.at(c - 1.1 * cos(t0), 0), 3.4))
    _fence(g, rng)
    return True


def _fence(g, rng):
    """Cast concrete panels with arched openings round the school plot."""
    from src.district import ROADS
    plot = Polygon(SB).union(Polygon(LINK)).union(Polygon(WORK)).union(Polygon(GYM)).buffer(9, join_style=2)
    roads = [LineString(r['pts']).buffer(r['width'] / 2 + 1.5) for r in ROADS if len(r['pts']) > 1]
    index = STRtree(roads)
    homes = STRtree(g.footprints)
    ring = plot.exterior
    n = int(ring.length / 2.4)
    for k in range(n):
        a, c = ring.interpolate(k * 2.4), ring.interpolate(k * 2.4 + 2.3)
        seg = LineString([a, c])
        if len(index.query(seg, predicate='intersects')) or len(homes.query(seg, predicate='intersects')):
            continue
        f = Facade(g, (a.x, a.y), (c.x, c.y))
        f.face('dk14fence', 0, f.width, .02, 1.55, .04)
        f.face('dk14fence', f.width, 0, .02, 1.55, -.04)
        f.slab('dkivory', -.13, .13, 0, 1.75, .13, -.13, 'dkivory')
        g.solids.append([f.at(0, .06), f.at(f.width, .06), f.at(f.width, -.06), f.at(0, -.06)])


# --------------------------------------------------------------------------
# Children's music school No. 3: a long single storey under a hipped slate
# roof, a gabled porch at the south end, yellow plaster gone patchy.

DM_RECT = [(678.0, 1319.7), (693.1, 1324.1), (681.0, 1365.5), (665.9, 1361.1)]


def dmsh(g, b, p):
    rng = Random(DMSH)
    g.volumes.append((DMSH, 1, 8.5))
    H = 4.1
    a, b2, c, d = DM_RECT
    for p0, p1 in pairwise(DM_RECT + [a]):
        f = Facade(g, p0, p1)
        w = f.width
        _skin(f, 'dkdmwall', H, 3.0)
        f.face('dkcon', 0, w, 0, .7, .035, max(1, round(w / 3)), 1)
        if w > 30:
            for s in np.arange(2.4, w - 1.5, 3.05):
                _frame(g, f, s - .7, s + .7, 1.05, 3.05, .07, 2, 2, 'dkivory', variant=rng.randrange(8))
                f.slab('dkcon', s - .85, s + .85, .95, 1.03, .3, 0)
        else:
            for s in (w * .2, w * .8):
                _frame(g, f, s - .7, s + .7, 1.05, 3.05, .07, 2, 2, 'dkivory', variant=rng.randrange(8))
    # Hipped roof with 0.5 m eaves.
    ax = Facade(g, a, b2)
    long = Facade(g, b2, c)
    width, length = ax.width, long.width
    e = .5

    def corner(s, t, z):
        # s along the short south edge from a to b2, t along the long axis.
        x = a[0] + (b2[0] - a[0]) * s / width + (c[0] - b2[0]) * t / length
        y = a[1] + (b2[1] - a[1]) * s / width + (c[1] - b2[1]) * t / length
        return (x, y, z)

    ridge = H + width / 2 * .58
    E = [corner(-e, -e, H - .3), corner(width + e, -e, H - .3), corner(width + e, length + e, H - .3), corner(-e, length + e, H - .3)]
    R0, R1 = corner(width / 2, width / 2, ridge), corner(width / 2, length - width / 2, ridge)
    for tri in ((E[0], E[1], R0), (E[2], E[3], R1)):
        g.quad('dkslate', tri[0], tri[1], tri[2], tri[2], 3, 2)
    g.quad('dkslate', E[1], E[2], R1, R0, 8, 2)
    g.quad('dkslate', E[3], E[0], R0, R1, 8, 2)
    beam(g, 'dkzinc', R0, R1, .09)
    for k in range(4):
        beam(g, 'dkzinc', E[k], R0 if k in (0, 1) else R1, .05)
    # Gabled porch on the south end with the entrance and the school's board.
    S = Facade(g, a, b2)
    m = width / 2
    S.slab('dkdmwall', m - 3.8, m + 3.8, 0, H, 3.0, 0, 'dkdmwall')
    for side in (-1, 1):
        q = [(*S.at(m + side * 4.3, 3.4), H - .3), (*S.at(m + side * 4.3, -1), H - .3),
             (*S.at(m, -1), H + 2.4), (*S.at(m, 3.4), H + 2.4)]
        g.quad('dkslate', *q, 2, 1)
        g.quad('dkslate', *q[::-1], 2, 1)
    q = [(*S.at(m - 3.8, 3.0), H), (*S.at(m + 3.8, 3.0), H), (*S.at(m, 3.0), H + 2.1), (*S.at(m, 3.0), H + 2.1)]
    g.quad('dkdmwall', *q, 2, 1)
    g.quad('dkdmwall', *q[::-1], 2, 1)
    S.face('dkdark', m - 1.0, m + 1.0, .45, 2.75, 3.05)
    S.face('dkdm', m - 2.6, m + 2.6, 3.05, 3.75, 3.06)
    for j in range(3):
        S.slab('dkcon', m - 2.0, m + 2.0, j * .15, j * .15 + .15, 4.4 - j * .4, 3.0)
    g.solids.append([S.at(m - 3.9, 3.1), S.at(m + 3.9, 3.1), S.at(m + 3.9, 0), S.at(m - 3.9, 0)])
    # A few birches and lilacs in front, a bench by the door.
    for s, dd, h in ((m - 7, 7, 11), (m + 8, 9, 9.5), (m - 2, 11, 2), (m + 4, 12, 1.8)):
        g.trees.append((*S.at(s, dd), h, 4 if h > 5 else 5))
    return True


def custom_landmark(g, b, p):
    key = b['id']
    if key == KHIMIK:
        return khimik(g, b, p)
    if key == SCHOOL14:
        return school14(g, b, p)
    if key == DMSH:
        return dmsh(g, b, p)
    return False
