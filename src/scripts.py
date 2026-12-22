"""Build Ukraine Run scripts against the Aurora VM API, without a game install."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "scripts"
TOOL_DIR = ROOT / "tools" / "nwscript"
COMPILER = TOOL_DIR / "nwn_script_comp.exe"
TOOLS_URL = "https://github.com/niv/neverwinter.nim/releases/download/2.4.2/neverwinter-x86_64-windows.zip"
TOOLS_SHA = "1c5efd58d9bb33b806eb60845c2c4e61d84dd84fb1198fc8ed09f1410a612bc1"
SPEC_URL = ("https://raw.githubusercontent.com/niv/neverwinter.nim/2.4.2/"
            "tests/nwscript/base-game-data-37-17/nwscript.nss")
SPEC_SHA = "41e964b1643d18de65b39f4c6bf520cd18cf0c20408a2f04de517b101a1348a4"
ENTRY_POINTS = ("km_enter", "km_leave", "km_tick", "km_chat", "km_ui")


def _download(path: Path, url: str, checksum: str):
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == checksum:
        return
    with urllib.request.urlopen(url, timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError(f"Unexpected SHA256 for {url}")
    path.write_bytes(data)


def _tools():
    """Only install verified build tools into the local, unpackaged tool cache."""
    if os.name != "nt":
        raise RuntimeError("This build script targets Windows x64.")
    TOOL_DIR.mkdir(parents=True, exist_ok=True)
    if not COMPILER.exists():
        archive = TOOL_DIR / "neverwinter.zip"
        _download(archive, TOOLS_URL, TOOLS_SHA)
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.namelist():
                if item in ("nwn_script_comp.exe", "nwn_asm.exe", "nwn_erf.exe", "nwn_gff.exe") or item.endswith(".dll"):
                    bundle.extract(item, TOOL_DIR)
    # This header defines engine command numbers. Never put it into a mod or hak.
    _download(TOOL_DIR / "nwscript.nss", SPEC_URL, SPEC_SHA)
    (TOOL_DIR / "root" / "lang" / "en").mkdir(exist_ok=True, parents=True)


def _route(start, points, tram, buses):
    sx, sy, bearing = map(float, start)
    points = list(points)
    if len(points) < 4 or not all(math.isfinite(n) for n in (sx, sy, bearing)):
        raise ValueError("Expected at least four checkpoints and finite start coordinates")
    body = [
        "// Built from the same data as the area and map pins.",
        "const int KM_RIDER = 35;",  # Scoped HAK model c_a_deer
        "const int KM_STOPS = 4;",
        f"const int KM_PINS = {len(points)};",
        f"const float KM_BEARING = {bearing:.4f};",
        "vector Depot() { return Vector(%.4f, %.4f, 0.0); }" % (sx, sy),
        "vector Target(int n) {",
    ]
    names = []
    for i, (x, y, name) in enumerate(points, 1):
        if not math.isfinite(x) or not math.isfinite(y) or not name.isascii() or not name.isprintable():
            raise ValueError("Expected finite checkpoint coordinates and ASCII labels")
        body.append(f"    if (n == {i}) return Vector({x:.4f}, {y:.4f}, 0.0);")
        names.append(f"    if (n == {i}) return {json.dumps(name)};")
    body += ["    return Depot();", "}", "string StopName(int n) {", *names, '    return "Depot";', "}"]
    paths = [tram, *buses]
    if len(paths) > 3:
        raise ValueError("Expected one tram line and up to two minibus lines")
    tracks = ["vector Track(int n, int line) {"]
    for line, code in enumerate(("KM_TRACK", "KM_BUS_A", "KM_BUS_B")):
        track = []
        for x, y in (paths[line] if line < len(paths) else []):
            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError("Expected finite transit coordinates")
            if not track or math.dist(track[-1], (x, y)) >= 0.8:
                track.append((x, y))
        if len(track) > 1 and math.dist(track[-1], track[0]) < 0.8:
            track.pop()
        body.append(f"const int {code} = {len(track)};")
        tracks.append(f"    if (line == {line}) {{")
        for i, (x, y) in enumerate(track):
            tracks.append(f"        if (n == {i}) return Vector({x:.4f}, {y:.4f}, 0.0);")
        tracks.append("    }")
    body += [*tracks, "    return Depot();", "}"]
    return "\n".join(body) + "\n"


def _panel():
    # Inline NUI so no client-side .jui install or external include file is needed.
    data = json.loads((SCRIPT_DIR / "dashboard.json").read_text("ascii"))
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=True)
    chunks = [json.dumps(raw[i:i + 240]) for i in range(0, len(raw), 240)]
    return "json Dashboard() {\n    return JsonParse(\n        " + " +\n        ".join(chunks) + ");\n}\n"


def compile_scripts(output_dir, start, points, tram=(), buses=()):
    """Write only module-local .nss and .ncs into output_dir. Fail on warnings."""
    _tools()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TOOL_DIR) as scratch:
        tmp = Path(scratch)
        for path in SCRIPT_DIR.glob("km_*.nss"):
            (tmp / path.name).write_text(path.read_text("ascii"), encoding="ascii")
        (tmp / "km_route.nss").write_text(_route(start, points, tram, buses), encoding="ascii")
        (tmp / "km_panel.nss").write_text(_panel(), encoding="ascii")
        root = str(TOOL_DIR / "root")
        command = [
            str(COMPILER), "--root", root, "--userdirectory", root, "--no-keys", "--no-ovr",
            "--dirs", f"{TOOL_DIR},{tmp}", "--fatal-warnings", "--quiet", "-c",
            *(str(tmp / (name + ".nss")) for name in ENTRY_POINTS),
        ]
        subprocess.run(command, cwd=tmp, check=True)
        for name in ENTRY_POINTS:
            code = (tmp / (name + ".ncs")).read_bytes()
            if code[:9] != b"NCS V1.0B" or int.from_bytes(code[9:13], "big") != len(code):
                raise ValueError(f"Corrupt script {name}.ncs")
        for path in sorted(tmp.glob("km_*.*")):
            if path.suffix in (".nss", ".ncs"):
                (out / path.name).write_bytes(path.read_bytes())
