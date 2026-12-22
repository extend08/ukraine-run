"""Bake the summer broadleaf, poplar, coppice and hedge prototypes for UkraineRun.

The local origin is the centre of the root flare. A prototype is exactly
100 cm tall in Unreal space, before instance rotation and height scaling.
Use --materials to rebuild the engine texture atlas from the CC0 scans
at https://polyhaven.com/a/island_tree_01 and https://polyhaven.com/a/bark_brown_01.
The 1K inputs are cached in build/canopy and checked against Poly Haven metadata.
"""

import hashlib
import math
import random
import struct
import sys
import urllib.request
from pathlib import Path

import numpy as np


MODELS = Path(__file__).resolve().parents[2] / "Unreal/UkraineRun/Content/DniproData/Models"
UP = np.array([0., 0., 1.])
GOLDEN = math.radians(137.508)
PACKED = struct.Struct("<8f4B")


def materials():
    from PIL import Image, ImageDraw
    cache = Path(__file__).resolve().parents[2] / "build/canopy"
    cache.mkdir(parents=True, exist_ok=True)
    out = MODELS.parent / "Textures"

    def scan(file, md5):
        slug, directory = (("island_tree_01", "Models") if file.startswith("island")
                           else ("bark_brown_01", "Textures"))
        dest = cache / f"{file}_1k.jpg"
        if not dest.is_file():
            url = f"https://dl.polyhaven.org/file/ph-assets/{directory}/jpg/1k/{slug}/{dest.name}"
            request = urllib.request.Request(url, headers={"User-Agent": "UkraineRun/0.3 foliage bake"})
            with urllib.request.urlopen(request, timeout=30) as stream:
                dest.write_bytes(stream.read())
        if hashlib.md5(dest.read_bytes()).hexdigest() != md5:
            raise ValueError(f"Unexpected material data for {dest}")
        return Image.open(dest)

    # Each lateral shoot is built from independently rolled blades. Leave
    # sky gaps down to the secondary forks instead of a solid oval cutout.
    diffuse = scan("island_tree_01_leaves_diff", "1356cbb5a5dd1318f9f2a01eddbf03e1").convert("RGB")
    mask = scan("island_tree_01_leaves_alpha", "da7ea0a883265115f2c0f5fbc6101f8d").convert("L")
    diffuse.putalpha(mask)
    scan("bark_brown_01_diff", "b6d5dcde10b7cd1b36d70cd33a34724a").convert("RGB").save(out / "ue_bark.png")
    blades = [diffuse.crop((a, 10, b, h)) for a, b, h in [
        (12, 155, 425), (161, 353, 416), (366, 503, 387), (525, 674, 382), (697, 844, 433)]]
    blades += [diffuse.crop((a, 570, b, 1024)) for a, b in [(10, 190), (214, 372), (422, 583)]]
    size = 1024
    atlas = Image.new("RGBA", (size*2, size*2), (80, 107, 42, 0))
    for idx in range(4):
        rng = random.Random(823+97*idx)
        f = rng.uniform
        tex = Image.new("RGBA", (size, size), (80, 107, 42, 0))
        pencil = ImageDraw.Draw(tex)
        sprays = []
        stem = vec(512, 979, 0)
        bend = (-105, 73, -22, 115)[idx]
        leader = [stem]
        for j in range(1, 13):
            u = j / 12
            leader.append(vec(512+bend*u*u+f(-22, 22), 979-837*u, 0))
            pencil.line([tuple(p[:2]) for p in leader[-2:]], (77, 64, 49, 255), round(13-10*u))
        for j in range(1, 13):
            for sign in (-1, 1):
                if j > 1 and f(0, 1) < .18:
                    continue
                base = leader[j] + (leader[j-1]-leader[j]) * f(0, .79)
                length = (1-j/15) ** .46
                end = base + vec(sign*length*f(210, 421), -f(82, 238)*length, 0)
                end[:2] = np.clip(end[:2], 108, 910)
                elbow = mix(base, end, .46) + vec(f(-22, 22), f(-23, 38), 0)
                pencil.line([tuple(p[:2]) for p in (base, elbow, end)], (88, 77, 51, 255), 5)
                for m in range(6):
                    a = (mix(base, elbow, (m+1)/3) if m < 3 else mix(elbow, end, (m-2)/3))
                    b = a+vec(sign*f(15, 98), f(-104, 15) if m%2==0 else f(-25, 96), 0)
                    b[:2] = np.clip(b[:2], 88, 936)
                    pencil.line([tuple(p[:2]) for p in (a,b)], (98, 87, 57, 255), 3)
                    sprays.append((a,b, f(.65,1.18)))
        rng.shuffle(sprays)
        for a,b,shade in sprays:
            for j in range(4):
                root = mix(a,b,(j+f(.16, .97))/4)
                theta = math.atan2(*(b-a)[1::-1])+(-1 if j%2 else 1)*f(.3, 1.48)
                h = int(f(54, 97))
                w = int(h * f(.22, .67))
                mid = root + radial(theta)*(.39*h)
                if min(*mid[:2], *(size-mid[:2])) < h*.57+10:
                    continue
                # Diffuse variation is baked per leaf. White vertex values in
                # the mesh then allow the game to tint whole trees by location.
                base = rng.choice(blades).resize((w,h),Image.Resampling.BILINEAR)
                mat = np.asarray(base).copy()
                light = shade*f(.78,1.21)
                mat[:,:,:3] = np.clip(mat[:,:,:3]*np.array([1.04, 1.23, 1.46])*light,0,255)
                leaf = Image.fromarray(mat).rotate(-math.degrees(theta)-90,
                    resample=Image.Resampling.BILINEAR,expand=True)
                tex.alpha_composite(leaf,(int(mid[0]-leaf.width/2),int(mid[1]-leaf.height/2)))
        print("Twig",idx,"mask coverage",round((np.asarray(tex)[:,:,3]>87).mean(),3))
        atlas.paste(tex, ((idx%2)*size,(idx//2)*size))
    atlas.save(out/"ue_leaves.png")


def vec(x, y, z):
    return np.array([x, y, z], dtype=float)


def unit(v):
    return v / np.linalg.norm(v)


def radial(a):
    return vec(math.cos(a), math.sin(a), 0)


def mix(a, b, t):
    return a * (1 - t) + b * t


def frame(axis):
    other = UP if abs(axis[2]) < .95 else vec(1, 0, 0)
    side = unit(np.cross(axis, other))
    return side, np.cross(axis, side)


class Plant:
    def __init__(self, kind):
        self.kind = kind
        self.bush = kind == "hedge"
        self.rand = random.Random(dict(hedge=3785, poplar=979, coppice=6370, broadleaf=54461)[kind]).uniform
        self.bark = []
        self.leaves = []
        self.centre = vec(0, 0, 39) if self.bush else vec(1, 0, 60)
        self.low, self.high = vec(150, 168, 170), vec(255, 255, 242)

    @staticmethod
    def bark_face(a, b, c, normal):
        # UE front faces have clockwise winding seen from the exterior.
        if np.dot(np.cross(c[0] - a[0], b[0] - a[0]), normal) < 0:
            b, c = c, b
        return a, b, c

    def limb(self, nodes, radii, sides):
        """Tapered, continuous rings transported along a bent branch."""
        previous = None
        v = self.rand(0, 1)
        offset = self.rand(0, math.tau)
        flutes = [self.rand(.88, 1.12) for _ in range(sides)]
        for i, (point, radius) in enumerate(zip(nodes, radii)):
            tangent = unit(nodes[min(i + 1, len(nodes) - 1)] - nodes[max(0, i - 1)])
            if previous is None:
                x, _ = frame(tangent)
            else:
                # Project the previous ring's axis so an elbow doesn't twist its UVs.
                x = unit(x - tangent * np.dot(tangent, x))
                v -= np.linalg.norm(point - nodes[i - 1]) / (36. if self.bush else 10.8)
            y = np.cross(tangent, x)
            shade = min(1., point[2] * .085)
            tint = mix(vec(187, 188, 196), vec(235, 243, 254), shade)
            wrap = 2 if radii[0] > 2.1 and not self.bush else 1
            ring = []
            for j in range(sides + 1):
                angle = math.tau * (j % sides) / sides + offset
                axis = x * math.cos(angle) + y * math.sin(angle)
                q = point + axis * radius * flutes[j % sides]
                ring.append((q, unit(axis + .035 * tangent), (wrap*j / sides, v), tint))
            if previous is not None:
                for j in range(sides):
                    a, b = previous[j:j + 2]
                    c, d = ring[j:j + 2]
                    normal = a[1] + b[1]
                    self.bark.append(self.bark_face(a, b, c, normal))
                    if radius:
                        self.bark.append(self.bark_face(b, d, c, normal))
            previous = ring

    def spray(self, base, direction, width, length, roll, value):
        """Grow one of four sparse terminal shoots out of the parent fork."""
        axis = unit(direction)
        a, b = frame(axis)
        transverse = math.cos(roll) * a + math.sin(roll) * b
        if self.rand(0, 1) < .5:
            transverse *= -1
        centre = base + axis * length * .456
        tile = int(self.rand(0, 4))%4
        tone = self.rand(-.053, .053)
        corners = []
        for u, v in ((0, 1), (1, 1), (1, 0), (0, 0)):
            p = base + axis * length * (.956 - v) + transverse * width * (u - .5)
            # Blend the local spray dome with the larger canopy dome. Neighbouring
            # cards consequently read as one crown from a distance, even edge-on.
            outward = unit((p - self.centre) * vec(1, 1, 1.25))
            local = unit(p - centre)
            normal = unit(.76 * outward + .36 * local + .47 * UP)
            level = (p[2] - self.centre[2]) / (99 if self.bush else 66)
            lum = np.clip(.505 + value + level * .41 + (.50 - v) * .45 + tone, 0, 1)
            rgb = mix(self.low, self.high, lum)
            corners.append((p, normal, ((u+tile%2)*.5, (v+tile//2)*.5), rgb))
        a, b, c, d = corners
        self.leaves.extend(((a, b, c), (a, c, d)))

    def fan(self, a, b, count, scale, value, drape=False):
        """Unequal sprays spiral around a shoot, each at a different inclination."""
        heading = unit(b - a)
        theta = self.rand(0, math.tau)
        horizontal = unit(heading + vec(0, 0, -heading[2]))
        for i in range(count):
            t = (i + self.rand(.11, .97)) / count
            base = mix(a, b, t)
            angle = theta + i * GOLDEN + self.rand(-.27, .27)
            slope = self.rand(.12, 1.52)
            if self.kind == "poplar":
                slope = self.rand(1.25, 3.4)
            elif drape and i % 3 == 0:
                slope = self.rand(-.61 if self.bush else -.93, -.20)
            direction = radial(angle) + horizontal * (.26 + .19 * t) + UP * slope
            length = scale * self.rand(.78, 1.19) * (1.10 - .19 * t)
            self.spray(base, direction, length * self.rand(.82, 1.14), length,
                       self.rand(-1.36, 1.36), value + self.rand(-.16, .14))

    def tree(self):
        # Unevenly spaced whorls, a slight dogleg in the leader, and longer
        # low limbs on the open side of the crown.
        trunk = [vec(0, 0, 0), vec(-.21, .15, 3.5), vec(-.67, .46, 11),
                 vec(-.62, 1.07, 21), vec(.4, .68, 27), vec(3.5, -.56, 41),
                 vec(1.1, -1.65, 55), vec(2.72, -.35, 68), vec(1.04, 2.25, 82.2)]
        self.limb(trunk, [3.56, 2.43, 1.88, 1.67, 1.62, 1.35, 1.07, .68, 0.], 9)
        for i, (azimuth, height, reach, rise) in enumerate((
                (17, 22, 28, 20), (133, 25, 26, 20), (234, 28, 30, 21),
                (79, 30, 27, 33), (193, 33, 29, 22), (306, 36, 33, 24),
                (148, 40, 25, 29), (262, 42, 26, 27), (17, 48, 23, 25),
                (203, 55, 17, 23), (302, 59, 13, 21), (94, 61, 13, 20))):
            lower, upper = next((a, b) for a, b in zip(trunk, trunk[1:])
                                if a[2] <= height < b[2])
            origin = mix(lower, upper, (height - lower[2]) / (upper[2] - lower[2]))
            out = radial(math.radians(azimuth))
            side = np.cross(UP, out)
            drift = self.rand(-4.1, 4.1)
            elbow = origin + out * (reach * .26) + side * drift + UP * (rise * .48)
            fork = origin + out * (reach * .63) + side * (drift - 2.1) + UP * (rise * .81)
            tip = origin + out * reach + UP * rise
            radius = 1.10 - .055 * i
            self.limb([origin, elbow, fork, tip], [radius, radius * .66, .33, 0.], 4)
            scale = self.rand(16.1, 20.2)
            self.fan(elbow, fork, 4, scale, -.085, i <= 6)
            self.fan(fork, tip, 5, scale, .02, i <= 8)
            for sign, start, count in ((-1, elbow, 6), (1, fork, 6)):
                end = (start + out * self.rand(2.1, 8.7) + side * sign * self.rand(7.2, 14.2)
                       + UP * self.rand(4.3, 12.7))
                self.limb([start, end], [.34 if sign > 0 else .46, 0.], 3)
                self.fan(start, end, count, scale * self.rand(.88, 1.13), .022, i <= 5)
        self.fan(trunk[-3], trunk[-2], 9, 20., -.071)
        self.fan(trunk[-2], trunk[-1], 14, 18., .038)

    def poplar(self):
        pole = [vec(.5*math.sin(j*1.72),.3*math.sin(j*.93),j*10.) for j in range(10)]
        self.limb(pole,[2.15,1.32,1.21,1.09,.94,.82,.62,.40,.32,0],7)
        for i in range(23):
            h = 16 + i*3.
            root = mix(pole[int(h//10)],pole[int(h//10)+1], h%10/10)
            bearing = radial(i*GOLDEN)
            tip = root + bearing*self.rand(7.,13.)*(1.-(h-16)**2*.0001) + UP*self.rand(6,12)
            self.limb([root,tip],[.52,0],3)
            self.fan(root,tip,7,self.rand(12.5,16.7),-.025)
        self.fan(pole[7],pole[9],9,13.,.08)

    def coppice(self):
        self.limb([vec(0,0,0),vec(-.77,.42,6),vec(1.25,-.55,21)],[4.8,3.35,2.62],8)
        for j in range(5):
            axis=radial(j*GOLDEN)
            start=vec(1.25,-.55,20)
            knee=start+axis*self.rand(9,15)+UP*self.rand(10,19)
            tip=knee+axis*self.rand(4,14)+UP*self.rand(27,43)
            self.limb([start,knee,tip],[1.58,1.11,0],5)
            self.fan(knee,tip,11,20.,-.04,True)
            for k in range(3):
                base=mix(knee,tip,.22+k*.31)
                end=base+radial(j*GOLDEN+(k-1)*1.64)*self.rand(9,16)+UP*self.rand(2.,14.)
                self.limb([base,end],[.69,0],3)
                self.fan(base,end,8,17.,.05,k==0)

    def shrub(self):
        for i, (azimuth, reach, height) in enumerate((
                (15, 41, 33), (74, 42, 40), (153, 42, 25), (211, 38, 32),
                (280, 38, 39), (339, 26, 62), (141, 21, 66))):
            out = radial(math.radians(azimuth))
            side = np.cross(UP, out)
            base = out * self.rand(0., 5.)
            elbow = out * (reach * .38) + side * self.rand(-7., 7.) + UP * height * .55
            tip = out * reach + UP * height
            self.limb([base, elbow, tip], [1.51, .87, 0.], 3)
            self.fan(mix(base, elbow, .50), elbow, 5, 33., -.10, i < 5)
            self.fan(elbow, tip, 9, 34., .043, i < 5)
        self.fan(vec(0, 0, 44), vec(5, -4, 68), 3, 38., .097)

    def write(self, path, budget):
        triangles = self.bark + self.leaves
        xyz = np.array([v[0] for t in triangles for v in t])
        assert len(triangles) <= budget
        # Keep the roots at z=0. Fold any skirt of the lowest sprays up at
        # ground level so even a small roadside bush is planted on the soil.
        extent = xyz.max(0) - xyz.min(0)
        diameter = dict(broadleaf=92.,hedge=142.,poplar=39.,coppice=104.)[self.kind]
        width = diameter / max(extent[:2])
        factor = vec(width, width, 100. / xyz[:, 2].max())
        out = bytearray(struct.pack("<4sI", b"DRN1", 2))
        for name, faces in ((b"ue_bark", self.bark), (b"ue_leaves", self.leaves)):
            out += struct.pack("<32sI", name, len(faces) * 3)
            for tri in faces:
                pts = []
                for p, n, uv, rgb in tri:
                    q = p * factor
                    q[2] = max(0., q[2])
                    pts.append(q)
                    out += PACKED.pack(*q, *unit(n / factor), *uv, *np.rint(rgb).astype(int), 255)
                assert np.linalg.norm(np.cross(pts[1] - pts[0], pts[2] - pts[0])) > .0001
        path.write_bytes(out)
        print(path.name, len(triangles), "triangles,", len(self.leaves) // 2, "leaf sprays")


if __name__ == "__main__":
    if "--materials" in sys.argv:
        materials()
    for kind, method, file, budget in [
        ("broadleaf","tree","tree_lush",1000), ("hedge","shrub","bush_lush",275),
        ("poplar","poplar","poplar",540), ("coppice","coppice","stump",555)]:
        plant = Plant(kind)
        getattr(plant,method)()
        plant.write(MODELS / (file + ".dmesh"), budget)
