"""Exercise NCS extracted from the published MOD using a small test VM.

Run with python tests/mock_run.py [package directory] after building the module.
Requires the local neverwinter.nim tools used by the build, no game install.

The NCS branch logic is real. Native game actions are deterministic stubs.
NPCs immediately reach ordered transit points. The test supplies player and
patrol positions. No rendering, native pathfinding or real clock is simulated.
"""

import ast
import json
import math
import operator
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.verify import TOOLS, gff, read_archive


def disassemble(resources):
    """Decode bytecode from the actual package using the official action names."""
    code = {}
    with tempfile.TemporaryDirectory() as scratch:
        for filename, data in resources.items():
            if not filename.endswith(".ncs"):
                continue
            file = Path(scratch) / filename
            file.write_bytes(data)
            text = subprocess.check_output(
                [
                    TOOLS / "nwn_asm.exe",
                    "--root",
                    TOOLS / "root",
                    "--userdirectory",
                    TOOLS / "root",
                    "--no-ovr",
                    "--no-keys",
                    "--dirs",
                    TOOLS,
                    "--no-color",
                    "--quiet",
                    "--term-width",
                    "0",
                    "-n",
                    "5000",
                    "-d",
                    file,
                ],
                text=True,
            )
            script = {}
            following = None
            for line in reversed(re.sub(r"\x1b\[[0-9;]+m", "", text).splitlines()):
                ip, op, *args = line.strip().split(None, 2)
                script[int(ip)] = (op, args[0] if args else "", following)
                following = int(ip)
            code[file.stem] = script
    return code


def load_package(path):
    resources = read_archive(path / "modules" / "Ukraine Run.mod")
    info = gff(resources, "module.ifo")
    area = info["Mod_Entry_Area"]["value"]
    pins = gff(resources, area + ".git")["WaypointList"]["value"]
    positions = [tuple(info[f"Mod_Entry_{axis}"]["value"] for axis in "XYZ")]
    positions.extend(
        tuple(pin[f"{axis}Position"]["value"] for axis in "XYZ") for pin in pins
    )
    assert len(positions) > 10
    return resources, positions


if not __debug__:
    raise RuntimeError("Run without -O to enable checks")
resources, positions = load_package(
    Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "package"
)
code = disassemble(resources)
assert set(code) >= {"km_enter", "km_leave", "km_chat", "km_tick", "km_ui"}
spec = (TOOLS / "nwscript.nss").read_text("latin-1")

funcs = {}
for rt, name, args in re.findall(r"^(\w+)\s+(\w+)\((.*)\);", spec, re.MULTILINE):
    funcs[name] = (rt, re.findall(r"(?:^|,)\s*(\w+)\s+\w+", args))
ops = {
    "SUB": operator.sub,
    "ADD": operator.add,
    "MUL": operator.mul,
    "DIV": operator.truediv,
    "MOD": operator.mod,
    "EQUAL": operator.eq,
    "NEQUAL": operator.ne,
    "LOGOR": operator.or_,
    "LOGAND": operator.and_,
    "GEQ": operator.ge,
    "GT": operator.gt,
    "LT": operator.lt,
    "LEQ": operator.le,
}
messages = []
pc = "hero"
world = "city"
mod = "module"
locals_by_key = {}
effects = []
binds = {}
actions = []
moves = {}
who = {pc: positions[0]}
valid = {pc, world, mod}
skin = 6
skins = {}
blueprints = {
    name[:-4]: gff(resources, name)["Appearance_Type"]["value"]
    for name in resources if name.endswith(".utc")
}
chat = ""
event = ""
nextid = 100
panel = 0


def act(name, a):
    """Mock only the native functions used by this module."""
    global skin, chat, nextid, panel
    if name in [
        "GetFirstPC",
        "GetEnteringObject",
        "GetExitingObject",
        "GetPCChatSpeaker",
        "NuiGetEventPlayer",
    ]:
        return pc
    if name == "GetNextPC":
        return None
    if name == "GetModule":
        return mod
    if name == "GetIsPC":
        return int(a[0] == pc)
    if name == "GetIsDM":
        return 0
    if name == "GetIsObjectValid":
        return int(a[0] in valid)
    if name == "GetArea":
        return world
    if name == "GetPosition":
        return who[a[0]]
    if name == "GetLocation":
        return (world, who[a[0]], 7.0)
    if name == "GetAreaFromLocation":
        return a[0][0] if a[0] else None
    if name == "GetPositionFromLocation":
        return a[0][1]
    if name == "GetFacing":
        return 7.0
    if name == "GetDistanceBetween":
        return math.dist(who[a[0]], who[a[1]])
    if name == "GetDistanceBetweenLocations":
        return math.dist(a[0][1], a[1][1])
    if name == "GetCurrentAction":
        return 65535
    if name == "GetAppearanceType":
        return skin if a[0] == pc else skins[a[0]]
    if name == "SetCreatureAppearanceType":
        skin = a[1]
        return
    if name == "GetFirstEffect":
        return effects[0] if effects else None
    if name == "GetNextEffect":
        return None
    if name == "GetIsEffectValid":
        return int(a[0] is not None)
    if name == "RemoveEffect":
        effects.remove(a[1])
        return
    if name == "GetEffectTag":
        return a[0][1]
    if name == "TagEffect":
        return tuple(a)
    if name.startswith("Effect"):
        return name
    if name in ["ExtraordinaryEffect", "SupernaturalEffect"]:
        return a[0]
    if name == "ApplyEffectToObject":
        if a[2] == pc:
            effects.append(a[1])
        return
    if name == "GetPCChatMessage":
        return chat
    if name == "SetPCChatMessage":
        chat = a[0]
        return
    if name == "SendMessageToPC":
        messages.append(a[1])
        return
    if name.startswith("GetLocal"):
        return locals_by_key.get(
            tuple(a), 0 if name.endswith(("Int", "Float")) else None
        )
    if name.startswith("SetLocal"):
        locals_by_key[tuple(a[:2])] = a[2]
        return
    if name.startswith("DeleteLocal"):
        locals_by_key.pop(tuple(a), None)
        return
    if name == "CreateObject":
        assert a[1] + ".utc" in resources
        nextid += 1
        valid.add(nextid)
        who[nextid] = a[2][1]
        skins[nextid] = blueprints[a[1]]
        return nextid
    if name == "DestroyObject":
        valid.remove(a[0])
        return
    if name == "Location":
        return tuple(a)
    if name == "Vector":
        return tuple(a)
    if name == "VectorMagnitude":
        return math.dist(a[0], (0, 0, 0))
    if name == "VectorToAngle":
        return math.degrees(math.atan2(a[0][1], a[0][0])) % 360
    if name == "AngleToVector":
        return (math.cos(math.radians(a[0])), math.sin(math.radians(a[0])), 0)
    if name == "GetStringLeft":
        return a[0][: a[1]]
    if name == "GetStringRight":
        return a[0][-a[1] :]
    if name == "GetStringLowerCase":
        return a[0].lower()
    if name == "GetStringLength":
        return len(a[0])
    if name == "StringToInt":
        return int(a[0])
    if name == "IntToFloat":
        return float(a[0])
    if name == "FloatToInt":
        return int(a[0])
    if name == "IntToString":
        return str(a[0])
    if name == "JsonParse":
        return json.loads(a[0])
    if name.startswith("Json"):
        return a[0]
    if name == "NuiCreate":
        panel = 1
        assert a[1]["title"].startswith("UKRAINE")
        return panel
    if name == "NuiSetBind":
        binds[a[2]] = a[3]
        return
    if name in ["NuiFindWindow", "NuiGetEventWindow"]:
        return panel
    if name == "NuiGetWindowId":
        return "ukrainerun"
    if name == "NuiGetEventType":
        return "click"
    if name == "NuiGetEventElement":
        return event
    if name in [
        "SetPlotFlag",
        "SetAILevel",
        "SetAreaTileBorderDisabled",
        "ExploreAreaForPlayer",
        "PostString",
        "SetCameraMode",
        "SetCameraFacing",
        "ClearAllActions",
    ]:
        return
    if name == "ActionMoveToLocation":
        moves[obj] = a[0][1]
        return
    if name == "ActionMoveToObject":
        moves[obj] = who[a[0]]
        return
    if name == "JumpToLocation":
        who[obj] = a[0][1]
        return
    if name == "DelayCommand":
        actions.append(a[1])
        return
    if name == "AssignCommand":
        run(*a[1], a[0])
        return
    if name == "ExecuteScript":
        run(a[0], subject=a[1])
        return
    raise RuntimeError(name, a)


obj = mod


def run(file, ip=0, stack=None, subject=mod):
    """Interpret the compiled subset. Stack pointers use 4-byte slots."""
    global obj
    prior = obj
    obj = subject
    s = [] if stack is None else stack[:]
    calls = []

    def vec():
        v = tuple(s[-3:])
        del s[-3:]
        return v

    for _ in range(100000):
        orig = ip
        o, b, ip = code[file][ip]
        cmd, _, t = o.partition(".")
        try:
            if cmd == "RET":
                if not calls:
                    obj = prior
                    return
                ip = calls.pop()
            elif cmd == "RSADD":
                s.append(None)
            elif cmd == "CONST":
                s.append(ast.literal_eval(b))
            elif cmd == "MOVSP":
                assert int(b) < 0
                del s[int(b) // 4 :]
            elif cmd in ["CPTOPSP", "CPDOWNSP"]:
                offset, length = (int(i) // 4 for i in b.split(","))
                p = len(s) + offset
                if cmd == "CPTOPSP":
                    s.extend(s[p : p + length])
                else:
                    s[p : p + length] = s[-length:]
            elif cmd == "JMP":
                ip = int(b)
            elif cmd == "JSR":
                calls.append(ip)
                ip = int(b)
            elif cmd == "JZ":
                if not s.pop():
                    ip = int(b)
            elif cmd == "NOP":
                pass
            elif cmd == "NOT":
                s.append(int(not s.pop()))
            elif cmd in ["INCSP", "DECSP"]:
                s[int(b) // 4] += 1 if cmd == "INCSP" else -1
            elif cmd == "STORESTATE":
                n = int(b.split(",")[1]) // 4
                saved = (file, orig + 16, s[-n:] if n else [])
            elif cmd == "ACTION":
                rt, types = funcs[b]
                args = [
                    vec() if k == "vector" else saved if k == "action" else s.pop()
                    for k in types
                ]
                result = act(b, args)
                if rt == "vector":
                    s.extend(result)
                elif rt != "void":
                    s.append(result)
            elif cmd in ops:
                right = vec() if t[1] == "V" else s.pop()
                left = vec() if t[0] == "V" else s.pop()
                if t.startswith("V"):
                    s.extend(
                        ops[cmd](x, y)
                        for x, y in zip(left, right if t == "VV" else [right] * 3)
                    )
                else:
                    val = ops[cmd](left, right)
                    s.append(int(val) if t == "II" or isinstance(val, bool) else val)
            else:
                raise RuntimeError(cmd)
        except Exception:
            print(file, orig, o, b, s[-12:])
            raise
    raise RuntimeError("script overflow")


def tick(n=1):
    # One delayed event per half-second. Transit NPCs arrive instantly.
    for _ in range(n):
        for entity, target in list(moves.items()):
            if entity in valid and entity != v("cop"):
                who[entity] = target
        assert len(actions) == 1
        run(*actions.pop(0))


def say(msg):
    global chat
    chat = msg
    run("km_chat")
    assert not chat


def click(element):
    global event
    event = element
    run("km_ui")


def v(k):
    return locals_by_key.get((pc, "km_" + k), 0)


def scenario():
    run("km_enter")
    tick()
    assert v("ready") and v("bike") in valid and len(moves) == 3
    click("pin")
    assert v("pin") == 1
    for n, pos in enumerate(positions[1:], 1):
        say("!pin " + str(n))
        who[pc] = pos
        tick()
        assert v("pin") == n and "You are here" in binds["tip"]
    say("!pin 15")
    assert "ATB" in binds["route"]
    say("!pin 10")
    assert "KYUT" in binds["route"]
    say("!pin 0")
    assert not v("pin")
    print("PASS all", len(positions) - 1, "map pins and UI selection")
    assert all(locals_by_key[world, f"km_vaz_{i}"] in valid for i in range(1,5))
    who[pc] = positions[10]
    say("!auto")
    assert not v("sedan") and skin == 6 and "Move closer" in messages[-1]
    who[pc] = positions[0]
    first = locals_by_key[world, "km_vaz_1"]
    skins[first] = 9
    say("!auto")
    assert skin == 6 and first in valid and not v("sedan")
    skins[first] = blueprints["km_sedan"]
    say("!auto")
    assert skin == 176 and v("sedan") == 1 and first not in valid and len(effects) == 1
    assert v("bike") in valid and "VAZ 2106" in binds["route"]
    click("job")
    assert v("stop") == 1 and skin == 176
    say("!auto")
    assert skin == 6 and not effects and not v("stop") and not v("sedan")
    assert locals_by_key[world,"km_vaz_1"] in valid
    say("!ride")
    assert skin == 35
    say("!auto")
    assert skin == 176 and v("bike") in valid and len(effects) == 1
    say("!tact")
    assert skin == 35 and not v("bike") and len(effects) == 1
    say("!auto")
    click("reset")
    assert skin == 6 and not effects and not v("sedan") and v("bike") in valid
    for i,pin in ((2,1),(3,2),(4,14)):
        who[pc] = positions[pin]
        say("!auto")
        assert skin == 176 and v("sedan") == i
        click("ride")
        assert skin == 6 and not v("sedan") and not effects
    print("PASS four VAZ pickups, invalid vehicle rejection, parking, switching and reset")
    who[pc] = positions[0]
    click("ride")
    assert skin == 35 and effects and not v("bike")
    say("!ride")
    assert skin == 6 and not effects and v("bike")
    who[pc] = positions[10]
    say("!ride")
    assert skin == 6
    click("reset")
    assert math.dist(who[pc], positions[0]) < 0.01
    say("!tact")
    click("job")
    assert v("stop") == 1
    print("PASS mount, park, proximity rejection and reset")
    for p in positions[1:5]:
        tick(12)
        who[pc] = p
        tick()
    payout = v("cash")
    assert payout >= 400 and v("best") > 0 and not v("stop") and not v("cop")
    say("!job")
    tick(111)
    assert not v("stop") and v("cash") == payout and "Time expired" in messages[-1]
    click("job")
    for p in positions[1:3]:
        who[pc] = p
        tick()
    assert v("cop") in valid
    who[v("cop")] = who[pc]
    tick(10)
    assert (
        not v("stop")
        and v("cash") == payout
        and "Stopped by the patrol" in messages[-1]
    )
    print("PASS courier payout, timeout and patrol stop")
    for ref in ("km_tram", "km_22a", "km_22b"):
        vehicle = locals_by_key[world, ref]
        assert (
            vehicle in moves
            and vehicle in valid
            and locals_by_key[vehicle, "km_next"] > 1
        )
    print("PASS all three transit actors issue and advance their movement orders")
    run("km_leave")
    assert not effects and skin == 6 and not v("ready")
    print("PASS appearance and speed restoration on exit")
    who[pc] = positions[0]
    run("km_enter")
    tick()
    say("!auto")
    assert skin == 176
    run("km_leave")
    assert not effects and skin == 6 and not v("sedan")
    assert locals_by_key[world, "km_vaz_1"] in valid
    print("PASS VAZ return and original appearance on exit")


if __name__ == "__main__":
    scenario()
