"""Feed the exported collision data to the C++ driving test."""

import argparse
from io import StringIO
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Unreal/UkraineRun/Content/DniproData"


def payload():
    world = json.loads((DATA / "world.json").read_text(encoding="utf-8"))
    for name in ("beach", "lanes_detail"):
        extra = json.loads((DATA / "Models" / (name + ".json")).read_text(encoding="utf-8"))
        world["solids"].extend(extra["solids"])
    fleet = json.loads((DATA / "fleet.json").read_text(encoding="utf-8"))
    out = StringIO()
    print(len(world["places"]), file=out)
    for place in world["places"]:
        print(*place[:2], file=out)
    layers = {"buildings": (1, 1), "water": (1, 0), "solids": (1, 0), "cameraWalls": (0, 1)}
    print(sum(len(world[key]) for key in layers), file=out)
    for key, flags in layers.items():
        for polygon in world[key]:
            print(*flags, len(polygon), *(v for pt in polygon for v in pt), file=out)
    print(len(fleet["cars"]), file=out)
    for car in fleet["cars"]:
        print(*(car[k] for k in ("x", "y", "yaw", "width", "length")), file=out)
    return out.getvalue().encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, nargs="?", default=ROOT / "build/ue-drive.exe")
    args = parser.parse_args()
    subprocess.run([args.exe.resolve(), "--map"], input=payload(), check=True)
