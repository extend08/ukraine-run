"""Put ready-made cars from Sketchfab (CC BY 4.0) into the Ukraine Run fleet.

The GLB files sit in C:/ai/cars_src (downloaded by hand through Sketchfab,
see CARS for each source). Run after car_detail.py, which still writes the
ue_car atlas these cars use for their plain-coloured parts:
    python -B tools/unreal/import_cars.py
Each fleet slot gets a model of a similar size (SLOTS), turned to +X front,
+Y right, +Z up in cm, scaled to the real car's length, standing on Z=0.
Sections: ue_car (plain colours through the lacquer material; the body
paint takes the slot's colour from car_detail.PALETTE), ue_glass
(translucent) and uc_<car>_<n> (the model's own colour textures, also
through the lacquer material). Heavy plain-coloured meshes are decimated.
Updates fleet.json (name, length, width) and writes cars_credits.txt.
"""
from pathlib import Path
import json
import struct
import sys

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from car_detail import DATA, VERTEX, PALETTE  # noqa: E402

SRC = Path('C:/ai/cars_src')
BUDGET = 90000  # triangles per car

CARS = {
    'vaz2107': dict(file='vaz_2107.glb', length=414.5, forward='-z', paint=['Material_60'], name='ВАЗ 2107',
                    # Rubber mud flaps; the tail lamps' clear covers become
                    # lenses: reversing light, stop and tail, turn signal.
                    recolor={'Material_59': '1b1b1c'}, drop=['Material_37'],
                    lens={'Material_57': [(0, 'd9d4c8'), (43, 'a3130f'), (56.5, 'd9701a')]},
                    credit='"Vaz 2107" by Ford mondeo (@tnikita)', uid='4315e4d4f2aa48a7afe22ae759931f23'),
    'vaz2109': dict(file='vaz_2109.glb', length=400.6, forward='-z', paint=['2109'], name='ВАЗ 2109',
                    credit='"VAZ 2109" by Ford mondeo (@tnikita)', uid='cae567b477284a0c978da6e68d660200'),
    'niva': dict(file='lada_niva.glb', length=374., forward='+z', paint=[], name='ВАЗ 2121 «Нива»',
                 credit='"Lada Niva" by Greg McKechnie (@mckechniegreg6)', uid='26ebf5872bce4ff4ad2baee41882d6b2'),
    'lanos': dict(file='daewoo_lanos_5-door.glb', length=407.4, forward='+z', drop=['material_0'],
                  paint=['Car_Paint_PL', 'Procedural_Car_Paint'], name='Daewoo Lanos',
                  credit='"Daewoo Lanos 5-door" by ORO_POPROSTU (@oro_poprostu)', uid='f7d2a1ba5e7d49a0aedf5374cc724b83'),
    'lanos_lp': dict(file='low-poly_daewoo_lanos.glb', length=423.7, forward='-x', paint=['blue_body'],
                     name='Daewoo Lanos', credit='"low-poly Daewoo Lanos" by D_U (@DU1701)',
                     uid='537cf27c1f354cd79c4d990759d2da4c'),
    'nexia': dict(file='daewoo_-_nexiacielo.glb', length=448.2, forward='+z', paint=[], name='Daewoo Nexia',
                  credit='"Daewoo - Nexia\\Cielo" by sMoKi (@vsevolod_smoki)', uid='90006f59fd594d2b95f1469f651491f1'),
    'w124': dict(file='mercedes-benz_e-class_w124_unfinished.glb', length=474., forward='+z', paint=['CarPaint'],
                 name='Mercedes-Benz W124', credit='"Mercedes-Benz E-class W124 (unfinished)" by OverLord (@San.Dro)',
                 uid='4b468dbe4b6d4ca994bc7066b90781e2'),
    # Decimating the Golf tore holes in its doors: it keeps all 117k triangles.
    'golf2': dict(file='vw_golf_2.glb', length=398.5, forward='+z', paint=['phong4SG'], name='Volkswagen Golf II', budget=120000,
                  credit='"VW Golf 2" by Teofels (@teofels)', uid='c9f47e2e291241d2a490adab1d1ca921'),
    'logan': dict(file='renault_logan_2004.glb', length=425., forward='+z', paint=[], name='Renault Logan',
                  credit='"Renault Logan 2004" by Denis Petrushin (@goooddenis)', uid='e4f9463f6e004b90bb977d12f6375b9c'),
    'gazel': dict(file='gaz_322132.glb', length=554., forward='+z', paint=['material_50', 'Standardmater13'],
                  # The cab's outer skin shares a grey material with the inside:
                  # paint only the faces on the doors, wings and bonnet.
                  paint_faces={'Standardmater18': lambda c, n: (c[:, 0] > 55) & (
                      (np.abs(c[:, 1]) > 84) | ((c[:, 0] > 175) & (n[:, 2] > .5)))}, name='ГАЗель 322132',
                  credit='"Gaz 322132" by Ford mondeo (@tnikita)', uid='48d9f765ae454cab9c527029f8b86a51',
                  colors=['e0a73a', 'e8e6df']),
}

# Driver's seat per model, cm: hip point behind the front axle, its height
# above the road, the floor under the pedals, and the steering wheel's
# centre ahead of and above the hips. The ready-made driving clip sits bolt
# upright (on the MetaHuman its head top is ~96 cm over the hips), so seat()
# drops the hips below the typical height wherever the roof would cut the
# head; the GAZelle driver sits high over a tall floor with a flat wheel.
HEAD_TOP = 96
SEATS = {
    'vaz2107': (128, 52, 28, 44, 36), 'vaz2109': (131, 48, 26, 50, 37), 'niva': (110, 58, 41, 42, 36),
    'lanos': (136, 48, 26, 51, 37), 'lanos_lp': (136, 48, 26, 51, 37), 'nexia': (137, 48, 26, 51, 37),
    'w124': (147, 47, 25, 52, 37), 'golf2': (126, 50, 27, 48, 37), 'logan': (138, 52, 29, 49, 37),
    'gazel': (80, 110, 80, 36, 38),
}


def vertical_hits(T, x, y):
    """Heights where the vertical line through (x, y) crosses triangles T."""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    d = (b[:, 1]-c[:, 1])*(a[:, 0]-c[:, 0])+(c[:, 0]-b[:, 0])*(a[:, 1]-c[:, 1])
    ok = np.abs(d) > 1e-9
    d = np.where(ok, d, 1.)
    u = ((b[:, 1]-c[:, 1])*(x-c[:, 0])+(c[:, 0]-b[:, 0])*(y-c[:, 1]))/d
    v = ((c[:, 1]-a[:, 1])*(x-c[:, 0])+(a[:, 0]-c[:, 0])*(y-c[:, 1]))/d
    w = 1-u-v
    inside = ok & (u >= 0) & (v >= 0) & (w >= 0)
    return (u*a[:, 2]+v*b[:, 2]+w*c[:, 2])[inside]


def seat(key, width, wheels, sections):
    """Driver's hip, heel (x, z) and wrists (x, z, half span) in model cm."""
    back, hz, floor, wx, wz = SEATS[key]
    front = wheels['hubs'][0][0] if wheels else 0.
    hx = front-back
    hy0 = -.53*abs(wheels['hubs'][0][1]) if wheels else -36.
    # The roof over the driver's head: vertical rays down onto the body
    # (glass left out), the highest hit above head height for each.
    T = np.concatenate([v['p'] for sec, v in sections if sec != 'ue_glass']).astype(float).reshape(-1, 3, 3)
    tops = []
    for dx in (-5, 5, 15):
        hits = vertical_hits(T, hx+dx, hy0)
        hits = hits[hits > hz+60]
        if len(hits):
            tops.append(hits.max())
    if tops:
        hz = min(hz, int(min(tops)-4-HEAD_TOP))
    hy = -round(.53*abs(wheels['hubs'][0][1]), 1) if wheels else -36.
    return dict(hip=[round(hx, 1), hy, hz], heel=[round(hx+(62 if hz-floor > 30 else 78), 1), floor],
                grip=[round(hx+wx-7, 1), hz+wz+5, 16])


# Slot classes in fleet.json: 4.23 m sedans, 4.11 m hatchbacks, 3.72 m small
# cars, 5.32 m vans. As on BAM streets around 2010: mostly Zhiguli and
# Daewoo, a few older imports, two GAZelles.
SLOTS = {
    'sedan': ['vaz2107']*7+['nexia']*4+['logan']*3+['w124']*3+['lanos_lp']*2,
    'hatch': ['vaz2109']*4+['lanos_lp']*3+['golf2']*2,
    'small': ['niva']*3+['golf2']*2+['vaz2109'],
    'van': ['gazel']*2,
}


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)


def factor(m):
    f = getattr(m, 'baseColorFactor', None)
    if f is None:
        return np.array([1., 1., 1., 1.])
    f = np.array(f, float)
    if f.max() > 1.5:
        f = f/255.
    return f if len(f) == 4 else np.append(f, 1.)


def is_glass(name, m):
    n = name.lower()
    return getattr(m, 'alphaMode', None) == 'BLEND' or any(k in n for k in ('glass', 'window', 'fenster', 'windshield', 'steklo'))


def rough_of(name, m, paint):
    n = name.lower()
    r = getattr(m, 'roughnessFactor', None)
    metal = getattr(m, 'metallicFactor', None) or 0.
    if 'chrome' in n or (metal > .7 and (r is None or r < .35)):
        return .19
    if paint:
        return .3
    if any(k in n for k in ('tire', 'tyre', 'rubber', 'shina')):
        return .88
    if r is None:
        return .7
    return float(np.clip(r, .28, .95))


def load(cfg):
    """All triangles of the model in game axes (cm), grouped by material."""
    sc = trimesh.load(SRC/cfg['file'], force='scene')
    fwd = {'+x': (1, 0, 0), '-x': (-1, 0, 0), '+z': (0, 0, 1), '-z': (0, 0, -1)}[cfg['forward']]
    f = np.array(fwd, float)
    u = np.array((0, 1., 0))
    r = np.cross(f, u)
    M = np.stack([f, r, u])          # rows: game X, Y, Z
    parts = []
    for g in sc.dump(concatenate=False):
        if not isinstance(g, trimesh.Trimesh) or len(g.faces) == 0:
            continue
        m = getattr(g.visual, 'material', None)
        name = str(getattr(m, 'name', ''))
        if name in cfg.get('drop', []):
            continue
        uv = getattr(g.visual, 'uv', None)
        if uv is not None and len(uv) == len(g.vertices):
            uv = np.array(uv, float)
            uv[:, 1] = 1.-uv[:, 1]   # trimesh flips glTF's top-left V
        else:
            uv = None
        parts.append(dict(name=name, mat=m, v=g.vertices@M.T, n=g.vertex_normals@M.T, f=np.array(g.faces), uv=uv))
    allv = np.concatenate([p['v'] for p in parts])
    lo, hi = allv.min(0), allv.max(0)
    s = cfg['length']/(hi[0]-lo[0])
    shift = np.array(((hi[0]+lo[0])/2, (hi[1]+lo[1])/2, lo[2]))
    for p in parts:
        p['v'] = (p['v']-shift)*s
    return parts


def decimate(parts, budget):
    total = sum(len(p['f']) for p in parts)
    plain = [p for p in parts if p['uv'] is None or getattr(p['mat'], 'baseColorTexture', None) is None]
    spare = total-budget
    if spare <= 0:
        return parts
    import fast_simplification
    reducible = sum(len(p['f']) for p in plain if len(p['f']) > 300)
    ratio = min(.85, spare/max(reducible, 1))
    for p in plain:
        if len(p['f']) <= 300:
            continue
        v, f = fast_simplification.simplify(p['v'].astype(np.float32), p['f'].astype(np.int32), ratio)
        mesh = trimesh.Trimesh(v, f, process=False)
        p['v'], p['f'], p['n'], p['uv'] = np.array(v, float), np.array(f), mesh.vertex_normals, None
    return parts


def find_wheels(parts):
    """Label every face with the wheel it belongs to (-1: the body).

    Wheels are found from the ground up: the faces touching Z=0 in each
    quarter of the car are the tyre treads; the connected pieces holding
    them give the hub and radius, and every other piece that lies wholly
    inside that wheel's cylinder (rim, hub cap, bolts, brake disc) turns
    with it. Order: front left, front right, rear left, rear right (+X
    front, +Y right). Returns the labels per part and the four hubs, or
    None when the model does not split this way."""
    pieces = []
    for pi, p in enumerate(parts):
        mesh = trimesh.Trimesh(p['v'], p['f'], process=False)
        mesh.merge_vertices(merge_tex=True, merge_norm=True)
        labels = trimesh.graph.connected_component_labels(mesh.face_adjacency, node_count=len(p['f']))
        tri = p['v'][p['f']]
        for c in np.unique(labels):
            faces = np.flatnonzero(labels == c)
            pts = tri[faces].reshape(-1, 3)
            pieces.append(dict(part=pi, faces=faces, lo=pts.min(0), hi=pts.max(0), pts=pts))
    hubs = []
    for k, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, -1), (-1, 1))):
        # Every small piece on the ground in this quarter: a whole tyre, or
        # the separate tread blocks of one.
        treads = [q for q in pieces if q['lo'][2] < 2.5 and q['hi'][2] < 95 and
                  (q['lo'][0]+q['hi'][0])*sx > 0 and (q['lo'][1]+q['hi'][1])*sy > 0 and
                  q['hi'][0]-q['lo'][0] < 100 and q['hi'][1]-q['lo'][1] < 45]
        tall = [q for q in treads if q['hi'][2] > 30]
        if not tall:
            hubs.append(None)
            continue
        lo = np.min([q['lo'] for q in treads], 0)
        hi = np.max([q['hi'] for q in treads], 0)
        r = (hi[2]-lo[2])/2
        if abs((hi[0]-lo[0])/2-r) > .18*r:
            q = max(tall, key=lambda q: q['hi'][2])
            lo, hi = q['lo'], q['hi']
            r = (hi[2]-lo[2])/2
            if abs((hi[0]-lo[0])/2-r) > .18*r:
                hubs.append(None)
                continue
        hub = np.array(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]+r))
        hubs.append((hub, r, lo[1], hi[1]))
    # A wheel the treads did not give away mirrors the one across the axle.
    for k in range(4):
        if hubs[k] is None:
            other = hubs[k ^ 1]
            if other is None:
                return None
            hub, r, ylo, yhi = other
            hubs[k] = (hub*(1, -1, 1), r, -yhi, -ylo)
    labels = [np.full(len(p['f']), -1) for p in parts]
    for k, (hub, r, ylo, yhi) in enumerate(hubs):
        inner, outer = (yhi+14, ylo-3) if hub[1] < 0 else (ylo-14, yhi+3)
        for q in pieces:
            # Wholly inside this wheel's cylinder: tyre, tread, rim, cap, bolts.
            if (q['lo'][2] > -1 and q['hi'][2] < hub[2]+r*1.06 and
                    abs(q['lo'][0]-hub[0]) < r*1.06 and abs(q['hi'][0]-hub[0]) < r*1.06 and
                    min(inner, outer) < q['lo'][1] and q['hi'][1] < max(inner, outer) and
                    np.hypot(q['pts'][:, 0]-hub[0], q['pts'][:, 2]-hub[2]).max() < r*1.05):
                labels[q['part']][q['faces']] = k
    return labels, [h[0] for h in hubs]


def cut(tri, n, y):
    """Split triangles where |Y| crosses y, so that bands get clean edges."""
    out, normals = [], []
    for t, m in zip(tri, n):
        side = np.abs(t[:, 1]) > y
        if side.all() or not side.any():
            out.append(t)
            normals.append(m)
            continue
        k = int(np.flatnonzero(side == (side.sum() == 1))[0])
        a, b, c = (k, (k+1) % 3, (k+2) % 3)
        s = np.sign(t[:, 1].mean())
        f, g = ((s*y-t[a, 1])/(t[e, 1]-t[a, 1]) for e in (b, c))
        p, q = t[a]+f*(t[b]-t[a]), t[a]+g*(t[c]-t[a])
        u, v = m[a]+f*(m[b]-m[a]), m[a]+g*(m[c]-m[a])
        out += [np.array((t[a], p, q)), np.array((p, t[b], t[c])), np.array((p, t[c], q))]
        normals += [np.array((m[a], u, v)), np.array((u, m[b], m[c])), np.array((u, m[c], v))]
    return np.array(out), np.array(normals)


def steered(parts, hub, k):
    """Angle in radians that a front wheel was modelled turned by: the axle is
    the direction in which the wheel is thinnest."""
    tri = np.concatenate([p['v'][p['f'][p['wheel'] == k]] for p in parts])
    w = np.linalg.norm(np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]), axis=1)
    c = tri.mean(1)-hub
    a, own = 0., np.full(len(c), True)
    for _ in range(4):
        # Without the steering arms, which reach far inside of the wheel.
        d, m = c[own], w[own][:, None]
        d = d-(d*m).sum(0)/m.sum()
        axle = np.linalg.eigh((d*m).T@d)[1][:, 0]
        a = (np.arctan2(axle[0], axle[1])+np.pi/2) % np.pi-np.pi/2
        own = -(c[:, 0]*np.sin(a)+c[:, 1]*np.cos(a))*np.sign(hub[1]) < 24
    return a


def build(key, cfg, paint_hex, textures):
    parts = decimate(load(cfg), cfg.get('budget', BUDGET))
    found = find_wheels(parts)
    if found:
        for p, lab in zip(parts, found[0]):
            p['wheel'] = lab
    # Some models come with the front wheels turned: the game steers them.
    turned = [steered(parts, found[1][k], k) if found else 0. for k in range(2)]
    sections = {}

    def put(sec, tri_p, tri_n, tri_uv, rgba, wheel=None):
        a, b = sections.setdefault(sec, ([], []))
        w = np.full(len(tri_p), -1) if wheel is None else wheel
        a.append((tri_p, tri_n, tri_uv, w))
        b.append(np.repeat(np.asarray([rgba], np.uint8), len(tri_p)*3, axis=0))
    for p in parts:
        m, name = p['mat'], p['name']
        tri_p = p['v'][p['f']]
        tri_n = p['n'][p['f']]
        wl = p.get('wheel')
        for k, a in enumerate(turned):
            if abs(a) < .05:
                continue
            hub = found[1][k]
            R = np.array(((np.cos(a), np.sin(a), 0), (-np.sin(a), np.cos(a), 0), (0, 0, 1)))
            straight = (tri_p-hub)@R+hub
            # Steering arms and the like stay on the body.
            wl[(wl == k) & (np.abs(straight[:, :, 1]).min(1) < abs(hub[1])-24)] = -1
            on = wl == k
            tri_p[on] = straight[on]
            tri_n[on] = tri_n[on]@R
        tex = getattr(m, 'baseColorTexture', None)
        fac = factor(m)
        paint = name in cfg['paint']
        if name in cfg.get('lens', {}):
            bands = cfg['lens'][name]
            for y, _ in bands[1:]:
                tri_p, tri_n = cut(tri_p, tri_n, y)
            at = np.abs(tri_p[:, :, 1].mean(1))
            for (y, hexed), (end, _) in zip(bands, bands[1:]+[(1e9, '')]):
                s = (at >= y) & (at < end)
                put('ue_car', tri_p[s], tri_n[s], np.full((s.sum(), 3, 2), .125),
                    (*bytes.fromhex(hexed), int(.22*255)))
            continue
        if is_glass(name, m):
            rgb = srgb(fac[:3]*.55+.02)
            alpha = int(255*np.clip(fac[3] if fac[3] < .99 else .5, .3, .65))
            uv = p['uv'][p['f']] if p['uv'] is not None else np.full(tri_p.shape[:2]+(2,), .5)
            put('ue_glass', tri_p, tri_n, uv, (*(rgb*255).astype(int), alpha), wl)
            continue
        rough = rough_of(name, m, paint)
        if tex is not None and p['uv'] is not None:
            tid = (key, name)
            if tid not in textures:
                textures[tid] = ('uc_%s_%d' % (key, sum(1 for t in textures if t[0] == key)), tex)
            sec = textures[tid][0]
            rgb = srgb(fac[:3])
            put(sec, tri_p, tri_n, p['uv'][p['f']], (*(rgb*255).astype(int), int(rough*255)), wl)
            continue
        rgb = np.array([int(paint_hex[i:i+2], 16) for i in (0, 2, 4)])/255. if paint and paint_hex else srgb(fac[:3])
        if name in cfg.get('recolor', {}):
            rgb = np.array(list(bytes.fromhex(cfg['recolor'][name])))/255.
        uv = np.full(tri_p.shape[:2]+(2,), .125)
        zone = cfg.get('paint_faces', {}).get(name)
        if zone is not None and paint_hex:
            face_n = np.cross(tri_p[:, 1]-tri_p[:, 0], tri_p[:, 2]-tri_p[:, 0])
            face_n /= np.maximum(np.linalg.norm(face_n, axis=1, keepdims=True), 1e-9)
            skin = zone(tri_p.mean(1), face_n)
            if wl is not None:
                skin &= wl < 0
            hexrgb = np.array([int(paint_hex[i:i+2], 16) for i in (0, 2, 4)])/255.
            put('ue_car', tri_p[skin], tri_n[skin], uv[skin], (*(hexrgb*255).astype(int), int(.3*255)),
                None if wl is None else wl[skin])
            tri_p, tri_n, uv = tri_p[~skin], tri_n[~skin], uv[~skin]
            wl = None if wl is None else wl[~skin]
        if paint and wl is not None and (wl >= 0).any():
            # Steel wheels in body paint looked like toys: plain grey steel.
            steel = wl >= 0
            put('ue_car', tri_p[steel], tri_n[steel], uv[steel], (88, 90, 92, int(.45*255)), wl[steel])
            tri_p, tri_n, uv, wl = tri_p[~steel], tri_n[~steel], uv[~steel], wl[~steel]
        put('ue_car', tri_p, tri_n, uv, (*(np.clip(rgb, 0, 1)*255).astype(int), int(rough*255)), wl)
    out = []
    spans = []
    for sec, (geo, cols) in sections.items():
        # Body triangles first, then each wheel's own run of triangles, so
        # the game can lift the wheels out by vertex ranges (fleet.json).
        W = np.concatenate([g[3] for g in geo])
        order = np.argsort(W, kind='stable')
        P = np.concatenate([g[0] for g in geo])[order].reshape(-1, 3)
        N = np.concatenate([g[1] for g in geo])[order].reshape(-1, 3)
        UV = np.concatenate([g[2] for g in geo])[order].reshape(-1, 2)
        C = np.concatenate(cols).reshape(-1, 3, 4)[order].reshape(-1, 4)
        W = W[order]
        # Engine winding: (v2-v0)x(v1-v0) along the surface normal.
        T = P.reshape(-1, 3, 3)
        cross = np.cross(T[:, 2]-T[:, 0], T[:, 1]-T[:, 0])
        flip = (cross*N.reshape(-1, 3, 3).sum(1)).sum(1) < 0
        idx = np.arange(len(P)).reshape(-1, 3)
        idx[flip] = idx[flip][:, [0, 2, 1]]
        keep = np.linalg.norm(cross, axis=1) > 1e-6
        idx = idx[keep].reshape(-1)
        W = W[keep]
        for k in range(4):
            at = np.flatnonzero(W == k)
            if len(at):
                spans.append([k, len(out), int(at[0])*3, len(at)*3])
        v = np.empty(len(idx), dtype=VERTEX)
        v['p'] = P[idx]
        nn = N[idx]
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        bad = ~np.isfinite(nn).all(1)
        nn[bad] = (0, 0, 1)
        v['n'] = nn
        v['uv'] = UV[idx]
        v['col'] = C[idx]
        out.append((sec, v))
    lo = np.min([v['p'].min(0) for _, v in out], axis=0)
    hi = np.max([v['p'].max(0) for _, v in out], axis=0)
    wheels = None
    if found and len({s[0] for s in spans}) == 4:
        wheels = dict(hubs=[[round(float(c), 2) for c in h] for h in found[1]], spans=spans)
    print('   %s wheels: %s' % (key, 'none' if not wheels else
          ' '.join('%.0f/%.0f/r%.0f' % (h[0], h[1], h[2]) for h in wheels['hubs'])))
    return out, lo, hi, wheels


def main():
    fleet_path = DATA/'fleet.json'
    fleet = json.loads(fleet_path.read_text(encoding='utf8'))
    classes = {'sedan': [], 'hatch': [], 'small': [], 'van': []}
    for i, car in enumerate(fleet['cars']):
        # The slot class comes from the original procedural fleet; kept in
        # fleet.json so the import can be repeated.
        if 'slot' not in car:
            L = car['length']
            car['slot'] = 'van' if L > 5 else 'small' if L < 3.9 else 'hatch' if L < 4.18 else 'sedan'
        classes[car['slot']].append(i)
    textures = {}
    cache = {}
    for cls, idxs in classes.items():
        models = SLOTS[cls]
        assert len(models) == len(idxs), (cls, len(models), len(idxs))
        for k, (i, key) in enumerate(zip(idxs, models)):
            cfg = CARS[key]
            colours = cfg.get('colors')
            paint_hex = (colours[k % len(colours)] if colours else PALETTE[i]) if cfg['paint'] else None
            ck = (key, paint_hex)
            if ck not in cache:
                cache[ck] = build(key, cfg, paint_hex, textures)
            sections, lo, hi, wheels = cache[ck]
            blob = struct.pack('<4sI', b'DRN1', len(sections))
            for sec, v in sections:
                blob += struct.pack('<32sI', sec.encode(), len(v))+v.tobytes()
            (DATA/fleet['cars'][i]['file']).write_bytes(blob)
            car = fleet['cars'][i]
            car['name'] = cfg['name']
            car['length'] = round(float(hi[0]-lo[0])/100, 3)
            car['width'] = round(float(hi[1]-lo[1])/100*.92, 3)
            if wheels:
                car['wheels'] = wheels
            else:
                car.pop('wheels', None)
            car['seat'] = seat(key, car['width']/.92, wheels, sections)
            print('%2d %-8s %-9s tris %6d sections %s' % (i, key, paint_hex, sum(len(v) for _, v in sections)//3,
                                                       ','.join(s for s, _ in sections)))
    for tid, (slug, tex) in textures.items():
        im = tex.convert('RGB')
        if max(im.size) > 2048:
            im = im.resize((2048, 2048*im.size[1]//im.size[0]), Image.LANCZOS)
        im.save(DATA/'Textures'/(slug+'.png'))
    fleet_path.write_text(json.dumps(fleet, ensure_ascii=False, indent=1), encoding='utf8')
    lines = ['Cars in Ukraine Run 0.13 are based on these models from Sketchfab, licensed under',
             'Creative Commons Attribution 4.0 (https://creativecommons.org/licenses/by/4.0/).',
             'Changes: re-oriented, scaled, partly decimated, recoloured and converted.', '']
    used = {m for models in SLOTS.values() for m in models}
    for key, cfg in CARS.items():
        if key not in used:
            continue
        lines.append('%s, https://sketchfab.com/3d-models/%s' % (cfg['credit'], cfg['uid']))
    (DATA/'cars_credits.txt').write_text('\n'.join(lines)+'\n', encoding='utf8')
    print(len(textures), 'textures')


if __name__ == '__main__':
    main()
