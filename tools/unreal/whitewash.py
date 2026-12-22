"""Whitewash the trunks of the street-tree prototypes, as every spring in
Soviet and Ukrainian towns: lime up to about 1.2 m. Run after tree_lush.py.
Prototypes are 100 units tall and scaled to 5-11 m, so the band is 13-15
units of the model. Idempotent: the band is repainted, not darkened twice."""
from pathlib import Path
import struct
import numpy as np

MODELS = Path(__file__).resolve().parents[2]/'Unreal/UkraineRun/Content/DniproData/Models'
V = np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('col', 'u1', 4)])
LIME = np.array([236, 234, 226])

for name, band in (('tree_lush', 14.), ('poplar', 9.), ('stump', 13.)):
    path = MODELS/(name+'.dmesh')
    b = bytearray(path.read_bytes())
    n = struct.unpack_from('<I', b, 4)[0]
    o = 8
    for _ in range(n):
        sec, cnt = struct.unpack_from('<32sI', b, o)
        o += 36
        v = np.frombuffer(b, V, cnt, o).copy()
        if sec.rstrip(b'\0') == b'ue_bark':
            z = v['p'][:, 2]
            w = np.clip((band+.8-z)/1.6, 0, 1)[:, None]
            v['col'][:, :3] = np.where(w > 0, (LIME*w+v['col'][:, :3]*(1-w)).astype(np.uint8), v['col'][:, :3])
            b[o:o+cnt*36] = v.tobytes()
        o += cnt*36
    path.write_bytes(bytes(b))
    print(name, 'whitewashed to', band)
