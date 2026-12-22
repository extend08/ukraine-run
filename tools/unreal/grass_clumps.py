"""Grass clumps for the instanced lawns and verges (StreetVerge.cpp).

Each clump is a tuft of curved, tapering blades of real geometry (no alpha
cards), written as binary glTF with three levels of detail per variant:

  A  lush summer grass, 18-40 cm
  B  tall unmown grass going to seed, straw-tipped, 30-65 cm
  C  short trodden grass, 6-16 cm

Vertex colour: R per-blade shade, G height along the blade (0 root, 1 tip,
for root darkening and for the wind), B per-blade dryness. Normals lean to
the sky so thin blades never go black from behind. Units are metres here;
the importer converts to centimetres. Run:
    python tools/unreal/grass_clumps.py
Writes C:/ai/data/grass/SM_Grass_<V>_LOD<n>.glb.
"""
from math import cos, pi, sin
from pathlib import Path
from random import Random

import numpy as np
import trimesh

OUT = Path('C:/ai/data/grass')
VARIANTS = {
    # blades per LOD, segments per LOD, height range m, width m, spread radius m, curl, dryness
    'A': dict(blades=(56, 22, 9), segs=(4, 2, 1), height=(.18, .40), width=(.006, .010), spread=.17, curl=.35, dry=(.0, .35)),
    'B': dict(blades=(40, 18, 8), segs=(5, 3, 1), height=(.30, .65), width=(.005, .009), spread=.20, curl=.5, dry=(.35, .9)),
    'C': dict(blades=(64, 24, 10), segs=(3, 2, 1), height=(.06, .16), width=(.005, .008), spread=.15, curl=.2, dry=(.1, .55)),
}


def clump(spec, lod, seed):
    rng = Random(seed)
    count, segs = spec['blades'][lod], spec['segs'][lod]
    widen = (spec['blades'][0] / count) ** .5   # fewer, wider blades keep the coverage at distance
    pos, nor, col, uv, faces = [], [], [], [], []
    for b in range(count):
        a = rng.uniform(0, 2 * pi)
        r = spec['spread'] * rng.random() ** .6
        root = np.array([cos(a) * r, sin(a) * r, 0.])
        h = rng.uniform(*spec['height']) * (1. - .35 * r / spec['spread'])
        w = rng.uniform(*spec['width']) * widen
        lean_dir = rng.uniform(0, 2 * pi)
        lean = np.array([cos(lean_dir), sin(lean_dir), 0.]) * h * rng.uniform(.15, .45 + spec['curl'])
        face_dir = lean_dir + pi / 2 + rng.uniform(-.6, .6)
        across = np.array([cos(face_dir), sin(face_dir), 0.])
        shade = rng.uniform(.6, 1.)
        dry = rng.uniform(*spec['dry'])
        base = len(pos)
        rows = segs + 1
        for s in range(rows):
            t = s / segs
            # Arc: the lean grows with the square of the height, the tip droops.
            centre = root + lean * t * t + np.array([0, 0, h * (t - .18 * spec['curl'] * t ** 3)])
            half = w * (1. - t) ** .8 if s < segs else 0.
            normal = np.cross(across, np.array([0, 0, 1.]) + lean / max(h, 1e-3) * 2 * t)
            normal = normal / (np.linalg.norm(normal) + 1e-9)
            up = normal * .35 + np.array([0, 0, 1.])
            up /= np.linalg.norm(up)
            for side in (-1, 1):
                pos.append(centre + across * half * side)
                nor.append(up)
                col.append((shade, t, dry, 1.))
                uv.append(((side + 1) / 2, t))
        for s in range(segs):
            i = base + s * 2
            if s < segs - 1:
                faces += [(i, i + 1, i + 3), (i, i + 3, i + 2)]
            else:
                faces += [(i, i + 1, i + 3)]   # the tip row collapses to a point
    mesh = trimesh.Trimesh(vertices=np.array(pos), faces=np.array(faces), process=False)
    mesh.vertex_normals = np.array(nor)
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uv))
    mesh.visual.vertex_attributes['color'] = (np.array(col) * 255).astype(np.uint8)
    return mesh, np.array(col)


def write(mesh, colors, path):
    # trimesh drops vertex colours when a texture visual is attached; build
    # the scene with a ColorVisuals copy that keeps the UVs as an attribute.
    # glTF is Y-up: (x, y, z) here becomes (x, z, -y) there.
    v, n = np.asarray(mesh.vertices), np.asarray(mesh.vertex_normals)
    m = trimesh.Trimesh(vertices=np.c_[v[:, 0], v[:, 2], -v[:, 1]], faces=mesh.faces, process=False,
                        vertex_normals=np.c_[n[:, 0], n[:, 2], -n[:, 1]])
    m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=(colors * 255).astype(np.uint8))
    m.export(path, file_type='glb')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, spec in VARIANTS.items():
        for lod in range(3):
            mesh, colors = clump(spec, lod, seed=ord(name) * 31 + 17)
            path = OUT / f'SM_Grass_{name}_LOD{lod}.glb'
            write(mesh, colors, path)
            print(path.name, len(mesh.faces), 'triangles')


if __name__ == '__main__':
    main()
