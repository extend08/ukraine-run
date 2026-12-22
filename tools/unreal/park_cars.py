"""Park the shared cars in another city: its fleet.json.

    python -B tools/unreal/park_cars.py --city poltava-center

The models are those of the first city, so this needs no graphics software.
cities/<folder>/parking.json puts every car by hand:
    [{"at": [49.58941, 34.55142], "heading": 90, "model": "Lanos"}]
Without that file the cars stand along quiet streets, clear of buses, lamps,
crossings, yards and places on the map.
"""
import argparse
import copy
import json
from math import atan2, cos, dist, pi, sin
from pathlib import Path
from random import Random
import sys

from shapely import LineString, Point, Polygon, STRtree

from export_world import DEFAULT_OUTPUT, FIRST, ROOT, city_folder

ON_ROAD = .089          # the asphalt lies above the ground
QUIET = {"residential", "unclassified", "living_street", "service", "tertiary"}


def base(x, y, yaw, width, length, gap=0.):
    """Footprint of a car. The yaw is clockwise from north, as in fleet.json."""
    s, c = sin(yaw), cos(yaw)
    w, h = width/2+gap, length/2+gap
    return Polygon([(x+s*v+c*u, y+c*v-s*u) for u, v in ((-w, -h), (w, -h), (w, h), (-w, h))])


def obstacles(world):
    shapes = [Polygon(p) for key in ("buildings", "water", "solids") for p in world[key]]
    shapes += [Point(p[:2]).buffer(.45) for key in ("trees", "lights") for p in world[key]]
    shapes += [Point(p[:2]).buffer(7) for p in [world["start"], *world["places"]]]
    for circuit in [*world["buses"], world["tram"]]:
        if len(circuit) > 1:
            shapes.append(LineString([p[:2] for p in circuit]).buffer(1.7))
    return shapes


def by_hand(city, path, catalogue):
    """The cars of parking.json."""
    from src.city import load, verify
    result = []
    for number, item in enumerate(load(path), 1):
        verify(f"cities/{city.slug}/parking.json: car {number}", item)
        wanted = item.get("model", "").casefold()
        fits = [c for c in catalogue if wanted in c["name"].casefold()]
        if not fits:
            names = ", ".join(sorted({c["name"] for c in catalogue}))
            sys.exit(f"{path}: car {number} has an unknown model \"{item['model']}\". There are: {names}")
        x, y = city.point(item)
        result.append((fits[number % len(fits)], x, y, item.get("heading", 0)*pi/180, item.get("lift", ON_ROAD)))
    return result


def along_streets(world, catalogue):
    rng = Random(1986)
    blocked = STRtree(obstacles(world))
    roads = [(LineString(r["pts"]), r["width"], r["kind"], r["id"]) for r in world["roads"] if len(r["pts"]) > 1]
    lanes = STRtree([line for line, *_ in roads])
    spots = []
    for line, width, kind, key in roads:
        if kind not in QUIET or width < 8 or line.length < 40:
            continue
        t = rng.uniform(12, 24)
        while t < line.length-12:
            spots.append((line, width, key, t, rng.choice((1, -1))))
            t += rng.choice((6.4, 6.6, 13, 38, 70))
    rng.shuffle(spots)
    result, taken = [], []
    cars = catalogue[:]
    rng.shuffle(cars)
    for line, width, key, t, side in spots:
        if len(result) == len(catalogue):
            break
        car = cars[len(result)]
        a, c = line.interpolate(t-1), line.interpolate(t+1)
        ux, uy = (c.x-a.x)/2, (c.y-a.y)/2
        off = side*(width/2-car["width"]/2-.12)
        x, y = (a.x+c.x)/2+uy*off, (a.y+c.y)/2-ux*off
        # Traffic keeps right, so the cars on the other side face the other way.
        yaw = atan2(ux*side, uy*side)
        place = base(x, y, yaw, car["width"], car["length"], .35)
        if len(blocked.query(place, predicate="intersects")) or any(place.intersects(q) for q in taken):
            continue
        # Junctions stay free: no other street within reach.
        near = lanes.query(place.buffer(9), predicate="intersects")
        if any(roads[i][3] != key and roads[i][1] >= 5 for i in near):
            continue
        taken.append(place)
        result.append((car, x, y, yaw, ON_ROAD))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--city", required=True, help="folder in cities/")
    slug = parser.parse_args().city
    if slug == FIRST:
        sys.exit("The cars of the first city are placed by export_models.cjs and car_detail.py")
    sys.path.insert(0, str(ROOT))
    from src.city import City
    city = City(slug)
    folder = city_folder(slug)
    world = json.loads((folder / "world.json").read_text(encoding="utf8"))
    fleet = json.loads((DEFAULT_OUTPUT / "fleet.json").read_text(encoding="utf8"))
    path = city.folder / "parking.json"
    chosen = by_hand(city, path, fleet["cars"]) if path.is_file() else along_streets(world, fleet["cars"])
    solid = STRtree([Polygon(p) for key in ("buildings", "solids") for p in world[key]])
    cars, stood = [], []
    for model, x, y, yaw, lift in chosen:
        place = base(x, y, yaw, model["width"], model["length"])
        if len(solid.query(place, predicate="intersects")) or any(place.intersects(q) for q in stood):
            lat, lon = city.degrees(x, y)
            print(f"Left out: {model['name']} at {lat:.6f}, {lon:.6f} would stand in a wall or in another car")
            continue
        stood.append(place)
        car = copy.deepcopy(model)
        car.update(x=round(x, 2), y=round(y, 2), yaw=round(yaw, 5), lift=lift)
        cars.append(car)
    if not cars:
        sys.exit(f"No room for parked cars was found. Put them by hand: cities/{slug}/parking.json")
    fleet["cars"] = cars
    (folder / "fleet.json").write_text(json.dumps(fleet, ensure_ascii=False, indent=1), encoding="utf8")
    print(len(cars), "parked cars")


if __name__ == "__main__":
    main()
