"""Package verified Ukraine Run UE5 archives after UAT has finished staging.

    python tools/unreal/release.py
    python tools/unreal/release.py --only win
    python tools/unreal/release.py --only source

No editor or build tools are invoked. The Windows build retains its UAT
directory structure. The source archive retains the project's checkout paths. It is a
private backup: Content holds Epic and Quixel assets that must not be shared
as source files. Run python -m src.build first for the map data.
"""

import argparse
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "Unreal/UkraineRun"
WINDOWS = ROOT / "build/Ukraine-Win/Windows"
TOOLS = ROOT / "tools/unreal"
CREDITS = PROJECT / "Content/DniproData"
MAP_DATA = ROOT / "build/map-data"
SKIP_DIRS = {
    "saved", "extras", "symbols", "logs", "intermediate", "deriveddatacache",
    "__pycache__", ".vs", ".git", ".pytest_cache", ".ruff_cache", ".idea",
}
SKIP_EXTENSIONS = {
    ".pdb", ".ipdb", ".iobj", ".sym", ".debug", ".dmp", ".mdmp", ".log", ".tmp",
    ".bak", ".pyc", ".pyo", ".ilk", ".obj", ".exp", ".lib", ".suo", ".user",
}
WIN_ZIP = ROOT / "Ukraine-Run-Impact.zip"
SOURCE_ZIP = ROOT / "Ukraine-Run-Impact-Source.zip"


def files_under(folder: Path, base: Path) -> dict[str, Path]:
    """Collect only regular files under the requested subtree."""
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    entries = {}
    for path in folder.rglob("*"):
        key = path.relative_to(base)
        if any(part.casefold() in SKIP_DIRS for part in key.parts[:-1]):
            continue
        if path.suffix.lower() in SKIP_EXTENSIONS or path.name.casefold() in {"thumbs.db", ".ds_store"}:
            continue
        if path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError(f"Outside package tree: {path}")
        entries[key.as_posix()] = path
    return entries


def required(path: Path) -> Path:
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Missing or empty release input: {path}")
    return path


def documents() -> dict[str, Path]:
    files = {name: required(PROJECT/name) for name in ("README-UA.md","MUSIC-UA.md")}
    files.update({path.name: required(path) for path in CREDITS.glob("*.txt")})
    for name in ("city.json", "district.json"):
        files["map-data/" + name] = required(MAP_DATA / name)
    # The build holds every city prepared on this computer, so it brings their maps too.
    for about in sorted((CREDITS / "Cities").glob("*/about.json")):
        slug = about.parent.name
        files[f"map-data/{slug}.json"] = required(ROOT / "cities" / slug / "map.json")
    return files


def source_entries(docs: dict[str, Path]) -> dict[str, Path]:
    files = dict(docs)
    for name in ("UkraineRun.uproject", "Start.cmd", "Run-Unreal.ps1", "README-UA.md", "MUSIC-UA.md"):
        path = required(PROJECT / name)
        files[path.relative_to(ROOT).as_posix()] = path
    for name in ("Config", "Content", "Source", "Tools"):
        files.update(files_under(PROJECT / name, ROOT))
    sources = files_under(TOOLS, ROOT)
    files.update({name: p for name, p in sources.items()
                  if p.suffix.lower() in {".py", ".cjs", ".mjs", ".js", ".cpp", ".h", ".ps1", ".cmd", ".md"}})
    for name in ("Config/DefaultEngine.ini", "Source/UkraineRun/UkraineRun.Build.cs",
                 "Content/Dnipro/BAM.umap", "Content/DniproData/world.json",
                 "Content/DniproData/fleet.json", "Tools/setup_assets.py",
                 "Content/Dnipro/M_Paint.uasset", "Content/Dnipro/M_Grain.uasset",
                 "Content/DniproData/Models/street_bodies.dmesh",
                 "Content/DniproData/Models/street_bodies.json"):
        required(PROJECT / name)
    return files


def windows_entries(docs: dict[str, Path]) -> dict[str, Path]:
    required(WINDOWS / "UkraineRun.exe")
    files = files_under(WINDOWS, WINDOWS)
    if not any(name.lower().startswith("ukrainerun/binaries/win64/ukrainerun")
               and path.suffix.lower() == ".exe" and path.stat().st_size
               for name, path in files.items()):
        raise FileNotFoundError("UAT has not staged the Win64 game executable.")
    if not any(name.lower().startswith("ukrainerun/content/paks/")
               and path.suffix.lower() in {".pak", ".utoc", ".ucas"} and path.stat().st_size
               for name, path in files.items()):
        raise FileNotFoundError("UAT has not staged game content in UkraineRun/Content/Paks.")
    # Always use current credits, including when updating a previously staged build.
    files = {name: p for name, p in files.items()
             if not name.lower().startswith(("manifest_", "map-data/"))}
    files.update(docs)
    return files


def write_zip(destination, files: dict[str, Path]) -> None:
    if len({name.casefold() for name in files}) != len(files):
        raise ValueError("Duplicate Windows archive paths.")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=4, allowZip64=True) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
    with ZipFile(destination) as archive:
        if set(archive.namelist()) != files.keys():
            raise ValueError("Archive inventory differs from its input.")
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"ZIP CRC verification failed for {bad}")


def publish(destination: Path, files: dict[str, Path]) -> None:
    # Keep the previous good ZIP intact if UAT is still writing or a CRC fails.
    with NamedTemporaryFile(dir=destination.parent, prefix=destination.stem+"-", suffix=".tmp",
                            delete=False) as handle:
        temp = Path(handle.name)
    try:
        write_zip(temp, files)
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Verified {destination.name} ({len(files)} files, {destination.stat().st_size:,} bytes)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=("win", "source", "both"), default="both")
    parser.add_argument("--dry-run", action="store_true", help="Check inputs and list totals without writing.")
    args = parser.parse_args()
    docs = documents()
    jobs = {}
    if args.only != "source":
        jobs[WIN_ZIP] = windows_entries(docs)
    if args.only != "win":
        jobs[SOURCE_ZIP] = source_entries(docs)
    for destination, files in jobs.items():
        if args.dry_run:
            print(f"{destination.name} ({len(files)} files, {sum(p.stat().st_size for p in files.values()):,} input bytes)")
            continue
        if destination == WIN_ZIP:
            for name, path in docs.items():
                target = WINDOWS / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                files[name] = target
        publish(destination, files)


if __name__ == "__main__":
    main()
