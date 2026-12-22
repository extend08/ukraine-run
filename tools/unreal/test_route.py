"""Feed the exported collision data to the C++ driving test."""

import argparse
from io import StringIO
import json
from pathlib import Path
import subprocess

from export_world import FIRST, city_folder


ROOT = Path(__file__).resolve().parents[2]
# Places a scooter must be able to leave straight ahead, and passages it must
# fit through: x, y and compass heading. Other cities are checked at the start.
EXITS = {"kamianske-bam": [2, 16, 17, *range(34, 43)]}
GATES = {"kamianske-bam": [(1851.6, 287.45, 74), (1890.62, 298.64, 254), (1452.41, 478.85, 164)]}


def payload(slug):
    world = json.loads((city_folder(slug) / "world.json").read_text(encoding="utf-8"))
    city = world["city"]
    for name in city["models"]:
        extra = json.loads((city_folder(slug) / f"Models/{name}.json").read_text(encoding="utf-8"))
        world["solids"].extend(extra["solids"])
    fleet = json.loads((city_folder(slug) / "fleet.json").read_text(encoding="utf-8"))
    out = StringIO()
    print(*world["bounds"], file=out)
    pins = [(*p[:2], v[0]) for p, v in zip(world["places"], city["views"])]
    tour = city.get("tour")
    exits = [pins[n - 1] for n in EXITS.get(slug, ())] or [world["start"]]
    gates = [(x, y, 90 - a) for x, y, a in GATES.get(slug, ())]
    loop = [(*pins[tour["place"] - 1][:2], tour["heading"])] if tour else []
    for poses in (exits, gates, loop):
        print(len(poses), file=out)
        for pose in poses:
            print(*pose, file=out)
    marks = tour["points"] if tour else []
    print(len(marks), file=out)
    for mark in marks:
        print(*mark[:3], file=out)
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
    parser.add_argument("--city", default=FIRST)
    args = parser.parse_args()
    subprocess.run([args.exe.resolve(), "--map"], input=payload(args.city), check=True)
