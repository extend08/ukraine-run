"""Convert the built Dnipro district into streamable, texture-sorted UE meshes.

The metadata keeps the game's original (east, north) metres. The mesh records
are absolute, centre-relative UE centimetres with +X north and +Y east.
Run with Python 3.11+ and the workspace requirements, from any directory.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import math
import re
import struct
from collections import defaultdict
from io import BytesIO
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image

from surfaces_hd import SETS

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "Unreal/UkraineRun/Content/DniproData"
FIRST = "kamianske-bam"
SIDE = 140
SPAN = 2240
MID = SPAN // 2
# The playable rectangle in local metres. The original square was 0..2240 on
# both axes; the wider map keeps its coordinates and only moves the edges.
X0, Y0, X1, Y1 = 0, 0, SPAN, SPAN
NX = NY = SPAN // SIDE
APRON = 530
HEADER = struct.Struct("<4sI")
SECTION = struct.Struct("<32sI")
VERTEX = np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("uv", "<f4", 2), ("rgb", "u1", 4)])


def city_folder(slug):
    """The first city lies in DniproData itself, the others in Cities."""
    return DEFAULT_OUTPUT if slug == FIRST else DEFAULT_OUTPUT / "Cities" / slug


def read_world(path):
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith("const WORLD=") or not text.endswith(";"):
        raise ValueError(f"Unsupported source envelope in {path}")
    metadata = json.loads(text[len("const WORLD=") : -1])
    if metadata["span"] != SPAN:
        raise ValueError(f"Expected a {SPAN} metre map")
    global X0, Y0, X1, Y1, NX, NY
    X0, Y0, X1, Y1 = metadata.get("bounds", [0, 0, SPAN, SPAN])
    if any(v % SIDE for v in (X0, Y0, X1, Y1)):
        raise ValueError("Map bounds must fall on the 140 m tile grid")
    NX, NY = (X1 - X0) // SIDE, (Y1 - Y0) // SIDE
    raw = gzip.decompress(base64.b64decode(metadata.pop("xyz"), validate=True))
    materials = metadata.pop("materials")
    batches = metadata.pop("batches")
    if set(batches) - set(materials) or "dkgrass" not in materials:
        raise ValueError("Missing texture for a mesh section")
    if any(not re.fullmatch(r"[a-z0-9_]{1,31}", name) for name in materials):
        raise ValueError("Texture names must fit a 32-byte ASCII C string")
    vertices = np.frombuffer(raw, dtype="<f4").reshape(-1, 5)
    if sum(batches.values()) != len(vertices) or not np.isfinite(vertices).all():
        raise ValueError("Source vertex count or values are invalid")
    meshes = {}
    pos = 0
    for name, count in batches.items():
        if count < 0 or count % 3:
            raise ValueError(f"Bad vertex count for {name}")
        meshes[name] = vertices[pos : pos + count].reshape(-1, 3, 5)
        pos += count
    return metadata, meshes, materials


def textures(directory, materials, shared=None):
    """The first city fills the shared folder. Another city keeps in its own
    folder only what differs from it, so no city can repaint a sign of another
    one that happens to have the same name."""
    directory.mkdir(parents=True, exist_ok=True)
    needed = set()
    for name, uri in materials.items():
        kind, payload = uri.split(",", 1)
        ext = {"data:image/jpeg;base64": ".jpg", "data:image/png;base64": ".png"}[kind]
        raw = base64.b64decode(payload, validate=True)
        with Image.open(BytesIO(raw)) as im:
            im.verify()
        # Preserve the exact source compression, colour space and orientation.
        # The scans of surfaces_hd.py stay.
        common = (shared or directory) / (name + ext)
        if common.exists() and (name in SETS or common.read_bytes() == raw):
            continue
        path = directory / (name + ext)
        needed.add(path)
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
    if shared:
        for old in set(directory.iterdir()) - needed:
            old.unlink()


def clip(points, axis, limit, above):
    """Clip one convex polygon and interpolate XYZ and UV at the same time."""
    result = []
    if not points:
        return result
    prev = points[-1]
    inside = prev[axis] >= limit if above else prev[axis] <= limit
    for p in points:
        keep = p[axis] >= limit if above else p[axis] <= limit
        if keep != inside:
            # Use the same endpoint order on both sides of a shared edge.
            a, b = (prev, p) if prev[axis] < p[axis] else (p, prev)
            t = (limit - a[axis]) / (b[axis] - a[axis])
            result.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
        if keep:
            result.append(p)
        prev, inside = p, keep
    return result


def partition(tris):
    """Keep whole triangles on a vectorized path. Clip long spans, e.g. roads."""
    keys = np.floor((tris[:, :, :2] - (X0, Y0)) / SIDE)
    keys = np.stack((np.clip(keys[:, :, 0], 0, NX - 1), np.clip(keys[:, :, 1], 0, NY - 1)), axis=2).astype(np.int32)
    lo, hi = keys.min(axis=1), keys.max(axis=1)
    whole = np.all(lo == hi, axis=1)
    bins = defaultdict(list)
    ids = lo[:, 0] + NX * lo[:, 1]
    order = np.flatnonzero(whole)
    order = order[np.argsort(ids[order], kind="stable")]
    for group in np.split(order, np.flatnonzero(np.diff(ids[order])) + 1):
        if len(group):
            bins[int(ids[group[0]])].append(tris[group])
    split = defaultdict(list)
    for f in np.flatnonzero(~whole):
        x0, y0 = lo[f]
        x1, y1 = hi[f]
        tri = tris[f].tolist()
        # Keep curb and wall overhangs beyond the playable boundary on the
        # outermost tiles, just like the larger continuous grass plane.
        for col in range(x0, x1 + 1):
            poly = clip(tri, 0, X0 + col * SIDE, True) if col > x0 else tri
            if col < x1:
                poly = clip(poly, 0, X0 + (col + 1) * SIDE, False)
            for row in range(y0, y1 + 1):
                piece = clip(poly, 1, Y0 + row * SIDE, True) if row > y0 else poly
                if row < y1:
                    piece = clip(piece, 1, Y0 + (row + 1) * SIDE, False)
                for i in range(2, len(piece)):
                    split[col + row * NX].append((piece[0], piece[i - 1], piece[i]))
    for cell, faces in split.items():
        bins[cell].append(np.asarray(faces, dtype=np.float64))
    return bins


def add_grass(bins, holes=()):
    """Equivalent to the 3,300 m plane with 550 texture repeats in render.js.
    Sunken ground (world "holes", e.g. the ATB forecourt) is cut out of the
    plane; the scene supplies its own lowered grass there."""
    from shapely import Polygon, box, constrained_delaunay_triangles, orient_polygons, union_all
    ex = [X0 - APRON, *range(X0 + SIDE, X1, SIDE), X1 + APRON]
    ey = [Y0 - APRON, *range(Y0 + SIDE, Y1, SIDE), Y1 + APRON]
    cut = union_all([Polygon(ring) for ring in holes]) if holes else None

    def point(i, j):
        x, y = ex[i], ey[j]
        return x, y, 0, (x - ex[0]) / 6, (y - ey[0]) / 6

    for row in range(NY):
        for col in range(NX):
            square = box(ex[col], ey[row], ex[col + 1], ey[row + 1])
            if cut is not None and square.intersects(cut):
                faces = []
                for t in constrained_delaunay_triangles(square.difference(cut)).geoms:
                    pts = list(orient_polygons(t).exterior.coords)[:3]
                    faces.append([(x, y, 0, (x - ex[0]) / 6, (y - ey[0]) / 6) for x, y in pts])
                bins[col + NX * row].append(np.asarray(faces, dtype=np.float64))
                continue
            a, b = point(col, row), point(col + 1, row)
            c, d = point(col + 1, row + 1), point(col, row + 1)
            bins[col + NX * row].append(np.asarray([(a, b, c), (a, c, d)]))


def street_furniture(meta, meshes):
    """Bake the tapered street lamps and tram contact network from decor.js."""
    arms = defaultdict(list)
    lamps = []
    rails = []
    streets = defaultdict(list)
    for road in meta["roads"]:
        rail = road["kind"] == "tram"
        if not rail and road["width"] < 5:
            continue
        margin = 1.54 if rail else road["width"] * 0.5 + 0.47
        for (x, y), (X, Y) in pairwise(road["pts"]):
            dx, dy = X - x, Y - y
            d2 = dx * dx + dy * dy
            if d2 < 0.0001:
                continue
            if rail:
                rails.append((x, y, X, Y, math.sqrt(d2)))
            for i in range(
                math.floor((min(x, X) - margin) / 24), math.floor((max(x, X) + margin) / 24) + 1
            ):
                for j in range(
                    math.floor((min(y, Y) - margin) / 24), math.floor((max(y, Y) + margin) / 24) + 1
                ):
                    streets[i, j].append((x, y, dx, dy, d2, margin))

    def clear(x, y):
        for u, v, dx, dy, d2, r in streets[math.floor(x / 24), math.floor(y / 24)]:
            t = min(1, max(0, ((x - u) * dx + (y - v) * dy) / d2))
            if (x - u - dx * t) ** 2 + (y - v - dy * t) ** 2 < r * r:
                return False
        return True

    def rod(mat, a, b, radius, sides=4):
        arms[mat, sides].append((*a, *b, radius))

    masts = 0
    for x, y, a, kind in meta["lights"]:
        dx, dy = -math.sin(a), math.cos(a)
        if kind == "rail":
            span = next(
                (t for t in (2.88, -2.88, 4.22, -4.22, 5.6, -5.6) if clear(x + dx * t, y + dy * t)),
                None,
            )
            if span is None:
                continue
            X, Y = x + span * dx, y + span * dy
            rod("dkcon", (X, Y, -0.1), (X, Y, 7.4), 0.146, 6)
            rod("dkmetal", (X, Y, 6.37), (x, y, 6.37), 0.062)
            rod("dkdark", (X, Y, 7.27), (x, y, 6.38), 0.03)
            rod("dkdark", (x, y, 6.38), (x, y, 5.63), 0.035)
            rod("dkoxide", (x, y, 6.24), (x, y, 6.04), 0.084)
            masts += 1
        elif clear(x, y):
            rod("dkcon", (x, y, -0.05), (x, y, 6.36), 0.139, 6)
            rod("dkivory", (x, y, 0.01), (x, y, 1.19), 0.162)
            prev = (x, y, 6.1)
            for k in range(1, 8):
                theta = k * math.pi / 14
                reach = 2.37 * (1 - math.cos(theta))
                tip = x + dx * reach, y + dy * reach, 6.1 + 2.02 * math.sin(theta)
                rod("dkmetal", prev, tip, 0.048)
                prev = tip
            lamps.append((x + dx * 2.51, y + dy * 2.51, dx, dy))
    for x, y, X, Y, d in rails:
        rod("dkdark", (x, y, 5.62), (X, Y, 5.62), 0.028)
        count = math.ceil(d / 36)
        du, dv = (X - x) / count, (Y - y) / count
        for i in range(count):
            u, v = x + du * i, y + dv * i
            mid = u + du * 0.5, v + dv * 0.5, 6.10
            rod("dkmetal", (u, v, 6.35), mid, 0.019)
            rod("dkmetal", mid, (u + du, v + dv, 6.35), 0.019)
            if d > 8:
                rod("dkdark", mid, (*mid[:2], 5.62), 0.016)

    def quads(name, faces):
        xyz = faces.reshape(-1, 4, 3)
        uv = np.broadcast_to([(0, 0), (1, 0), (1, 1), (0, 1)], (*xyz.shape[:-1], 2))
        tris = np.concatenate((xyz, uv), axis=-1)[:, (0, 1, 2, 0, 2, 3), :].reshape(-1, 3, 5)
        meshes[name] = np.concatenate((meshes[name], tris)) if name in meshes else tris

    for (mat, sides), rods in arms.items():
        rows = np.asarray(rods)
        start, end = rows[:, :3], rows[:, 3:6]
        direction = end - start
        direction /= np.linalg.norm(direction, axis=1)[:, None]
        baseline = np.broadcast_to([0.0, 0.0, 1.0], direction.shape).copy()
        baseline[np.abs(direction[:, 2]) > 0.95] = [1.0, 0.0, 0.0]
        u = np.cross(direction, baseline)
        u /= np.linalg.norm(u, axis=1)[:, None]
        v = np.cross(direction, u)
        angles = np.arange(sides)[None, :, None] * (2 * math.pi / sides)
        radial = (np.cos(angles) * u[:, None] + np.sin(angles) * v[:, None]) * rows[
            :, 6, None, None
        ]
        bot = start[:, None] + radial
        top = end[:, None] + radial * (0.59 if sides == 6 else 0.78)
        quads(mat, np.stack((bot, np.roll(bot, -1, 1), np.roll(top, -1, 1), top), axis=2))
    if lamps:
        poses = np.asarray(lamps)
        axis = poses[:, None, 2:4]
        normal = axis[:, :, ::-1] * [-1, 1]
        for name, z, length, h, w in (
            ("dkmetal", 8.12, 1.09, 0.21, 0.445),
            ("dklamp", 7.989, 0.919, 0.081, 0.382),
        ):
            xy = (
                poses[:, None, :2]
                + axis * (length * 0.5) * np.array([-1, 1, 1, -1])[None, :, None]
                + normal * (w * 0.5) * np.array([-1, -1, 1, 1])[None, :, None]
            )
            bottom = np.concatenate((xy, np.full((*xy.shape[:-1], 1), z - h * 0.5)), axis=2)
            top = bottom + [0, 0, h]
            quads(
                name, np.stack((bottom, np.roll(bottom, -1, 1), np.roll(top, -1, 1), top), axis=2)
            )
            quads(name, np.concatenate((top, bottom[:, ::-1])))
    meta["streetLamps"] = len(lamps)
    meta["tramMasts"] = masts
    print(f"{len(lamps):,} lamps, {masts} tram masts, {len(rails)} track spans")


def cross(p):
    # Swapping east and north changes handedness. UE's front normal is
    # (C-A) x (B-A), so the original vertex order remains unchanged.
    xyz = p.astype(np.float64, copy=False)
    return np.cross(xyz[:, 2] - xyz[:, 0], xyz[:, 1] - xyz[:, 0])


def encode(tris):
    v = np.empty(tris.shape[:2], dtype=VERTEX)
    v["p"][:, :, 0] = (tris[:, :, 1] - MID) * 100
    v["p"][:, :, 1] = (tris[:, :, 0] - MID) * 100
    v["p"][:, :, 2] = tris[:, :, 2] * 100
    v["uv"][:, :, 0] = tris[:, :, 3]
    v["uv"][:, :, 1] = 1 - tris[:, :, 4]
    v["rgb"] = 255
    # Compute normals AFTER conversion to the stored precision. A clipping
    # boundary can reduce a sliver to a line at single-precision resolution.
    normal = cross(v["p"])
    size = np.linalg.norm(normal, axis=1)
    # Drop sub-millimetre slivers whose normals become unstable after a cut.
    keep = size > 0.005
    v = v[keep]
    v["n"] = (normal[keep] / size[keep, None])[:, None, :]
    return v.tobytes()


def export(source, output, shared=None):
    meta, meshes, materials = read_world(source)
    textures(output / "Textures", materials, shared and shared / "Textures")
    directory = output / "World"
    directory.mkdir(parents=True, exist_ok=True)
    cells = [{} for _ in range(NX * NY)]
    for old in directory.glob("*.dmesh"):
        old.unlink()
    meta["sourceTriangles"] = sum(map(len, meshes.values()))
    street_furniture(meta, meshes)
    meshes.setdefault("dkgrass", np.empty((0, 3, 5)))  # the plane below stands on it
    for name, tris in meshes.items():
        bins = partition(tris)
        if name == "dkgrass":
            add_grass(bins, meta.get("holes", ()))
        for cell, arrays in bins.items():
            blob = encode(np.concatenate(arrays, dtype=np.float64))
            if blob:
                cells[cell][name] = blob
    meta["tiles"] = []
    meta["tileSize"] = SIDE
    for cell, sections in enumerate(cells):
        row, col = divmod(cell, NX)
        path = directory / f"{col}_{row}.dmesh"
        total = 0
        with path.open("wb") as stream:
            stream.write(HEADER.pack(b"DRN1", len(sections)))
            for name, blob in sections.items():
                count = len(blob) // VERTEX.itemsize
                stream.write(SECTION.pack(name.encode("ascii"), count))
                stream.write(blob)
                total += count // 3
        meta["tiles"].append(
            {
                "file": path.relative_to(output).as_posix(),
                "x": (Y0 + (row + 0.5) * SIDE - MID) * 100,
                "y": (X0 + (col + 0.5) * SIDE - MID) * 100,
                "triangles": total,
                "sections": len(sections),
            }
        )
    meta["triangles"] = sum(t["triangles"] for t in meta["tiles"])
    (output / "world.json").write_text(
        json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    city = meta["city"]
    if city["slug"] != FIRST:
        about = {key: city[key] for key in ("title", "authors")}
        (output / "about.json").write_text(json.dumps(about, ensure_ascii=False), encoding="utf-8")
    print(
        f"{meta['sourceTriangles']:,} source triangles, {meta['triangles']:,} with ground and tile splits, "
        f"{len(meta['tiles'])} tiles, {len(materials)} textures, {len(meta['places'])} locations"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", default=FIRST, help="folder in cities/")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="DniproData folder")
    args = parser.parse_args()
    first = args.city == FIRST
    source = args.source or ROOT / "build" / ("" if first else args.city) / "world.js"
    export(source, args.output if first else args.output / "Cities" / args.city, args.output)
