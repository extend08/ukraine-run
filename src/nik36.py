"""Nikopolska 36. Six entrances to the north, twelve loggia stacks to the south.

The OSM vertices mark the six porches. The panel joints and glazing pattern
are modelled after the supplied summer street views. Where trees conceal a
flat or a whole section, its finishes are inferred from its neighbours.
"""

from itertools import pairwise
from math import atan2, dist
from random import Random

import numpy as np
from PIL import Image
from shapely import Polygon

from .district import rect
from .dunaiska import StreetWall
from .frontage import NIKOPOL
from .yard import beam, bench


BASE = 1.08
RISE = 3.06
TOP = BASE + RISE * 9
HEIGHT = 30.0


def nik36_textures():
    """Small glazed tiles with rain streaks, edge spalling and worn mortar."""
    rng = np.random.default_rng(NIKOPOL)

    def mosaic(rows, cols, rgb, style):
        w, h = 512, {"wall": 512, "foot": 128, "rail": 256}[style]
        y, x = np.indices((h, w))
        i, j = x * cols // w, y * rows // h

        def field(a, b):
            noise = rng.random((b, a), dtype=np.float32)
            return np.asarray(Image.fromarray(noise).resize((w, h), Image.Resampling.BICUBIC))

        grid = np.full((rows, cols, 3), rgb, dtype=float)
        if style == "rail":
            grid[[0, -1]] = (133, 79, 72)
        grid += rng.normal(0, 6, (rows, cols, 1))
        grout = ((x * cols % w < cols) | (y * rows % h < rows))
        surface = grid[j, i] - grout[..., None] * 38
        v = y / h
        runoff = field(93, 3) * field(14, 4)
        shade = 1.045 - .19 * runoff - .10 * (1 - v) ** 14 - .08 * v ** 9
        if style == "foot":
            holes = field(8, 2) * .54 + field(41, 15) * .23 + field(130, 30) * .17
            holes += field(w, h) * .08 + v ** 4 * .30
            surface[holes > .72] = (184, 169, 148)
            surface[holes > .8] = (141, 133, 122)
            shade -= .31 * v ** 11
        else:
            # Chips in the glaze pick up dirt at the edge of a tile.
            chip = rng.random((rows, cols))[j, i] + field(127, 157) * .12
            surface[chip > 1.083] *= .64
        a = surface * shade[..., None] + rng.normal(0, 5, (h, w, 1))
        return Image.fromarray(np.uint8(np.clip(a, 0, 255)))

    return {
        "dk36wall": mosaic(32, 32, (218, 203, 183), "wall"),
        "dk36rail": mosaic(12, 32, (192, 148, 142), "rail"),
        "dk36foot": mosaic(10, 32, (120, 78, 72), "foot"),
    }


class PanelWall(StreetWall):
    def __init__(self, g, a, b):
        super().__init__(g, a, b, NIKOPOL, 9, HEIGHT)

    def pipe(self, a, b, radius=.036, mat="dkoxide"):
        def local(x, d, z):
            return (*self.at(x, d), z)

        beam(self.g, mat, local(*a), local(*b), radius)

    def barrier(self, left, right, depth):
        # Slightly overlap the OSM outline so the centimetre walkmesh grid
        # also closes the gap under the projecting first-floor loggias.
        self.g.solids.append([self.at(left, -.06), self.at(left, depth),
                              self.at(right, depth), self.at(right, -.06)])
        self.g.camera_walls.append(self.g.solids[-1])

    def envelope36(self, cuts, white=()):
        # Separate horizontal and vertical joints into non-overlapping strips.
        self.flat("dk36wall", 0, self.L, BASE, HEIGHT, 0, 3.12)
        self.g.wall("dk36foot", self.at(0), self.at(self.L), 0, BASE, self.L / 3.24)
        self.flat("dkstone", 0, self.L, BASE - .055, BASE, .035)
        for i in range(10):
            z = BASE + i * RISE
            caulk = "dkbalc" if i in white else "dkbase"
            half = .091 if i in white else .05
            self.flat(caulk, 0, self.L, z - half, z + half, .052)
            for x in cuts:
                end = min(z + RISE - (.091 if i + 1 in white else .05), HEIGHT - .16)
                self.flat("dkbase", x - .042, x + .042, z + half, end, .052)
                if i in white or i + 1 in white:
                    repair = .37 if i < 3 else RISE * .77
                    lo = z if i in white else z + RISE - repair
                    self.flat("dkbalc", x - .06, x + .06, lo, lo + repair, .074)
        self.flat("dkmetal", 0, self.L, HEIGHT - .16, HEIGHT, .044)

    def gable(self, east):
        L = self.L
        self.envelope36([1.55, L * .5, L - 1.55] if east else [1.55, L - 1.55], (2, 7))
        if not east:
            self.flat("dkmark", L - 3.8, L - 2.46, .36, 1.19, .082)
            return
        # The white insulation wraps around the eastern stack on floor six.
        z = BASE + 5 * RISE
        self.block("dkstucco", -1.045, L, z - .055, z + RISE + .055, .124, -.012)
        self.flat("dkdark", -1.045, L, z - .110, z - .055, .12)
        self.flat("dkstuccowear", .98, L - .46, BASE + .13, 1.89, .087, 1.85)
        self.flat("dkmark", 2.68, 4.08, .6, 1.56, .102)
        self.flat("dkads1", L - .95, L - .53, 2.21, 2.79, .091)
        line = BASE + RISE
        self.pipe((-.54, .205, line), (L + .08, .205, line), .082)
        self.pipe((-.54, .205, 0), (-.54, .205, line), .06, "dkbalc")
        for x in (-.54, 1.72, 4.45, 6.12, 8.85, L - .33):
            self.block("dkmetal", x - .037, x + .037, line - .17, line + .078, .3)
        self.block("dkstone", -.63, -.45, 1.86, 2.22, .31, .108)
        self.pipe((-.54, .32, 2.1), (-.32, .32, 2.1), .044, "dkbalc")
        self.pipe((L - .35, .16, 0), (L - .35, .16, HEIGHT), .019, "dkdark")

    def grille(self, x, z, width, height, depth):
        count = round(width / .17)
        for i in range(count + 1):
            a = x - width / 2 + i * width / count
            self.flat("dkmetal", a - .012, a + .012, z, z + height, depth)
        for f in (.13, .52, .87):
            a = z + f * height
            self.flat("dkmetal", x - width / 2, x + width / 2, a, a + .027, depth + .016)

    def drying_frame(self, x, z):
        # The rusted triangular outriggers over the blue-framed loggia.
        for dx in (-.65, .65):
            a = x + dx
            self.pipe((a, 1, z + 2.12), (a, 1.78, z + 2.74), .022)
            self.pipe((a, 1, z + 2.74), (a, 1.78, z + 2.74), .022)
        for d in (1.42, 1.78):
            self.pipe((x - .76, d, z + 2.74), (x + .76, d, z + 2.74), .016, "dkzinc")

    def stack(self, left, right, terminal=False):
        """Paired halves sharing one slab and a dark recessed base."""
        self.barrier(left, right, 1.11)
        mid = (left + right) / 2
        width = mid - left
        self.flat("dkdark", left, right, .07, BASE - .1, .104)
        for x in (left + .12, mid, right - .12):
            self.block("dkbasetile", x - .12, x + .12, 0, BASE - .1, 1.03, .06)
        for i in range(9):
            z = BASE + i * RISE
            # Slabs terminate at the outer cheeks. Both faces of each cheek
            # are visible when looking into a loggia with the glazing removed.
            self.block("dkcon", left, right, z - .10, z + .055, 1.053, .013, "dkbase")
            for a in (left, right - .13):
                self.block("dk36wall", a, a + .13, z + .055, z + RISE - .10, 1.04, .014)
            for side, x in enumerate((mid - width / 2, mid + width / 2)):
                l, r = x - width / 2, x + width / 2
                variant = self.rng.randrange(24)
                rail = "dk36rail"
                open_rail = i > 0 and variant < 4
                if variant in (4, 5, 6):
                    rail = ("dkribs", "dkfaded", "dkstucco")[variant - 4]
                glass = self.rng.choice((12, 13, 13, 14, 15, 15, 2, 10))
                if terminal:
                    rail = "dkstucco" if (i, side) in ((5, 1), (7, 0)) else "dk36rail"
                    open_rail = (i, side) == (2, 1)
                    glass = ((12, 12), (15, 2), (2, 14), (2, 15), (15, 5),
                             (10, 12), (15, 15), (2, 13), (2, 2))[i][side]
                self.flat(rail, l, r, z + .055, z + 1.18, 1.08)
                self.flat("dkmetal", l, r, z + 1.18, z + 1.25, 1.09)
                self.flat("dkdark", l + .01, r - .01, z + 1.25, z + RISE - .1, .12)
                if open_rail:
                    self.window(x, z + .32, width * .77, 2.21, 4, .163)
                    self.flat("dkteal", l + .08, r - .08, z + 2.77, z + RISE - .10, 1.01)
                    for a in (l + .12, x, r - .12):
                        self.flat("dkteal", a - .035, a + .035, z + 1.25, z + 2.77, 1.01)
                    if terminal:
                        for a in (l + .16, r - .71):
                            self.flat("dkfaded", a, a + .55, z + 1.25, z + 2.62, .94)
                        self.drying_frame(x, z)
                    elif variant == 0:
                        self.flat("dkblue", l + .14, x + .24, z + .57, z + 1.31, 1.129)
                else:
                    self.window(x, z + 1.25, width - .13, RISE - 1.36, glass, 1.016)
                    if not i:
                        self.grille(x, z + 1.16, width - .14, RISE - 1.28, 1.138)
                if (terminal and (i, side) in ((3, 0), (5, 0))) or (
                        not terminal and i in (2, 3, 5) and variant == 19):
                    self.block("dkbalc", x - .45, x + .37, z + .45, z + 1, 1.47, 1.05)
                    self.flat("dkunit", x - .45, x + .37, z + .45, z + 1, 1.49)
                    self.pipe((x + .34, 1.12, z + .58), (x + .74, 1.12, z + 1.19), .022, "dkdark")
                if (terminal and (i, side) == (6, 0)) or (not terminal and i > 2 and variant == 17):
                    self.dish(x - .74, z + .81)
            self.flat("dkstone", mid - .033, mid + .033, z + .055, z + RISE - .10, 1.108)
        self.block("dk36wall", left, right, TOP - .10, HEIGHT - .16, 1.08, .012)
        self.block("dkmetal", left, right, HEIGHT - .16, HEIGHT, 1.115, 0)
        if terminal:
            self.pipe((right - 1.14, 1.142, 9.15), (right - 1.83, 1.142, 8.16), .014, "dkdark")
            self.pipe((right - 1.83, 1.142, 8.16), (right - 1.73, 1.142, 6.77), .014, "dkdark")

    def flats(self, start, pitch, bays, terminal=False):
        rng = self.rng
        for j in bays:
            x = start + (j + .5) * pitch
            width = 1.52 if j in (2, 5) else 1.71
            if j % 2:
                self.flat("dkdark", x - .49, x + .49, .24, .73, .105)
                self.grille(x, .23, .98, .51, .146)
            for i in range(9):
                z = BASE + RISE * i
                if (terminal and i == 7 and j >= 4) or rng.random() < .097:
                    self.flat("dkstucco", x - pitch / 2, x + pitch / 2, z, z + RISE, .088)
                self.window(x, z + .88, width, 1.54, depth=.142)
                if i == 0:
                    self.grille(x, z + .86, width, 1.6, .197)
                elif (terminal and i == 5 and j == 5) or rng.random() < .09:
                    self.aircon(x + .24, z + .13)

    def stadium(self):
        pitch = self.L / 48
        self.envelope36([pitch * i for i in range(1, 48)])
        for section in range(6):
            x = section * 8 * pitch
            self.stack(x + .04, x + pitch * 2 - .065)
            self.flats(x, pitch, (2, 3, 4, 5), section == 5)
            self.stack(x + pitch * 6 + .065, x + pitch * 8 - .04, section == 5)

    def porch(self, x, index):
        # Ground level is lower than the first residential floor. Entrances
        # share one deep concrete hood and rise to an intermediate landing.
        self.flat("dkdark", x - 2.48, x + 2.48, .02, 3.18, .112)
        self.block("dkraw", x - 2.64, x + 2.64, 3.18, 3.41, 1.92, -.01, "dkroof")
        self.flat("dkeroded", x - 2.64, x + 2.64, 3.18, 3.41, 1.94)
        for a in (x - 2.36, x, x + 2.36):
            self.block("dkbroken", a - .096, a + .096, .36, 3.18, 1.36, 1.16)
        for j in range(3):
            self.block("dkraw", x - 2.6, x + 2.6, j * .12, (j + 1) * .12, 1.99 - j * .29, 0, "dkcon")
        for offset, paint in ((-1.18, "dkfaded"), (1.18, "dkpatina")):
            a = x + offset
            self.block("dkmetal", a - .89, a + .89, .36, 2.89, .177)
            self.flat(paint, a - .82, a + .82, .38, 2.55, .205)
            self.flat("dkmetal", a - .24, a - .205, .38, 2.55, .227)
            self.flat("dkteal", a - .81, a + .81, 2.61, 2.82, .204)
            self.block("dkmetal", a - .08, a - .036, 1.22, 1.53, .29, .193)
            self.flat("dklamp", a - .2, a + .2, 2.96, 3.07, .21)
            self.flat("dkads0", a + .31, a + .59, 1.75, 2.12, .226)
        self.block("dkmetal", x + 2.57, x + 3.58, 1.21, 2.31, .221)
        self.flat("dkads" + str(index % 3), x + 2.61, x + 3.54, 1.25, 2.27, .234)
        self.flat(f"dk43n{6-index}", x - .22, x + .22, 2.18, 2.62, 1.38)
        for side in (-1, 1):
            a = x + side * 2.3
            self.pipe((a, 1.4, 1.27), (a, 2.1, .92), .038, "dkpatina")
            self.pipe((a, 2.1, .06), (a, 2.1, .92), .035, "dkpatina")
            self.pipe((a, 1.4, .93), (a, 2.1, .58), .021)
        self.block("dkbase", x - .117, x + .117, 1.33, 1.72, 1.407, 1.35)
        for j in range(4):
            for k in range(3):
                a = x - .081 + k*.061
                self.flat("dkzinc", a, a+.04, 1.38+j*.049, 1.41+j*.049, 1.412)
        self.flat("dkgreen", x-.07, x+.07, 1.61, 1.668, 1.411)
        if index in (0, 3, 5):
            self.block("dkmetal", x - 1.34, x + 1.34, 3.12, 3.70, 1.965, 1.89)
            self.flat("dk36", x - 1.30, x + 1.30, 3.16, 3.66, 1.99)
        self.barrier(x - 2.6, x + 2.6, 1.99)
        self.garden(x, index)

    def garden(self, x, index):
        # Stay inside the 6 m green strip between the facade and the service drive.
        angle = atan2(self.edge.v, self.edge.u)
        g, rng = self.g, Random(3600+index)
        g.lid(Polygon(rect(*self.at(x,2.38),5.43,.94,angle)),.062,"dk38dust",2.15)
        u = x+3.49
        bench(g,*self.at(u,3.12),angle)
        g.solids.append(rect(*self.at(u+.26,3.12),3.27,.66,angle))
        g.lid(Polygon(rect(*self.at(u+.26,3.27),3.62,1.39,angle)),.061,"dk38dust",2.7)
        start=x+5.74
        end=x+9.12
        color=("dkflaked","dk45green","dkblue")[index%3]
        g.lid(Polygon(rect(*self.at((start+end)*.5,3.02),end-start,2.16,angle)),.045,"dkearth",2.7)
        for i in range(5):
            a=start+(end-start)*i/4
            self.pipe((a,4.14,.02),(a,4.14,rng.uniform(.57,.68)),.023,color)
        for z in (.21,.54):
            self.pipe((start,4.14,z),(end,4.14,z),.022,color)
        for j in range(12):
            a=rng.uniform(start+.12,end-.12)
            d=rng.uniform(2.07,3.87)
            h=rng.uniform(.22,.68)
            self.pipe((a,d,.04),(a+.025,d,h),.011,"dkgreen")
            self.block(rng.choice(("dkivory","dkyellow","dkrose")),a-.042,a+.085,h-.026,h+.057,d+.056,d-.053)
        for a,d in ((start+.73,2.57),(end-.5,3.08),(x-6.84,3.82),(x-8.42,3.36)):
            g.trees.append((*self.at(a,d),rng.uniform(1.15,2.36),rng.choice((0,1,2,5))))

    def courtyard(self, entries):
        pitch = self.L / 48
        self.envelope36([i * pitch for i in range(1, 48)])
        for part, x in enumerate(entries):
            start = part * 8 * pitch
            self.flats(start, pitch, (1, 2, 5, 6))
            self.flat("dkrosepanel", start + pitch * 3, start + pitch * 5, BASE, TOP, .025, 3.15)
            for i in range(1, 9):
                z = BASE + i * RISE
                self.window(start + 3.5 * pitch, z + 1.27, 1.34, .86, 1, .112)
                for dz in (.3, 1.78):
                    self.window(start + 4.5 * pitch, z + dz, 2.43, .86, 2, .112)
            self.porch(x, part)
            a = start + pitch * 1.065
            self.pipe((a, .164, .34), (a, .164, HEIGHT), .072, "dkzinc")
            self.pipe((a, .164, .34), (a, .45, .12), .072, "dkzinc")
            for i in range(9):
                z = BASE + i * RISE + .42
                self.flat("dkdark", a - .108, a + .108, z, z + .084, .257)
            self.block("dkraw", x - 2.5, x + 2.5, HEIGHT, HEIGHT + 1.45, -2.9, -6.5, "dkroof")
            self.block("dkdark", x - 2.6, x + 2.6, HEIGHT + 1.45, HEIGHT + 1.57, -2.83, -6.57)
            self.flat("dkmetal", x - 1.69, x - .49, HEIGHT + .4, HEIGHT + .98, -2.86)
        for j in range(1, 6):
            self.stack((j * 8 - 1) * pitch + .057, (j * 8 + 1) * pitch - .057)
        self.flats(0, pitch, (0,))
        self.flats(40 * pitch, pitch, (7,))


def nik36(g, b, p):
    if b["id"] != NIKOPOL:
        return False
    g.volumes.append((NIKOPOL, 9, HEIGHT))
    g.lid(p, HEIGHT, "dkroof")
    for a, end in pairwise(p.exterior.coords):
        wall = PanelWall(g, a, end)
        if wall.L < 15:
            wall.gable(end[1] > a[1])
        elif end[0] > a[0]:
            wall.stadium()
        else:
            entries = sorted(dist(a, q) for q in b["pts"][:-1]
                             if 2 < dist(a, q) < wall.L - 2
                             and abs((q[0] - a[0]) * wall.edge.v - (q[1] - a[1]) * wall.edge.u) < .1)
            wall.courtyard(entries)
    return True
