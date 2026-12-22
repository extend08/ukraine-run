"""Feed current exported collision data and browser waypoints to the C++ test."""

import argparse
from io import StringIO
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Unreal/UkraineRun/Content/DniproData"


def payload():
    world = json.loads((DATA / "world.json").read_text(encoding="utf-8"))
    for name in ("beach", "lanes_detail"):
        extra = json.loads((DATA / "Models" / (name + ".json")).read_text(encoding="utf-8"))
        world["solids"].extend(extra["solids"])
    fleet = json.loads((DATA / "fleet.json").read_text(encoding="utf-8"))
    source = (ROOT / "preview/main.js").read_text(encoding="utf-8")
    loop = source.split("const loop=[")[1].split("].map")[0]
    marks = re.findall(r"\[([\d.]+),([\d.]+),'[^']+',([\d.]+)\]", loop)
    if len(marks) != 17:
        raise ValueError("Expected a 17-stop tour in preview/main.js")
    # Departures use the parked heading, independent of the initial photo.
    bearings = source.split("const road={")[1].split("};")[0]
    views = [float(a) for a in source.split("angles=[")[1].split("]")[0].split(",")]
    lanes = {int(i): float(a) for i, a in re.findall(r"(\d+):([\d.]+)", bearings)}
    if len(views) != 42 or len(world["places"]) != 42:
        raise ValueError("Expected 42 viewpoints")
    out = StringIO()
    for mark in marks:
        print(*mark, file=out)
    for index, (place, view) in enumerate(zip(world["places"], views)):
        scenic = (index >= 15 and index != 17) or index in (1, 8)
        print(*place[:2], view, lanes.get(index, view), int(scenic), file=out)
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
