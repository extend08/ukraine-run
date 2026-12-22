"""Add your city to the game, or rebuild it after a change. Run Add-City.cmd.

    Add-City.cmd                             asks for the name and the centre
    Add-City.cmd poltava-center              builds cities/poltava-center
    Add-City.cmd poltava-center --refresh    downloads the map again

A new folder can also be described in one line:
    Add-City.cmd poltava-center --city Полтава --name Центр --center "49.5894, 34.5514" --author nick

Only cities/<folder> is yours to edit and to send. The game data made from it
stays on this computer.
"""
import argparse
import hashlib
import json
from math import dist
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/unreal"
DATA = ROOT / "Unreal/UkraineRun/Content/DniproData"
sys.path.insert(0, str(ROOT))
from src import city as cities, geodata, newcity  # noqa: E402


def ask(question, default=""):
    try:
        answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip()
    except EOFError:
        answer = ""
    if not (answer or default):
        sys.exit("Nothing was entered. Nothing was changed.")
    return answer or default


def coordinates(text):
    try:
        latitude, longitude = (float(v) for v in text.replace(";", ",").split(","))
        return round(latitude, 6), round(longitude, 6)
    except ValueError:
        sys.exit(f"\"{text}\" is not a pair of coordinates. Copy them from a map site, for example 49.5894, 34.5514")


def describe(args):
    """The folder of a new city, from the options or from questions."""
    if not args.folder:
        print("A new city. Two answers are enough to start, everything can be changed later.\n")
        args.folder = ask("Folder name in Latin letters, for example poltava-center")
        if (cities.CITIES / args.folder / "city.json").is_file():
            return args.folder
    slug = args.folder
    if (cities.CITIES / slug / "city.json").is_file():
        return slug
    if not args.center and not sys.stdin.isatty():
        sys.exit(f"There is no cities/{slug} yet. Describe it:\n"
                 f"  Add-City.cmd {slug} --city Полтава --name Центр --center \"49.5894, 34.5514\" --author nick")
    center = coordinates(args.center or ask("Centre: latitude, longitude, copied from a map site"))
    town = args.city or ask("City")
    name = args.name or ask("District", "Центр")
    author = args.author or ask("Your GitHub name")
    newcity.create(slug, name, town, center, args.size, author)
    print(f"Created cities/{slug}")
    return slug


def tiles(slug):
    folder = DATA / "Cities" / slug / "World"
    return {p.stem: hashlib.sha256(p.read_bytes()).digest() for p in folder.glob("*.dmesh")}


def renew_light(slug, before):
    """Blocks that changed lose their stored light, so the next start redoes only them."""
    after = tiles(slug)
    changed = {name for name in before | after if before.get(name) != after.get(name)}
    if not changed:
        return
    (DATA / "Cities" / slug / "lumen.json").unlink(missing_ok=True)
    for path in (DATA.parent / "Dnipro/Lumen" / slug).glob("L_*.uasset"):
        if path.stem[2:].rsplit("_", 1)[0] in changed:
            path.unlink()


def problems(slug, city):
    """Places, starts and cars that a player could not use."""
    from shapely import Point, Polygon, STRtree
    world = json.loads((DATA / "Cities" / slug / "world.json").read_text(encoding="utf8"))
    walls = STRtree([Polygon(p) for key in ("buildings", "solids", "water") for p in world[key]])
    cars = json.loads((DATA / "Cities" / slug / "fleet.json").read_text(encoding="utf8"))["cars"]
    found = []
    for i, car in enumerate(cars, 1):
        if dist((car["x"], car["y"]), world["start"][:2]) < 4:
            found.append(f'Car {i} "{car["name"]}" stands on the start. Move one of them.')
    spots = [("The start", world["start"])]
    spots += [(f'Place {i} "{p[3]}"', p) for i, p in enumerate(world["places"], 1)]
    for label, (x, y, *_) in spots:
        if len(walls.query(Point(x, y).buffer(.65), predicate="intersects")):
            lat, lon = city.degrees(x, y)
            found.append(f"{label} is inside a wall, a fence or water: {lat:.6f}, {lon:.6f}. Move it to the street.")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", help="folder in cities/")
    parser.add_argument("--city", help="the town, as people write it")
    parser.add_argument("--name", help="the district")
    parser.add_argument("--center", nargs="+", help='latitude and longitude, "49.5894, 34.5514"')
    parser.add_argument("--size", type=int, default=1400, choices=cities.SIZES, help="side of the map in metres")
    parser.add_argument("--author", help="your GitHub name")
    parser.add_argument("--refresh", action="store_true", help="download the map again")
    args = parser.parse_args()
    args.center = ", ".join(part.strip(", ") for part in args.center) if args.center else None  # with or without quotes
    if args.folder == cities.DEFAULT:
        sys.exit("The first city is prepared by Setup.cmd")
    if not (DATA / "fleet.json").is_file() or not (DATA / "Models/Arcade/dummy.dmesh").is_file():
        sys.exit("Run Setup.cmd first: every city shares its cars, people and textures.")
    slug = describe(args)
    started = time.monotonic()
    city = cities.City(slug)
    if args.refresh and city.info.get("snapshot"):
        sys.exit(f"cities/{slug} is built by hand on this copy of the map, so it is not downloaded again.")
    if args.refresh or not (city.folder / "map.json").is_file() or \
            "start" not in city.info or not (city.folder / "places.json").is_file():
        world, named = geodata.extract(city, args.refresh)
        newcity.complete(city, world, named)
    before = tiles(slug)
    logs = ROOT / "build" / slug
    logs.mkdir(parents=True, exist_ok=True)
    python = [sys.executable, "-B", "-X", "utf8"]
    plan = [("Houses, streets and trees", [*python, "-m", "src.build", "--city", slug]),
            ("City tiles", [*python, str(TOOLS / "export_world.py"), "--city", slug]),
            ("Parked cars", [*python, str(TOOLS / "park_cars.py"), "--city", slug]),
            ("Street details", [*python, str(TOOLS / "street_detail.py"), "--city", slug])]
    for number, (label, command) in enumerate(plan, 1):
        print(f"[{number}/{len(plan)}] {label}: ", end="", flush=True)
        begun = time.monotonic()
        log = logs / f"step{number}.log"
        with log.open("wb") as output:
            code = subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT).returncode
        lines = log.read_text(encoding="utf8", errors="replace").strip().splitlines()
        if code:
            print("failed\n\n" + "\n".join(lines[-15:]) + f"\n\nFull log: {log}")
            sys.exit(1)
        print(f"{time.monotonic() - begun:.0f} s")
        for line in lines:
            if line.startswith("Left out:"):
                print("      " + line)
    renew_light(slug, before)
    for line in problems(slug, city):
        print("Check: " + line)
    print(f"\n{city.title} is ready in {time.monotonic() - started:.0f} s. Drive it:\n"
          f"  Unreal\\UkraineRun\\Start.cmd -City {slug}\n"
          "The first start after a change also prepares the light, which takes a few minutes.")


if __name__ == "__main__":
    main()
