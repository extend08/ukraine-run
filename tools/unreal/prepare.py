"""Prepare everything the game reads, from a fresh checkout. Run Setup.cmd.

Builds the first city, cities/kamianske-bam, from its map, then the models, trees and people, in the order
the scripts depend on each other. A second run repeats only the steps whose
sources changed, and everything after them. Logs are in build/setup.

    Setup.cmd            prepare what is missing or out of date
    Setup.cmd --list     show the steps and exit
    Setup.cmd --force    run every step again, replacing existing models
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/unreal"
CONTENT = ROOT / "Unreal/UkraineRun/Content"
STATE = ROOT / "build/setup"
PYTHON = [sys.executable, "-B", "-X", "utf8"]


def tool(name, *args, uses=()):
    """A script of tools/unreal and the sibling modules it imports."""
    sources = [TOOLS / f"{name}.py", *(TOOLS / f"{other}.py" for other in uses)]
    return [*PYTHON, str(TOOLS / f"{name}.py"), *args], sources


def steps():
    npm, node = shutil.which("npm.cmd") or "npm", shutil.which("node") or "node"
    models = TOOLS / "export_models.cjs"
    return [
        ("python-packages", "Python packages",
         [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt"],
         [ROOT / "requirements.txt"]),
        ("node-packages", "Node packages", [npm, "ci"], [ROOT / "package-lock.json"]),
        ("city", "City from the map", [*PYTHON, "-m", "src.build"],
         [*sorted((ROOT / "src").glob("*.py")), *sorted(p for p in (ROOT / "data/surfaces").iterdir()),
          *sorted(p for p in (ROOT / "cities/kamianske-bam").rglob("*") if p.suffix in (".json", ".py"))]),
        ("world", "City tiles", *tool("export_world")),
        ("models", "Scooter, transport and trees", [node, str(models)],
         [models, *sorted((TOOLS / "models").glob("*.js")), ROOT / "cities/kamianske-bam/parking.json"]),
        ("cars", "Cars", *tool("car_detail")),
        ("transit", "Buses and trams", *tool("transit_detail")),
        ("rider", "Rider", *tool("rider_detail", uses=["locals"])),
        ("foliage", "Tree models and leaves", *tool("tree_lush", "--materials")),
        ("whitewash", "Whitewashed trunks", *tool("whitewash")),
        ("people", "People, dogs and cats", *tool("locals")),
        ("shoes", "Shoes", *tool("shoes")),
        ("beach", "Beach", *tool("beach")),
        ("lanes", "Private lanes", *tool("lanes_detail")),
        ("street", "Street details", *tool("street_detail", uses=["street_bodies"])),
        ("arcade", "Fictional market", *tool("arcade")),
        ("fracture", "Breakable walls", *tool("fracture")),
        ("mannequin", "Mannequins", *tool("mannequin")),
    ]


def check_tools():
    problems = []
    if sys.version_info < (3, 11):
        problems.append("Python 3.11 or newer: https://www.python.org/downloads/")
    if not shutil.which("node") or not (shutil.which("npm.cmd") or shutil.which("npm")):
        problems.append("Node.js: https://nodejs.org/")
    if problems:
        sys.exit("Install first:\n  " + "\n  ".join(problems))


def fingerprint(previous, command, sources):
    """Each step also depends on every step before it."""
    digest = hashlib.sha256(previous.encode())
    digest.update(repr([Path(command[0]).name, *(Path(a).name for a in command[1:])]).encode())
    for path in sources:
        # Git may check text out with either line ending.
        digest.update(path.name.encode() + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="run every step, replacing existing models")
    parser.add_argument("--list", action="store_true", help="show the steps and exit")
    args = parser.parse_args()
    plan = steps()
    if args.list:
        for name, label, command, _ in plan:
            print(f"{name:16} {label}")
        return
    check_tools()
    models = CONTENT / "DniproData/Models"
    if not args.force and not STATE.is_dir() and any(models.glob("*.dmesh")):
        sys.exit(f"{models} already has models that this script did not make.\n"
                 "Nothing was changed. Setup.cmd --force would replace them.")
    STATE.mkdir(parents=True, exist_ok=True)
    world = CONTENT / "DniproData/world.json"
    before = world.read_bytes() if world.is_file() else b""
    started, key = time.monotonic(), ""
    for number, (name, label, command, sources) in enumerate(plan, 1):
        key = fingerprint(key, command, sources)
        stamp, log = STATE / f"{name}.done", STATE / f"{name}.log"
        print(f"[{number:2}/{len(plan)}] {label}: ", end="", flush=True)
        if not args.force and stamp.is_file() and stamp.read_text() == key:
            print("up to date")
            continue
        stamp.unlink(missing_ok=True)
        begun = time.monotonic()
        with log.open("wb") as output:
            code = subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT).returncode
        if code:
            tail = log.read_text(encoding="utf8", errors="replace").strip().splitlines()[-15:]
            print(f"failed with exit code {code}\n\n" + "\n".join(tail) + f"\n\nFull log: {log}")
            sys.exit(1)
        stamp.write_text(key)
        print(f"{time.monotonic() - begun:.0f} s")
    print(f"\nReady in {time.monotonic() - started:.0f} s. Start the game with Unreal\\UkraineRun\\Start.cmd")
    if (CONTENT / "DniproData/lumen.json").is_file() and world.read_bytes() != before:
        print("The city changed. To refresh its indirect light, delete Content\\DniproData\\lumen.json and\n"
              "Content\\Dnipro\\Lumen before the next start. Rebuilding them takes a while.")


if __name__ == "__main__":
    main()
