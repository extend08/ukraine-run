"""Original fictional market court with paired display states for arcade play.

Only the vacant grass parcel and existing texture palette come from the map.
Local X is east, Y is north. Storefronts on opposite sides of the new lane
use the same local frame, facing out of their negative Y wall.
"""

import json
import math
from collections import defaultdict
from pathlib import Path
from random import Random

import numpy as np
from export_world import DEFAULT_OUTPUT as DATA
from export_world import HEADER, MID, SECTION, VERTEX, cross
from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Point, Polygon

OUT = DATA / "Models/Arcade"
CX, CY = 852.0, 1696.0
START = [820.5, 1694.85, 0.0]
CREAM = (245, 229, 191)
WHITE = (255, 255, 255)
IRON = (57, 66, 65)
WARM = (244, 183, 77)
GREEN = (49, 109, 94)
INK = (44, 59, 76)
# Name, shop sign, local centre X, side, width, depth, setback from lane,
# upper storeys, roof pitch height, attached one-storey bay, facade, enamel.
LOTS = [
    ("bakers", "ПЕКАРНЯ", -23, 1, 14, 8, 9, 1, 1.63, 3.7, (250, 218, 175), (158, 66, 47)),
    ("florist", "КВІТИ", -8.8, 1, 7.6, 5.3, 8.3, 0, 0.0, 0, (220, 236, 194), (52, 108, 76)),
    ("coffee", "КАВ’ЯРНЯ", 9.9, 1, 12.6, 9.2, 10, 2, 1.34, 0, (210, 229, 230), (30, 85, 103)),
    ("records", "ПЛАТІВКИ", 24, 1, 10, 6.3, 8.9, 0, 0.8, 3.5, (251, 204, 154), (89, 63, 96)),
    ("news", "ПРЕСА", -24, -1, 8.2, 5.2, 8.8, 0, 0.0, 0, (221, 215, 178), (31, 100, 132)),
    ("lime", "ЛИМОНАД", -10.7, -1, 12.4, 8.4, 10, 1, 1.26, 0, (219, 232, 193), (51, 116, 91)),
    ("books", "КНИГИ", 9.8, -1, 12.7, 7.5, 9.2, 1, 0.0, 3.9, (243, 208, 182), (148, 57, 52)),
    ("wheels", "ВЕЛО", 25, -1, 12.7, 8.8, 9.7, 0, 0.82, 5.0, (225, 224, 219), (54, 80, 105)),
]


def paint_atlases():
    rng = Random(2401)
    font = Path("C:/Windows/Fonts/arialbd.ttf")

    def face(size):
        return ImageFont.truetype(str(font) if font.exists() else "DejaVuSans-Bold.ttf", size)

    signs = Image.new("RGB", (1024, len(LOTS) * 192))
    d = ImageDraw.Draw(signs)
    for n, (_, title, *_, color) in enumerate(LOTS):
        y = n * 192
        d.rectangle((0, y, 1023, y + 191), color)
        d.rounded_rectangle((11, y + 10, 1012, y + 181), 14, outline=CREAM, width=4)
        d.text((512, y + 95), title, fill=CREAM, font=face(122), anchor="mm", stroke_width=1)
        for x in (77, 947):
            d.polygon([(x - 22, y + 96), (x, y + 71), (x + 22, y + 96), (x, y + 121)], fill=WARM)
            for z in (24, 166):
                d.ellipse((x - 4, y + z - 4, x + 4, y + z + 4), fill=(147, 151, 145))
        for _ in range(1380):
            x, z = rng.randint(5, 1010), y + rng.randint(5, 184)
            d.line((x, z, x + rng.randrange(1, 6), z), rng.choice([color, (106, 102, 83)]))
    signs.save(DATA / "Textures/ue_arc_signs.jpg", quality=94, subsampling=0)
    glass = Image.new("RGB", (1024, 1024))
    d = ImageDraw.Draw(glass)
    for i in range(4):
        x, y = i % 2 * 512, i // 2 * 512
        for z in range(512):
            d.line((x, y + z, x + 511, y + z), (36 + z // 29, 55, 60 - z // 26))
        d.rectangle((x + 17, y + 98, x + 487, y + 115), (121, 113, 92))
        d.rectangle((x + 66, y + 43, x + 464, y + 57), (243, 225, 174))
        for j in range(4):
            z = y + 198 + 86 * j
            d.rectangle((x + 19, z, x + 484, z + 8), (125, 107, 82))
            u = x + 26
            while u < x + 459:
                w, h = rng.randrange(9, 27), rng.randrange(25, 68)
                c = rng.choice(
                    [(162, 96, 62), (131, 145, 99), (184, 155, 97), (70, 136, 150), (150, 78, 70)]
                )
                d.rectangle((u, z - h, u + w, z - 1), c)
                d.rectangle((u + 2, z - h + 8, u + w - 2, z - h + 15), (201, 183, 153))
                u += w + rng.randrange(2, 8)
    overlay = Image.new("RGBA", glass.size)
    d = ImageDraw.Draw(overlay)
    for i in range(4):
        x, y = i % 2 * 512, i // 2 * 512
        d.rectangle((x, y, x + 511, y + 511), (41, 66, 85, 103))
        d.polygon(
            [(x + 297, y), (x + 464, y), (x + 180, y + 511), (x + 10, y + 511)], (181, 201, 209, 51)
        )
        d.polygon(
            [(x + 487, y), (x + 511, y), (x + 228, y + 511), (x + 201, y + 511)],
            (191, 213, 221, 37),
        )
    Image.alpha_composite(glass.convert("RGBA"), overlay).convert("RGB").save(
        DATA / "Textures/ue_arc_glass.jpg", quality=92
    )


class Mesh:
    def __init__(self, x=0, y=0, side=1):
        self.x, self.y, self.side = CX + x, CY + y, side
        self.parts = defaultdict(list)
        self.plants = []

    def xy(self, x, y):
        return self.x + self.side * x, self.y + self.side * y

    def quad(self, c, a, b, d, e, mat="white", uv=(0.0, 0.0, 1.0, 1.0)):
        l, t, r, bt = uv
        for p, u, v in ((a, l, bt), (b, r, bt), (d, r, t), (a, l, bt), (d, r, t), (e, l, t)):
            self.parts[mat].append((*p, u, v, *c))

    def box(self, c, x, y, z, w, d, h, mat="white", spin=0.0, tilt=0.0):
        # z denotes the foot before rotation. Rotate around the box centre.
        ca, sa = math.cos(spin), math.sin(spin)
        cb, sb = math.cos(tilt), math.sin(tilt)

        def point(i, j, k):
            a, b = i * cb - k * sb, j
            return (x + a * ca - b * sa, y + a * sa + b * ca, z + h * 0.5 + i * sb + k * cb)

        bottom = [
            point(i * w / 2, j * d / 2, -h / 2) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        top = [point(i * w / 2, j * d / 2, h / 2) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
        self.quad(c, *top, mat, (0, 0, w / 3.4, d / 3.4))
        self.quad(c, *reversed(bottom), mat)
        for i in range(4):
            self.quad(
                c,
                bottom[i - 1],
                bottom[i],
                top[i],
                top[i - 1],
                mat,
                (0, 0, (w if i % 2 else d) / 3.4, h / 3.4),
            )

    def panel(self, c, x, y, z, w, h, mat="white", uv=(0.0, 0.0, 1.0, 1.0)):
        self.quad(
            c,
            (x - w / 2, y, z),
            (x + w / 2, y, z),
            (x + w / 2, y, z + h),
            (x - w / 2, y, z + h),
            mat,
            uv,
        )

    def surface(self, mat, l, r, b, t, z, scale, c=WHITE):
        self.quad(
            c,
            (l, b, z),
            (r, b, z),
            (r, t, z),
            (l, t, z),
            mat,
            (l / scale, -t / scale, r / scale, -b / scale),
        )

    def save(self, name):
        sections = defaultdict(bytearray)
        for tex, src in self.parts.items():
            a = np.asarray(src).reshape(-1, 3, 8)
            v = np.empty(a.shape[:2], dtype=VERTEX)
            xx, yy = self.xy(a[:, :, 0], a[:, :, 1])
            v["p"] = np.stack((yy - MID, xx - MID, a[:, :, 2]), axis=2) * 100
            normals = cross(v["p"])
            mag = np.linalg.norm(normals, axis=1)
            assert mag.min() > 0.005, (name, tex, mag.min())
            v["n"] = (normals / mag[:, None])[:, None, :]
            v["uv"] = a[:, :, 3:5]
            v["rgb"][:, :, :3] = a[:, :, 5:]
            v["rgb"][:, :, 3] = 255
            sections[tex].extend(v.tobytes())
        for x, y, h, kind, angle in self.plants:
            blob = (DATA / f"Models/{kind}.dmesh").read_bytes()
            offset = 8
            ca, sa = math.cos(angle), math.sin(angle)
            for _ in range(HEADER.unpack_from(blob)[1]):
                label, num = SECTION.unpack_from(blob, offset)
                offset += 36
                v = np.frombuffer(blob, dtype=VERTEX, count=num, offset=offset).copy()
                offset += num * 36
                for key in ("p", "n"):
                    t = v[key]
                    t[:, 0], t[:, 1] = t[:, 0] * ca - t[:, 1] * sa, t[:, 1] * ca + t[:, 0] * sa
                v["p"] *= h
                v["p"] += np.array([(CY + y - MID) * 100, (CX + x - MID) * 100, 0])
                sections[label.rstrip(b"\0").decode("ascii")].extend(v.tobytes())
        p = OUT / (name + ".dmesh")
        with p.open("wb") as f:
            f.write(HEADER.pack(b"DRN1", len(sections)))
            for k, blob in sections.items():
                f.write(SECTION.pack(k.encode("ascii"), len(blob) // 36))
                f.write(blob)
        return p.relative_to(DATA).as_posix()


def window(m, x, y, z, w, h, style, shop=False, back=False):
    s = -1 if back else 1
    pitch = 2 if shop else 4
    u, v = (style % pitch) / pitch, (style // pitch % pitch) / pitch
    uv = (u + 0.005, v + 0.005, u + 1 / pitch - 0.005, v + 1 / pitch - 0.005)
    m.box(IRON, x, y - s * 0.049, z - 0.067, w + 0.16, 0.118, h + 0.14)
    m.panel(WHITE, x, y - s * 0.119, z, w, h, "ue_arc_glass" if shop else "dkglass", uv)
    for i in (-1, 0, 1):
        m.box(CREAM, x + w * 0.5 * i, y - s * 0.147, z - 0.024, 0.045, 0.065, h + 0.058)
    m.box(CREAM, x, y - s * 0.15, z + h * 0.74, w, 0.069, 0.055)
    m.box(WHITE, x, y - s * 0.143, z - 0.138, w + 0.32, 0.37, 0.098, "dkbalc")


def balcony(m, x, z, color):
    m.box(WHITE, x, -0.55, z, 2.85, 1.15, 0.14, "dkcon")
    m.box(color, x, -1.098, z + 0.12, 2.8, 0.073, 0.43)
    for t in (-1, 1):
        m.box(color, x + t * 1.37, -0.56, z + 0.12, 0.064, 1.06, 0.43)
        m.box(IRON, x + t * 1.37, -0.56, z + 0.98, 0.064, 1.13, 0.054)
    m.box(IRON, x, -1.099, z + 0.98, 2.86, 0.077, 0.057)
    for k in range(17):
        m.box(IRON, x - 1.37 + 2.74 * k / 16, -1.098, z + 0.55, 0.029, 0.029, 0.44)
    m.box((158, 75, 48), x + 0.56, -1.13, z + 0.82, 0.83, 0.27, 0.23)
    for k in range(6):
        m.box(
            (91, 132, 55),
            x + 0.28 + 0.105 * k,
            -1.129,
            z + 1.05,
            0.108,
            0.183,
            0.104 + 0.045 * math.cos(k * 2),
        )


def sign(m, index, x, y, z, w, c):
    h = w * 0.1875
    m.box(IRON, x, y, z - 0.046, w + 0.13, 0.137, h + 0.092)
    m.panel(
        WHITE,
        x,
        y - 0.078,
        z,
        w,
        h,
        "ue_arc_signs",
        (0.003, index / 8 + 0.001, 0.997, (index + 1) / 8 - 0.001),
    )
    for k in (-1, 1):
        m.box(c, x + k * w * 0.42, y - 0.18, z + h + 0.09, 0.048, 0.52, 0.051)
        m.box(CREAM, x + k * w * 0.42, y - 0.38, z + h + 0.025, 0.32, 0.19, 0.079)


def storefront(m, index, x, w, accent):
    m.box(accent, x, -0.083, 0.24, w, 0.154, 2.9)
    m.box(IRON, x, -0.12, 0.21, 1.47, 0.163, 2.54)
    m.panel(WHITE, x, -0.213, 0.55, 1.13, 2.01, "ue_arc_glass", (0.03, 0.04, 0.42, 0.47))
    m.box(CREAM, x, -0.235, 1.95, 1.27, 0.05, 0.045)
    m.box(WARM, x + 0.394, -0.292, 0.98, 0.048, 0.098, 0.54)
    for t in (-1, 1):
        u = x + t * (w + 1.55) * 0.25
        span = (w - 2.37) * 0.5
        window(m, u, -0.164, 0.65, span, 1.86, index + (t > 0), True)
        m.box(CREAM, x + t * 0.768, -0.213, 0.28, 0.094, 0.18, 2.48)
        m.box(WHITE, x + t * (w * 0.5 - 0.08), -0.194, 0.24, 0.145, 0.28, 2.53, "dkbalc")
    m.box(WHITE, x, -0.64, 0.068, 2.21, 1.33, 0.11, "dkcon")
    m.box(WHITE, x, -0.44, 0.171, 2.16, 0.91, 0.113, "dkraw")
    m.box(IRON, x, -0.22, 2.69, w + 0.16, 0.41, 0.15)
    for j in range(18):
        a = x - w / 2 + w * j / 18
        b = a + w / 18
        color = accent if j % 2 else CREAM
        m.quad(color, (a, -1.13, 2.58), (b, -1.13, 2.58), (b, -0.18, 2.95), (a, -0.18, 2.95))
        m.panel(color, (a + b) / 2, -1.13, 2.44 - 0.024 * (j % 2), b - a, 0.14 + 0.024 * (j % 2))
    sign(m, index, x, -0.29, 2.989, min(4.44, w * 0.8), accent)


def roof(m, x, w, depth, z, rise, color):
    m.box(WHITE, x, depth * 0.5, z - 0.08, w + 0.4, depth + 0.47, 0.15, "dkbalc")
    if not rise:
        m.box(WHITE, x, depth * 0.5, z + 0.07, w + 0.55, depth + 0.55, 0.14, "dkroof")
        return
    left, right = x - w / 2 - 0.22, x + w / 2 + 0.22
    for side in (-1, 1):
        a = depth * 0.5 + side * (depth * 0.5 + 0.28)
        y = depth * 0.5
        p, q = (left, right) if side < 0 else (right, left)
        m.quad(
            color,
            (p, a, z + 0.08),
            (q, a, z + 0.08),
            (q, y, z + rise),
            (p, y, z + rise),
            "dkstucco",
            (0, 0, w / 3, depth / 6),
        )
        m.box(IRON, x, a, z - 0.04, w + 0.48, 0.127, 0.125)
        for j in range(1, 16):
            u = left + (right - left) * j / 16
            m.quad(
                IRON,
                (u - 0.019, a, z + 0.092),
                (u + 0.019, a, z + 0.092),
                (u + 0.019, y, z + rise + 0.012),
                (u - 0.019, y, z + rise + 0.012),
            )
    for xx in (left, right):
        m.quad(
            CREAM, (xx, 0, z), (xx, depth, z), (xx, y + 0.018, z + rise), (xx, y - 0.018, z + rise)
        )
    m.box(IRON, x, depth * 0.5, z + rise - 0.02, w + 0.58, 0.148, 0.124)
    m.box(WHITE, x + w * 0.27, depth * 0.61, z, 0.74, 0.69, rise + 0.59, "dk43brick")
    m.box(IRON, x + w * 0.27, depth * 0.61, z + rise + 0.59, 0.89, 0.88, 0.14)


def building(index, lot):
    name, _, at, side, w, depth, setback, floors, rise, annex, facade, color = lot
    m = Mesh(at, setback * side, side)
    x = -annex * 0.5
    width = w - annex
    ztop = 4.24 + floors * 3.18
    m.box(
        facade,
        x,
        depth / 2,
        0.09,
        width,
        depth,
        ztop - 0.09,
        "dk43brick" if index % 2 == 0 else "dkstucco",
    )
    m.box(WHITE, x, depth / 2, 0.08, width + 0.145, depth + 0.17, 0.44, "dk43chip")
    storefront(m, index, x, width - 0.27, color)
    for floor in range(floors):
        z = 4.23 + floor * 3.18
        m.box(WHITE, x, depth * 0.5, z - 0.14, width + 0.24, depth + 0.28, 0.18, "dkbalc")
        count = 3 if width < 11 else 4
        for j in range(count):
            u = x - width * 0.5 + width * (j + 0.5) / count
            window(m, u, 0, z + 0.82, 1.63, 1.7, j + index * 3 + floor)
            window(m, u, depth, z + 0.82, 1.63, 1.7, j * 2 + floor, back=True)
            if (j + floor) % 3 == 1:
                balcony(m, u, z, color)
    for t in (-1, 1):
        xx = x + t * (width / 2 - 0.127)
        m.box(CREAM, xx, -0.082, 3.04, 0.21, 0.17, ztop - 3.04)
        m.box(IRON, xx, -0.159, 0.22, 0.085, 0.087, ztop - 0.23)
        for j in range(2 + floors * 2):
            m.box(WARM, xx, -0.159, 0.64 + j * 1.55, 0.124, 0.122, 0.079)
        for j in range(1 + floors):
            if t == 1 and annex and not j:
                continue
            for y in (depth * 0.3, depth * 0.71):
                sx = x + t * width * 0.5
                z = 1.09 + j * 3.22
                m.box(IRON, sx + t * 0.038, y, z, 0.095, 1.73, 1.72)
                m.box((83, 110, 118), sx + t * 0.11, y, z + 0.08, 0.06, 1.61, 1.55)
                m.box(CREAM, sx + t * 0.133, y, z + 0.07, 0.072, 0.052, 1.58)
                m.box(CREAM, sx + t * 0.133, y, z + 1.23, 0.072, 1.62, 0.058)
                m.box(WHITE, sx + t * 0.14, y, z - 0.04, 0.31, 1.91, 0.127, "dkcon")
    m.box(color, x, depth + 0.11, 0.21, 1.28, 0.242, 2.29)
    m.panel(WHITE, x + 1.33, depth + 0.089, 1.22, 0.96, 0.98, "dkads1")
    m.box(IRON, x, depth + 0.41, 2.57, 2.14, 1.02, 0.1)
    roof(m, x, width, depth, ztop, rise, [(114, 70, 51), (70, 91, 88), (84, 110, 124)][index % 3])
    if annex:
        abx = (w - annex) / 2
        m.box(WHITE, abx, depth * 0.5, 0.07, annex, depth, 3.12, "dkmason")
        m.box(WHITE, abx, depth * 0.5, 3.19, annex + 0.36, depth + 0.34, 0.24, "dkroof")
        if index in (0, 7):
            m.box(color, abx, -0.061, 0.14, annex - 0.37, 0.17, 2.76)
            for j in range(20):
                m.box(IRON, abx, -0.153, 0.18 + j * 0.135, annex - 0.5, 0.024, 0.02)
            m.box(IRON, abx, -0.18, 0.59, 0.73, 0.072, 0.082)
        else:
            window(m, abx, 0, 1.06, annex - 0.68, 1.42, index, True)
            m.box(color, abx, -0.337, 1.015, annex - 0.31, 0.68, 0.106)
            m.box(color, abx, -0.367, 2.54, annex + 0.06, 0.79, 0.164)
    file = m.save(name)
    ruins = Mesh(at, setback * side, side)
    debris(ruins, index, w, depth, facade, color)
    return {
        "file": file,
        "ruins": ruins.save(name + "_ruins"),
        "footprint": [
            m.xy(a, b) for a, b in [(-w / 2, 0), (w / 2, 0), (w / 2, depth), (-w / 2, depth)]
        ],
        "height": ztop + rise + (0.73 if rise else 0.21),
        "x": CX + at,
        "y": CY + (setback + depth * 0.5) * side,
    }


def debris(m, index, w, d, facade, color):
    # A second hand-modelled appearance, independent of any simulation.
    rng = Random(105 + index)
    m.box(WHITE, 0, d / 2, 0.074, w, d, 0.12, "dkbroken")
    for j in range(11):
        z = rng.uniform(0.32, 1.65)
        m.box(facade, -w / 2 + (j + 0.5) * w / 11, d - 0.16, 0.17, w / 11, 0.32, z, "dk43brick")
    for side in (-1, 1):
        for j in range(6):
            m.box(
                facade,
                side * (w / 2 - 0.163),
                d * (j + 0.5) / 6,
                0.17,
                0.32,
                d / 6,
                rng.uniform(0.21, 1.21),
                "dkmason",
            )
    for _ in range(14):
        x, y = rng.uniform(-w * 0.31, w * 0.31), rng.uniform(1.45, d - 1.43)
        m.box(
            WHITE,
            x,
            y,
            rng.uniform(0.19, 0.44),
            rng.uniform(0.78, 2.14),
            rng.uniform(0.74, 1.57),
            rng.uniform(0.24, 0.52),
            "dkbroken",
            rng.uniform(0, math.pi),
            rng.uniform(-0.38, 0.38),
        )
    for j in range(120):
        x, y = rng.uniform(-w / 2 + 0.34, w / 2 - 0.34), rng.uniform(0.18, d - 0.36)
        angle = rng.uniform(0, math.pi)
        if j % 5 == 0:
            m.box(
                WHITE,
                x * 0.66,
                y,
                0.28,
                rng.uniform(0.68, 2.37),
                0.145,
                0.18,
                "dkflaked",
                angle,
                rng.uniform(-0.34, 0.34),
            )
        else:
            tint = rng.choice([CREAM, (184, 106, 81), (151, 91, 65), (146, 135, 111), color])
            m.box(
                tint,
                x,
                y,
                0.173,
                rng.uniform(0.20, 0.59),
                rng.uniform(0.13, 0.29),
                rng.uniform(0.13, 0.44),
                "white",
                angle,
                rng.uniform(-0.41, 0.41),
            )
    # A crooked, recognisable remnant of the shop enamel.
    m.box(color, -0.31, 0.59, 0.17, 3.38, 0.14, 0.73, "white", 0, 0.0)
    m.panel(
        WHITE,
        -0.31,
        0.5,
        0.21,
        3.23,
        0.62,
        "ue_arc_signs",
        (0.003, index / 8 + 0.001, 0.997, (index + 1) / 8 - 0.001),
    )


def furniture(m):
    rng = Random(67823)
    # Paved central street, broad cross lane and two smaller yard loops.
    m.surface("dkroad", -39, 64, -4.5, 4.5, 0.081, 5.1)
    m.surface("dkroad", -2.9, 2.9, -26, 26, 0.086, 5.1)
    for s in (-1, 1):
        m.surface("dkroad", -38.9, 38.9, s * 23.4 - 2.6, s * 23.4 + 2.6, 0.079, 5.1)
        m.surface("dkroad", s * 36.2 - 2.7, s * 36.2 + 2.7, -23.4, 23.4, 0.083, 5.1)
        for left, right in ((-33.5, -2.9), (2.9, 33.5)):
            m.surface("dkpath", left, right, s * 12.65 - 8.14, s * 12.65 + 8.14, 0.058, 3.24)
            m.surface("dkpave", left, right, s * 7.19 - 2.67, s * 7.19 + 2.67, 0.076, 2.64)
            m.box(WHITE, (left + right) / 2, s * 4.62, 0.042, right - left, 0.214, 0.116, "dkraw")
            for j in range(5):
                m.box(CREAM, left + 1.41 + j * 5.94, s * 4.61, 0.163, 0.95, 0.2, 0.02)
    for x in (-28, -15, 15, 28):
        for i in range(4):
            m.box(CREAM, x + 0.67 * i, -0.013, 0.084, 0.276, 6.72, 0.005)
    # Small tree islands and planters leave sight lines open at intersections.
    for s in (-1, 1):
        for x in (-32, -17.48, 17.2, 32):
            y = s * 6.45
            m.box(WHITE, x, y, 0.041, 1.56, 1.47, 0.307, "dk43chip")
            m.box(WHITE, x, y, 0.349, 1.46, 1.37, 0.042, "dkearth")
            m.plants.append((x, y, rng.uniform(4.1, 5.85), "tree", rng.random() * math.tau))
            for j in (-1, 1):
                m.plants.append((x + j * 0.4, y, 0.88, "bush", rng.random() * math.tau))
        for x in (-21, -6.33, 6.56, 20.33):
            y = s * 5.44
            m.box(IRON, x, y, 0.18, 0.134, 0.134, 5.07)
            m.box(IRON, x, y - s * 0.61, 5.13, 0.101, 1.31, 0.113)
            m.box(IRON, x, y - s * 1.29, 4.96, 0.43, 0.63, 0.164)
            m.box(CREAM, x, y - s * 1.29, 4.914, 0.39, 0.57, 0.051)
            m.box(WHITE, x, y, 0.078, 0.34, 0.34, 0.478, "dkcon")
        for x in range(-37, 39, 5):
            m.plants.append(
                (
                    x + rng.uniform(-1, 1),
                    s * rng.uniform(28.4, 31.1),
                    rng.uniform(7.5, 13.1),
                    rng.choice(["tree", "poplar"]),
                    rng.random() * math.tau,
                )
            )
        for x in (-27.3, -13.8, 13.36, 27.42):
            y = s * 6.07
            for t in (-0.82, 0.82):
                m.box(IRON, x + t, y, 0.08, 0.123, 0.44, 0.437)
                m.box(GREEN, x + t, y + s * 0.22, 0.086, 0.084, 0.083, 0.94)
            for j in range(3):
                m.box(WHITE, x, y + s * (j - 1) * 0.158, 0.498, 2.22, 0.126, 0.06, "dkflaked")
                m.box(WHITE, x, y + s * 0.23, 0.63 + 0.13 * j, 2.22, 0.07, 0.11, "dkflaked")
            m.box(GREEN, x + 1.46, y, 0.08, 0.47, 0.48, 0.72)
            m.box(IRON, x + 1.46, y, 0.8, 0.41, 0.41, 0.02)
    # Suspended cables and little alternating pennants over the two crossings.
    for x in (-21, 20.33):
        for j in range(23):
            y = -5.44 + j * 10.88 / 23
            z = 4.77 - 0.68 * math.sin(math.pi * j / 23)
            nxt = 4.77 - 0.68 * math.sin(math.pi * (j + 1) / 23)
            m.quad(
                IRON,
                (x, y, z),
                (x, y + 10.88 / 23, nxt),
                (x, y + 10.88 / 23, nxt + 0.021),
                (x, y, z + 0.021),
            )
            m.quad(
                (WARM, CREAM, GREEN, (177, 70, 48))[j % 4],
                (x, y + 0.04, z),
                (x, y + 0.431, nxt),
                (x + 0.04, y + 0.257, z - 0.315),
                (x + 0.04, y + 0.211, z - 0.315),
            )
    for k in range(44):
        x, y = rng.uniform(-40, -39.4), rng.uniform(-25.5, 25.5)
        if abs(y) > 6:
            m.plants.append((x, y, rng.uniform(0.97, 2.34), "bush", rng.random() * math.tau))


def verify(rows):
    data = json.loads((DATA / "world.json").read_text(encoding="utf8"))
    obstacles = [Polygon(p) for p in data["buildings"] + data["water"]]
    obstacles.extend(LineString(r["pts"]).buffer(r["width"] * 0.5) for r in data["roads"])
    # The map has since filled the parcel with yard fences and trees. They are
    # thin enough to leave the court usable, so they are only counted.
    thin = [Polygon(p) for p in data["solids"]]
    thin.extend(Point(x, y).buffer(h * 0.32) for x, y, h, _ in data["trees"])
    lane = LineString([(CX - 38, CY - 1.15), (CX + 39, CY - 1.15)])
    cross_lane = LineString([(CX, CY - 25), (CX, CY + 25)])
    for row in rows:
        poly = Polygon(row["footprint"])
        assert poly.is_valid and poly.distance(lane) > 6 and poly.distance(cross_lane) > 3
        assert all(not poly.intersects(other) for other in obstacles)
        obstacles.append(poly)
        crossing = sum(other.intersects(poly) for other in thin)
        if crossing:
            print(f"{row['file']}: {crossing} yard fences and trees reach inside")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    paint_atlases()
    items = [building(i, lot) for i, lot in enumerate(LOTS)]
    verify(items)
    props = Mesh()
    furniture(props)
    manifest = {"buildings": items, "props": props.save("props"), "start": START}
    (OUT / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(len(items), "fictional buildings, independent ruin variants and court scenery")
