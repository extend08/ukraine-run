"""Exercise the actual DRN1 files independently of the Unreal runtime."""

import base64
import json
import struct
import unittest
from collections import Counter

import numpy as np
from export_world import DEFAULT_OUTPUT, ROOT, read_world, street_furniture


class WorldExport(unittest.TestCase):
    def test_metadata_and_textures(self):
        original, _, textures = read_world(ROOT / "build/world.js")
        meta = json.loads((DEFAULT_OUTPUT / "world.json").read_text(encoding="utf-8"))
        for key, value in original.items():
            self.assertEqual(value, meta[key], key)
        for name, uri in textures.items():
            kind, payload = uri.split(",", 1)
            ext = "jpg" if "jpeg" in kind else "png"
            self.assertEqual(
                base64.b64decode(payload),
                (DEFAULT_OUTPUT / f"Textures/{name}.{ext}").read_bytes(),
                name,
            )

    def test_all_tiles(self):
        original, meshes, _ = read_world(ROOT / "build/world.js")
        street_furniture(original, meshes)
        meta = json.loads((DEFAULT_OUTPUT / "world.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {t["file"] for t in meta["tiles"]},
            {f"World/{x}_{y}.dmesh" for x in range(16) for y in range(16)},
        )
        self.assertEqual(original["streetLamps"], meta["streetLamps"])
        self.assertEqual(original["tramMasts"], meta["tramMasts"])
        area = Counter()
        total = 0
        for tile in meta["tiles"]:
            path = DEFAULT_OUTPUT / tile["file"]
            col, row = map(int, path.stem.split("_"))
            self.assertEqual(tile["x"], (row * 140 + 70 - 1120) * 100)
            self.assertEqual(tile["y"], (col * 140 + 70 - 1120) * 100)
            data = path.read_bytes()
            self.assertEqual(struct.unpack_from("<4sI", data), (b"DRN1", tile["sections"]))
            seen = set()
            offset, count = 8, 0
            for _ in range(tile["sections"]):
                slug, n = struct.unpack_from("<32sI", data, offset)
                name = slug.rstrip(b"\0").decode("ascii")
                self.assertIn(name, meshes)
                self.assertNotIn(name, seen)
                seen.add(name)
                self.assertTrue(n > 0 and n % 3 == 0)
                offset += 36
                floats = np.ndarray((n, 8), "<f4", data, offset, (36, 4))
                colors = np.ndarray((n, 4), "u1", data, offset + 32, (36, 1))
                self.assertTrue((colors == 255).all() and np.isfinite(floats).all())
                offset += 36 * n
                count += n // 3
                points = floats[:, :3].astype(float).reshape(-1, 3, 3)
                normals = floats[:, 3:6].reshape(-1, 3, 3)
                c = np.cross(points[:, 2] - points[:, 0], points[:, 1] - points[:, 0])
                length = np.linalg.norm(c, axis=1)
                self.assertGreater(length.min(), 0.005)
                self.assertLess(np.max(np.abs(c[:, None] / length[:, None, None] - normals)), 1e-6)
                if name in ("dkroad", "dkgrass", "dkpave", "dkpath", "dkrail"):
                    self.assertGreater(normals[:, :, 2].min(), 0.99)
                area[name] += length.sum() / 20000
                for axis, cell in enumerate([row, col]):
                    if cell > 0:
                        self.assertGreaterEqual(
                            points[:, :, axis].min(), (cell * 140 - 1120) * 100 - 0.01
                        )
                    if cell < 15:
                        self.assertLessEqual(
                            points[:, :, axis].max(), ((cell + 1) * 140 - 1120) * 100 + 0.01
                        )
            self.assertIn("dkgrass", seen)
            self.assertEqual(offset, len(data))
            self.assertEqual(count, tile["triangles"])
            total += count
        self.assertEqual(total, meta["triangles"])
        self.assertTrue({"dk36wall", "dk43brick", "dk36", "dk43"} <= set(area))
        # Cutting across a boundary changes the number of triangles. Test
        # total reconstructed surface for each material instead of counts.
        for name, tris in meshes.items():
            p = tris[:, :, :3].astype(float)
            source = (
                np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() * 0.5
            )
            if name == "dkgrass":
                source += 3300**2
            self.assertAlmostEqual(
                area[name], source, delta=max(0.0001, source * 0.00015), msg=name
            )


if __name__ == "__main__":
    unittest.main()
