"""An interpretive summer beach for the west bank of the BAM pond.

Geometry uses the same absolute-centimetre DRN1 format as the city. All
props below are original meshes, parameterized along a measured bank edge.
The jetty is visual only. The game's water boundary stays intact.
"""

import itertools
import json
import math
from collections import defaultdict
from random import Random

import numpy as np
from export_world import DEFAULT_OUTPUT, HEADER, MID, SECTION, VERTEX, cross
from PIL import Image
from shapely import (
    LineString,
    Point,
    Polygon,
    constrained_delaunay_triangles,
    orient_polygons,
)

SOUTH = (2209.69, 698.42)
NORTH = (2194.63, 760.27)
OX, OY = ((a + b) * 0.5 for a, b in zip(SOUTH, NORTH))
UX, UY = ((b - a) / math.dist(SOUTH, NORTH) for a, b in zip(SOUTH, NORTH))
PIN = (2191.87, 752.57)
APPROACH = LineString([(2152.84, 724.95), PIN])


def world(u, v):
    # u increases north along the water, v increases inland.
    return OX + UX * u - UY * v, OY + UY * u + UX * v


def coast(x, y, z):
    """Convert the extended, decorative bank back into the mesh's local frame."""
    return UX * (x - OX) + UY * (y - OY), UX * (y - OY) - UY * (x - OX), z


def grain_texture(path):
    rng = np.random.default_rng(47092)
    side = 512
    y, x = np.indices((side, side)) * math.tau / side
    grain = rng.normal(0, 8, (side, side))
    for scale, strength in [(80, 9), (26, 6), (7, 8), (3, 4)]:
        a = rng.standard_normal((scale, scale))
        pad = Image.fromarray(np.pad(a, 2, mode="wrap").astype(np.float32))
        grain += strength * np.asarray(
            pad.resize((side, side), Image.Resampling.BICUBIC, box=(2, 2, 2 + scale, 2 + scale))
        )
    grain += 3.6 * np.sin(x * 3 + y * 28 + np.sin(x * 4) * 1.47 + np.sin(y * 7))
    grain -= rng.exponential(19, (side, side)) * (rng.random((side, side)) < 0.029)
    rgb = [236.0, 214.0, 172.0] + grain[:, :, None] * [0.83, 0.98, 1.0]
    Image.fromarray(np.uint8(np.clip(rgb, 0, 255))).save(path, quality=95, subsampling=0)


class Beach:
    def __init__(self):
        self.random = Random(201507)
        self.parts = defaultdict(list)
        self.solids = []
        self.trees = []

    def tri(self, rgb, a, b, c, material="white"):
        for i, p in enumerate((a, b, c)):
            color = rgb[i] if isinstance(rgb[0], tuple) else rgb
            self.parts[material].append((*p, *color))

    def quad(self, rgb, a, b, c, d, material="white"):
        self.tri(rgb, a, b, c, material)
        other = (rgb[0], rgb[2], rgb[3]) if isinstance(rgb[0], tuple) else rgb
        self.tri(other, a, c, d, material)

    def obstacle(self, u, v, w, d):
        self.solids.append(
            [world(u + w * i / 2, v + d * j / 2) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
        )

    def block(self, rgb, u, v, z, w, d, h):
        lower = [(u + i * w / 2, v + j * d / 2, z) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
        upper = [(x, y, z + h) for x, y, _ in lower]
        self.quad(rgb, *upper)
        self.quad(rgb, *reversed(lower))
        for i in range(4):
            self.quad(rgb, lower[i - 1], lower[i], upper[i], upper[i - 1])

    def pipe(self, rgb, a, b, r, sides=6):
        axis = np.subtract(b, a)
        axis = axis / np.linalg.norm(axis)
        first = np.cross(axis, [1, 0, 0] if abs(axis[2]) > 0.95 else [0, 0, 1])
        first *= r / np.linalg.norm(first)
        second = np.cross(axis, first)
        ring = [
            math.cos(t) * first + math.sin(t) * second for t in np.arange(sides) * math.tau / sides
        ]
        for i in range(sides):
            x, y = ring[i - 1], ring[i]
            self.quad(rgb, x + a, y + a, y + b, x + b)
            if i > 1:
                self.tri(rgb, ring[0] + b, x + b, y + b)
                self.tri(rgb, ring[0] + a, y + a, x + a)

    def terrain(self):
        # Several wet/dry bands hug the existing shoreline. Ground elevation
        # stays below the road, so wheels never sink through the sand.
        previous = None
        for i in range(81):
            u = -31 + i * 62 / 80
            bound = 19 + 1.4 * math.sin(u * 0.37) + self.random.uniform(-0.5, 0.6)
            bound *= 1 - 0.72 * (abs(u) / 31) ** 10
            wet = 1.05 + 0.26 * math.sin(u * 0.64) + self.random.uniform(-0.12, 0.12)
            row = [
                ((u, v, z), color)
                for v, z, color in [
                    (0.002, 0.023, (144, 160, 164)),
                    (wet * 0.44, 0.026, (177, 176, 175)),
                    (wet, 0.03, (222, 222, 224)),
                    (2.15, 0.038, (245, 246, 249)),
                    (bound * 0.51, 0.042, (255, 255, 255)),
                    (bound - 0.85, 0.037, (223, 227, 208)),
                    (bound, 0.006, (155, 164, 140)),
                ]
            ]
            if previous:
                for j in range(1, len(row)):
                    corners = [previous[j - 1], row[j - 1], row[j], previous[j]]
                    pts, colors = zip(*corners)
                    self.quad(colors, *pts, "ue_sand")
            previous = row
        # An uneven trail through the rough grass links the road to the pin.
        previous = None
        for i in range(30):
            v = 16.2 + i
            center = 25 - 0.396 * (v - 4.5) + 0.29 * math.sin(v * 0.54)
            w = 1.46 + self.random.uniform(-0.15, 0.19)
            row = [
                (center + w * t, v, z)
                for t, z in [(-1, 0.006), (-0.78, 0.023), (0.79, 0.023), (1, 0.005)]
            ]
            if previous:
                for j in range(1, 4):
                    self.quad(
                        (188, 185, 161) if j != 2 else (213, 211, 199),
                        previous[j - 1],
                        previous[j],
                        row[j],
                        row[j - 1],
                        "ue_sand",
                    )
            previous = row

    def parasols(self):
        # Folded sheet canopies with four shallow ridges, ribs and aprons.
        metal = (112, 112, 101)
        for i in range(10):
            u = -23.4 + i * 3.84
            v = 9.2 + 0.24 * math.sin(i * 2.4)
            h = 2.26 + self.random.uniform(-0.07, 0.06)
            self.obstacle(u, v, 0.28, 0.28)
            self.pipe((178, 171, 153), (u, v, 0.008), (u, v, 0.16), 0.236, 9)
            self.pipe((241, 226, 187), (u, v, 0.16), (u, v, h + 0.56), 0.065, 9)
            self.pipe((169, 110, 52), (u, v, 0.47), (u, v, 0.52), 0.072, 9)
            self.pipe(metal, (u, v, h - 0.45), (u, v, h - 0.38), 0.091, 9)
            yellow = self.random.choice(
                [(249, 185, 28), (252, 200, 46), (240, 173, 23), (245, 193, 43)]
            )
            peak = (u, v, h + 0.61)
            corners = [
                (u + a * 1.46, v + b * 1.46, h) for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
            for k in range(4):
                a, b = corners[k - 1], corners[k]
                self.tri(yellow, a, b, peak)
                self.quad((197, 126, 21), (*a[:2], h - 0.074), (*b[:2], h - 0.074), b, a)
                self.pipe((246, 212, 85), a, peak, 0.018, 4)
                self.pipe(
                    metal,
                    (u, v, h - 0.42),
                    (u + (a[0] - u) * 0.83, v + (a[1] - v) * 0.83, h + 0.073),
                    0.022,
                    4,
                )
            self.pipe((222, 156, 34), peak, (u, v, h + 0.666), 0.062)

    def screen(self):
        # Woven metal backstop. Two crossing sets of thin ribbons leave real
        # openings, avoiding an extra transparent shader or a solid screen.
        green = (40, 104, 70)
        v = 16.5
        for i in range(12):
            u = -22.6 + 3.1 * i
            self.pipe((145, 139, 121), (u, v, 0), (u, v, 0.23), 0.17)
            self.pipe(green, (u, v, 0.18), (u, v, 4.18), 0.065)
            self.pipe((103, 75, 52), (u, v, 4.18), (u, v, 4.25), 0.073)
        self.obstacle(-5.55, v, 34.32, 0.25)
        for z in (0.18, 2.1, 4.11):
            self.pipe(green, (-22.6, v, z), (11.5, v, z), 0.048)
        for sign in [-1, 1]:
            y = v + sign * 0.009
            for j in range(-16, 139):
                a = -22.6 + j * 0.247
                x0 = max(a, -22.6)
                x1 = min(a + 3.94, 11.5)
                if x1 - x0 < 0.035:
                    continue
                z0 = 0.17 if sign == 1 else 4.11
                p = z0 + (x0 - a) * sign
                q = z0 + (x1 - a) * sign
                self.quad(
                    (57, 124, 78), (x0, y, p), (x1, y, q), (x1, y, q + 0.018), (x0, y, p + 0.018)
                )
        for u in (-22.6, 11.5):
            self.pipe(green, (u, v, 2.4), (u, v + 1.36, 0.1), 0.041)

    def jetty(self):
        # Low timber deck on paired supports with visible stringers, nail
        # heads, two worn steps at the head and a curved metal swim ladder.
        u = 15.4
        steel = (97, 94, 82)
        self.obstacle(u, 1.41, 2.17, 2.94)
        for side in (-1, 1):
            x = u + 0.82 * side
            self.block((92, 71, 56), x, -5.61, 0.38, 0.14, 15.3, 0.15)
            for i in range(8):
                v = 1.66 - i * 2.08
                self.pipe((108, 85, 69), (x, v, -0.25), (x, v, 0.41), 0.095, 8)
                self.pipe((76, 72, 57), (x, v, 0.02), (x, v, 0.15), 0.098, 8)
                if i % 2 == 0:
                    self.pipe(steel, (x, v, 0.11), (x, v - 0.7, 0.41), 0.033, 4)
        for i in range(80):
            v = 2.006 - i * 0.192
            z = 0.53 + self.random.uniform(-0.004, 0.004)
            c = self.random.choice(
                [(163, 142, 112), (157, 132, 97), (184, 162, 128), (144, 129, 106)]
            )
            self.block(c, u, v, z, 2.08 + self.random.uniform(-0.04, 0.015), 0.182, 0.069)
            for dx in (-0.82, 0.82):
                self.block(steel, u + dx, v, z + 0.069, 0.026, 0.026, 0.004)
        for i in range(3):
            self.block((157, 146, 123), u, 2.245 + i * 0.30, 0.02, 2.08, 0.294, 0.439 - i * 0.14)
        for x in [u - 0.33, u + 0.33]:
            last = (x, -12.84, 0.58)
            for j in range(11):
                t = j * math.pi / 10
                nxt = (x, -13.15 + 0.31 * math.cos(t), 1.02 + 0.31 * math.sin(t))
                self.pipe((184, 192, 185), last, nxt, 0.028)
                last = nxt
            self.pipe((184, 192, 185), last, (x, -13.46, -0.2), 0.028)
        for z in (0.17, 0.44, 0.71):
            self.pipe(steel, (u - 0.33, -13.46, z), (u + 0.33, -13.46, z), 0.026)

    def detail(self):
        rng = self.random
        # Tussocks and seed-bearing stalks in the dry fringe above the beach.
        for _ in range(1150):
            u, v = rng.uniform(-32, 31), rng.uniform(16, 32)
            if APPROACH.distance(Point(*world(u, v))) < 1.95:
                continue
            h = rng.uniform(0.14, 0.59)
            color = rng.choice(
                [(148, 150, 79), (165, 153, 84), (173, 156, 90), (113, 133, 61), (186, 179, 110)]
            )
            for j in range(4):
                a = rng.random() * math.tau
                x, y = math.cos(a) * 0.061, math.sin(a) * 0.061
                self.tri(
                    color,
                    (u - x, v - y, 0.005),
                    (u + x, v + y, 0.005),
                    (u - y * 2, v + x * 2, h * rng.uniform(0.55, 1.23)),
                )
            if rng.random() < 0.28:
                self.quad(
                    (201, 183, 118),
                    (u, v, 0.03),
                    (u + 0.012, v, 0.03),
                    (u + 0.17, v + 0.085, h + 0.26),
                    (u + 0.151, v + 0.085, h + 0.26),
                )
        # Small stones by the waterline and at the outer edge of the sand.
        for _ in range(490):
            u = rng.uniform(-30, 30)
            v = rng.uniform(0.04, 0.64) if rng.random() < 0.7 else rng.uniform(11, 15)
            size = rng.uniform(0.016, 0.085)
            color = rng.choice([(144, 124, 99), (112, 101, 89), (201, 178, 135), (237, 217, 178)])
            q = [
                (u + size * x, v + size * y, 0.019)
                for x, y in [(-1, 0), (0, -0.58), (0.84, 0), (0.1, 0.66)]
            ]
            for j in range(4):
                self.tri(color, q[j - 1], q[j], (u, v, 0.026 + size * 0.49))

    def planting(self):
        # A spaced irregular line behind the court, keeping the approach open.
        rng = self.random
        points = [
            (-31, 27),
            (-26, 32),
            (-22, 25),
            (-17, 33),
            (-12, 27),
            (-9, 36),
            (-4, 28),
            (2, 32),
            (6, 25),
            (12, 28),
            (19, 37),
            (23, 27),
            (28, 23),
            (34, 20),
            (34, 34),
            (27, 40),
            (-35, 14),
            (-39, 23),
            (39, 14),
            (40, 28),
        ]
        for i, (u, v) in enumerate(points):
            x, y = world(u, v)
            if APPROACH.distance(Point(x, y)) > 3.4:
                self.trees.append([x, y, rng.uniform(8.1, 13.2), [0, 3, 2, 4, 5][i % 5]])
        for _ in range(60):
            x, y = world(rng.uniform(-31, 31), rng.uniform(21, 34))
            if APPROACH.distance(Point(x, y)) < 2.3:
                continue
            if any(math.hypot(x - a, y - b) < 2.05 for a, b, *_ in self.trees):
                continue
            self.trees.append([x, y, rng.uniform(1.08, 2.47), 3])

    def far_bank(self, meta):
        """Close the visual horizon beyond the east clipping plane, x=2240 m."""
        rng = Random(557468)
        valley = [
            (2240, 645.59),
            (2251, 643.8),
            (2267, 636),
            (2274, 629),
            (2291, 621),
            (2306, 620),
            (2327, 624),
            (2335, 633),
            (2354, 640),
            (2360, 650),
            (2356, 661),
            (2358, 674),
            (2354, 686),
            (2338, 698),
            (2336, 705),
            (2341, 718),
            (2352, 730),
            (2355, 747),
            (2347, 757),
            (2331, 763),
            (2314, 778),
            (2308, 794),
            (2292, 799),
            (2278, 796),
            (2268, 798),
            (2254, 806),
            (2240, 804.55),
        ]
        shore = []
        for a, b in itertools.pairwise(valley):
            steps = math.ceil(math.dist(a, b) / 2.1)
            shore.append(a)
            for i in range(1, steps):
                t = i / steps
                shore.append(
                    (
                        max(2240.01, a[0] + t * (b[0] - a[0]) + rng.uniform(-0.59, 0.59)),
                        a[1] + t * (b[1] - a[1]) + rng.uniform(-0.51, 0.51),
                    )
                )
        shore.append(valley[-1])
        pond = Polygon(shore)
        assert pond.is_valid and pond.bounds[0] >= 2240
        for face in constrained_delaunay_triangles(pond).geoms:
            points = list(orient_polygons(face).exterior.coords)[:3]
            self.tri((255, 255, 255), *(coast(x, y, 0.022) for x, y in points), material="dkwater")

        # Join the two short headlands to the existing in-map bank. Faces only
        # skirt the edge, never extend the gameplay limits or the road system.
        water = next(Polygon(p) for p in meta["water"] if SOUTH in map(tuple, p))
        assert water.intersection(pond).area < 0.001
        line = LineString(
            [
                (2210.6, 696.585),
                (2213.16, 690.99),
                (2220.04, 672.54),
                (2226.6, 656.46),
                (2233.69, 647.56),
                *shore,
                (2230.19, 820.18),
                (2211.9, 839.78),
                (2191.34, 856.99),
            ]
        )
        roads = [LineString(r["pts"]).buffer(r["width"] * 0.5) for r in meta["roads"]]
        previous = None
        for i in range(int(line.length)):
            a = line.interpolate(i)
            diff = min(2.0, line.length - i)
            before, after = line.interpolate(max(0, i - 2.0)), line.interpolate(i + diff)
            length = before.distance(after)
            dx, dy = (after.y - before.y) / length, (before.x - after.x) / length

            def at(distance, z, a=a, dx=dx, dy=dy):
                return coast(a.x + dx * distance, a.y + dy * distance, z)

            width = 1.15 + 0.21 * math.sin(i * 0.27) + rng.uniform(-0.08, 0.08)
            height = 0.45 + 0.21 * math.sin(i * 0.121) + rng.uniform(-0.08, 0.09)
            row = [
                (at(-0.26, 0.021), (65, 109, 94)),
                (at(0.11, 0.097), (116, 101, 77)),
                (at(0.72 * width, height * 0.65), (135, 128, 79)),
                (at(width * 1.35, height), (119, 136, 64)),
                (at(width * 2.11, 0.035), (99, 113, 54)),
            ]
            if previous:
                for k in range(1, len(row)):
                    points, colors = zip(previous[k - 1], row[k - 1], row[k], previous[k])
                    self.quad(colors, *points)
            previous = row
            if math.sin(i * 0.163) + 0.72 * math.sin(i * 0.63) + rng.random() > 0.0:
                # Narrow blades blend into dense clumps with tawny seed heads.
                for _ in range(13):
                    u, v, _ = at(rng.uniform(-0.57, 1.15), 0)
                    u += rng.uniform(-0.36, 0.36)
                    v += rng.uniform(-0.36, 0.36)
                    h = rng.uniform(0.56, 1.8) * (0.84 + 0.18 * math.sin(i * 0.22))
                    ori = rng.random() * math.tau
                    du, dv = 0.078 * math.cos(ori), 0.078 * math.sin(ori)
                    color = rng.choice(
                        [(106, 121, 48), (135, 142, 69), (144, 132, 58), (122, 137, 65)]
                    )
                    self.tri(
                        color,
                        (u - du, v - dv, 0.01),
                        (u + du, v + dv, 0.01),
                        (u + 0.21, v + 0.08, h),
                    )
                    if rng.random() < 0.17:
                        self.quad(
                            (175, 146, 80),
                            (u + 0.109, v + 0.05, h * 0.7),
                            (u + 0.156, v + 0.04, h * 0.7),
                            (u + 0.253, v + 0.1, h + 0.24),
                            (u + 0.201, v + 0.12, h + 0.24),
                        )

        # Fill gaps behind the water with shallow relief. The first ridge is
        # deliberately set back so it never clips foreground vegetation.
        for pass_id in range(2):
            previous = None
            for i in range(101):
                t = math.radians(-89.9 + 1.798 * i)
                radius = 192 + pass_id * 41 + 6 * math.sin(4 * t) + rng.uniform(-2, 2)
                height = (
                    7
                    + pass_id * 7
                    + 2.5 * math.cos(7 * t)
                    + 1.9 * math.sin(t * 12)
                    + rng.uniform(-0.71, 0.81)
                )

                def slope(r, z, t=t):
                    return coast(2241 + r * math.cos(t), 720 + r * math.sin(t), z)

                shade = 13 * pass_id
                row = [
                    (slope(radius - 42, -0.03), (80, 107, 66)),
                    (slope(radius - 19, 0.41 * height), (82 + shade, 104 + shade, 62 + shade)),
                    (slope(radius, height), (69 + shade, 94 + shade, 69 + shade)),
                    (slope(radius + 17, 0.04), (96, 121, 75)),
                ]
                if previous:
                    for k in range(1, len(row)):
                        points, colors = zip(previous[k - 1], previous[k], row[k], row[k - 1])
                        self.quad(colors, *points)
                previous = row

        # Two broken ranks of locally familiar poplars and spreading trees.
        # The camera sees the southern bend first, so carry trees around the
        # point behind the clipped edge and up to the far end of the beach.
        existing = [(x, y) for x, y, *_ in meta["trees"] if x > 2150 and 550 < y < 900]

        def plant(x, y, height, kind):
            pt = Point(x, y)
            if pt.distance(pond) < 2.4 or pt.distance(water) < 2.4:
                return
            if pt.distance(APPROACH) < 4 or math.dist(PIN, (x, y)) > 248:
                return
            if any(pt.distance(road) < 2 for road in roads):
                return
            if any(math.hypot(x - tx, y - ty) < 2.05 for tx, ty in existing):
                return
            if any(
                math.hypot(x - tx, y - ty) < (1.9 if height < 3.25 else 3.65)
                for tx, ty, *_ in self.trees
            ):
                return
            self.trees.append([x, y, height, kind])

        for k in range(2):
            d = 0
            while d < line.length:
                p = line.interpolate(d)
                before = line.interpolate(max(0, d - 3))
                after = line.interpolate(d + 3)
                depth = rng.uniform(4.1, 10.7) + k * rng.uniform(12, 19)
                x = p.x + depth * (after.y - before.y) / before.distance(after)
                y = p.y - depth * (after.x - before.x) / before.distance(after)
                plant(x, y, rng.uniform(7.2, 14.2) + k * 4.25, rng.choice((0, 2, 4, 5)))
                d += rng.uniform(3, 6.5)
        for i in range(110):
            x, y = rng.uniform(2183, 2261), rng.uniform(585, 687)
            plant(x, y, rng.uniform(6.2, 14.9), rng.choice((0, 2, 4, 5)))
        for i in range(120):
            a = line.interpolate(rng.random() * line.length)
            plant(a.x + rng.uniform(-5, 5), a.y + rng.uniform(-6, 6), rng.uniform(1.85, 3.15), 3)

    def write(self, folder):
        total = 0
        path = folder / "beach.dmesh"
        with path.open("wb") as stream:
            stream.write(HEADER.pack(b"DRN1", len(self.parts)))
            for mat, points in self.parts.items():
                src = np.asarray(points).reshape(-1, 3, 6)
                u, v, z = np.moveaxis(src[:, :, :3], 2, 0)
                verts = np.empty(u.shape, dtype=VERTEX)
                x, y = world(u, v)
                verts["p"][:, :, 0] = (y - MID) * 100
                verts["p"][:, :, 1] = (x - MID) * 100
                verts["p"][:, :, 2] = z * 100
                normal = cross(verts["p"])
                size = np.linalg.norm(normal, axis=1)
                assert size.min() > 0.005, mat
                verts["n"] = (normal / size[:, None])[:, None, :]
                verts["uv"][:, :, 0] = u / 4.7
                verts["uv"][:, :, 1] = v / 4.7
                if mat == "dkwater":
                    verts["uv"][:, :, 0] = x / 10
                    verts["uv"][:, :, 1] = 1 - y / 10
                verts["rgb"][:, :, :3] = src[:, :, 3:]
                verts["rgb"][:, :, 3] = 255
                stream.write(SECTION.pack(mat.encode("ascii"), verts.size))
                stream.write(verts.tobytes())
                total += len(src)
        data = {"solids": self.solids, "trees": self.trees}
        (folder / "beach.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
        print(
            f"{total} beach triangles, {len(self.solids)} obstacles, {len(self.trees)} trees and shrubs"
        )

    def check(self, meta):
        water = next(Polygon(p) for p in meta["water"] if SOUTH in map(tuple, p))
        assert (
            Polygon([world(-31, 0), world(31, 0), world(31, 16), world(-31, 16)])
            .intersection(water)
            .area
            < 0.001
        )
        assert water.contains(Point(*world(15.4, -13.5)))
        roads = [LineString(r["pts"]).buffer(r["width"] / 2) for r in meta["roads"]]
        buildings = [Polygon(p) for p in meta["buildings"] + meta["solids"]]
        site = Polygon([world(-31, 0), world(31, 0), world(31, 21), world(-31, 21)])
        assert all(not site.intersects(p) for p in roads + buildings)
        free = LineString([PIN, world(-29, 4.5)])
        # The mapped park has trees of its own on the sand. They may stay as long
        # as no trunk is inside a prop or on the way in.
        props = [Polygon(p) for p in self.solids]
        for x, y, *_ in meta["trees"]:
            p = Point(x, y)
            if site.contains(p):
                assert p.distance(free) > 0.5 and p.distance(APPROACH) > 0.5
                assert all(p.distance(prop) > 0.5 for prop in props)
        for poly in self.solids:
            p = Polygon(poly)
            assert p.distance(free) > 1.4 and p.distance(APPROACH) > 1.4
        for x, y, *_ in self.trees:
            p = Point(x, y)
            assert p.distance(water) > 2 and all(p.distance(r) > 1.7 for r in roads)


if __name__ == "__main__":
    beach = Beach()
    beach.terrain()
    beach.parasols()
    beach.screen()
    beach.jetty()
    beach.detail()
    beach.planting()
    meta = json.loads((DEFAULT_OUTPUT / "world.json").read_text(encoding="utf8"))
    beach.far_bank(meta)
    beach.check(meta)
    texture = DEFAULT_OUTPUT / "Textures/ue_sand.jpg"
    if not texture.exists():
        grain_texture(texture)
    beach.write(DEFAULT_OUTPUT / "Models")
