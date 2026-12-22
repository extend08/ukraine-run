"""Offline checks on the final Ukraine Run MOD and HAK, without loading NWN.

Run python -m src.verify [path-to-package] after the build. Verification
uses the local neverwinter.nim binaries and makes no network requests.
"""

import configparser
import hashlib
import json
import math
from pathlib import Path
import re
from struct import unpack_from
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools/nwscript"
EXT = {3: "tga", 2002: "mdl", 2009: "nss", 2010: "ncs", 2012: "are", 2013: "set",
       2014: "ifo", 2016: "wok", 2017: "2da", 2022: "txi", 2023: "git", 2027: "utc",
       2030: "itp", 2038: "fac", 2046: "gic", 2058: "utw", 2072: "mtr"}


def check(condition, problem):
    if not condition:
        raise ValueError(problem)


def read_archive(path):
    """Read the on-disk key and payload tables independently of the packer."""
    data = path.read_bytes()
    magic, count, keys, table = unpack_from("<8s8xI4xII", data)
    check(magic == path.suffix[1:].upper().encode() + b" V1.0", f"{path}: wrong header")
    end = table + 8 * count
    check(0 < count and 160 <= keys <= keys + 24 * count <= table < end <= len(data),
          f"{path}: invalid resource directory")
    result = {}
    for i in range(count):
        name, idx, kind = unpack_from("<16sIH", data, keys + 24 * i)
        name = name.rstrip(b"\0").decode("ascii")
        check(re.fullmatch(r"[a-z0-9_-]+", name) and idx == i and kind in EXT,
              f"{path}: bad resource key {i}, {name}, type {kind}")
        key = f"{name}.{EXT[kind]}"
        offset, length = unpack_from("<II", data, table + 8 * idx)
        check(key not in result and offset == end and length and offset + length <= len(data),
              f"{path}: overlapping, missing or duplicate entry {key}")
        end += length
        result[key] = data[offset:end]
    check(end == len(data), f"{path}: unexpected trailing bytes")
    print(f"{path.name}: {count} resources, {len(data):,} bytes, SHA256 {hashlib.sha256(data).hexdigest()}")
    return result


def gff(resources, filename):
    data = resources[filename]
    check(data[:8] == filename[-3:].upper().encode() + b" V3.2", f"Invalid GFF {filename}")
    result = subprocess.check_output([TOOLS / "nwn_gff.exe", "-l", "gff", "-k", "json"],
                                     input=data)
    return json.loads(result)


def verify_scripts(mod, info):
    hooks = {field: item["value"] for field, item in info.items()
             if field.startswith("Mod_On") and item["value"]}
    check(hooks.get("Mod_OnClientEntr") == "km_enter" and
          hooks.get("Mod_OnClientLeav") == "km_leave" and
          hooks.get("Mod_OnPlrChat") == "km_chat", f"Missing module events: {hooks}")
    names = {name[:-4] for name in mod if name.endswith(".ncs")}
    check(set(hooks.values()) | {"km_tick", "km_ui"} <= names, "Missing compiled event script")
    check("nwscript.nss" not in mod, "Engine API header included in game package")
    # Rebuild the actual archived source files and compare the bytecode.
    with tempfile.TemporaryDirectory(dir=TOOLS) as scratch:
        work = Path(scratch)
        for name, source in mod.items():
            if name.endswith(".nss"):
                (work / name).write_bytes(source)
        subprocess.run([
            TOOLS / "nwn_script_comp.exe", "--root", TOOLS / "root", "--userdirectory",
            TOOLS / "root", "--no-keys", "--no-ovr", "--dirs", f"{TOOLS},{work}",
            "--quiet", "--fatal-warnings", "-c", *(work / f"{name}.nss" for name in sorted(names))
        ], cwd=work, check=True)
        for name in names:
            code = mod[name + ".ncs"]
            check(code[:9] == b"NCS V1.0B" and int.from_bytes(code[9:13], "big") == len(code)
                  and code == (work / (name + ".ncs")).read_bytes(), f"Stale bytecode {name}")
    print(f"{len(hooks)} module event hooks, {len(names)} scripts recompiled byte-for-byte")


def verify_pins(mod, info, area, width):
    git = gff(mod, area + ".git")
    pins = git["WaypointList"]["value"]
    check(len(pins) == len(gff(mod, area + ".gic")["WaypointList"]["value"]), "GIC pin count")
    check(len(pins) >= 4, "Missing route pins")
    positions = []
    for i, pin in enumerate(pins, 1):
        point = tuple(pin[axis + "Position"]["value"] for axis in "XY")
        check(pin["Tag"]["value"] == f"KM_PIN_{i}" and pin["MapNoteEnabled"]["value"]
              and all(0 <= x < width * 10 for x in point)
              and pin["MapNote"]["value"]["0"] and pin["TemplateResRef"]["value"] + ".utw" in mod,
              f"Bad marker {i} at {point}")
        positions.append(point)
    origin = tuple(info["Mod_Entry_" + axis]["value"] for axis in "XY")
    route = mod["km_route.nss"].decode("ascii")
    vectors = [(float(x), float(y)) for x, y in
               re.findall(r"return Vector\(([-.\d]+),\s*([-.\d]+),", route)]
    check(len(vectors) >= 5, "Missing route vectors")
    for expected, actual in zip([origin, *positions[:4]], vectors):
        check(math.dist(expected, actual) < 0.001, f"Route mismatch: {expected}, {actual}")
    print(f"{len(pins)} map pins, 4 route stops, entry ({origin[0]:.2f}, {origin[1]:.2f})")
    return [origin, *positions]


def verify_vehicles(mod, hak):
    check(len(gff(mod, "repute.fac")["FactionList"]["value"]) >= 4, "Invalid faction table")
    for key, number, model in (("km_car", 34, "c_a_cow"), ("km_patrol", 37, "c_a_deerwhite"),
                               ("km_22a", 21, "c_boar"), ("km_22b", 8, "c_badger"),
                               ("km_sedan", 176, "c_dog"), ("km_tram", 9, "c_direbadg"), (None, 35, "c_a_deer")):
        if key:
            obj = gff(mod, key + ".utc")
            check(obj["Tag"]["value"] == key.upper() and obj["TemplateResRef"]["value"] == key
                  and obj["Appearance_Type"]["value"] == number and obj["FactionID"]["value"] == 2,
                  f"Invalid {key}.utc")
        mdl = hak[model + ".mdl"]
        for anim in (b"cpause1", b"cwalk", b"crun"):
            check(b"newanim " + anim + b" " + model.encode() in mdl, f"Missing {anim} in {model}")
    print("6 neutral creature templates, 7 animated models")


def check_model(name, data, hak):
    stem = name[:-4].encode()
    check(b"newmodel " + stem in data and data.rstrip().endswith(b"donemodel " + stem),
          f"Invalid model {name}")
    for texture in set(re.findall(rb"\bbitmap\s+(\w+)", data)):
        check(texture.decode() + ".tga" in hak, f"{name}: missing texture {texture!r}")


def walkmesh(name, hak, points):
    """Check paired embedded/external walk geometry and the AABB leaf indices."""
    wok = hak[name + ".wok"]
    payload = wok.strip().split(b"\n", 1)[1].rsplit(b"\n", 1)[0]
    check(payload in hak[name + ".mdl"], f"{name}: walkmesh differs from model")
    lines = iter(payload.splitlines())
    n = next(int(line.split()[1]) for line in lines if line.startswith(b"  verts "))
    vertices = [tuple(map(float, next(lines).split()[:2])) for _ in range(n)]
    count = int(next(lines).split()[1])
    reached = set()
    area = 0.0
    for _ in range(count):
        ids = list(map(int, next(lines).split()))
        check(len(ids) == 8 and min(ids[:3]) >= 0 and max(ids[:3]) < n, f"{name}: invalid face")
        a, b, c = [vertices[idx] for idx in ids[:3]]
        area += ((b[0]-a[0]) * (c[1]-a[1]) - (c[0]-a[0]) * (b[1]-a[1])) / 2
        if points and ids[7] not in (0, 2, 7, 8, 15, 16, 17, 23):
            for x, y in points:
                if all((q[0]-p[0])*(y-p[1]) - (q[1]-p[1])*(x-p[0]) >= -1e-6
                       for p, q in ((a, b), (b, c), (c, a))):
                    reached.add((x, y))
    leaves = [int(next(lines).split()[-1]) for _ in range(2 * count - 1)]
    check(sorted(index for index in leaves if index >= 0) == list(range(count)),
          f"{name}: invalid AABB leaves")
    check(abs(area - 100) < 0.05, f"{name}: walkmesh covers {area:.4f} m2")
    check(set(points) == reached, f"{name}: blocked route coordinates {set(points) - reached}")
    return count


def verify(package=ROOT / "package"):
    package = Path(package)
    mod = read_archive(package / "modules/Ukraine Run.mod")
    info = gff(mod, "module.ifo")
    hakname = info["Mod_HakList"]["value"][0]["Mod_Hak"]["value"]
    check(hakname == "dkcity", "Wrong hak dependency")
    hak = read_archive(package / "hak" / (hakname + ".hak"))
    area = info["Mod_Entry_Area"]["value"]
    check(area == info["Mod_Area_list"]["value"][0]["Area_Name"]["value"], "Missing entry area")
    are = gff(mod, area + ".are")
    width = are["Width"]["value"]
    check(2 <= width == are["Height"]["value"] <= 32, "Invalid area dimensions")
    verify_scripts(mod, info)
    points = verify_pins(mod, info, area, width)
    verify_vehicles(mod, hak)

    tileset = are["Tileset"]["value"]
    layout = configparser.ConfigParser()
    layout.read_string(hak[tileset + ".set"].decode("ascii"))
    check(layout["GENERAL"]["Name"] == tileset and layout.getint("TILES", "Count") == width**2,
          "Tileset mismatch")
    palette = gff(hak, tileset + "palstd.itp")
    check(palette["MAIN"]["value"][2]["LIST"]["value"][0]["RESREF"]["value"]
          == layout["TERRAIN0"]["Name"].lower(), "Terrain picker mismatch")
    for name, data in hak.items():
        if name.endswith(".mdl"):
            check_model(name, data, hak)
        if name.endswith(".tga"):
            w, h, bits = unpack_from("<HHB", data, 12)
            check(w and h and bits in (24, 32) and data[2] == 2 and len(data) >= 18 + w*h*bits//8,
                  f"{name}: invalid texture data")

    tiles = are["Tile_List"]["value"]
    check(len(tiles) == width**2, "Missing tiles")
    names, faces = set(), 0
    for i, tile in enumerate(tiles):
        check(tile["Tile_ID"]["value"] == i and tile["Tile_Orientation"]["value"] == 0,
              f"Bad tile {i}")
        spec = layout[f"TILE{i}"]
        name = spec["Model"]
        check(name not in names and spec["ImageMap2D"] + ".tga" in hak, f"Invalid tile {name}")
        names.add(name)
        local = [(x % 10 - 5, y % 10 - 5) for x, y in points if int(y//10)*width + int(x//10) == i]
        faces += walkmesh(name, hak, local)
    print(f"{width} x {width} tiles, {len(names)} matching MDL/WOK pairs, {faces:,} walkmesh faces")
    print("Package verified offline. Engine playtest is separate.")


if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else ROOT / "package")
