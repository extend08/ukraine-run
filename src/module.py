"""Ukraine Run resources. Emit native Aurora GFF V3.2 and ERF V1.0 files.

References: BioWare's IFO, AreaFile, Faction, Waypoint and Creature specs.
Use the case-sensitive NWN:EE field names (e.g. Area_Name, Tileset) and byte
tile animation fields found in modern Toolset output.
"""

from __future__ import annotations

from collections.abc import Mapping
from math import cos, isfinite, radians, sin
from pathlib import Path
from struct import pack
from uuid import UUID


# NWN resource IDs, consistent with niv/neverwinter.nim's restype.nim.
RESTYPES = {
    "bmp": 1, "tga": 3, "wav": 4, "ini": 7, "txt": 10, "mdl": 2002,
    "nss": 2009, "ncs": 2010, "are": 2012, "set": 2013, "ifo": 2014,
    "wok": 2016, "2da": 2017, "txi": 2022, "git": 2023, "uti": 2025,
    "utc": 2027, "dlg": 2029, "itp": 2030, "utt": 2032, "dds": 2033,
    "uts": 2035, "gff": 2037, "fac": 2038, "utp": 2044, "gic": 2046,
    "pwk": 2053, "jrl": 2056, "utw": 2058, "mtr": 2072, "png": 2080,
    "jui": 2083,
}


def _resref(name: str) -> bytes:
    raw = name.lower().encode("ascii")
    if len(raw) > 16 or any(c not in b"abcdefghijklmnopqrstuvwxyz0123456789_-" for c in raw):
        raise ValueError(f"Invalid NWN resource name {name!r}")
    return raw


def write_erf(path, resources: Mapping[str, bytes] | Path | str) -> int:
    """Pack a flat resource directory or a filename-to-bytes mapping.

    Fail on invalid references and case collisions instead of silently
    truncating filenames. Sorting and fixed metadata make builds reproducible.
    """
    path = Path(path)
    kind = path.suffix[1:].upper()
    if kind not in {"MOD", "HAK", "ERF"}:
        raise ValueError(f"Unsupported ERF output {path}")
    if not isinstance(resources, Mapping):
        resources = {p.name: p.read_bytes() for p in Path(resources).iterdir() if p.is_file()}
    entries = {}
    for filename, payload in resources.items():
        name, _, ext = filename.lower().rpartition(".")
        if not name or ext not in RESTYPES:
            raise ValueError(f"Unknown ERF resource {filename!r}")
        key = (_resref(name), RESTYPES[ext])
        if key in entries:
            raise ValueError(f"Duplicate resource {filename!r}")
        entries[key] = payload

    count = len(entries)
    key_offset = 160
    list_offset = key_offset + count * 24
    offset = list_offset + count * 8
    keys = bytearray()
    locations = bytearray()
    ordered = sorted(entries)
    for idx, (name, restype) in enumerate(ordered):
        keys.extend(pack("<16sIHH", name, idx, restype, 0))
        length = len(entries[name, restype])
        locations.extend(pack("<II", offset, length))
        offset += length
    header = pack("<4s4s9I116x", (kind + " ").encode(), b"V1.0",
                  0, 0, count, key_offset, key_offset, list_offset, 126, 0, 0xFFFFFFFF)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as out:
        out.write(header)
        out.write(keys)
        out.write(locations)
        for key in ordered:
            out.write(entries[key])
    return count


# GFF fields are (type, value) pairs. Lists contain (struct_id, fields)
# records, including the special case of single-field structs.
def _typed(kind):
    return lambda value: (kind, value)


byte, word, short, dword, integer, real = map(_typed, (0, 2, 3, 4, 5, 8))
string, ref, loc, blob, child, rows = map(_typed, range(10, 16))


def _gff(kind: str, root: dict) -> bytes:
    structs, fields = [], []
    labels = {}
    data, indices, lists = bytearray(), bytearray(), bytearray()
    primitives = {0: "B", 2: "H", 3: "h", 4: "I", 5: "i", 8: "f"}

    def encode_value(ft, value):
        if ft in primitives:
            return pack("<" + primitives[ft], value).ljust(4, b"\0")
        if ft == 14:
            return pack("<I", emit_struct(*value))
        if ft == 15:
            children = [emit_struct(sid, record) for sid, record in value]
            offset = len(lists)
            lists.extend(pack(f"<I{len(children)}I", len(children), *children))
            return pack("<I", offset)

        offset = len(data)
        if ft in (10, 13):
            raw = value.encode("ascii") if ft == 10 else value
            data.extend(pack("<I", len(raw)) + raw)
        elif ft == 11:
            raw = _resref(value)
            data.extend(pack("<B", len(raw)) + raw)
        elif ft == 12:
            # CExoLocString. English/default text has language+gender ID 0.
            # Empty strings have no translations and no TLK dependency.
            raw = value.encode("ascii")
            encoded = pack("<II", 0, len(raw)) + raw if raw else b""
            data.extend(pack("<III", 8 + len(encoded), 0xFFFFFFFF, int(bool(raw))) + encoded)
        else:
            raise ValueError(f"Unknown GFF field type {ft}")
        return pack("<I", offset)

    def emit_struct(sid, record):
        idx = len(structs)
        structs.append(None)
        ids = []
        for name, (ft, value) in record.items():
            if not 1 <= len(name) <= 16:
                raise ValueError(f"Invalid GFF field label {name!r}")
            label = labels.setdefault(name, len(labels))
            raw = encode_value(ft, value)
            ids.append(len(fields))
            fields.append(pack("<II", ft, label) + raw)
        if len(ids) == 1:
            pos = ids[0]
        else:
            pos = len(indices)
            indices.extend(pack(f"<{len(ids)}I", *ids))
        structs[idx] = pack("<III", sid, pos, len(ids))
        return idx

    emit_struct(0xFFFFFFFF, root)
    blocks = (b"".join(structs), b"".join(fields),
              b"".join(pack("<16s", label.encode("ascii")) for label in labels),
              data, indices, lists)
    header = bytearray(kind.ljust(4).encode("ascii") + b"V3.2")
    pos = 56
    for block, stride in zip(blocks, (12, 12, 16, 1, 1, 1)):
        header.extend(pack("<II", pos, len(block) // stride))
        pos += len(block)
    return bytes(header) + b"".join(blocks)


def tileset_palette() -> bytes:
    """Three standard paint branches in dkcitypalstd.itp for the editor."""
    terrain = (0, {"NAME": string("City"), "RESREF": ref("city")})
    branches = [
        (0, {"ID": byte(idx), "STRREF": dword(strref),
             "LIST": rows([terrain] if idx == 2 else [])})
        for idx, strref in enumerate((63261, 63262, 8282))
    ]
    return _gff("ITP", {"MAIN": rows(branches)})


AREA = "dkcity"
MODULE_ID = UUID("17b807a1-0649-46d8-9aa9-5f641c74c8de")
MODULE_EVENTS = (
    "Mod_OnAcquirItem", "Mod_OnActvtItem", "Mod_OnClientEntr", "Mod_OnClientLeav",
    "Mod_OnCutsnAbort", "Mod_OnHeartbeat", "Mod_OnModLoad", "Mod_OnModStart",
    "Mod_OnPlrChat", "Mod_OnPlrDeath", "Mod_OnPlrDying", "Mod_OnPlrEqItm",
    "Mod_OnPlrLvlUp", "Mod_OnPlrRest", "Mod_OnPlrUnEqItm", "Mod_OnSpawnBtnDn",
    "Mod_OnUnAqreItem", "Mod_OnUsrDefined",
)


def _ifo(start, hooks):
    unknown = set(hooks).difference(MODULE_EVENTS)
    if unknown:
        raise ValueError(f"Unknown module events: {unknown}")
    x, y, bearing = start
    return _gff("IFO", {
        "Mod_Name": loc("Ukraine Run - Dniprodzerzhynsk"),
        "Mod_Description": loc("Explore BAM and Sotsmisto on your Honda Tact.\r\n\r\n"
                               "Map data (c) OpenStreetMap contributors, ODbL 1.0. "
                               "https://www.openstreetmap.org/copyright"),
        "Mod_Tag": string("DNIPRO_RUN"), "Mod_ID": blob(MODULE_ID.bytes),
        "Mod_UUID": string(str(MODULE_ID)), "Mod_Version": dword(3),
        "Mod_MinGameVer": string("1.89"), "Expansion_Pack": word(3),
        "Mod_Creator_ID": integer(2), "Mod_IsSaveGame": byte(0),
        "Mod_Area_list": rows([(6, {"Area_Name": ref(AREA)})]),
        "Mod_HakList": rows([(8, {"Mod_Hak": string("dkcity")})]),
        "Mod_Entry_Area": ref(AREA), "Mod_Entry_X": real(x),
        "Mod_Entry_Y": real(y), "Mod_Entry_Z": real(0.0),
        "Mod_Entry_Dir_X": real(cos(radians(bearing))),
        "Mod_Entry_Dir_Y": real(sin(radians(bearing))),
        "Mod_DawnHour": byte(6), "Mod_DuskHour": byte(20), "Mod_MinPerHour": byte(4),
        "Mod_StartDay": byte(14), "Mod_StartMonth": byte(8), "Mod_StartYear": dword(2015),
        "Mod_StartHour": byte(16), "Mod_XPScale": byte(0), "Mod_StartMovie": ref(""),
        "Mod_CustomTlk": string(""), "Mod_CacheNSSList": rows([]),
        "Mod_CutSceneList": rows([]), "Mod_Expan_List": rows([]), "Mod_GVar_List": rows([]),
        **{event: ref(hooks.get(event, "")) for event in MODULE_EVENTS},
    })


def _area(size):
    # SW corner comes first, then all remaining tiles in the same row, eastward.
    tiles = [(1, {
        "Tile_ID": integer(i), "Tile_Height": integer(0), "Tile_Orientation": integer(0),
        "Tile_AnimLoop1": byte(0), "Tile_AnimLoop2": byte(0), "Tile_AnimLoop3": byte(0),
        "Tile_MainLight1": byte(0), "Tile_MainLight2": byte(0),
        "Tile_SrcLight1": byte(0), "Tile_SrcLight2": byte(0),
    }) for i in range(size * size)]
    return _gff("ARE", {
        "Name": loc("BAM - Sotsmisto"), "Tag": string("DK_CITY"), "ResRef": ref(AREA),
        "Tileset": ref("dkcity"), "Width": integer(size), "Height": integer(size),
        "Tile_List": rows(tiles), "Flags": dword(0), "ID": integer(-1),
        "Creator_ID": integer(-1), "Version": dword(1), "Expansion_List": rows([]),
        "Comments": string("Ukraine Run - outdoor urban district"),
        "ChanceLightning": integer(0), "ChanceRain": integer(0), "ChanceSnow": integer(0),
        "DayNightCycle": byte(0), "IsNight": byte(0), "LightingScheme": byte(0),
        "LoadScreenID": word(0), "WindPower": integer(1), "SkyBox": byte(1),
        "ModListenCheck": integer(0), "ModSpotCheck": integer(0),
        "NoRest": byte(1), "PlayerVsPlayer": byte(0),
        # Aurora colors are packed in BGR order. Cool skylight, warm daylight.
        "SunAmbientColor": dword(0xA29089), "SunDiffuseColor": dword(0xBFE3FF),
        "SunFogColor": dword(0xFFE1BF), "SunFogAmount": byte(2), "SunShadows": byte(1),
        "MoonAmbientColor": dword(0x604236), "MoonDiffuseColor": dword(0xB88672),
        "MoonFogColor": dword(0x503432), "MoonFogAmount": byte(3), "MoonShadows": byte(1),
        "FogClipDist": real(110), "ShadowOpacity": byte(45),
        "OnEnter": ref(""), "OnExit": ref(""), "OnHeartbeat": ref(""), "OnUserDefined": ref(""),
    })


def _factions():
    names = ("PC", "Hostile", "Commoner", "Merchant")
    factions = [(i, {"FactionName": string(name), "FactionGlobal": word(1),
                     "FactionParentID": dword(0xFFFFFFFF)}) for i, name in enumerate(names)]
    reputations = []
    for a in range(len(names)):
        for b in range(len(names)):
            rank = 100 if a == b else (0 if 1 in (a, b) else 50)
            reputations.append((len(reputations), {
                "FactionID1": dword(a), "FactionID2": dword(b), "FactionRep": dword(rank)
            }))
    return _gff("FAC", {"FactionList": rows(factions), "RepList": rows(reputations)})


def _waypoint(index, name):
    return {
        "Tag": string(f"KM_PIN_{index}"), "TemplateResRef": ref("km_pin"),
        "Appearance": byte(0), "LocalizedName": loc(name), "Description": loc(""),
        "HasMapNote": byte(1), "MapNote": loc(name), "MapNoteEnabled": byte(1),
        "LinkedTo": string(""),
    }


def _instances(points):
    empty = {k: rows([]) for k in (
        "Creature List", "Door List", "Encounter List", "List", "Placeable List",
        "SoundList", "StoreList", "TriggerList",
    )}
    pins = [(5, {
        **_waypoint(i, label),
        "XOrientation": real(0), "YOrientation": real(1),
        "XPosition": real(x), "YPosition": real(y), "ZPosition": real(0),
    }) for i, (x, y, label) in enumerate(points, 1)]
    properties = {name: integer(0) for name in (
        "AmbientSndDay", "AmbientSndDayVol", "AmbientSndNight", "AmbientSndNitVol",
        "EnvAudio", "MusicBattle", "MusicDay", "MusicDelay", "MusicNight",
    )}
    return {
        AREA + ".git": _gff("GIT", {**empty, "AreaProperties": child((100, properties)),
                                   "WaypointList": rows(pins)}),
        AREA + ".gic": _gff("GIC", {**empty, "WaypointList": rows([
            (5, {"Comment": string(label)}) for _, _, label in points
        ])}),
        "km_pin.utw": _gff("UTW", {**_waypoint(0, "Map marker"),
                                   "PaletteID": byte(0), "Comment": string("")}),
    }


def _vehicle(resref, name, appearance):
    """Neutral, script-driven creature. No default combat, wandering or loot."""
    empty_scripts = ("ScriptAttacked", "ScriptDamaged", "ScriptDeath", "ScriptDialogue",
                     "ScriptDisturbed", "ScriptEndRound", "ScriptHeartbeat", "ScriptOnBlocked",
                     "ScriptOnNotice", "ScriptRested", "ScriptSpawn", "ScriptSpellAt",
                     "ScriptUserDefine")
    return _gff("UTC", {
        "Tag": string(resref.upper()), "TemplateResRef": ref(resref),
        "FirstName": loc(name), "LastName": loc(""), "Description": loc(""),
        "PaletteID": byte(0), "Comment": string(""), "Conversation": ref(""),
        "Appearance_Type": word(appearance), "PortraitId": word(0),
        "Phenotype": integer(0), "Tail_New": dword(0), "Wings_New": dword(0),
        "FactionID": word(2), "ChallengeRating": real(0), "CRAdjust": integer(0),
        "Gender": byte(4), "GoodEvil": byte(50), "LawfulChaotic": byte(50),
        "Race": byte(10), "Subrace": string(""), "Deity": string(""),
        "ClassList": rows([(2, {"Class": integer(13), "ClassLevel": short(1)})]),
        "StartingPackage": byte(0), "BodyBag": byte(0), "DecayTime": dword(5000),
        "WalkRate": integer(4), "PerceptionRange": byte(11), "SoundSetFile": word(0xFFFF),
        "IsPC": byte(0), "Plot": byte(1), "IsImmortal": byte(1), "NoPermDeath": byte(1),
        "Interruptable": byte(1), "Lootable": byte(0), "Disarmable": byte(0),
        "CurrentHitPoints": short(10), "HitPoints": short(10), "MaxHitPoints": short(10),
        "NaturalAC": byte(0), "fortbonus": short(0), "refbonus": short(0), "willbonus": short(0),
        **{stat: byte(10) for stat in ("Str", "Dex", "Con", "Int", "Wis", "Cha")},
        **{script: ref("") for script in empty_scripts},
        "SkillList": rows([(0, {"Rank": byte(0)}) for _ in range(28)]),
        "SpecAbilityList": rows([]), "TemplateList": rows([]), "VarTable": rows([]),
        "Equip_ItemList": rows([]), "ItemList": rows([]), "FeatList": rows([]),
    })


def module_resources(size, start, hooks, points) -> dict[str, bytes]:
    """Create module data. Add compiled scripts, then call write_erf().

    size is the number of 10 m tiles per side. start=(x, y, bearing in
    degrees CCW from east). points=[(x, y, map label), ...] in game metres.
    """
    if not 2 <= size <= 32 or not isfinite(start[2]):
        raise ValueError("Invalid area dimensions or entry direction")
    points = list(points)
    for x, y, label in [start, *points]:
        if not (0 <= x < size * 10 and 0 <= y < size * 10):
            raise ValueError(f"Point outside the area: {(x, y, label)}")
    return {
        "module.ifo": _ifo(start, hooks),
        "repute.fac": _factions(),
        AREA + ".are": _area(size),
        **_instances(points),
        "km_car.utc": _vehicle("km_car", "Honda Tact", 34),
        "km_sedan.utc": _vehicle("km_sedan", "VAZ 2106", 176),
        "km_patrol.utc": _vehicle("km_patrol", "Patrol", 37),
        "km_tram.utc": _vehicle("km_tram", "Tram 2", 9),
        "km_22a.utc": _vehicle("km_22a", "Bus 22A", 21),
        "km_22b.utc": _vehicle("km_22b", "Bus 22B", 8),
    }
