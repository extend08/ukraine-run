"""Phong-tessellate the organic models (people, dogs, cats, the rider).

Each triangle becomes four; the new edge midpoints are pulled onto the
surface implied by the vertex normals, so silhouettes round out. Normals for
the displacement are averaged per position, which keeps shared edges
watertight even across hard-shaded seams; the shading normals, UVs and
colours of the new vertices are interpolated from the triangle itself.
Run python -B tools/unreal/smooth_models.py [--passes N] files...
Originals are kept in build/flat_models (outside the packaged content) and
reused as input, so running it again does not smooth twice.
"""
import argparse
import struct
from pathlib import Path

import numpy as np

HEADER = struct.Struct("<4sI")
SECTION = struct.Struct("<32sI")
VERTEX = np.dtype([("p", "<f4", 3), ("n", "<f4", 3), ("uv", "<f4", 2), ("rgb", "u1", 4)])


def read(path):
    b = Path(path).read_bytes()
    magic, n = HEADER.unpack_from(b, 0)
    off = HEADER.size
    out = []
    for _ in range(n):
        name, count = SECTION.unpack_from(b, off)
        off += SECTION.size
        v = np.frombuffer(b, VERTEX, count, off).copy()
        off += count * VERTEX.itemsize
        out.append((name, v))
    assert off == len(b), path
    return magic, out


def write(path, magic, sections):
    parts = [HEADER.pack(magic, len(sections))]
    for name, v in sections:
        parts += [SECTION.pack(name, len(v)), v.tobytes()]
    Path(path).write_bytes(b"".join(parts))


def tessellate(v, alpha=.75):
    t = v.reshape(-1, 3)
    p = t["p"].astype(np.float64)
    n = t["n"].astype(np.float64)
    # Average normals over every corner at the same position (0.01 mm grid).
    key = np.round(p.reshape(-1, 3) * 100).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv, n.reshape(-1, 3))
    acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
    smooth = acc[inv].reshape(-1, 3, 3)

    def project(q, a, na):
        return q - ((q - a) * na).sum(-1, keepdims=True) * na

    def mid(i, j):
        a, b = p[:, i], p[:, j]
        q = (a + b) / 2
        phong = (project(q, a, smooth[:, i]) + project(q, b, smooth[:, j])) / 2
        pos = (1 - alpha) * q + alpha * phong
        out = np.empty(len(t), VERTEX)
        out["p"] = pos
        nn = n[:, i] + n[:, j]
        out["n"] = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
        out["uv"] = (t["uv"][:, i] + t["uv"][:, j]) / 2
        out["rgb"] = ((t["rgb"][:, i].astype(np.int32) + t["rgb"][:, j]) // 2).astype(np.uint8)
        return out

    m01, m12, m20 = mid(0, 1), mid(1, 2), mid(2, 0)
    c0, c1, c2 = t[:, 0], t[:, 1], t[:, 2]
    tris = np.stack([np.stack([c0, m01, m20], 1), np.stack([m01, c1, m12], 1),
                     np.stack([m20, m12, c2], 1), np.stack([m01, m12, m20], 1)], 1)
    return tris.reshape(-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--extra", default="", help="section indices that get one more pass, e.g. 1,8,9,12")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    for f in map(Path, args.files):
        flat = Path(__file__).resolve().parents[2] / "build/flat_models" / (f.stem + ".flat.dmesh")
        flat.parent.mkdir(parents=True, exist_ok=True)
        if not flat.exists():
            flat.write_bytes(f.read_bytes())
        magic, sections = read(flat)
        before = sum(len(v) for _, v in sections) // 3
        for _ in range(args.passes):
            sections = [(name, tessellate(v)) for name, v in sections]
        extra = {int(k) for k in args.extra.split(",") if k.strip()}
        sections = [(name, tessellate(v) if i in extra else v) for i, (name, v) in enumerate(sections)]
        write(f, magic, sections)
        print(f.name, before, "->", sum(len(v) for _, v in sections) // 3, "triangles")


if __name__ == "__main__":
    main()
