"""School 19, Andriivska 1. The original images are reference only.

Facade reference https://rostoksh19.dnepredu.com/
Building https://www.openstreetmap.org/way/324345385
Annexes OSM 1450783015–1450783019, sports court 1450783020.
The school gate is mapped at node 5758880071. The central door, planting and
temporary celebration decorations are visual estimates in the local street frame.
Modelling details on the street elevation use two user-supplied July 2015
views as visual references. All surface patterns are generated locally.
"""

import math
from itertools import pairwise
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from shapely import Polygon, orient_polygons

from .school import Facade

# These exact OSM vertices are retained here because simplifying the collision
# footprint coalesces some of the wall junctions that determine roof heights.
MAIN = [
    (1401.10, 369.58),
    (1454.73, 384.51),
    (1448.21, 407.76),
    (1437.96, 404.91),
    (1441.44, 392.51),
    (1408.96, 383.46),
    (1405.58, 395.51),
    (1394.69, 392.47),
]
ANNEXES = [
    (
        2,
        7.35,
        [(1403.61, 394.95), (1394.69, 392.47), (1391.24, 404.77), (1400.16, 407.25)],
    ),
    (
        3,
        10.70,
        [
            (1394.10, 428.91),
            (1400.16, 407.25),
            (1388.02, 403.87),
            (1380.94, 429.14),
            (1393.08, 432.52),
        ],
    ),
    (
        1,
        3.85,
        [(1400.17, 430.60), (1399.16, 434.21), (1393.08, 432.52), (1394.10, 428.91)],
    ),
    (
        2,
        7.35,
        [(1421.85, 451.00), (1396.44, 443.93), (1401.08, 427.37), (1426.48, 434.45)],
    ),
    (
        1,
        6.30,
        [(1424.82, 440.38), (1447.84, 446.78), (1444.34, 459.29), (1421.32, 452.89)],
    ),
]


def school19_textures():
    """Deterministic brick, deep classroom windows and folded cloth."""
    rng = Random(1973)
    noise = np.random.default_rng(1900)
    # In the 2010 panoramas the brick is dark and sooty grey-brown.
    brick = Image.new("RGB", (512, 512), "#5e564d")
    d = ImageDraw.Draw(brick)
    for j in range(32):
        for k in range(-1, 10):
            x = k * 64 + 32 * (j % 2)
            y = j * 16
            v = rng.randrange(-11, 12)
            d.rectangle(
                (x + 1, y + 1, x + 62, y + 14), fill=(142 + v, 133 + v, 122 + v)
            )
            d.line((x + 2, y + 1, x + 62, y + 1), fill=(163 + v, 153 + v, 141 + v))
            d.line((x + 1, y + 14, x + 62, y + 14), fill=(98 + v, 90 + v, 82 + v))
    raw = np.array(brick, dtype=float) + noise.normal(0, 6, (512, 512, 1))
    brick = Image.fromarray(np.uint8(raw.clip(0, 255)))
    glass = Image.new("RGB", (1024, 512), "#565249")
    for i in range(8):
        frame = Image.new("RGB", (256, 256), "#4f473a")
        d = ImageDraw.Draw(frame)
        older = i >= 4
        paint = "#45372e" if older else "#d8d5cb"
        d.rectangle((7, 10, 248, 251), fill=paint)
        d.line((8, 12, 247, 12), fill="#a3a7a0", width=3)
        # The old red timber frames have three small transoms. The white
        # replacement units have one wide transom and three lower panes.
        spans = [(15, 79), (90, 165), (176, 240)]
        panes = [(l, r, 82, 241) for l, r in spans]
        panes.extend((l, r, 18, 71) for l, r in (spans if older else [(15, 240)]))
        for l, r, t, b in panes:
            d.rectangle(
                (l - 2, t - 2, r + 2, b + 2), fill="#30261f" if older else "#7f8a8c"
            )
            k = rng.randrange(-12, 12)
            for y in range(t, b + 1):
                light = int((245 - y) * 0.145) + k
                d.line((l, y, r, y), fill=(59 + light, 75 + light, 84 + light))
            for x in range(l + 1, r, 4):
                z = round(160 + 23 * math.cos((x + i * 43) * 0.037)) + rng.randint(
                    -12, 12
                )
                if b > z:
                    d.line((x, z, x, b), fill=(42 + k, 57 + k, 59 + k), width=4)
            if i in (1, 4, 6) and b > 100:
                for x in range(l, r, 2):
                    a = round(24 * math.cos(x * 0.54))
                    d.line(
                        (x, t, x, b - (38 if i == 1 else 3)),
                        fill=(158 + a, 155 + a, 138 + a),
                        width=2,
                    )
            if i == 3 and l == 176:
                d.rectangle((l, t, r, b), fill="#172a2a")
            d.line((l, t, r, t), fill="#273436", width=4)
            d.line((l, t, l, b), fill="#303e40", width=3)
        d.rectangle((2, 248, 253, 252), fill="#4f4137" if older else "#cfcdc4")
        glass.paste(frame, (256 * (i % 4), 256 * (i // 4)))
    # Alternating vertical folds, with a warm central band of gauze.
    cloth = Image.new("RGB", (512, 256))
    d = ImageDraw.Draw(cloth)
    bands = [
        (46, 105, 145),
        (192, 83, 96),
        (238, 186, 72),
        (228, 219, 193),
        (228, 219, 193),
        (228, 219, 193),
        (228, 219, 193),
        (238, 186, 72),
        (192, 83, 96),
        (46, 105, 145),
    ]
    for x in range(512):
        shade = 0.88 + 0.095 * math.cos(x * 0.28) + 0.035 * math.sin(x * 0.63)
        d.line(
            (x, 0, x, 255), fill=tuple(round(c * shade) for c in bands[x * 10 // 512])
        )
    # Staggered, rain-streaked precast masonry on the service lane.
    concrete = Image.new("RGB", (512, 512), "#695f57")
    d = ImageDraw.Draw(concrete)
    for j in range(8):
        for k in range(-1, 4):
            x, y = 128 * k + (j % 2) * 64, j * 64
            tint = rng.randrange(125, 176)
            d.rectangle(
                (x + 2, y + 2, x + 126, y + 61), fill=(tint + 4, tint + 1, tint)
            )
            d.line((x + 2, y + 2, x + 126, y + 2), fill="#bfbab0", width=2)
    pixels = np.asarray(concrete, dtype=float)
    pixels += noise.normal(0, 10, (512, 512, 1))
    pixels += noise.normal(0, 7, (1, 512, 1))
    concrete = Image.fromarray(np.uint8(pixels.clip(0, 255)))
    return {
        "dk19block": concrete,
        "dk19bars": Image.new("RGB", (8, 8), "#318bb0"),
        "dk19post": Image.new("RGB", (8, 8), "#ad3929"),
        "dk19rung": Image.new("RGB", (8, 8), "#ebc452"),
        "dk19brick": brick,
        "dk19pane": glass,
        "dk19cloth": cloth,
        "dk19flag": Image.new("RGB", (8, 8), "#1473bd"),
        "dk19rail": Image.new("RGB", (8, 8), "#315728"),
        "dk19iron": Image.new("RGB", (8, 8), "#4c782d"),
        "dk19red": Image.new("RGB", (8, 8), "#a15a44"),
        "dk19base": Image.new("RGB", (8, 8), "#999995"),
        "dk19lily": Image.new("RGB", (8, 8), "#ef6728"),
        "dkleaf7": Image.new("RGB", (8, 8), "#527738"),
    }


class SchoolWall(Facade):
    def opening(self, x, z, w, h, n):
        left, right = x - w / 2, x + w / 2
        self.face("dkbase", left - 0.05, right + 0.05, z - 0.02, z + h + 0.07, 0.025)
        p, q = self.at(left, 0.056), self.at(right, 0.056)
        u, v = (n % 4) * 0.25 + 0.002, (1 - (n // 4) % 2) * 0.5 + 0.003
        a, b, c, d = (
            (*p, z, u, v),
            (*q, z, u + 0.246, v),
            (*q, z + h, u + 0.246, v + 0.494),
            (*p, z + h, u, v + 0.494),
        )
        self.s.meshes["dk19pane"].extend([(a, b, c), (a, c, d)])
        # Projecting sill, shadow on lintel and painted jambs.
        self.s.quad(
            "dkbalc",
            (*self.at(left - 0.08, 0.21), z - 0.045),
            (*self.at(right + 0.08, 0.21), z - 0.045),
            (*self.at(right + 0.08, 0.04), z),
            (*self.at(left - 0.08, 0.04), z),
        )
        self.face(
            "dk19red" if n % 8 >= 4 else "dkivory",
            left - 0.08,
            right + 0.08,
            z - 0.091,
            z - 0.042,
            0.208,
        )
        self.face(
            "dkcon", left - 0.05, right + 0.05, z + h - 0.054, z + h + 0.022, 0.084
        )

    def render(self, height, levels, seed, entrance=False, detail=None):
        w = self.width
        self.face("dk19brick", 0, w, 0, height, 0, w / 2.16, height / 2.45)
        self.face("dk19base", 0, w, 0, 0.74, 0.035, w / 2.7, 0.25)
        self.face("dkzinc", 0, w, 0.74, 0.80, 0.09)
        self.face("dkivory", 0, w, 0.80, 0.92, 0.116, w / 2.7, 0.12)
        self.face("dk19brick", 0, w, height - 0.35, height, 0.058, w / 2.16, 0.14)
        self.face("dkzinc", 0, w, height - 0.055, height + 0.056, 0.097)
        if detail:
            self.service_wall(detail)
            return
        if w < 5.8:
            return
        # One wide opening per bay. The road-facing elevation is nearly 56 m.
        count = 15 if entrance else max(1, round(w / 3.3))
        # The classroom bands start well in from both blank brick corners.
        colours = (
            "rrrwwrrrrrrrrrr",
            "wwwwrrwwwwwwrrr",
            "rwwrrrwwwwrwwrr",
            "wwwwwwwwwwwwwww",
        )
        margin = 6.15 if entrance else 0
        bay = (w - 2 * margin) / count
        for floor in range(levels):
            h = height / levels
            for j in range(count):
                if entrance and floor == 0 and j == count // 2:
                    continue
                self.opening(
                    margin + (j + 0.5) * bay,
                    1.40 + floor * 3.28 if entrance else 1.12 + floor * h,
                    1.83 if entrance else min(1.96, bay - 0.54),
                    2.18 if entrance else (2.02 if h < 4 else 2.68),
                    (seed + floor + j * 3) % 4
                    + (4 if entrance and colours[floor][j] == "r" else 0),
                )
        if entrance:
            self.door()
            self.face("dk19red", 0, w, height - 0.27, height - 0.21, 0.098)
            for x in (0.19, margin + bay * 5, margin + bay * 10, w - 0.19):
                self.slab("dkzinc", x - 0.065, x + 0.065, 0.28, height, 0.205, 0.067)
                for z in (0.85, 4.23, 7.72, 11.24, 13.8):
                    self.slab("dkmetal", x - 0.08, x + 0.08, z, z + 0.044, 0.215, 0.04)

    def service_wall(self, detail):
        """Offset stairwell windows over a low door, with old timber frames."""
        w = self.width
        if detail == "gym":
            for j in range(7):
                x = (j + 0.5) * w / 7
                self.opening(x, 2.12, 2.33, 3.13, 4 + j % 3)
                self.face("dk19red", x - 0.016, x + 0.016, 2.12, 5.26, 0.095)
                self.face("dk19red", x - 1.17, x + 1.17, 3.51, 3.566, 0.107)
            return
        rear = detail == "rear"
        count = 7
        step = w / count
        door = 3
        for j in range(count):
            x = (j + 0.5) * step
            if j == door:
                self.face("dkbase", x - 0.78, x + 0.78, 0.09, 2.46, 0.158)
                self.face("dkmetal", x - 0.71, x + 0.71, 0.13, 2.39, 0.176)
                self.face("dkdark", x - 0.61, x + 0.61, 0.16, 2.04, 0.18)
                self.slab("dkraw", x - 0.99, x + 0.99, 0.045, 0.144, 0.64, 0.12)
                self.face("dkzinc", x + 0.4, x + 0.45, 0.98, 1.26, 0.19)
                for floor in range(1, 2 if rear else 4):
                    self.opening(x, 2.91 + 3.20 * (floor - 1), 1.95, 2.22, 5)
                continue
            for floor in range(2 if rear else 4):
                z = 1.12 + 3.46 * floor if rear else 1.35 + 3.28 * floor
                self.opening(
                    x, z, 1.93, 2.19, 4 + (j + floor) % 4 if rear else ((j + floor) % 4)
                )
            self.face("dkbase", x - 0.61, x + 0.61, 0.24, 0.40, 0.073)
            if rear:
                self.face("dkfilth", x - 1.61, x - 1.53, 0.85, 7.22, 0.04, 0.03, 1.73)
        for x in (0.06, w - 0.074):
            self.slab(
                "dkzinc", x - 0.057, x + 0.057, 0.19, 7.38 if rear else 14, 0.134, 0.018
            )
        if rear:
            self.slab("dkmetal", w * 0.65, w * 0.65 + 0.046, 7.3, 9.75, 0, -0.047)
            self.slab(
                "dkmetal", w * 0.65 - 0.17, w * 0.65 + 0.17, 9.68, 9.73, 0, -0.047
            )
        else:
            for z in (2.05, 5.63):
                self.slab("dkivory", w - 0.93, w - 0.17, z, z + 0.44, 0.42, 0.04)
                self.face("dkzinc", w - 0.86, w - 0.48, z + 0.052, z + 0.39, 0.44)

    def door(self):
        m = self.width / 2
        self.face("dkivory", m - 1.74, m + 1.74, 0.19, 3.22, 0.05)
        self.face("dkbase", m - 1.30, m + 1.30, 0.28, 3.23, 0.055)
        self.face("dkivory", m - 1.06, m + 1.06, 0.37, 3.10, 0.084)
        for direction in (-1, 1):
            x = m + 0.5 * direction
            self.face("dkmetal", x - 0.445, x + 0.445, 1.04, 2.55, 0.10)
            self.face("dkdark", x - 0.445, x + 0.445, 2.64, 3.03, 0.10)
            self.slab(
                "dkzinc",
                x - 0.38 * direction - 0.026,
                x - 0.38 * direction + 0.026,
                1.26,
                1.62,
                0.19,
                0.12,
            )
        self.slab("dkraw", m - 1.76, m + 1.76, 3.22, 3.43, 1.64, 0.013, "dkzinc")
        self.s.quad(
            "dkbase",
            (*self.at(m - 1.76, 0.013), 3.22),
            (*self.at(m + 1.76, 0.013), 3.22),
            (*self.at(m + 1.76, 1.64), 3.22),
            (*self.at(m - 1.76, 1.64), 3.22),
        )
        self.face("dk19", m - 1.15, m + 1.15, 3.51, 4.05, 0.104)
        self.slab("dkzinc", m - 0.028, m + 0.028, 3.41, 5.87, 1.22, 1.16)
        for j in range(5):
            left = m + j * 0.21
            d0 = 1.19 + 0.14 * math.sin(j * 1.65)
            d1 = 1.19 + 0.14 * math.sin((j + 1) * 1.65)
            for col, z in (("dk19flag", 5.43), ("dkyellow", 5.05)):
                self.s.wall(
                    col, self.at(left, d0), self.at(left + 0.21, d1), z, z + 0.38
                )
                self.s.wall(
                    col, self.at(left + 0.21, d1), self.at(left, d0), z, z + 0.38
                )
        for i in range(3):
            self.slab(
                "dkraw",
                m - 1.61,
                m + 1.61,
                0.04 + i * 0.12,
                0.16 + i * 0.12,
                1.92 - i * 0.32,
                0.012,
                "dkcon",
            )

    def paving(self, left, right, near, far):
        pts = [
            self.at(left, far),
            self.at(right, far),
            self.at(right, near),
            self.at(left, near),
        ]
        p = orient_polygons(Polygon(pts))
        self.s.lid(p, 0.069, "dkroad", 5.0)
        self.s.obstacles.append(p)

    def ironwork(self, points, depth, width=0.018):
        """Thin, double-sided wrought-iron ribbon, seen from street and yard."""
        for (x, z), (u, v) in pairwise(points):
            f = 0.5 * width / math.hypot(v - z, u - x)
            a, b = (v - z) * f, (x - u) * f
            strip = (
                (*self.at(x + a, depth), z + b),
                (*self.at(u + a, depth), v + b),
                (*self.at(u - a, depth), v - b),
                (*self.at(x - a, depth), z - b),
            )
            self.s.quad("dk19rail", *strip)
            self.s.quad("dk19rail", *strip[::-1])

    def fence(self, left, right, depth, perimeter=False):
        self.s.solids.append([self.at(x,depth+d) for x,d in
            [(left,-.046),(right,-.046),(right,.046),(left,.046),(left,-.046)]])
        count = max(1, round((right - left) / 3.16))
        span = (right - left) / count
        for i in range(count + 1):
            x = left + i * span
            self.slab(
                "dk19rail",
                x - 0.038,
                x + 0.038,
                0.04,
                1.26,
                depth + 0.035,
                depth - 0.035,
            )
        for z in (0.134, 0.962, 1.17):
            self.slab(
                "dk19rail", left, right, z, z + 0.035, depth + 0.018, depth - 0.018
            )
        for i in range(count):
            start = left + i * span
            for j in range(1, 19):
                x = start + j * span / 19
                self.ironwork(((x, 0.155), (x, 0.975)), depth, 0.014)
            x = start + span / 2
            # Stamped steel diamond at the heart of each gate panel.
            face = (
                (*self.at(x - 0.218, depth + 0.012), 0.55),
                (*self.at(x, depth + 0.012), 0.405),
                (*self.at(x + 0.218, depth + 0.012), 0.55),
                (*self.at(x, depth + 0.012), 0.695),
            )
            self.s.quad("dk19iron", *face)
            self.s.quad("dk19iron", *face[::-1])
            motifs = 3 if perimeter else 4
            sides = 7 if perimeter else 10
            for j in range(motifs):
                x = start + span * (j + 0.5) / motifs
                self.ironwork(
                    (
                        (x - 0.178, 1.087),
                        (x, 1.175),
                        (x + 0.178, 1.087),
                        (x, 0.995),
                        (x - 0.178, 1.087),
                    ),
                    depth,
                    0.013,
                )
                for sign in (-1, 1):
                    mid = x + sign * 0.221
                    self.ironwork(
                        [
                            (
                                mid + 0.084 * math.cos(t * math.tau / sides),
                                1.086 + 0.093 * math.sin(t * math.tau / sides),
                            )
                            for t in range(sides + 1)
                        ],
                        depth,
                        0.012,
                    )

    def gate(self, left, right, depth, solid=False):
        # Each gate swings back into the lot, away from the driving corridor.
        for x, direction in ((left, -1), (right, 1)):
            self.slab(
                "dk19rail",
                x - 0.063,
                x + 0.063,
                0,
                1.97 if solid else 1.34,
                depth + 0.060,
                depth - 0.060,
            )
            length = 2.14 if solid else 1.83
            leaf = SchoolWall(
                self.s, self.at(x, depth), self.at(x + direction * 1.01, depth - length)
            )
            w = leaf.width
            if not solid:
                leaf.fence(0, w, 0)
                continue
            self.s.solids.append([leaf.at(x,d) for x,d in
                [(0,-.038),(w,-.038),(w,.038),(0,.038),(0,-.038)]])
            leaf.slab("dk19iron", 0, w, 0.102, 1.124, 0.02, -0.02)
            for h in (0.102, 1.105, 1.889):
                leaf.slab("dk19rail", 0, w, h, h + 0.039, 0.028, -0.028)
            for a in (0, w):
                leaf.slab("dk19rail", a - 0.022, a + 0.022, 0.09, 1.939, 0.026, -0.026)
            for j in range(5):
                leaf.ironwork(
                    (
                        (w * j / 5, 1.115),
                        (w * (j + 0.5) / 5, 1.9),
                        (w * (j + 1) / 5, 1.115),
                    ),
                    0,
                    0.018,
                )

    def flowers(self, a, b):
        # Leafy bedding plants and the odd orange flower along the outer fence.
        rng = Random(173 + int(a))
        for i in range(round((b - a) * 3.4)):
            x = a + (i + rng.random()) / 3.4
            d = rng.uniform(11.1, 11.83)
            self.s.flora.append(('bed_leaf', *self.at(x, d), 0.04, rng.uniform(0, math.tau), rng.uniform(1.1, 1.6)))
            if rng.random() < 0.3:
                self.s.flora.append(('bed_flower', *self.at(x + 0.1, d), 0.04, rng.uniform(0, math.tau),
                                     rng.uniform(1.2, 1.7)))

    def border(self, a, b):
        # Narrow soil strip with a pale concrete kerb and low flowering plants.
        self.slab("dkearth", a, b, 0.073, 0.227, 3.28, 1.12)
        self.s.quad(
            "dkgrass",
            (*self.at(a, 3.28), 0.228),
            (*self.at(b, 3.28), 0.228),
            (*self.at(b, 1.12), 0.228),
            (*self.at(a, 1.12), 0.228),
            (b - a) / 2.2,
            1.0,
        )
        self.slab("dkbalc", a, b, 0.073, 0.302, 3.39, 3.23, "dkivory")
        self.slab("dkbalc", a, b, 0.073, 0.267, 1.21, 1.09)
        for x in (a, b):
            self.slab("dkbalc", x - 0.05, x + 0.05, 0.073, 0.29, 3.32, 1.18)
        rnd = Random(round(b * 11))
        # Marigold-like bedding flowers among leafy plants (Poly Haven, CC0).
        for i in range(int((b - a) * 12)):
            x = rnd.uniform(a + 0.15, b - 0.15)
            d = rnd.uniform(1.25, 3.08)
            kind = 'bed_flower' if rnd.random() < 0.55 else 'bed_leaf'
            self.s.flora.append((kind, *self.at(x, d), 0.228, rnd.uniform(0, math.tau), rnd.uniform(1.15, 1.7)))

    def garland(self, a, b, height, count):
        def xyz(t):
            return (
                *self.at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t),
                height - 0.92 * math.sin(math.pi * t),
            )

        for i in range(count):
            p = xyz(i / count)
            q = xyz((i + 1) / count)
            cord = [p, q, (q[0], q[1], q[2] + 0.022), (p[0], p[1], p[2] + 0.022)]
            self.s.quad("dkmetal", *cord)
            self.s.quad("dkmetal", *cord[::-1])
            l = xyz((i + 0.14) / count)
            r = xyz((i + 0.86) / count)
            x, y, z = xyz((i + 0.5) / count)
            flag = (
                (*l, 0, 1),
                (*r, 1, 1),
                (x + 0.061 * math.sin(i), y + 0.053 * math.cos(i), z - 0.41, 0.5, 0),
            )
            self.s.meshes["dkyellow" if i % 2 else "dk19flag"].extend(
                (flag, flag[::-1])
            )

    def courtyard(self):
        # The original map has a patch of turf within the service loop. Leave a
        # narrow planted fringe and open the middle for the assembly space.
        self.paving(10.1, 62.2, -54.15, -22.9)
        self.paving(12.2, 44.6, -22.9, -11.34)
        for x in (18.0, 37.0, 55.0):
            for d in (-30.6, -50.9):
                self.slab(
                    "dkmetal", x - 0.069, x + 0.069, 0.055, 5.41, d + 0.065, d - 0.065
                )
            self.garland((x, -30.6), (x, -50.9), 5.36, 27)
        # Freestanding fabric backdrop at the west end of the assembly space.
        a = self.at(10.55, -35.0)
        b = self.at(10.55, -46.2)
        display = Facade(self.s, a, b)
        for x in (0.1, display.width - 0.1):
            display.slab("dkmetal", x - 0.064, x + 0.064, 0.07, 3.43, 0.0, -0.17)
        display.slab("dkmetal", 0, display.width, 3.32, 3.43, 0.02, -0.16)
        display.face("dk19cloth", 0.1, display.width - 0.1, 0.24, 3.34, 0.08)
        display.face("dk19cloth", display.width - 0.1, 0.1, 0.24, 3.34, 0.04)
        for x in (2.05, display.width - 2.05):
            display.slab(
                "dkwood", x - 1.53, x + 1.53, 0.73, 0.81, 1.98, 1.21, "dkcream"
            )
            for offset in (-1.28, 1.28):
                for d in (1.34, 1.86):
                    display.slab(
                        "dkmetal",
                        x + offset - 0.034,
                        x + offset + 0.034,
                        0.075,
                        0.75,
                        d + 0.035,
                        d - 0.035,
                    )
        # Keep the mapped drive along the east side clear for the courier.
        for x, d, h in [
            (17.08, -33.51, 10),
            (25, -31.3, 11),
            (43, -31.2, 9.2),
            (54, -31.7, 10.6),
            (21, -49, 11.5),
            (37, -49.45, 9.8),
            (54, -48.3, 10.6),
            (65, -42, 12.5),
        ]:
            self.s.trees.append((*self.at(x, d), h, (0, 1, 4)[int(x) % 3]))

    def front_yard(self):
        self.paving(-4, 62, 0.06, 11.23)
        m = self.width / 2
        for a, b in ((0.24, m - 2.4), (m + 2.4, self.width - 0.23)):
            self.border(a, b)
        self.gate(m - 2.34, m + 2.34, 10.91)
        self.gate(49.86, 65.14, 10.91, True)
        for a, b in ((-10, m - 2.34), (m + 2.34, 49.86), (65.14, 93.4)):
            self.fence(a, b, 10.91)
            self.flowers(a, b)
        for a, b in ((m - 2.32, m + 2.32), (50.01, 65.05)):
            self.paving(a, b, 10.81, 18.57)
        # Cracked paving slabs either side of the driveway, and a verge.
        for a, b in ((-10, 59.28), (64.56, 93.4)):
            count = round((b - a) / 2.23)
            pitch = (b - a) / count
            for i in range(count):
                self.slab(
                    "dkfilth",
                    a + pitch * i + 0.014,
                    a + pitch * (i + 1) - 0.014,
                    0.01,
                    0.082,
                    15.9,
                    13.66,
                )
        for i, x in enumerate(
            (
                -9.1,
                -3.13,
                2.93,
                9.21,
                15.17,
                21.61,
                31.54,
                35.51,
                45.23,
                48.64,
                68.16,
                74.18,
                80.66,
                86.49,
                92.57,
            )
        ):
            self.s.trees.append(
                (
                    *self.at(x, 12.29 + 0.18 * math.sin(i * 3.1)),
                    9.32 + (i * 7 % 5) * 0.67,
                    7,
                )
            )
        self.s.obstacles.append(
            Polygon(
                [self.at(x, d) for x, d in ((-10, 16), (93.4, 16), (93.4, 8), (-10, 8))]
            )
        )
        for x in (8.25, 25.06, 65.93):
            self.slab("dkcon", x - 0.075, x + 0.075, 0.07, 5.96, 10.46, 10.31)
            self.slab("dkmetal", x - 0.039, x + 0.039, 5.87, 5.99, 10.4, 9.48)
            self.slab("dklamp", x - 0.12, x + 0.12, 5.77, 5.93, 9.94, 9.36)


def _perimeter(front):
    """Complete the roadside ironwork, keeping OSM service way 43219285 open."""
    s, at = front.s, front.at
    rng = Random(197309)

    def section(a, b):
        edge = SchoolWall(s, at(*a), at(*b))
        edge.fence(0, edge.width, 0, True)

    west, east, south, north = -38.19, 93.83, 10.91, -81.2
    section((west, south), (-10, south))
    section((west, north), (west, south))
    section((93.4, south), (east, north))
    section((74.7, north), (west, north))
    section((86.93, north), (82, north))
    # The last seven metres of the fence line are the masonry of the small
    # utility building at the corner. Gate leaves stand folded into the yard.
    inward = SchoolWall(s, at(82, north), at(74.7, north))
    inward.gate(0, inward.width, 0)
    front.slab("dk19base", 74.24, 74.63, 0.03, 3.06, -61.9, -81.16)
    for l,r,d,e in [(74.24,74.63,-61.9,-81.16),(65.74,74.25,-61.9,-62.19)]:
        s.solids.append([at(l,d),at(l,e),at(r,e),at(r,d),at(l,d)])
    screen = SchoolWall(s, at(74.63, -61.9), at(74.63, -81.16))
    screen.face("dk19block", 0, screen.width, 0.04, 3.11, 0.026, 4.7, 1)
    screen.face("dk19block", screen.width, 0, 0.04, 3.11, -0.413, 4.7, 1)
    front.slab("dk19base", 65.74, 74.25, 0.06, 3.06, -61.9, -62.19)
    front.face("dk19block", 65.74, 74.35, 0.04, 3.11, -61.87, 2.1, 1)
    front.slab("dkfilth", 74.19, 74.68, 3.09, 3.18, -61.91, -81.2)
    front.slab("dkfilth", 65.71, 74.54, 3.09, 3.18, -61.85, -62.25)
    front.slab("dkfilth", 74.21, 74.67, 0.09, 3.11, -81.16, -81.2)
    # Mature poplars in the rear verge, with two cut-back trunks and shoots.
    for i, x in enumerate(
        (
            -35.1,
            -29.86,
            -24.4,
            -18.55,
            -12.2,
            -5.87,
            0.66,
            6.3,
            12,
            17.45,
            22.2,
            29.36,
            35.11,
            40.6,
            46.35,
            52,
            58.8,
            65.23,
            69.65,
            73.85,
            82.75,
        )
    ):
        d = -83.44 + rng.uniform(-0.36, 0.38)
        if i in (10, 13):
            front.slab(
                "dkwood", x - 0.187, x + 0.187, 0.02, 2.64, d + 0.18, d - 0.18, "dkraw"
            )
            front.slab("dkivory", x - 0.19, x + 0.19, 0.02, 0.86, d + 0.185, d - 0.187)
            s.trees.append((*at(x + 0.19, d + 0.16), 1.69, 4))
        else:
            s.trees.append((*at(x, d), rng.uniform(9.54, 13.5), 7))
        for j in range(2):
            s.trees.append(
                (
                    *at(x + rng.uniform(-1.02, 0.76), d + 0.86 + j * 0.42),
                    rng.uniform(0.4, 1.14),
                    rng.choice((0, 1, 2, 4)),
                )
            )
    for i in range(15):
        d = 8.69 - i * 6.13 + rng.uniform(-0.48, 0.48)
        s.trees.append(
            (
                *at(-39.55 + rng.uniform(-0.22, 0.27), d),
                rng.uniform(10.35, 15.86),
                rng.choice((7, 0, 4, 5)),
            )
        )
        if i < 12:
            s.trees.append(
                (*at(95.74, d), rng.uniform(8.46, 12.97), rng.choice((0, 4, 7)))
            )
    for i in range(5):
        s.trees.append(
            (*at(-35.65 + i * 5.56, 12.6), rng.uniform(11.36, 16.3), 0 if i == 0 else 7)
        )
    for x, d in [
        (-34.36, 6.13),
        (-32.98, -12.65),
        (-31.24, -66.97),
        (-30.19, -75.54),
        (-23.66, -75.4),
        (-6.72, -70.9),
        (2.64, -74.5),
        (9.35, -69.5),
        (84.71, -22.4),
        (87.8, -39.6),
        (85.43, -55.5),
    ]:
        s.trees.append((*at(x, d), rng.uniform(9.21, 15.63), rng.choice((5, 0, 4))))
    # Pavement around the old tram bend and beneath the west-side trees.
    for i in range(11):
        x = west + 2.56 * i
        front.slab("dkfilth", x, x + 2.54, 0.015, 0.081, 15.9, 13.66)
    for i in range(36):
        d = 15.9 - 2.68 * i
        front.slab("dkfilth", -42.97, -40.95, 0.012, 0.08, d, d - 2.658)
    s.obstacles.append(
        Polygon(
            [
                at(x, d)
                for x, d in ((-43.1, 16), (96, 16), (96, -85.44), (-43.1, -85.44))
            ]
        )
    )


def _playground(front):
    """Open paved practice area, striped tubular equipment and climbing arches."""
    from src.kit import beam

    s = front.s
    blue, red, gold = "dk19bars", "dk19post", "dk19rung"

    def tube(colour, a, b, radius=0.031):
        beam(s, colour, (*front.at(*a[:2]), a[2]), (*front.at(*b[:2]), b[2]), radius)

    def arch(x, d, r, colour):
        for i in range(12):

            def point(k):
                angle = math.pi * k / 12
                return (x + r * math.cos(angle), d, 0.077 + r * 1.21 * math.sin(angle))

            tube(colour, point(i), point(i + 1))

    front.paving(-31.9, -0.1, -20.94, 4.48)
    front.paving(-31.96, -10, 4.48, 7.37)
    for center, d in ((-34.41, 5.66), (-6.68, 7.88), (-18.67, -73.6)):
        for i in range(4):
            arch(center, d - i * 0.72, 0.86, (gold, blue, red, blue)[i])
        for x in (center - 1.17, center + 1.17):
            for h in range(3):
                tube(
                    (blue, red, gold)[h],
                    (x, d + 0.94, h + 0.04),
                    (x, d + 0.94, h + 1.06),
                    0.052,
                )
        for i in range(10):
            z = 0.34 + 0.30 * i
            tube(
                (gold, red, blue)[i % 3],
                (center - 1.17, d + 0.94, z),
                (center + 1.17, d + 0.94, z),
                0.024,
            )
    for x, y in ((-28.1, 7.78), (-12.71, 7.83), (-28.46, -68.47)):
        for offset in (-0.59, 0.59):
            for p in (x, x + 4.38):
                tube(blue, (p, y + offset, 0.08), (p, y + offset, 2.11), 0.045)
            tube(gold, (x, y + offset, 2.11), (x + 4.38, y + offset, 2.11))
        for k in range(10):
            p = x + 0.42 * k + 0.31
            tube(
                red if k % 2 else gold, (p, y - 0.59, 2.11), (p, y + 0.59, 2.11), 0.025
            )
    # A low A-frame ladder, visible behind the two-storey wing.
    for side in (-1, 1):
        for d in (-73.6, -72.05):
            tube(blue, (-11.2, d, 0.08), (-11.2, d, 2.46), 0.055)
            tube(gold, (-11.2 + side * 3.3, d, 0.08), (-11.2, d, 2.46), 0.049)
        for k in range(1, 10):
            x = -11.2 + side * k * 0.33
            tube(blue, (x, -73.6, 2.46 - k * 0.238), (x, -72.05, 2.46 - k * 0.238))
    # Slender iron uprights and a high ball stop by the street-facing court.
    for x in (-29.5, -25.4, -21.3, -17.2, -13.1):
        tube("dkmetal", (x, 8.88, 0.02), (x, 8.88, 3.37), 0.042)
    for z in (1.46, 2.87):
        tube("dkmetal", (-29.5, 8.88, z), (-13.1, 8.88, z), 0.025)
    for i in range(34):
        x = -29.47 + 0.494 * i
        front.ironwork(((x, 1.46), (x, 2.87)), 8.88, 0.009)
    for d in (-17.45, 0.97):
        for x in (-24.23, -18.17):
            tube("dkivory", (x, d, 0.06), (x, d, 2.32), 0.047)
        tube("dkivory", (-24.23, d, 2.32), (-18.17, d, 2.32), 0.045)
    for d in (-20.5, -8.44, 3.82):
        front.slab("dkivory", -30.89, -9.97, 0.073, 0.084, d, d - 0.076)
    for x in (-30.89, -9.97):
        front.slab("dkivory", x, x + 0.076, 0.073, 0.084, 3.82, -20.5)


def _hipped_roof(s, front):
    """Connected shallow ridges over the street block and its two returns."""
    eaves = [(*p, 14.0) for p in MAIN]
    ridges = [
        (*front.at(x, -y), 15.88)
        for x, y in ((5.60, 5.60), (50.35, 5.60), (50.35, 18.65), (5.60, 18.25))
    ]
    points = eaves + ridges
    for face in [
        (0, 1, 9, 8),
        (1, 2, 10, 9),
        (2, 3, 10),
        (3, 4, 9, 10),
        (4, 5, 8, 9),
        (5, 6, 11, 8),
        (6, 7, 11),
        (7, 0, 8, 11),
    ]:
        v = [(*points[i], points[i][0] / 3.5, points[i][1] / 3.5) for i in face]
        for k in range(2, len(v)):
            s.meshes["dkzinc"].append((v[0], v[k - 1], v[k]))
    for x in (10.2, 25.22, 43.5):
        front.slab("dk19brick", x - 0.45, x + 0.45, 15.11, 16.42, -4.94, -5.94)
        front.slab("dkraw", x - 0.62, x + 0.62, 16.42, 16.57, -4.86, -6.02)


def _sports_court(scene):
    # OSM 1450783020. A faded play surface with a plain pair of backboards.
    points = [
        (1384.32, 387.67),
        (1371.13, 427.82),
        (1351.14, 421.29),
        (1364.32, 381.14),
    ]
    p = orient_polygons(Polygon(points))
    scene.lid(p, 0.075, "dkcourt", 5.2)
    scene.obstacles.append(p)
    edge = Facade(scene, points[3], points[0])
    for x in (3.0, 17.98):
        edge.face("dkivory", x, x + 0.1, 0.1, 0.12, -7)
        edge.slab("dkbalc", x, x + 0.095, 0.083, 0.094, -7, -35)
    for y in (7, 21, 35):
        edge.slab("dkbalc", 3.0, 18.0, 0.083, 0.094, -y, -y - 0.095)
    for y in (5.9, 36.1):
        edge.slab("dkmetal", 10.4, 10.57, 0.08, 3.6, -y, -y - 0.18)
        edge.slab("dkivory", 9.58, 11.41, 2.75, 3.95, -y - 0.03, -y - 0.16)
        offset = -y - 0.2 if y < 20 else -y + 0.07
        edge.slab("dkred", 10.19, 10.81, 3.01, 3.09, offset + 0.13, offset - 0.13)


def custom_school19(scene, b, poly):
    """Replace only School 19. The caller retains its original collision outline."""
    if b["id"] != 324345385:
        return False
    scene.volumes.append((b["id"], 4, 14))
    front = SchoolWall(scene, MAIN[0], MAIN[1])
    for i, (a, c) in enumerate(pairwise(MAIN + [MAIN[0]])):
        wall = SchoolWall(scene, a, c)
        wall.render(14, 4, i * 3, i == 0, "west" if i == 7 else None)
    _hipped_roof(scene, front)
    for i, (floors, height, points) in enumerate(ANNEXES):
        p = orient_polygons(Polygon(points))
        scene.lid(p, height, "dkroof")
        for a, c in pairwise(p.exterior.coords):
            rear = a[1] > 440 and c[1] > 440 and math.dist(a, c) > 21
            detail = ("rear" if i == 3 else "gym") if rear else None
            SchoolWall(scene, a, c).render(height, floors, 9 + i, detail=detail)
    front.front_yard()
    front.courtyard()
    _perimeter(front)
    _playground(front)
    _sports_court(scene)
    return True
