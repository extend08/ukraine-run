"""The hero's Makarov PM from a ready-made model: "Makarov PM" by Martin
Trafas (@TinoD2) on Sketchfab, CC BY 4.0
(https://sketchfab.com/3d-models/dbf03ce95c834cb7b07edba799dcd46a).

The scan lies on a table and stand with a suppressor and a sight mount: all
four are dropped.
The pistol is turned so the bore runs along +X (muzzle forward), the slide
is up (+Z) and the origin sits in the grip where the palm closes, scaled to
the real 161 mm length, then written like the cars (import_cars.build):
Models/pm.dmesh with its textures as uc_pm_<n>, and Models/pm.json with the
muzzle point in the same centimetres.
    python -B tools/unreal/import_weapon.py
"""
from pathlib import Path
import json
import struct
import sys

import numpy as np
import trimesh
from PIL import Image, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_cars as ic  # noqa: E402
from car_detail import DATA  # noqa: E402

SRC = Path('C:/ai/data/weapons/makarov/makarov_pm_4k.glb')
DROP = {'Object_20', 'Object_16', 'Object_22', 'Object_12'}  # table, suppressor, stand, sight mount
SLIDE, GRIP = 'Object_14', 'Object_10'
LENGTH = 16.1                          # cm


def parts_in_hand():
    sc = trimesh.load(SRC, force='scene')
    raw = []
    for node in sc.graph.nodes_geometry:
        if node in DROP:
            continue
        T, name = sc.graph[node]
        g = sc.geometry[name].copy()
        g.apply_transform(T)
        raw.append((node, g))
    pts = {n: g.vertices for n, g in raw}
    slide = pts[SLIDE] - pts[SLIDE].mean(0)
    axis = np.linalg.svd(slide, full_matrices=False)[2][0]
    grip = pts[GRIP].mean(0)
    # The muzzle is the end of the slide farther from the grip.
    proj = (pts[SLIDE]-grip)@axis
    if abs(proj.max()) < abs(proj.min()):
        axis = -axis
    up = pts[SLIDE].mean(0)-grip
    up -= axis*(up@axis)
    up /= np.linalg.norm(up)
    right = np.cross(axis, up)
    M = np.stack([axis, right, up])
    allv = np.concatenate([g.vertices for _, g in raw])@M.T
    s = LENGTH/(allv[:, 0].max()-allv[:, 0].min())
    origin = (grip@M.T)*s
    parts = []
    for node, g in raw:
        m = getattr(g.visual, 'material', None)
        uv = getattr(g.visual, 'uv', None)
        if uv is not None and len(uv) == len(g.vertices):
            uv = np.array(uv, float)
            uv[:, 1] = 1.-uv[:, 1]
        else:
            uv = None
        parts.append(dict(name=str(getattr(m, 'name', node)), mat=m, v=(g.vertices@M.T)*s-origin,
                          n=g.vertex_normals@M.T, f=np.array(g.faces), uv=uv))
    slide_v = (pts[SLIDE]@M.T)*s-origin
    muzzle = [float(slide_v[:, 0].max()), 0., float(np.median(slide_v[:, 2]))]
    return parts, muzzle


def main():
    parts, muzzle = parts_in_hand()
    ic.load = lambda cfg: parts
    # Blued steel: the model's grey albedo expects a metallic map our lacquer
    # material lacks, so it is darkened and given a slight gloss.
    ic.rough_of = lambda name, m, paint: .34
    textures = {}
    sections, lo, hi, _ = ic.build('pm', dict(paint=[], budget=200000), None, textures)
    blob = struct.pack('<4sI', b'DRN1', len(sections))
    for sec, v in sections:
        blob += struct.pack('<32sI', sec.encode(), len(v))+v.tobytes()
    (DATA/'Models'/'pm.dmesh').write_bytes(blob)
    for tid, (slug, tex) in textures.items():
        im = ImageEnhance.Brightness(tex.convert('RGB')).enhance(.42)
        if max(im.size) > 2048:
            im = im.resize((2048, 2048*im.size[1]//im.size[0]), Image.LANCZOS)
        im.save(DATA/'Textures'/(slug+'.png'))
    (DATA/'Models'/'pm.json').write_text(json.dumps(dict(muzzle=[round(c, 2) for c in muzzle],
        credit='"Makarov PM" by Martin Trafas (@TinoD2), CC BY 4.0, '
               'https://sketchfab.com/3d-models/dbf03ce95c834cb7b07edba799dcd46a')), encoding='utf8')
    print('pm', ' '.join(s for s, _ in sections), 'tris', sum(len(v) for _, v in sections)//3,
          'box', lo.round(1), hi.round(1), 'muzzle', [round(c, 1) for c in muzzle])


if __name__ == '__main__':
    main()
