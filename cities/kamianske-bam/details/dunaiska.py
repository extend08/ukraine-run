"""Dunaiska 45, 41-A and the through passage, in projected OSM metres.

The road under 45 is way 368821788, its overhead structure way 379073290.
Entrances are positioned from OSM nodes 7693167205–13 and 3310841661.
The twin lift penthouses are OSM ways 379075396 and 379075397.
Ornament, masonry, balcony treatments and the low parapet are interpretations
of the supplied street views. No photographic pixels are used as textures.
"""

from itertools import pairwise
from math import cos, dist, pi, sin, tau
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from shapely import LineString, Polygon, orient_polygons

from src.frontage import Elevation
from .school import Facade

D45 = 44280543
TOWERS = {44280548, 324333739}
LINKS = {379075882, 379075883}
# Clockwise order looking down the street from the towers. Both faces are
# directed with their outward normals to the right, as in the shared scene.
FRONT = ((1837.50, 405.85), (1897.46, 202.23))
REAR = ((1905.67, 218.10), (1849.36, 409.32))
CROSS = ((1852.37, 287.75), (1870.77, 292.89), (1882.65, 296.24), (1891.45, 299.13))
OPENING = ((114.54, 121.02), (78.32, 84.80))
CAPS = {
    44280548: [
        (1864.60, 467.09),
        (1850.74, 462.90),
        (1848.72, 469.55),
        (1862.57, 473.74),
    ],
    324333739: [
        (1874.87, 450.53),
        (1888.71, 454.72),
        (1890.77, 447.99),
        (1876.92, 443.79),
    ],
}


def dunaiska_textures():
    """Seamless pale brick, relief brickwork, concrete and peeling paint."""
    random = Random(1976)
    rng = np.random.default_rng(1976)

    def finish(im, sigma):
        arr = np.array(im, dtype=float)
        arr += rng.normal(0, sigma, (*arr.shape[:2], 1))
        return Image.fromarray(np.uint8(arr.clip(0, 255)))

    def bricks(w, h, motif):
        im = Image.new("RGB", (w, h), "#86837b")
        d = ImageDraw.Draw(im)
        for j in range(h // 8):
            for i in range(-1, w // 32 + 1):
                x = i * 32 + 16 * (j % 2)
                y = j * 8
                tone = random.randrange(-12, 12)
                # Grey sand-lime brick, a little yellow where it is newer.
                warm = random.choice((0, 0, 0, 3, 6))
                fill = (183 + tone + warm, 180 + tone + warm // 2, 172 + tone - warm)
                d.rectangle((x, y, x + 30, y + 6), fill=fill)
                d.line((x + 1, y, x + 29, y), fill=(196 + tone, 193 + tone, 185 + tone))
                if motif:
                    # Six complete woven diamonds and a half-diamond at the base.
                    dx = abs(x + 15 - w / 2) / (w / 2)
                    dy = abs((j % 40) - 20) / 20
                    r = dx + dy
                    if (
                        1.10 < r < 1.99
                        or 0.02 < r < 0.18
                        or 0.28 < r < 0.47
                        or 0.56 < r < 0.77
                    ):
                        # Retain the relief shadows when the brickwork is
                        # minified to a few dozen pixels across the street.
                        d.rectangle((x, y, x + 30, y + 7), fill="#5c5750")
                        d.rectangle((x + 2, y, x + 30, y + 2), fill="#cfcac0")
        return finish(im, 6)

    panel = bricks(512, 2048, True)
    stone = Image.new("RGB", (1024, 128), "#796f64")
    d = ImageDraw.Draw(stone)
    for row in range(3):
        x = -random.randint(1, 110)
        while x < 1024:
            w = random.randrange(65, 159)
            y = row * 42
            v = random.randint(-21, 20)
            d.rectangle((x, y + 2, x + w - 3, y + 39), fill=(142 + v, 134 + v, 118 + v))
            d.line((x, y + 3, x + w - 4, y + 3), fill="#c2baaa", width=3)
            d.line((x, y + 40, x + w - 4, y + 40), fill="#665c53", width=3)
            x += w
    green = Image.new("RGB", (512, 128), "#325144")
    for paint in (stone, green):
        d = ImageDraw.Draw(paint)
        for _ in range(430):
            x = random.randrange(paint.width)
            y = random.randrange(128)
            if paint is stone:
                if y > 77:
                    continue
                c = random.choice(["#4d7b79", "#76a7a6", "#7d9390", "#93a9a3"])
            else:
                c = random.choice(["#63786b", "#6a7466", "#263d32", "#364538"])
            d.ellipse(
                (x, y, x + random.randint(2, 21), y + random.randint(1, 12)), fill=c
            )
    return {
        "dk45sand": bricks(512, 512, False),
        "dk45weave": panel,
        "dk45low": finish(stone, 19),
        "dk45green": finish(green, 9),
    }


def _parapet(g):
    # Keep the actual drive and paths to entrances 7 and 8 free.
    edge = Facade(g, *REAR)
    return Facade(g, edge.at(99.0, 4.28), edge.at(117.15, 4.28))


def dunaiska_footprints(b, p):
    """Return true ground solids, without blocking the open lane under 45."""
    key = b["id"]
    if key == D45:
        front = Facade(None, *FRONT)
        # Extend the cut well beyond the two facades. The 45 cm extra width
        # in the depth direction prevents tiny shards at OSM rounding seams.
        a, c = OPENING[0]
        void = Polygon(
            [
                front.at(a, 0.45),
                front.at(a, -12.85),
                front.at(c, -12.85),
                front.at(c, 0.45),
            ]
        )
        parts = orient_polygons(p.difference(void))
        return [q for q in parts.geoms if q.area > 1]
    if key == -100:
        edge = _parapet(None)
        return [
            Polygon(
                [
                    edge.at(0, 0.25),
                    edge.at(edge.width, 0.25),
                    edge.at(edge.width, -0.25),
                    edge.at(0, -0.25),
                ]
            )
        ]
    return [p]


class StreetWall(Elevation):
    """A measured wall, using the project's glazing, entry and balcony atlas."""

    def __init__(self, g, a, b, key, floors, height):
        edge = Facade(g, a, b)
        super().__init__(g, edge.at, edge.width, key, height, floors, None)
        self.edge = edge

    def envelope(self, arch=None):
        spans = [(0, self.L)] if not arch else [(0, arch[0]), (arch[1], self.L)]
        if arch:
            self.flat("dk45sand", *arch, 6, self.H, 0, 4.18)
        for lo, hi in spans:
            self.flat("dk45sand", lo, hi, 0, self.H, 0, 4.18)
            self.flat(
                "dk45green" if self.key == D45 else "dkfilth",
                lo,
                hi,
                0,
                0.84,
                0.033,
                3.7,
            )
            self.flat("dkcon", lo, hi, 0.81, 0.89, 0.052)
        self.flat("dkmetal", 0, self.L, self.H - 0.14, self.H, 0.081)
        self.flat("dkcon", 0, self.L, self.H - 0.26, self.H - 0.14, 0.039)

    def ornament(self):
        # White-on-white relief, shifted to the left as seen from the lane.
        self.envelope()
        a, b = 0.096 * self.L, 0.525 * self.L
        self.flat("dk45weave", a, b, 1.15, self.H - 2.14, 0.080)
        for x in (a, b):
            self.block(
                "dk45sand", x - 0.065, x + 0.065, 1.07, self.H - 2.02, 0.17, 0.02
            )
        for z in (1.085, self.H - 2.16):
            self.block("dk45sand", a, b, z, z + 0.13, 0.17, 0.02)
        self.flat("dkraw", 0, self.L, 0.03, 0.88, 0.083, 2.0)
        self.flat("dk45", self.L - 3.69, self.L - 0.62, 2.65, 3.25, 0.124)

    def dish(self, x, z):
        # Satellite dish on a short iron bracket.
        self.block("dkmetal", x - 0.03, x + 0.03, z - 0.13, z + 0.11, 1.43, 0.94)
        center = (*self.at(x, 1.42), z, 0.5, 0.5)

        def p(t):
            return (
                *self.at(x + 0.33 * cos(t), 1.58 - 0.13 * sin(t)),
                z + 0.36 * sin(t),
                0.5 + 0.4 * cos(t),
                0.5 + 0.4 * sin(t),
            )

        for j in range(9):
            a, b = p(j * tau / 9), p((j + 1) * tau / 9)
            self.g.meshes["dkbalc"].append((center, a, b))
            self.g.meshes["dkcon"].append((center, b, a))

    def home(self, entries=(), arch=None, street=False):
        self.envelope(arch)
        # Paired long balconies alternate with two-window bays. Passage
        # framing takes priority over the lower two floors on either side.
        rise = 3.14
        runs = [(0, self.L)]
        if arch:
            runs = [(0, arch[0] - 1.10), (arch[1] + 1.10, self.L)]
            a, b = arch
            for l, r in ((a - 1.1, a), (b, b + 1.1)):
                self.flat("dkbroken", l, r, 0.05, 6.3, 0.117, 2.2)
                self.flat("dkbase", l, r, 0.03, 0.45, 0.123, 1)
            self.flat("dkfilth", a - 1.09, b + 1.09, 6, 6.29, 0.102, 2.6)
            for floor in range(2, 9):
                self.balcony((a + b) / 2, b - a + 0.40, rise * floor, rise)
            self.block("dkraw", a - 0.29, b + 0.29, 28.24, 28.45, 1.13)
            self.dish(b - 0.52, 22.75)
            if street:
                # Window grille and a low claret panel beside the opening.
                self.flat("dkrust", b + 1.1, b + 4.52, 0.21, 0.90, 0.086)
                self.window(b + 2.82, 0.96, 3.02, 1.92, 12, 0.15)
                for i in range(12):
                    t = b + 1.37 + i * 0.263
                    self.flat("dkmetal", t, t + 0.04, 0.97, 2.86, 0.20)
                self.flat("dkmetal", b + 1.31, b + 4.32, 2.18, 2.23, 0.21)
        for l, r in runs:
            if r - l < 2:
                continue
            count = max(1, round((r - l) / 3.43))
            w = (r - l) / count
            for col in range(count):
                x = l + (col + 0.5) * w
                access = next((k for k in entries if abs(k - x) < w * 0.49), None)
                balcony = col % 7 in (0, 1, 5) if street else col % 7 in (0, 6)
                if any(abs(k - x) < w * 0.98 for k in entries):
                    balcony = False
                for i in range(9):
                    z = i * rise
                    if street and arch and i == 0 and 0 < x - arch[1] < 4.4:
                        continue
                    if i == 0 and any(abs(k - x) < 2.84 for k in entries):
                        continue
                    if i and balcony:
                        self.balcony(x, w - 0.14, z, rise)
                        if i == 8:
                            self.block(
                                "dkraw", x - w / 2, x + w / 2, 28.22, 28.38, 1.2
                            )
                        if self.rng.random() < 0.064:
                            self.dish(x + 0.42, z + 0.74)
                    else:
                        if access is not None and i:
                            self.window(x, z + 1.35, 1.34, 1.04, 0)
                        else:
                            if self.rng.random() < 0.044:
                                self.flat(
                                    "dkeroded",
                                    x - 0.48 * w,
                                    x + 0.48 * w,
                                    z + 0.12,
                                    z + rise + 0.02,
                                    0.025,
                                )
                            self.window(x, z + 1.0, min(1.79, w * 0.74), 1.59)
                            if i > 0 and self.rng.random() < 0.077:
                                self.aircon(x + 0.34, z + 0.20)
                if col % 7 == 3:
                    self.block(
                        "dkzinc", x + w * 0.43, x + w * 0.47, 0.33, 29.84, 0.16, 0.023
                    )
        # The low attic shows as a row of square vents under the coping.
        self.vents(28.86)
        for n, x in enumerate(entries):
            self.entry(x)
            if n % 3 == 0:
                self.flat("dk45", x - 1.42, x + 1.42, 3.31, 3.86, 0.161)
        if street and self.L > 200:
            self.flat("dk45", 87.21, 90.91, 3.23, 3.95, 1.14)
            self.block("dkmetal", 87.1, 91, 3.20, 3.99, 1.123, 0.97)
            self.flat("dk45", arch[0] - 4.48, arch[0] - 0.92, 3.18, 3.90, 0.148)

    def tower(self, key):
        self.envelope()
        if self.L < 7.1:
            return
        width = self.L
        rise = 3.08
        # One stack of open stair galleries, flanked by long glazed loggias
        # and vertical brick fins. The far end retains a flat blank margin.
        if width >= 25:
            left, right = width * 0.17, width * 0.80
            bay = (right - left) / 3
            for i in range(1, 14):
                z = i * rise
                for j in (0, 2):
                    x = left + bay * (j + 0.5)
                    self.loggia(x, bay - 0.18, z, rise, True)
                    if self.rng.random() < 0.135:
                        self.dish(x + 1.4, z + 0.63)
                lo = left + bay
                hi = left + 2 * bay
                self.flat("dkbase", lo, hi, z, z + rise, 0.083)
                self.window((lo + hi) * 0.5, z + 0.74, bay * 0.57, 1.74, 5, 0.149)
                self.block("dkraw", lo, hi, z - 0.08, z + 0.12, 0.97, 0.11)
                self.flat("dkcon", lo, hi, z + 0.12, z + 1.05, 0.92)
                self.flat("dkstone", lo, hi, z + 1.03, z + 1.15, 0.97)
            for i in range(4):
                x = left + i * bay
                self.block("dk45sand", x - 0.135, x + 0.135, 2.9, 44.17, 1.05, 0.036)
                self.flat("dkcon", x - 0.06, x + 0.06, 3.08, 44.12, 1.063)
            self.block("dkraw", left - 0.17, right + 0.17, 43.08, 43.33, 1.13)
            for x in (width * 0.09, width * 0.876):
                for i in range(14):
                    self.window(x, i * rise + 0.94, 1.91, 1.53)
            for j in range(3):
                x = left + (j + 0.5) * bay
                self.window(x, 0.93, bay * 0.68, 1.58, 12)
                self.flat("dkmetal", x - 0.41, x + 0.41, 43.78, 44.28, 0.082)
        else:
            # Short brick ends have one large loggia and a line of windows.
            for i in range(14):
                z = i * rise
                if i:
                    self.loggia(width * 0.72, width * 0.42, z, rise, True)
                self.window(width * 0.37, z + 1.0, 1.83, 1.54)
            self.block("dkraw", width * 0.50, width * 0.94, 43.08, 43.36, 1.01)


def _portal(g):
    # The arch is a rectangular six-metre-high passage in the slab. Physical
    # footprints were cut earlier. Both jamb faces and the soffit face inward.
    f, r = Facade(g, *FRONT), Facade(g, *REAR)
    fl, fr = (f.at(x) for x in OPENING[0])
    rr, rl = (r.at(x) for x in OPENING[1])
    g.wall("dkbroken", fl, rl, 0.69, 6, 4.6, 2.3)
    g.wall("dkbroken", rr, fr, 0.69, 6, 4.6, 2.3)
    g.wall("dkbase", fl, rl, 0, 0.69, 4.6, 0.27)
    g.wall("dkbase", rr, fr, 0, 0.69, 4.6, 0.27)
    g.quad("dkfilth", rl + (6,), rr + (6,), fr + (6,), fl + (6,), 2.5, 4.7)
    for dist_in in (1.7, 6.17, 10.65):
        f.slab("dkbase", 114.5, 121.06, 5.78, 6, -dist_in, -dist_in - 0.24)
        f.slab("dklamp", 117.02, 118.53, 5.73, 5.80, -dist_in, -dist_in - 0.17)
    for s in (-1, 1):
        x = 117.77 + s * 2.72
        f.slab("dkzinc", x - 0.07, x + 0.07, 5.59, 5.83, 0.15, -12.49)
    # Imported centreline normally supplies the lane. Its shoulders in the
    # underpass taper towards the concrete wall, on both sides of the drive.
    route = LineString(CROSS)
    g.ground["dkroad"].append(route.buffer(2.55, cap_style="flat"))
    g.obstacles.append(route.buffer(4.51))
    # Uneven two-layer canopy on either side of the arch. Keep the drive
    # open, even where the lower shrubs follow the curve of the pavement.
    for loc, d, h, c in (
        (111.94, 6.82, 13.8, 5),
        (113.39, 10.91, 8.4, 0),
        (109.11, 11.46, 14.9, 5),
        (106.93, 5.63, 10.8, 0),
        (124.31, 5.55, 14.1, 5),
        (122.93, 9.24, 10.2, 0),
        (128.08, 11.7, 13.35, 0),
        (131.65, 6.06, 14.4, 5),
        (126.25, 8.65, 6.77, 2),
        (108.19, 8.14, 6.3, 5),
    ):
        g.trees.append((*f.at(loc, d), h, c))
    rng = Random(1945)
    for start, count in [(104, 10), (121.99, 12)]:
        for i in range(count):
            s = start + i * rng.uniform(0.90, 0.99)
            d = 11.45 + rng.uniform(-0.81, 0.71)
            g.trees.append(
                (*f.at(s, d), rng.uniform(0.57, 1.44), rng.choice((0, 1, 4)))
            )
    for loc in (108, 111.16, 127.35, 131.7):
        _clump(g, rng, *f.at(loc, 7.8), 3, 1.55, 2.6)
    for x, y, h, c in (
        (1900.16, 300.66, 13, 5),
        (1904.0, 304.77, 11.4, 1),
        (1897.55, 305.29, 9.3, 0),
        (1903.76, 296.08, 6.48, 4),
    ):
        g.trees.append((x, y, h, c))


def _clump(g, rng, x, y, count, low, high):
    """A little thicket with a higher centre and broken, uneven edges."""
    for n in range(count):
        theta = n * 2.4 + rng.uniform(-0.35, 0.35)
        radius = 0.57 * (n**0.5)
        h = high if not n else rng.uniform(low, high)
        g.trees.append(
            (
                x + radius * cos(theta),
                y + radius * sin(theta),
                h,
                rng.choice((0, 1, 2, 4, 5)),
            )
        )


def _courtyard(g):
    rng = Random(1445)
    # On the gable side, mature broad crowns sweep down the street. The
    # lower hedge below the ornament stays clear of its upper five diamonds.
    for x, y, h, c in (
        (1832.67, 403.56, 15.46, 5),
        (1827.39, 404.67, 13.10, 0),
        (1824.38, 400.11, 10.60, 5),
        (1831.45, 398.1, 11.27, 0),
        (1836.33, 409.18, 6.7, 5),
        (1830.91, 409.91, 7.41, 0),
        (1827.87, 392.25, 13.66, 0),
        (1832.02, 388.6, 9.81, 1),
        (1823.44, 444.7, 9.27, 0),
        (1826.50, 450.85, 8.61, 1),
        (1845.21, 441.9, 6.9, 0),
        (1840.34, 448.6, 12.3, 5),
        # Poplars on the verge across the lane screen the long courtyard.
        (1864.16, 425.94, 18.36, 4),
        (1868.72, 427.62, 21.23, 1),
        (1872.49, 430.66, 16.68, 4),
        (1874.01, 426.84, 18.83, 4),
        (1863.19, 431.27, 8.9, 0),
        (1869.16, 431.8, 9.37, 5),
        (1863.58, 413.95, 16.13, 1),
        (1868.83, 414.93, 20.62, 4),
        (1873.26, 415.86, 18.91, 4),
        (1878.19, 417.65, 17.75, 1),
        (1882.60, 418.53, 22.75, 4),
        (1887.35, 420.03, 20.4, 1),
        (1891.78, 421.33, 17.13, 4),
        (1895.18, 421.65, 19.35, 4),
        (1898.34, 421.31, 21.41, 1),
        (1903.08, 424.11, 17.26, 4),
        (1865.55, 409.17, 10.75, 5),
        (1872.77, 409.91, 8.5, 0),
        (1883.49, 413.44, 14.36, 5),
        (1893.41, 413.7, 9.44, 0),
        (1901.47, 417.2, 11.58, 5),
        (1853.72, 411.44, 11.14, 0),
    ):
        g.trees.append((x, y, h, c))
    for x, y, n, h in (
        (1819.66, 420.25, 5, 1.33),
        (1821.16, 419.75, 4, 1.75),
        (1822.82, 420.13, 4, 2.25),
        (1824.76, 419.98, 4, 1.07),
        (1819.43, 426.32, 4, 1.08),
        (1819.36, 429, 6, 1.38),
        (1820.36, 431.02, 5, 2.0),
        (1827.28, 431.6, 3, 1.24),
        (1839.74, 409.44, 5, 2.02),
        (1842.46, 411.23, 4, 1.32),
        (1845.65, 411.92, 5, 1.85),
        (1848.17, 412.33, 4, 1.41),
        (1836.08, 410.95, 6, 1.96),
        (1833.58, 409.76, 6, 2.48),
        (1828.8, 408.43, 7, 2.5),
        (1826.31, 408.01, 5, 1.68),
        (1824.58, 403.68, 6, 1.94),
        (1825.16, 399.74, 4, 1.46),
        (1844.23, 425.45, 4, 1.16),
        (1847.61, 439.66, 5, 1.58),
        (1868.35, 413.42, 4, 1.54),
        (1873.14, 414.61, 3, 2.18),
    ):
        _clump(g, rng, x, y, n, 0.64, h)


def _gable(w):
    """The east end of the wing: blind brick, one downpipe, tiled plinth."""
    w.envelope()
    w.flat("dk45green", 0, w.L, 0, 1.32, 0.036, 2.6)
    w.flat("dkcon", 0, w.L, 1.30, 1.38, 0.05)
    w.block("dkzinc", w.L * 0.62 - 0.06, w.L * 0.62 + 0.06, 0.25, 29.7, 0.17, 0.04)
    for z in (3.1, 9.4, 15.7, 22, 28.3):
        w.flat("dkmetal", w.L * 0.62 - 0.1, w.L * 0.62 + 0.1, z, z + 0.06, 0.18)
    w.flat("dkfilth", w.L * 0.55, w.L * 0.7, 0.3, 29.5, 0.012)
    w.flat("dkads2", w.L * 0.18, w.L * 0.18 + 0.7, 1.45, 2.4, 0.02)


# The covered row on the lane in front of No. 45: slender plastered posts,
# heavy beams and a scalloped roof of big-wave sheeting, the stalls behind
# shut with welded bar grilles. Placed from the 2010 street panoramas.
PAVILION = (81.0, 106.0)


def _pavilion(g):
    f = Facade(g, *FRONT)
    s0, s1 = PAVILION
    front, back, grille = 11.8, 7.4, 10.3
    rng = Random(4545)
    g.ground["dkpave"].append(
        Polygon([f.at(s0 - 1.5, 15.4), f.at(s1 + 1.5, 15.4), f.at(s1 + 1.5, 6.2), f.at(s0 - 1.5, 6.2)])
    )
    g.obstacles.append(
        Polygon([f.at(s0 - 1, front + 0.9), f.at(s1 + 1, front + 0.9), f.at(s1 + 1, back - 0.6), f.at(s0 - 1, back - 0.6)])
    )
    posts = [s0 + (s1 - s0) * k / 7 for k in range(8)]
    for s in posts:
        for d in (front, back):
            f.slab("dkcream", s - 0.16, s + 0.16, 0, 2.72, d + 0.16, d - 0.16)
            g.solids.append([f.at(s - 0.17, d + 0.17), f.at(s + 0.17, d + 0.17), f.at(s + 0.17, d - 0.17), f.at(s - 0.17, d - 0.17)])
            # Peeling paint and paper notices up to head height.
            f.face("dkflaked", s - 0.165, s + 0.165, 0.05, rng.uniform(0.6, 1.4), d + 0.165)
            f.face("dkads" + str(rng.randrange(3)), s - 0.15, s + 0.15, 1.15, 1.75, d + 0.17)
        # Transverse beam on the pair of posts, overhanging the front.
        f.slab("dkcon", s - 0.17, s + 0.17, 2.72, 3.08, front + 0.95, back - 0.5, "dkcon")
    for d in (front, back):
        f.slab("dkcon", s0 - 0.6, s1 + 0.6, 2.72, 3.02, d + 0.18, d - 0.18, "dkcon")
    # Scalloped roof: each sheet humps up between ridges, 1.56 m apart.
    n = int(round((s1 - s0 + 1.2) / 1.56))
    pitch = (s1 - s0 + 1.2) / n
    for k in range(n):
        a = s0 - 0.6 + k * pitch
        steps = 6
        for j in range(steps):
            t0, t1 = j / steps, (j + 1) / steps
            z0 = 3.08 + 0.26 * sin(pi * t0) ** 0.7
            z1 = 3.08 + 0.26 * sin(pi * t1) ** 0.7
            x0, x1 = a + pitch * t0, a + pitch * t1
            dz = 0.22  # falls towards the lane
            p = [(*f.at(x0, front + 1.05), z0 - dz), (*f.at(x1, front + 1.05), z1 - dz),
                 (*f.at(x1, back - 0.7), z1), (*f.at(x0, back - 0.7), z0)]
            g.quad("dkcon", *p, 1, 2)
            g.quad("dkeroded", *p[::-1], 1, 2)
            # The scalloped front edge.
            g.quad("dkfilth", (*f.at(x0, front + 1.05), z0 - dz - 0.05), (*f.at(x1, front + 1.05), z1 - dz - 0.05),
                   (*f.at(x1, front + 1.05), z1 - dz), (*f.at(x0, front + 1.05), z0 - dz))
    # Bar grilles shut the stalls, with a back wall of plywood and brick.
    for k in range(7):
        a, b = posts[k] + 0.2, posts[k + 1] - 0.2
        f.face("dkmetal", a, b, 2.55, 2.62, grille)
        f.face("dkmetal", a, b, 0.1, 0.17, grille)
        bars = int((b - a) / 0.13)
        for j in range(bars + 1):
            s = a + (b - a) * j / bars
            f.face("dkmetal", s - 0.012, s + 0.012, 0.1, 2.62, grille)
            f.face("dkmetal", s + 0.012, s - 0.012, 0.1, 2.62, grille - 0.02)
        f.face(rng.choice(["dkwood", "dkfaded", "dkdark", "dkwood"]), a, b, 0.05, 2.7, back + 0.2)
        g.solids.append([f.at(a, grille + 0.05), f.at(b, grille + 0.05), f.at(b, grille - 0.05), f.at(a, grille - 0.05)])
        if rng.random() < 0.5:
            f.face("dkads" + str(rng.randrange(3)), a + 0.4, a + 1.0, 1.0, 1.8, grille + 0.03)
    for s in (s0, s1):
        f.slab("dkraw", s - 0.1, s + 0.1, 0, 2.7, grille + 0.05, back - 0.1)
    for _ in range(9):
        s = rng.uniform(s0, s1)
        g.trees.append((*f.at(s, rng.uniform(back - 0.4, back + 0.3)), rng.uniform(0.6, 1.5), rng.choice((0, 4, 5))))


def _block45(g, p):
    g.lid(p, 30, "dkroof")

    def wall(a, b):
        return StreetWall(g, a, b, D45, 9, 30)

    wall(*FRONT).home(arch=OPENING[0], street=True)
    wall(*REAR).home(
        entries=(2.1, 23.06, 45.70, 68.53, 96.85, 119.45, 143.83, 166.43, 188.82),
        arch=OPENING[1],
    )
    wall(REAR[1], FRONT[0]).ornament()
    wall(FRONT[1], (1959.19, 220.30)).home(street=True)
    _gable(wall((1959.19, 220.30), (1955.54, 232.70)))
    wall((1955.54, 232.70), REAR[0]).home(entries=(9.12, 31.12))
    _portal(g)
    _courtyard(g)
    _pavilion(g)
    front = Facade(g, *FRONT)
    for x in (10.54, 32.93, 55.53, 79.91, 102.52, 130.83, 153.66, 176.30, 199.3):
        front.slab("dkraw", x - 2.28, x + 2.28, 30, 31.12, -4.40, -8.3, "dkzinc")
        front.slab("dkmetal", x - 2.36, x + 2.36, 31.12, 31.27, -4.32, -8.38)
    # Preserve the oblique sightline from the intersection to the white gable.
    g.obstacles.append(
        Polygon([(1808, 417), (1811, 437), (1849, 424), (1850, 405), (1831, 402)])
    )
    for s, d, h, c in [
        (9, 9.6, 9.8, 4),
        (25, 6, 9.4, 1),
        (42, 6.6, 11, 0),
        (81, 5.7, 9.5, 4),
        (96, 5.8, 11, 1),
        (107.5, 4.6, 10.1, 0),
    ]:
        g.trees.append((*front.at(s, d), h, c))


def _low_wall(g):
    edge = _parapet(g)
    edge.face("dk45low", 0, edge.width, 0.02, 0.48, 0.25, 4, 1)
    edge.face("dk45low", edge.width, 0, 0.02, 0.48, -0.25, 4, 1)
    for x in (0, edge.width):
        first, last = (0.25, -0.25) if x else (-0.25, 0.25)
        g.wall("dk45low", edge.at(x, first), edge.at(x, last), 0.01, 0.48, 0.12, 1)
    rng = Random(4519)
    for i in range(16):
        x = i * edge.width / 16
        z = 0.535 + rng.uniform(-0.016, 0.018)
        edge.slab(
            "dkfilth",
            x + 0.007,
            x + edge.width / 16 - 0.007,
            0.47,
            z,
            0.285,
            -0.285,
            "dkraw",
        )
    g.obstacles.append(
        Polygon(
            [
                edge.at(-2, -3.6),
                edge.at(edge.width + 2, -3.6),
                edge.at(edge.width + 2, 5),
                edge.at(-2, 5),
            ]
        )
    )
    # Cracked pavement next to the wall, then a thin verge before the road.
    for i in range(9):
        x = i * edge.width / 9
        g.quad(
            "dkfilth",
            (*edge.at(x + 0.02, 2.13), 0.06),
            (*edge.at(x + edge.width / 9 - 0.02, 2.13), 0.06),
            (*edge.at(x + edge.width / 9 - 0.02, 0.26), 0.06),
            (*edge.at(x + 0.02, 0.26), 0.06),
        )
    for s, d, h, c in (
        (1.09, -1.44, 7.36, 0),
        (5.04, -1.91, 10.38, 5),
        (10.86, -1.66, 9.1, 0),
        (14.16, -2.34, 10.67, 5),
        (17.78, -1.27, 6.46, 0),
        (24.99, -2.15, 12.7, 4),
        (30.16, -0.79, 8.16, 0),
        (35.13, -1.52, 10.32, 5),
        (39.46, -0.57, 7.65, 0),
    ):
        g.trees.append((*edge.at(s, d), h, c))
    for s, h in (
        (0.54, 1.22),
        (2.17, 2.26),
        (5.44, 1.47),
        (9.81, 1.23),
        (15.42, 1.62),
        (17.4, 1.27),
        (24.21, 2.36),
        (26, 1.71),
        (39.8, 2.06),
    ):
        _clump(g, rng, *edge.at(s, -1.79), 4, 0.7, h)
    # Light and a low-slung service line on the grass strip behind No. 45.
    pole = edge.at(edge.width - 0.7, 1.98)
    g.poles.append((*pole, -1.285, "lamp"))

    def cable(t):
        return (
            *edge.at(-3 + t * (edge.width + 2.3), -4.3 + t * 6.28),
            5.76 - 2.1 * t * (1 - t),
        )

    for i in range(7):
        p, q = cable(i / 7), cable((i + 1) / 7)
        face = (p, q, (*q[:2], q[2] + 0.03), (*p[:2], p[2] + 0.03))
        g.quad("dkmetal", *face)
        g.quad("dkmetal", *face[::-1])


def custom_dunaiska(g, b, p):
    """Handle custom solids before generic footprint insertion in Scene."""
    key = b["id"]
    if key not in TOWERS | LINKS | {D45, -100}:
        return False
    g.footprints.extend(dunaiska_footprints(b, p))
    if key == -100:
        _low_wall(g)
        return True
    if key == D45:
        g.volumes.append((key, 9, 30))
        _block45(g, p)
        return True
    if key in LINKS:
        g.volumes.append((key, 1, 3.71))
        g.lid(p, 3.71, "dkroof")
        for a, c in pairwise(p.exterior.coords):
            wall = StreetWall(g, a, c, key, 1, 3.71)
            wall.flat("dkfilth", 0, wall.L, 0, 3.71, 0, 2.1)
            if dist(a, c) > 6 and (
                (key == 379075883 and c[1] < a[1]) or (key == 379075882 and c[1] > a[1])
            ):
                wall.entry(wall.L * 0.5)
                wall.flat(
                    "dk14", wall.L * 0.5 - 1.78, wall.L * 0.5 + 1.78, 3.05, 3.68, 0.33
                )
        return True
    g.volumes.append((key, 14, 45))
    g.lid(p, 45, "dkroof")
    for a, c in pairwise(p.exterior.coords):
        StreetWall(g, a, c, key, 14, 45).tower(key)
    cap = orient_polygons(Polygon(CAPS[key]))
    g.lid(cap, 48, "dkzinc")
    for a, c in pairwise(cap.exterior.coords):
        g.wall("dk45sand", a, c, 45, 48, dist(a, c) / 4.18, 0.72)
    return True
