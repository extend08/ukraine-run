"""School No. 42, Dunaiska 51 (now Gymnasium 17).

Dimensions and way identifiers from the same OpenStreetMap extract as district.py.
The main school is a multipolygon. Its two untagged member ways are skipped by
the ordinary building importer. Four simple strips leave the inner court open
in both the NWN walkmesh and browser polygon collision tests.

Plan: https://www.openstreetmap.org/relation/4519875
Campus: https://www.openstreetmap.org/way/232124352
Entrance and schoolyard photo references: https://www.gymnasium17.pp.ua/про-гімназію/історія-закладу
The original school photos are monochrome. Blue-grey concrete and white brick
follow OSM tags. The painted courtyard artwork is an original interpretation.
"""

import itertools
from math import dist
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from shapely import Polygon, orient_polygons

# OSM ways 324333732 (outer) and 324333731 (inner) projected to local metres.
OUTER = [(1925.41, 512.05), (1967.61, 524.48), (1955.30, 565.98), (1913.11, 553.55)]
INNER = [(1933.92, 528.52), (1951.32, 533.64), (1946.19, 550.96), (1928.78, 545.83)]
MAIN = 4519875
PARTS = (MAIN, -4201, -4202, -4203)
FRONT = ((1946.41, 563.37), (1922.55, 556.33))
BLOCKS = {
    324333733: (2, 10, "dkmason"),  # South classroom wing
    324333734: (1, 10, "dkmason"),  # High single-volume hall
    324333735: (1, 5, "dk42panel"),  # Link to the east wing
    324333736: (2, 10, "dk42panel"),  # West wing, with two raised sections
    324333737: (2, 10, "dk42panel"),  # East wing
    331648733: (1, 10, "dkmason"),  # Enclosed bridge, 5 m clearance
    331648917: (1, 3.8, "dkraw"),  # Detached service building inside the site
}


def missing_school():
    """Simple, nonoverlapping wall footprints for the original OSM relation."""
    result = []
    for i, key in enumerate(PARTS):
        j = (i + 1) % 4
        points = [OUTER[i], OUTER[j], INNER[j], INNER[i], OUTER[i]]
        result.append(
            {
                "id": key,
                "pts": points,
                "kind": "school",
                "height": 15,
                "floors": 3,
                "name": "Школа №42",
                "address": "Дунайська вулиця 51",
            }
        )
    return result


def school_textures():
    """Produce a concrete panel, an eight-room glazing atlas and a courtyard mural."""
    rng = np.random.default_rng(4236)
    panels = np.zeros((512, 512, 3), dtype=float) + [187, 204, 206]
    panels += rng.normal(0, 4.0, (512, 512, 1))
    grain = rng.normal(0, 4.0, (1, 512, 1))
    panels += grain * np.linspace(1, 0, 512)[:, None, None]
    panels[:, :3] *= 0.63
    panels[:4] *= 0.61
    panels[:, 3:6] *= 1.08
    panels[4:6] *= 1.07
    panel = Image.fromarray(np.uint8(np.clip(panels, 0, 255)))

    # Flat glass is split by a stout white centre stile and a narrow upper vent.
    atlas = Image.new("RGB", (1024, 512), "#383c3a")
    rand = Random(4242)
    for k in range(8):
        tile = Image.new("RGB", (256, 256), "#444b4e")
        d = ImageDraw.Draw(tile)
        d.rectangle((4, 4, 251, 250), fill="#ebede9")
        for left, right in [(11, 124), (132, 244)]:
            v = rand.randrange(-13, 15)
            d.rectangle((left - 2, 9, right + 2, 244), fill="#485456")
            for y in range(11, 243):
                sky = (243 - y) / 232
                d.line(
                    (left, y, right, y),
                    fill=(
                        int(33 + 48 * sky + v),
                        int(51 + 49 * sky + v),
                        int(59 + 60 * sky + v),
                    ),
                )
            for x in range(left, right, 7):
                level = rand.randint(159, 197) + (k % 3) * 14
                d.line((x, level, x, 242), fill=(27 + v, 41 + v, 42 + v), width=6)
            if (left == 11 and k in (1, 4)) or k == 6:
                for y in range(15, 162, 5):
                    d.line((left, y, right, y), fill="#bdbab0", width=4)
            if (left == 11) == (k % 3 == 0):
                d.rectangle((left - 1, 67, right + 1, 76), fill="#edece3")
                d.line((left, 76, right, 76), fill="#405462", width=2)
        atlas.paste(tile, (256 * (k % 4), 256 * (k // 4)))

    # A painted-paper motif recalls the schoolyard's 2019 art project.
    mural = Image.new("RGB", (512, 512), "#4a98aa")
    d = ImageDraw.Draw(mural)
    d.ellipse((85, 49, 362, 325), fill="#f5ca61")
    d.polygon(
        [
            (0, 302),
            (120, 275),
            (252, 380),
            (384, 299),
            (512, 282),
            (512, 512),
            (0, 512),
        ],
        fill="#337184",
    )
    d.polygon(
        [(0, 404), (135, 333), (382, 430), (512, 345), (512, 512), (0, 512)],
        fill="#28546a",
    )
    d.polygon([(52, 194), (434, 108), (175, 277)], fill="#f9f2df")
    d.polygon([(175, 277), (434, 108), (213, 310), (169, 363)], fill="#becfd2")
    d.polygon([(207, 262), (434, 108), (316, 344)], fill="#fffefa")
    return {"dk42panel": panel, "dk42glass": atlas, "dk42paint": mural}


class Facade:
    """One directed wall. Positive depth projects towards the observer."""

    def __init__(self, scene, a, b):
        self.s = scene
        self.a = a
        self.width = dist(a, b)
        self.u = (b[0] - a[0]) / self.width
        self.v = (b[1] - a[1]) / self.width

    def at(self, x, depth=0):
        return (
            self.a[0] + x * self.u + depth * self.v,
            self.a[1] + x * self.v - depth * self.u,
        )

    def face(self, mat, x0, x1, z0, z1, depth=0.0, u=1, v=1):
        self.s.wall(mat, self.at(x0, depth), self.at(x1, depth), z0, z1, u, v)

    def slab(self, mat, x0, x1, z0, z1, front, back=0, roof=None):
        pts = [
            self.at(x0, front),
            self.at(x1, front),
            self.at(x1, back),
            self.at(x0, back),
        ]
        self.s.solid(pts + [pts[0]], z0, z1, mat, roof)

    def panel(self, floors, z0, top, mat):
        n = max(1, round(self.width / 3.55))
        self.face(
            mat,
            0,
            self.width,
            z0,
            top,
            0,
            n,
            floors if mat == "dk42panel" else (top - z0) / 3.3,
        )
        self.face("dkbase", 0, self.width, z0, z0 + 0.58, 0.022, self.width / 3, 0.18)
        self.face(
            "dkcreamtiles", 0, self.width, top - 0.33, top, 0.025, self.width / 3, 0.12
        )
        self.face("dkmetal", 0, self.width, top - 0.08, top + 0.018, 0.04)

    def window(self, mid, z, width, h, variant):
        a, b = mid - width / 2, mid + width / 2
        self.face("dkmetal", a - 0.064, b + 0.064, z - 0.056, z + h + 0.066, 0.049)
        p, q = self.at(a, 0.07), self.at(b, 0.07)
        u, v = (variant % 4) / 4 + 0.001, (1 - (variant // 4) % 2) / 2 + 0.002
        corners = [
            (*p, z, u, v),
            (*q, z, u + 0.248, v),
            (*q, z + h, u + 0.248, v + 0.496),
            (*p, z + h, u, v + 0.496),
        ]
        self.s.meshes["dk42glass"].extend(
            [(corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])]
        )
        self.s.quad(
            "dkbalc",
            (*self.at(a - 0.09, 0.22), z - 0.027),
            (*self.at(b + 0.09, 0.22), z - 0.027),
            (*self.at(b + 0.09, 0.03), z),
            (*self.at(a - 0.09, 0.03), z),
        )

    def row(self, z, h, count, width, seed):
        pitch = self.width / count
        for k in range(count):
            self.window(
                (k + 0.5) * pitch, z, min(width, pitch - 0.5), h, (seed + 5 * k) % 8
            )

    def entrance(self):
        self.panel(3, 0, 15, "dk42panel")
        mid = self.width / 2
        for i in (1, 2):
            self.row(1.27 + i * 4.5, 2.46, 6, 3.22, i)
        for k in (-1, 1):
            for idx, width in ((4.84, 1.91), (6.93, 1.91), (10.35, 3.25)):
                self.window(mid + k * idx, 2.94, width, 0.75, 2)
        # Recessed vestibule, two glazed entrance leaves and wide floating canopy.
        self.face("dkbase", mid - 3.5, mid + 3.5, 1.25, 4.43, 0.065)
        for x in (mid - 1.27, mid + 1.27):
            self.face("dkwood", x - 0.85, x + 0.85, 1.29, 4.27, 0.117)
            self.face("dkdark", x - 0.71, x + 0.71, 1.82, 3.61, 0.13)
            self.face("dksky", x - 0.61, x + 0.61, 2.33, 3.52, 0.14)
            self.face("dkivory", x - 0.66, x + 0.66, 3.79, 4.07, 0.143)
            self.slab("dkbalc", x + 0.55, x + 0.61, 2.14, 2.61, 0.24, 0.14)
        self.slab("dkstucco", mid - 4.6, mid + 4.6, 4.35, 4.88, 3.15, 0.02, "dkroof")
        self.s.quad(
            "dkcon",
            (*self.at(mid - 4.6, 0.02), 4.35),
            (*self.at(mid + 4.6, 0.02), 4.35),
            (*self.at(mid + 4.6, 3.15), 4.35),
            (*self.at(mid - 4.6, 3.15), 4.35),
        )
        self.face("dk42", mid - 2.23, mid + 2.23, 4.24, 5.09, 3.18)
        # Eight granite treads divided by two sloping inset planter beds.
        self.slab("dkraw", mid - 8.35, mid + 8.35, 0.08, 1.32, 2.64, 0.01, "dkcon")
        for a, b in [(-8.35, -4.65), (-2.35, 2.35), (4.65, 8.35)]:
            for k in range(8):
                d = 5.68 - k * 0.38
                z = 0.12 + 0.15 * k
                self.slab("dkraw", mid + a, mid + b, z, z + 0.15, d, 2.635, "dkcon")
                self.face("dkbalc", mid + a, mid + b, z + 0.12, z + 0.15, d + 0.007)
        for sign in (-1, 1):
            center = mid + sign * 3.5
            for x0, x1, mat in [
                (-1.15, -0.97, "dkbalc"),
                (-0.97, 0.97, "dkbase"),
                (0.97, 1.15, "dkbalc"),
            ]:
                self.s.quad(
                    mat,
                    (*self.at(center + x0, 5.68), 0.24),
                    (*self.at(center + x1, 5.68), 0.24),
                    (*self.at(center + x1, 2.64), 1.385),
                    (*self.at(center + x0, 2.64), 1.385),
                )
            for i in (0, 1, 2, 3):
                z = 0.37 + i * 0.265
                self.slab(
                    "dkleaf5" if i % 2 else "dkleaf0",
                    center - 0.76,
                    center + 0.76,
                    z,
                    z + 0.27,
                    5.26 - i * 0.67,
                    4.77 - i * 0.67,
                )
            # Rail upright followed by a descending handrail.
            x = mid + 8.16 * sign
            for k in range(5):
                d = 2.5 + k * 0.78
                z = 1.27 - k * 0.28
                self.slab(
                    "dkmetal", x - 0.037, x + 0.037, z, z + 0.91, d + 0.037, d - 0.037
                )
            for edge in (-0.04, 0.04):
                vertices = [
                    (*self.at(x + edge, 5.65), 0.998),
                    (*self.at(x + edge, 2.48), 2.14),
                    (*self.at(x + edge, 2.48), 2.23),
                    (*self.at(x + edge, 5.65), 1.088),
                ]
                self.s.quad("dkmetal", *(vertices if edge > 0 else vertices[::-1]))
        for x in (mid - self.width / 3, mid + self.width / 3):
            self.slab("dkzinc", x - 0.073, x + 0.073, 0.3, 14.97, 0.23, 0.09)
            for z in (0.73, 4.84, 9.83, 14.56):
                self.slab("dkmetal", x - 0.09, x + 0.09, z, z + 0.065, 0.25, 0.02)


def _perimeter(scene, vertices, base, height, floors, mat, seed, classroom=True):
    for i, (a, b) in enumerate(itertools.pairwise(vertices)):
        if dist(a, b) < 0.08:
            continue
        wall = Facade(scene, a, b)
        wall.panel(floors, base, height, mat)
        if not classroom or wall.width < 6:
            continue
        if wall.width < 13 and floors > 1:
            wall.face(
                "dk42paint", 0.65, wall.width - 0.65, base + 1.1, height - 0.93, 0.055
            )
            continue
        for j in range(floors):
            rise = (height - base) / floors
            h = 2.45 if rise < 6 else 2.75
            wall.row(
                base + j * rise + (rise - h) * 0.61,
                h,
                max(1, round(wall.width / 3.83)),
                3.02,
                i + j + seed,
            )


def _core(scene):
    shell = orient_polygons(Polygon(OUTER, holes=[INNER]))
    scene.lid(shell, 15, "dkroof")
    _perimeter(scene, list(shell.interiors[0].coords), 0, 15, 3, "dk42panel", 2)
    _perimeter(
        scene, [OUTER[3], OUTER[0], OUTER[1], OUTER[2]], 0, 15, 3, "dk42panel", 6
    )
    # Two wings flank the north-facing forecourt. Avoid overlapping party walls.
    for a, b, h in ((OUTER[2], FRONT[0], 5), (FRONT[1], OUTER[3], 10)):
        Facade(scene, a, b).panel(round((15 - h) / 5), h, 15, "dk42panel")
    wall = Facade(scene, *FRONT)
    wall.entrance()
    yard = Polygon(
        [
            wall.at(a, d)
            for a, d in ((0.0, 0.0), (wall.width, 0.0), (wall.width, 38.0), (0.0, 38.0))
        ]
    )
    scene.ground["dkpave"].append(yard)
    scene.obstacles.append(yard)
    # Guard the axis of the entry, leaving a generous gap for a moving scooter.
    for x in (2.6, wall.width - 2.6):
        for d in (10.0, 19.0):
            wall.slab("dkwood", x - 1.5, x + 1.5, 0.44, 0.56, d + 0.36, d - 0.19)
            wall.slab("dkwood", x - 1.5, x + 1.5, 0.55, 0.98, d + 0.39, d + 0.26)
            for dx in (-1.13, 1.13):
                wall.slab(
                    "dkmetal",
                    x + dx - 0.055,
                    x + dx + 0.055,
                    0.07,
                    0.48,
                    d + 0.26,
                    d - 0.15,
                )
            tx, ty = wall.at(x, d + 2.6)
            scene.trees.append((tx, ty, 5.6, 1))
    for x, y in ((1930, 521), (1955, 532)):
        scene.solid(
            [
                (x - 1.95, y - 1),
                (x + 1.95, y - 1),
                (x + 1.95, y + 1),
                (x - 1.95, y + 1),
                (x - 1.95, y - 1),
            ],
            15,
            16.1,
            "dkzinc",
            "dkmetal",
        )


def custom_school(scene, b, poly):
    """Emit the complete building after the caller adds the footprint."""
    key = b["id"]
    if key in PARTS:
        if key == MAIN:
            scene.volumes.append((MAIN, 3, 15))
            _core(scene)
        return True
    if key not in BLOCKS:
        return False
    floors, height, mat = BLOCKS[key]
    scene.volumes.append((key, floors, height))
    base = 5 if key == 331648733 else 0
    scene.lid(poly, height, "dkroof")
    pts = list(poly.exterior.coords)
    _perimeter(scene, pts, base, height, floors, mat, key, key != 331648917)
    if key == 331648917:
        for a, end in itertools.pairwise(pts):
            if dist(a, end) > 55 and end[1] < a[1]:
                wall = Facade(scene, a, end)
                for i in range(14):
                    x = wall.width * (i + 0.5) / 14
                    wall.face("dkmetal", x - 1.85, x + 1.85, 0.07, 3.18, 0.055)
                    wall.face(
                        "dkpatina" if i % 3 else "dkribs",
                        x - 1.74,
                        x + 1.74,
                        0.15,
                        3.07,
                        0.071,
                    )
                    wall.face("dkdark", x - 0.018, x + 0.018, 0.15, 3.07, 0.083)
    if key == 331648733:
        corners = list(poly.simplify(0.15).exterior.coords)[:-1]
        if len(corners) == 4:
            scene.quad("dkraw", *((x, y, 5) for x, y in reversed(corners)))
        for a, end in itertools.pairwise(pts):
            if dist(a, end) > 8:
                wall = Facade(scene, a, end)
                wall.face("dkzinc", 0, wall.width, 5, 5.32, 0.06)
    if key == 324333736:
        # Surveyed third-floor pieces 331654737 and 331654738.
        for q in [
            [
                (1910.66, 571.02),
                (1907.32, 582.26),
                (1890.82, 577.40),
                (1894.15, 566.15),
            ],
            [
                (1894.15, 566.15),
                (1891.08, 565.25),
                (1893.02, 558.71),
                (1896.09, 559.62),
            ],
        ]:
            p = orient_polygons(Polygon(q))
            scene.lid(p, 15, "dkroof")
            _perimeter(scene, list(p.exterior.coords), 10, 15, 1, "dk42panel", 5)
    return True
