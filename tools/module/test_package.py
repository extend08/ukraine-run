"""Offline NWN:EE resource and Windows installer checks.

Run with python tools/module/test_package.py after building the project.
The installer always receives a disposable profile directory.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from module import module_resources, tileset_palette, write_erf


class PackageChecks(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        self.hooks = {
            "Mod_OnClientEntr": "km_enter",
            "Mod_OnClientLeav": "km_leave",
            "Mod_OnPlrChat": "km_chat",
        }
        self.points = [(i + 1, i + 3, f"Checkpoint {i}") for i in range(15)]
        self.resources = module_resources(32, (99, 100, 90), self.hooks, self.points)
        self.palette = tileset_palette()
        self.package = self.temp / "installer files"
        self.mod = self.package / "modules/Ukraine Run.mod"
        self.hak = self.package / "hak/dkcity.hak"
        write_erf(self.mod, self.resources)
        write_erf(self.hak, {"dkcitypalstd.itp": self.palette})

    def test_independent_decoders(self):
        tools = ROOT / "tools/nwscript"
        for path in (self.mod, self.hak):
            subprocess.run([tools / "nwn_erf.exe", "-f", path, "-x"], check=True, cwd=self.temp)
        decoded = {}
        for name, data in {**self.resources, "dkcitypalstd.itp": self.palette}.items():
            self.assertEqual(data, (self.temp / name).read_bytes())
            result = subprocess.check_output([tools / "nwn_gff.exe", "-i", name, "-k", "json"],
                                             cwd=self.temp)
            decoded[name] = json.loads(result)
        info = decoded["module.ifo"]
        self.assertEqual(info["Mod_Area_list"]["value"][0]["Area_Name"]["value"], "dkcity")
        self.assertEqual(info["Mod_HakList"]["value"][0]["Mod_Hak"]["value"], "dkcity")
        self.assertEqual(info["Mod_Entry_Dir_Y"]["value"], 1.0)
        for field, script in self.hooks.items():
            self.assertEqual(info[field], {"type": "resref", "value": script})
        area = decoded["dkcity.are"]
        self.assertEqual(area["Tileset"]["value"], "dkcity")
        self.assertEqual([t["Tile_ID"]["value"] for t in area["Tile_List"]["value"]],
                         list(range(1024)))
        git = decoded["dkcity.git"]
        for i, (_, _, label) in enumerate(self.points):
            pin = git["WaypointList"]["value"][i]
            self.assertEqual(pin["MapNote"]["value"]["0"], label)
            self.assertEqual(pin["Tag"]["value"], f"KM_PIN_{i + 1}")
        self.assertEqual(decoded["km_car.utc"]["Appearance_Type"]["value"], 34)
        self.assertEqual(decoded["km_patrol.utc"]["Appearance_Type"]["value"], 37)
        self.assertEqual(decoded["km_tram.utc"]["Appearance_Type"]["value"], 9)
        self.assertEqual(decoded["dkcitypalstd.itp"]["MAIN"]["value"][2]
                         ["LIST"]["value"][0]["RESREF"]["value"], "city")

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            write_erf(self.hak, {"DKCITY.set": b"a", "dkcity.set": b"b"})
        with self.assertRaises(ValueError):
            write_erf(self.hak, {"long_resource_name.mdl": b"x"})
        with self.assertRaises(ValueError):
            module_resources(32, (330, 10, 0), self.hooks, [])
        with self.assertRaises(ValueError):
            module_resources(32, (30, 10, 0), {"Mod_Invalid": "km_chat"}, [])

    def test_install(self):
        for name in ("Install-NWN.ps1", "Install-NWN.cmd"):
            shutil.copyfile(ROOT / "package" / name, self.package / name)
        profile = self.temp / "Test [NWN] profile"
        profile.mkdir()
        command = [self.package / "Install-NWN.cmd", "-HomeDir", profile]
        targets = [profile / "modules/Ukraine Run.mod", profile / "hak/dkcity.hak"]
        for _ in range(2):
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(targets[0].read_bytes(), self.mod.read_bytes())
            self.assertEqual(targets[1].read_bytes(), self.hak.read_bytes())
            self.assertEqual(list(profile.rglob("*.bak")), [])
        for path in targets:
            path.write_bytes(b"prior content")
        subprocess.run(command, check=True, capture_output=True)
        self.assertEqual([p.read_bytes() for p in profile.rglob("*.bak")], [b"prior content"] * 2)
        targets[1].write_bytes(b"keep")
        self.mod.write_bytes(self.mod.read_bytes()[:-1])
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertEqual(targets[1].read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
