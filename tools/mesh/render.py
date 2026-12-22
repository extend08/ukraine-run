"""Offline inspection of the original vehicle MDLs using their atlas and resting pose."""

import argparse
from pathlib import Path
import numpy as np
from PIL import Image


def read_model(path):
    out = []
    lines = iter(path.read_text("ascii").splitlines())
    for line in lines:
        if not line.startswith("node trimesh "):
            continue
        for data in lines:
            values = data.split()
            if values[0] == "position":
                pos = np.array(values[1:], dtype=float)
            if values[0] == "verts":
                points = np.array([next(lines).split() for _ in range(int(values[1]))], dtype=float) + pos
            if values[0] == "tverts":
                coords = np.array([next(lines).split() for _ in range(int(values[1]))], dtype=float)
            if values[0] == "faces":
                faces = np.array([next(lines).split() for _ in range(int(values[1]))], dtype=int)
                out.append((points[faces[:, :3]], coords[faces[:, 4:7]]))
            if values[0] == "endnode":
                break
    return tuple(map(np.concatenate, zip(*out)))


def unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def draw(triangles, uv, atlas, camera, size=520):
    # All normals and colours come from the actual exported meshes.
    n = unit(np.cross(triangles[:,1]-triangles[:,0], triangles[:,2]-triangles[:,0]))
    front = unit(np.array(camera))
    light = unit(np.array([-.5,.48,1]))
    right = unit(np.cross([0,0,1],front))
    screen = triangles @ np.stack([right,np.cross(right, front),front], axis=1)
    high, low = screen.max(axis=(0,1)), screen.min(axis=(0,1))
    screen = (screen-(high+low)/2)*size*.88/(high-low)[:2].max()
    screen[:, :, :2] += size/2
    shaded = .76+.26*np.maximum(n @ light,0)+.09*n[:,2]
    uv = (uv[:,:,:2]*[1,-1]+[0,1])*[atlas.shape[1],atlas.shape[0]]
    buffer = np.full((size,size), -np.inf)
    pixels = np.full((size,size,3), [232,236,237], dtype=np.uint8)
    for pts, tint, tex in zip(screen[n@front>0], shaded[n@front>0], uv[n@front>0]):
        x0, y0 = np.floor(pts.min(axis=0)[:2]).astype(int)
        x1, y1 = np.ceil(pts.max(axis=0)[:2]).astype(int)
        y, x = np.ogrid[y0:y1, x0:x1]
        a,b,c = pts
        ax, ay, _ = a-c
        bx, by, _ = b-c
        det = ax*by-bx*ay
        if abs(det) < 1e-8:
            continue
        u = ((x-c[0])*by - (y-c[1])*bx)/det
        v = ((y-c[1])*ax - (x-c[0])*ay)/det
        z = a[2]*u + b[2]*v + c[2]*(1-u-v)
        update = (u>=0) & (v>=0) & (u+v <= 1) & (z > buffer[y0:y1,x0:x1])
        tx,ty = ((u[update,None]*tex[0]+v[update,None]*tex[1]+
                  (1-u[update,None]-v[update,None])*tex[2])).astype(int).T
        pixels[y0:y1,x0:x1][update] = np.clip(atlas[ty,tx]*tint,0,255)
        buffer[y0:y1,x0:x1][update] = z[update]
    return pixels


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("dir", type=Path)
    args.add_argument("output", type=Path)
    cfg = args.parse_args()
    atlas = np.array(Image.open(cfg.dir / "dkauto.tga"))
    rows = []
    for cameras, models in [
        ([(-1,.51,.41),(-1,-.56,.46)], ["c_a_cow", "c_a_deer"]),
        ([(1,.59,.58),(1,.65,.43)], ["c_a_deerwhite", "c_direbadg"]),
        ([(1,.73,.32),(-1,.77,.45)], ["c_boar", "c_badger"])
    ]:
        rows.append(np.hstack([draw(*read_model(cfg.dir/(name+".mdl")), atlas, camera, 1040)
                              for camera,name in zip(cameras,models)]))
    Image.fromarray(np.vstack(rows)).resize((960,1440),Image.Resampling.LANCZOS).save(cfg.output)
