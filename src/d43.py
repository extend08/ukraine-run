"""Dunaiska 43, six entrances of way 44280546, local projected metres.

The six thresholds follow OSM nodes on the southern edge. Roof outlines,
planting and the apartment layout interpret the supplied aerial views.
Small fittings and finishes are variations on the neighbouring BAM blocks.
"""

import itertools
from math import atan2, dist, pi
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Point, Polygon, STRtree

from .district import ROADS, rect
from .dunaiska import StreetWall
from .yard import beam, bench, refuse

D43 = 44280546
SW, SE = (1887.08, 381.41), (2019.95, 421.51)
NE, NW = (2016.07, 434.29), (1883.21, 394.19)
ANGLE = atan2(SE[1] - SW[1], SE[0] - SW[0])
ENTRIES = tuple(
    dist(SW, q)
    for q in (
        (1897.95, 384.69),
        (1919.87, 391.31),
        (1941.68, 397.88),
        (1965.51, 405.07),
        (1988.17, 411.91),
        (2009.49, 418.35),
    )
)
RISE = 3.14
SILL = 0.65


def d43_textures():
    """Original brick, stair glazing, stone-chip base and enamel numerals."""
    rnd = Random(D43)
    rng = np.random.default_rng(D43)

    def grain(im, sigma):
        pixels = np.asarray(im, dtype=np.float32)
        pixels += rng.normal(0, sigma, (im.height, im.width, 1))
        return Image.fromarray(pixels.clip(0, 255).astype("uint8"))

    wall = Image.new("RGB", (512, 512), "#878479")
    d = ImageDraw.Draw(wall)
    for row in range(64):
        for col in range(-1, 16):
            x = col * 32 + 16 * (row % 2)
            y = row * 8
            v = rnd.randrange(-13, 13)
            d.rectangle((x, y, x + 30, y + 6), (186 + v, 183 + v, 175 + v))
            d.line((x, y, x + 30, y), (198 + v, 195 + v, 188 + v))

    chips = Image.new("RGB", (512, 128), "#867d70")
    d = ImageDraw.Draw(chips)
    # Irregular offcuts in cement, darkened along the base.
    for j in range(9):
        for i in range(-1, 26):
            x = 20 * i + (j % 2) * 10
            y = 16 * j
            t = rnd.randrange(2, 9)
            for poly in (
                [(x, y), (x + 18, y), (x + t, y + 14)],
                [(x + 19, y + 2), (x + 19 + t, y + 14), (x + t + 2, y + 14)],
            ):
                v = rnd.randrange(-33, 40) - 3 * j
                d.polygon(poly, (110 + v, 105 + v, 97 + v))
    pane = Image.new("RGB", (256, 256), "#343e40")
    d = ImageDraw.Draw(pane)
    d.rectangle((6, 5, 249, 250), "#a6a497")
    for i in range(3):
        left = 11 + 80 * i
        for y, h in ((11, 62), (81, 163)):
            d.rectangle((left, y, left + 73, y + h), "#32414a")
            d.rectangle((left + 5, y + 4, left + 72, y + h), "#526366")
            d.polygon(
                [
                    (left + 6, y + 4),
                    (left + 72, y + 4),
                    (left + 72, y + h // 3),
                    (left + 6, y + h - 5),
                ],
                "#728186",
            )
            d.line((left + 1, y + h + 1, left + 74, y + h + 1), "#ded4bd", 2)
    mats = {
        "dk43brick": grain(wall, 7),
        "dk43chip": grain(chips, 11),
        "dk43stair": grain(pane, 5),
    }
    face = Path("C:/Windows/Fonts/ARIALNB.TTF")
    font = ImageFont.truetype(
        str(face) if face.is_file() else "DejaVuSans-Bold.ttf", 87
    )
    for n in range(1, 7):
        plate = Image.new("RGB", (128, 128), "#234c59")
        d = ImageDraw.Draw(plate)
        d.rounded_rectangle((5, 5, 122, 122), 8, outline="#f6f0d6", width=4)
        d.text((64, 62), str(n), "#f6f0d6", font=font, anchor="mm")
        mats[f"dk43n{n}"] = grain(plate, 4)
    return mats


def _skin(w):
    w.flat("dk43brick", 0, w.L, 0, w.H, repeat=4.18)
    # Use the 4:1 mosaic texture without stretching the chips vertically.
    w.g.wall("dk43chip", w.at(0, 0.024), w.at(w.L, 0.024), 0.01, 0.91, w.L / 3.6)
    w.block("dkcon", 0, w.L, 0.91, 0.99, 0.074)
    w.flat("dkstone", 0, w.L, 29.13, 29.36, 0.055)
    if w.L > 40:
        w.vents(28.6)
    w.block("dkmetal", 0, w.L, 29.88, 30.02, 0.105, -0.06, "dkzinc")


def _entry(w, x, n):
    g = w.g
    # Recessed double steel door, mail slot, entryphone, stair light and notices.
    paint = ("dkpatina", "dkblue", "dkoxide", "dk45green", "dkrose", "dkteal")[n - 1]
    w.flat("dkfilth", x - 1.85, x + 1.85, 0.05, 2.87, 0.095)
    w.flat("dkmetal", x - 0.97, x + 0.97, 0.22, 2.75, 0.125)
    w.flat(paint, x - 0.88, x + 0.27, 0.31, 2.55, 0.14)
    w.flat(paint, x + 0.32, x + 0.87, 0.31, 2.55, 0.14)
    w.flat("dkdark", x - 0.72, x - 0.26, 1.57, 1.64, 0.161)
    w.block("dkzinc", x + 0.094, x + 0.144, 1.10, 1.49, 0.226, 0.15)
    w.flat("dkmetal", x + 1.02, x + 1.19, 1.24, 1.53, 0.13)
    w.flat("dkcream", x + 1.056, x + 1.155, 1.42, 1.49, 0.143)
    w.flat(f"dk43n{n}", x + 1.20, x + 1.61, 1.96, 2.37, 0.137)
    w.flat(f"dkads{n % 3}", x - 1.72, x - 1.05, 1.22, 2.12, 0.136)
    w.block("dklamp", x - 0.26, x + 0.26, 2.71, 2.81, 0.43, 0.16)
    w.block("dkraw", x - 2.03, x + 2.03, 2.87, 3.11, 2.04, 0.004, "dkroof")
    w.flat("dkeroded", x - 2.04, x + 2.04, 2.84, 3.06, 2.06)
    if n in (1, 2, 3, 6):
        w.block("dkmetal", x - 1.4, x + 1.4, 2.68, 3.23, 2.122, 2.073)
        w.flat("dk43", x - 1.38, x + 1.38, 2.70, 3.21, 2.144)
    for s in (-1, 1):
        a = x + s * 1.68
        w.block("dkbroken", a - 0.083, a + 0.083, 0.28, 2.87, 1.82, 1.64)
        # Keep the handrails outside the surveyed 2.4 m public footways.
        a = x + 1.31 * s
        for d, z in ((1.48, 1.19), (2.68, 0.95)):
            beam(g, "dkpatina", (*w.at(a, d), 0.09), (*w.at(a, d), z), 0.033)
        beam(g, "dkpatina", (*w.at(a, 1.48), 1.19), (*w.at(a, 2.68), 0.95), 0.039)
    w.block("dkraw", x - 1.82, x + 1.82, 0.038, 0.30, 1.95, 0.002, "dkstone")
    w.block("dkcon", x - 1.51, x + 1.51, 0.036, 0.18, 2.39, 1.947, "dkraw")
    # A projecting entrance has a solid step and columns under its canopy.
    porch = [w.at(x-1.81,-.06),w.at(x-1.81,1.96),w.at(x+1.81,1.96),w.at(x+1.81,-.06)]
    g.solids.append(porch)
    g.camera_walls.append(porch)


def _windows(w, left, right, center, front):
    # Two living-room bays either side of an outer balcony stack. The outer
    # boundary of each half-section follows the midpoint between stair axes.
    for side, edge in ((-1, left), (1, right)):
        span = abs(edge - center)
        x = center + side * span * (0.533 if front else 0.379)
        width = span * 0.323
        positions = (0.252, 0.834) if front else (0.108, 0.667, 0.884)
        for fl in range(9):
            z = SILL + RISE * fl
            if fl:
                w.balcony(x, width, z, RISE)
                if w.rng.random() < 0.077:
                    w.dish(x + side * 0.72, z + 0.63)
            else:
                w.window(x, z + 0.75, width * 0.77, 1.72, w.rng.randrange(12, 16))
                for i in range(11):
                    y = x + width * 0.073 * (i - 5)
                    w.flat("dkmetal", y - 0.017, y + 0.017, z + 0.77, z + 2.45, 0.124)
                w.flat(
                    "dkmetal",
                    x - width * 0.39,
                    x + width * 0.39,
                    z + 1.77,
                    z + 1.812,
                    0.145,
                )
                w.flat("dkmetal", x - 0.52, x + 0.52, 0.28, 0.61, 0.061)
                w.flat("dkzinc", x - 0.56, x + 0.56, 0.59, 0.68, 0.079)
            for i, f in enumerate(positions):
                y = center + side * span * f
                size = 1.65 if i == 0 else 1.88
                if fl and w.rng.random() < 0.068:
                    w.flat(
                        "dkeroded",
                        y - size * 0.66,
                        y + size * 0.66,
                        z - 0.095,
                        z + 3.034,
                        0.024,
                    )
                w.window(y, z + 0.80, size, 1.62)
                if fl and w.rng.random() < 0.10:
                    w.aircon(y - 0.36 * side, z + 0.088)
        w.block(
            "dkraw",
            x - width / 2 - 0.09,
            x + width / 2 + 0.09,
            28.90,
            29.08,
            1.10,
            0.002,
            "dkzinc",
        )
    if front:
        for fl in range(1, 9):
            z = RISE * fl + 0.47
            w.flat("dk43stair", center - 1.08, center + 1.08, z, z + 2.12, 0.079)
            w.flat("dkstone", center - 1.17, center + 1.17, z - 0.125, z, 0.134)
        w.flat("dkmetal", center - 0.9, center + 0.9, 28.38, 28.68, 0.073)


def d43(g, b, p):
    """Replace the default apartment extrusion. Scene owns the footprint."""
    g.volumes.append((D43, b["floors"], b["height"]))
    g.lid(p, 30, "dkroof", 4.6)
    front = StreetWall(g, SW, SE, D43, 9, 30)
    rear = StreetWall(g, NE, NW, D43, 9, 30)
    for w in (front, rear):
        _skin(w)
        axes = ENTRIES if w is front else tuple(w.L - x for x in reversed(ENTRIES))
        edges = [0] + [(x + y) / 2 for x, y in itertools.pairwise(axes)] + [w.L]
        for i, x in enumerate(axes):
            _windows(w, edges[i], edges[i + 1], x, w is front)
        for x in edges[1:-1]:
            w.flat("dkcon", x - 0.046, x + 0.046, 1, 29.1, 0.047)
            w.block("dkzinc", x - 0.07, x + 0.07, 0.52, 29.74, 0.261, 0.119)
            for z in (1.04, 7.42, 16.78, 26.2):
                w.flat("dkmetal", x - 0.11, x + 0.11, z, z + 0.074, 0.28)

    for a, c in ((SE, NE), (NW, SW)):
        end = StreetWall(g, a, c, D43, 9, 30)
        _skin(end)
        # The two blind gables use the same local interlocking masonry motif
        # as number 45. The street plate faces the approach from the lane.
        end.flat("dk45weave", 1.28, 7.19, 1.18, 27.96, 0.057)
        for x in (1.27, 7.19):
            end.block("dk45sand", x - 0.066, x + 0.066, 1.13, 28.04, 0.154)
        end.flat("dk43", 8.75, 12.24, 2.92, 3.58, 0.084)

    last = 0.25
    for n, x in enumerate(ENTRIES, 1):
        _entry(front, x, n)
        # Ochre service pipe steps above the entrance awnings.
        for left, right, h in ((last, x - 2.22, 1.09), (x - 2.22, x + 2.22, 3.31)):
            beam(
                g,
                "dkcream",
                (*front.at(left, 0.34), h),
                (*front.at(right, 0.34), h),
                0.049,
            )
        for side in (-1, 1):
            pt = front.at(x + side * 2.22, 0.34)
            beam(g, "dkcream", (*pt, 1.09), (*pt, 3.31), 0.049)
        last = x + 2.22
        # Roof access and lift machines are offset from the parapet.
        xy = front.at(x, -5.76)
        g.solid(rect(*xy, 5.21, 4.91, ANGLE), 29.96, 32.16, "dkraw", "dkzinc")
        g.solid(rect(*xy, 5.52, 5.19, ANGLE), 32.16, 32.36, "dkcon", "dkbalc")
        front.flat("dkmetal", x - 0.82, x + 0.82, 30.66, 31.54, -3.27)
        for s in (-1, 1):
            top = front.at(x + 7.1 * s, -9.9)
            g.solid(rect(*top, 1.73, 0.87, ANGLE), 29.98, 31.03, "dkstone")
            g.solid(rect(*top, 1.92, 1.07, ANGLE), 31.03, 31.14, "dkmetal", "dkzinc")
        if n in (1, 4, 6):
            pt = front.at(x - 1.5, -6.14)
            beam(g, "dkmetal", (*pt, 32.34), (*pt, 35.88), 0.041)
            for j in range(3):
                z = 35.74 - 0.33 * j
                beam(
                    g,
                    "dkzinc",
                    (*front.at(x - 2.46, -6.14), z),
                    (*front.at(x - 0.54, -6.14), z),
                    0.026,
                )
    beam(
        g,
        "dkcream",
        (*front.at(last, 0.34), 1.09),
        (*front.at(front.L - 0.27, 0.34), 1.09),
        0.049,
    )
    return True


def yard43(g):
    """Dress the block while keeping the surveyed drive and footways clear."""
    rnd = Random(4343)
    at = StreetWall(g, SW, SE, D43, 9, 30).at
    # Local d is positive south, along the normal out of the entrance facade.
    area = Polygon([at(-16, -29), at(154, -29), at(154, 30), at(-16, 30)])
    g.obstacles.append(area)
    exclusions = [p for p in g.footprints if p.intersects(area)]
    for r in ROADS:
        line = LineString(r["pts"])
        if line.intersects(area):
            exclusions.append(line.buffer(r["width"] / 2, quad_segs=3))

    def path(pts, width, material="dkpath"):
        ribbon = LineString([at(*pt) for pt in pts]).buffer(width / 2, quad_segs=2)
        g.ground[material].append(ribbon)
        exclusions.append(ribbon)

    # Shortcuts around the two blind ends; rear garden track alongside school.
    path([(-18.7, -4.5), (-12, -3.7), (-4.6, 1), (-3.6, 8.3)], 1.52)
    path(
        [
            (-3.9, 4),
            (-3.45, -5.8),
            (-2.1, -14.8),
            (2, -16.2),
            (126, -16.5),
            (135, -17.1),
            (138, -23.3),
        ],
        1.34,
    )
    path([(138, -23.3), (141, -18), (142.5, -10), (142.3, 3.3), (139.9, 8.4)], 1.61)
    path([(57, 8.9), (56, 14), (52.7, 18.2), (44, 25), (37, 26.7)], 1.24)
    path([(127.7, 8.5), (126.1, 14.2), (120.8, 20.3), (111.4, 24.3)], 1.25)
    path([(81.9, 8.8), (82.7, 14.7), (87, 21.9), (89.6, 28)], 1.15)
    # Worn hardstanding between the eastern turning head and service shed.
    apron = Polygon(
        [
            at(*q)
            for q in [
                (137, 5),
                (142, -1.6),
                (152, -1.7),
                (154, 1.8),
                (150, 5.3),
                (140, 10.4),
            ]
        ]
    )
    g.ground["dkpave"].append(apron)
    exclusions.append(apron)
    refuse(g, *at(149.4, 0.13), ANGLE, 2, rnd)
    for n, x in enumerate(ENTRIES):
        # The six short perpendicular footways already exist in ROADS.
        s = -1 if n in (0, 1, 4) else 1
        u = x + 3.48 * s
        pad = rect(*at(x + 2.88 * s, 4.18), 4.42, 1.99, ANGLE)
        g.ground["dkpath"].append(Polygon(pad))
        exclusions.append(Polygon(pad))
        bench(g, *at(u, 3.70), ANGLE)
        g.solids.append(rect(*at(u + 0.24, 3.70), 3.14, 0.62, ANGLE))
        # Low welded flower fences have a gap either side of each stair.
        paint = ("dkpatina", "dk45green", "dkblue")[n % 3]
        x1, x2 = sorted([x - s * 2.18, x - s * 8.93])
        for j in range(5):
            p = at(x1 + (x2 - x1) * j / 4, 4.69)
            beam(g, paint, (*p, 0.03), (*p, 0.67), 0.031)
        for z in (0.20, 0.59):
            beam(g, paint, (*at(x1, 4.69), z), (*at(x2, 4.69), z), 0.027)
        bed = rect(*at((x1 + x2) / 2, 3.76), x2 - x1, 1.21, ANGLE)
        g.lid(Polygon(bed), 0.049, "dkearth", 2.6)
        for j in range(16):
            t = rnd.uniform(x1 + 0.16, x2 - 0.16)
            v = rnd.uniform(3.37, 4.17)
            h = rnd.uniform(0.27, 0.62)
            color = rnd.choice(("dkivory", "dkred", "dkyellow", "dkrose"))
            g.flora.append(("bed_flower" if j % 3 else "bed_leaf", *at(t, v), 0.049, rnd.uniform(0, 6.28), h / 0.3))
    for x in (19, 62, 114):
        bench(g, *at(x, 14.65), ANGLE + pi)
        benchpad = rect(*at(x, 14.23), 4.31, 2.06, ANGLE)
        g.ground["dkpath"].append(Polygon(benchpad))
        exclusions.append(Polygon(benchpad))
        g.solids.append(rect(*at(x - 0.24, 14.65), 3.14, 0.62, ANGLE))
    tree = STRtree(exclusions)
    occupied = []

    def plant(x, d, h):
        pt = Point(at(x, d))
        bush = h < 3.25
        if len(tree.query(pt, predicate="dwithin", distance=0.46 if bush else 1.1)):
            return
        radius = 0.54 if bush else 1.74
        if any(dist((x, d), q) < r + radius for q, r in occupied):
            return
        occupied.append(((x, d), radius))
        c = rnd.choice((2, 3, 5, 6) if bush else (0, 2, 3, 4, 5, 6))
        g.trees.append((pt.x, pt.y, h, c))

    # Avoid a wall of crowns in front of the entrances. A denser band shades
    # the back, with tall trees in the green strips across the carriageway.
    for x in (2.4, 21.4, 26.1, 45.9, 66.3, 72.5, 93.9, 117.4, 135.3):
        plant(x, 3.48, rnd.uniform(5.3, 8.7))
    for x in (-11, -5, 4, 10, 25, 48, 68, 75, 92, 100, 115, 128, 133, 139):
        plant(x, rnd.uniform(14.2, 17.8), rnd.uniform(7.9, 13.6))
    for x in range(-10, 142, 6):
        plant(x, rnd.uniform(-24, -19), rnd.uniform(8.4, 14.3))
    for _ in range(55):
        x = rnd.uniform(-13, 142)
        if 27 < x < 47:
            continue
        plant(x, rnd.uniform(19, 29), rnd.uniform(6, 12))
    for _ in range(85):
        x = rnd.uniform(-11, 139)
        d = rnd.choice(
            (rnd.uniform(-22, -18), rnd.uniform(2.05, 3.05), rnd.uniform(13, 16))
        )
        plant(x, d, rnd.uniform(0.85, 2.22))
