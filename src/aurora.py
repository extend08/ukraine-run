"""NWN:EE ASCII models, tile walkmeshes, automap icons and SET file.

Tile vertices are expressed in metres from tile centre. North is +Y and up
is +Z. Faces are counterclockwise. The last field of an AABB face is the
surfacemat.2da row, unrelated to the visible surface texture.

Format references:
https://nwn.wiki/spaces/NWN1/pages/38175567/SET
https://nwn.wiki/spaces/NWN1/pages/72417345/Tileset%2BConstruction%2BTutorial
https://nwn.wiki/spaces/NWN1/pages/139689996/Tile%2BPath%2BNodes
https://nwn.wiki/spaces/NWN1/pages/53671005/Model%2BTable%2Bof%2BParameters
"""

from collections import Counter, defaultdict
from math import cos, isfinite, sin, tau, hypot
from pathlib import Path
import re

from PIL import Image, ImageDraw


_BLOCKED = {0, 2, 7, 8, 15, 16, 17, 23}


def _name(value):
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,16}", value):
        raise ValueError(f"Invalid Aurora resource name {value!r}")
    return value.lower()


def _tile_name(index):
    return f"dkcity_{index:05}"


def _fmt(value):
    if not isfinite(value):
        raise ValueError(f"Invalid coordinate {value!r}")
    s = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _numbers(point):
    return " ".join(map(_fmt, point))


def _save(path, lines):
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("ascii"))


def _base(name, kind):
    return ["#MAXMODEL ASCII", f"newmodel {name}",
            f"setsupermodel {name} NULL", f"classification {kind}",
            "setanimationscale 1.0", f"beginmodelgeom {name}",
            f"node dummy {name}", "  parent NULL", "endnode"]


def _node(kind, name, parent, point=(0, 0, 0)):
    return [f"node {kind} {name}", f"  parent {parent}",
            f"  position {_numbers(point)}", "  orientation 0 0 1 0"]


def _mesh(name, parent, texture, triangles, *, fade=False, shadow=False,
          offset=(0, 0, 0), glow=(0, 0, 0)):
    # Keep separate indices for position and UV. Flat smoothing preserves
    # edges between perpendicular parts of buildings and body panels.
    verts, uvs, indices = {}, {}, []
    for tri in triangles:
        xyz = [_numbers(pt[:3]) for pt in tri]
        if len(set(xyz)) < 3:
            continue
        v = [verts.setdefault(value, len(verts)) for value in xyz]
        t = [uvs.setdefault(_numbers(pt[3:]), len(uvs)) for pt in tri]
        indices.append("    %d %d %d 0 %d %d %d 0" % (*v, *t))
    if not indices:
        return []
    return [
        *_node("trimesh", name, parent, offset), f"  bitmap {_name(texture)}",
        "  ambient 1 1 1", "  diffuse 1 1 1", "  specular 0 0 0",
        "  shininess 0", f"  selfillumcolor {_numbers(glow)}",
        "  render 1", f"  shadow {int(shadow)}", f"  tilefade {int(fade)}",
        f"  verts {len(verts)}", *(f"    {v}" for v in verts),
        f"  tverts {len(uvs)}", *(f"    {uv} 0" for uv in uvs),
        f"  faces {len(indices)}", *indices, "endnode"
    ]


def _boxes(faces, ids):
    """Preorder binary AABB tree. Leaves index the original face order."""
    axes = list(zip(*(p for i in ids for p in faces[i][0])))
    lo, hi = list(map(min, axes)), list(map(max, axes))
    yield _numbers(lo + hi) + (" -1" if len(ids) > 1 else f" {ids[0]}")
    if len(ids) > 1:
        axis = max(range(3), key=lambda k: hi[k] - lo[k])
        ids.sort(key=lambda i: sum(p[axis] for p in faces[i][0]))
        mid = len(ids) // 2
        yield from _boxes(faces, ids[:mid])
        yield from _boxes(faces, ids[mid:])


def _walkmesh(name, faces):
    points, indices = {}, []
    if not faces:
        raise ValueError(f"Missing walkmesh on {name}")
    for tri, material in faces:
        a, b, c = [points.setdefault(_numbers(p), len(points)) for p in tri]
        if len({a, b, c}) < 3:
            raise ValueError(f"Collapsed walkmesh face on {name}, {tri}")
        indices.append(f"    {a} {b} {c} 1 0 0 0 {int(material)}")
    boxes = _boxes(faces, list(range(len(faces))))
    return [
        *_node("aabb", f"{name}aabb", name),
        f"  verts {len(points)}", *(f"    {p}" for p in points),
        f"  faces {len(indices)}", *indices,
        "  aabb " + next(boxes), *("       " + b for b in boxes), "endnode"
    ]


def _area2(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])


def _balance_walkmesh(name, faces):
    """Keep at most eight walkable faces at each vertex, per Aurora's limit.

    Flip the common diagonal of coplanar triangles, preserving area, material,
    tile edge coordinates and blocked regions. A fan that curves inwards can
    first require a midpoint on an internal edge to admit a convex flip.
    """
    for _ in range(100):
        degree = Counter(p for tri, mat in faces if mat not in _BLOCKED for p in tri)
        overloaded = sorted((n,v) for v,n in degree.items() if n>8)
        if not overloaded:
            return faces
        choices, splits = [], []
        for n, v in reversed(overloaded):
            fan = {}
            for idx, (tri, mat) in enumerate(faces):
                if mat in _BLOCKED or v not in tri:
                    continue
                i = tri.index(v)
                fan[tri[(i+1)%3]] = (tri[(i+2)%3], idx, mat)
            for a, (b,i,m) in fan.items():
                if b not in fan:
                    continue
                d,j,m2 = fan[b]
                if m != m2:
                    continue
                if not v[2] == a[2] == b[2] == d[2]:
                    continue
                q1, q2 = _area2(v,a,d), _area2(d,a,b)
                if min(q1,q2) > 1e-7 and max(degree[a], degree[d]) < 8:
                    score = (-max(degree[a],degree[d]), min(q1,q2)/(q1+q2))
                    choices.append((score,i,j,((v,a,d),m),((d,a,b),m)))
                elif degree[d] < 7 and degree[b] < 8:
                    h = tuple((x+y)*.5 for x,y in zip(v,b))
                    splits.append((min(degree[a],degree[d]),a,b,d,i,j,v,h,m))
        if choices:
            _, i, j, t1, t2 = max(choices,key=lambda item:item[0])
            faces[i], faces[j] = t1, t2
        elif splits:
            _, a, b, d, i, j, v, h, m = min(splits)
            faces[i], faces[j] = ((v,a,h),m), ((v,h,d),m)
            faces.extend([((h,a,b),m), ((h,b,d),m)])
        else:
            break
    raise ValueError(f"{name} has a walkmesh fan with more than eight faces")


def _icon(path, faces, meshes):
    # North is the top of the in-game map. Draw at four times output size
    # to keep oblique streets and small corners legible across tile seams.
    palette = {1: "#a08767", 3: "#4f795c", 4: "#9da9ac", 5: "#ba9466",
               6: "#4e9bc6", 7: "#34404e", 10: "#7d858f", 17: "#265171",
               20: "#d0b887", 22: "#ebdbc1"}
    canvas = Image.new("RGB", (128, 128), palette[7])
    draw = ImageDraw.Draw(canvas)
    for triangle, mat in faces:
        polygon = [((x+5)*12.8, (5-y)*12.8) for x, y, _ in triangle]
        draw.polygon(polygon, fill=palette.get(mat, palette[7 if mat in _BLOCKED else 4]))
    for layer, color in [("dkwater","#1d6d95"),("dkpath","#cbbd9e"),("dkpave","#aaac93"),
                         ("dkroad","#e9e4d0"),("dkrail","#c44339")]:
        for tri in meshes.get(layer, ()):
            draw.polygon([((x+5)*12.8, (5-y)*12.8) for x,y,*_ in tri], fill=color)
    canvas.resize((32, 32), Image.Resampling.LANCZOS).save(path)


def write_tile(out_dir, tile_id, meshes, walk_faces):
    """Write a tile model, its matching WOK, and the in-game map icon.

    meshes maps texture names to triangles of (x,y,z,u,v) corners.
    walk_faces contains (triangle, surface_id) pairs with XYZ corners.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = _tile_name(tile_id)
    lines = _base(name, "TILE")
    # Separate tall geometry so the player's hide-second-storeys setting can
    # reveal the vehicle without accidentally fading its road or sidewalk.
    batches = defaultdict(list)
    for texture, triangles in meshes.items():
        for tri in triangles:
            batches[texture, max(p[2] for p in tri) > 1.3].append(tri)
    n = 0
    for (texture, fade), triangles in batches.items():
        for start in range(0, len(triangles), 8000):
            lines += _mesh(f"part{n:03}", name, texture, triangles[start:start+8000],
                           fade=fade, shadow=fade)
            n += 1
    # External daylight comes from the ARE. Optional tile lights stay off.
    for i, point in enumerate([(-2.5, 0, 4), (2.5, 0, 4)], 1):
        lines += _node("dummy", f"{name}ml{i}", name, point) + ["endnode"]
    faces = _balance_walkmesh(name, list(walk_faces))
    walk = _walkmesh(name, faces)
    _save(out / f"{name}.mdl",
          [*lines, *walk, f"endmodelgeom {name}", f"donemodel {name}"])
    _save(out / f"{name}.wok",
          [f"beginwalkmeshgeom {name}", *walk, f"endwalkmeshgeom {name}"])
    _icon(out / f"mi_{name}.tga", faces, meshes)


def _path_node(path):
    """Derive the coarse tile graph from the exact walkable edge segments."""
    lines = iter(path.read_text("ascii").splitlines())
    nv = next(int(s.split()[1]) for s in lines if s.startswith("  verts "))
    verts = [tuple(map(float, next(lines).split())) for _ in range(nv)]
    nf = int(next(lines).split()[1])
    exits = set()
    # Counterclockwise edge numbering, starting with east, then north, west, south.
    for _ in range(nf):
        row = list(map(int, next(lines).split()))
        if row[-1] in _BLOCKED:
            continue
        for edge, value in enumerate((5, 5, -5, -5)):
            if sum(verts[v][edge % 2] == value for v in row[:3]) >= 2:
                exits.add(edge)
    # Only the single-passage-per-edge shapes are needed for an outdoor city.
    for letter, edges in (("A", (0, 1, 2, 3)), ("I", (1, 2, 3)), ("H", (2, 3)),
                          ("L", (1, 3)), ("N", (1,)), ("T", ())):
        for turn in range(4):
            if {(e+turn) % 4 for e in edges} == exits:
                return letter, (0, 90, 180, -90)[turn]
    raise AssertionError(exits)


def write_set(out_dir, size):
    """Call after write_tile, with tiles numbered from southwest, row-major."""
    out = Path(out_dir)
    lines = [
        "[GENERAL]", "Name=dkcity", "Type=SET", "Version=V1.0", "Interior=0",
        "HasHeightTransition=0", "EnvMap=", "Transition=5", "SelectorHeight=5",
        "DisplayName=-1", "UnlocalizedName=BAM and Sotsmisto",
        "Border=City", "Default=City", "Floor=City", "",
        "[TERRAIN TYPES]", "Count=1", "", "[TERRAIN0]", "Name=City",
        "UnlocalizedName=City", "", "[CROSSER TYPES]", "Count=0", "",
        "[PRIMARY RULES]", "Count=0", "", "[SECONDARY RULES]", "Count=0", "",
        "[TILES]", f"Count={size*size}", ""
    ]
    for i in range(size*size):
        name = _tile_name(i)
        node, orientation = _path_node(out / f"{name}.wok")
        lines += [
            f"[TILE{i}]", f"Model={name}", "WalkMesh=msb01",
            "TopLeft=City", "TopLeftHeight=0", "TopRight=City", "TopRightHeight=0",
            "BottomLeft=City", "BottomLeftHeight=0", "BottomRight=City",
            "BottomRightHeight=0", "Top=", "Right=", "Bottom=", "Left=",
            "MainLight1=0", "MainLight2=0", "SourceLight1=0", "SourceLight2=0",
            "AnimLoop1=0", "AnimLoop2=0", "AnimLoop3=0", "Doors=0", "Sounds=0",
            f"PathNode={node}", f"Orientation={orientation}",
            "VisibilityNode=A", "VisibilityOrientation=0", f"ImageMap2D=mi_{name}", ""
        ]
    _save(out / "dkcity.set", [*lines, "[GROUPS]", "Count=0"])


# Shared original texture atlas for the three S-type vehicle appearances.
# The centre of each colour swatch remains stable when mipmapped.
_PALETTE = {
    "tire": "#1f2129", "black": "#111520", "rubber": "#343742",
    "metal": "#a3b3bf", "chrome": "#d6e7ef", "pearl": "#fff4da",
    "red": "#d73a34", "petrol": "#154464", "marine": "#104058",
    "yellow": "#ffbf1c", "lamp": "#fffedc", "tail": "#ff0f23",
    "rust": "#b93617", "orange": "#f46a29", "cuff": "#ffcf7a",
    "denim": "#213758", "ink": "#131f38", "blue": "#155fcc",
    "flash": "#30b7ff", "glass": "#233c57", "sky": "#456880",
    "white": "#f6faf9", "gold": "#f4bb33", "visor": "#18243b",
    "amber": "#ff7a1c", "graphite": "#494d56", "silver": "#918f8b",
}

_LABELS = {"22А": (96, 48), "22Б": (144, 48), "HONDA": (192, 64)}
_GLYPHS = {
    "2": (15, 1, 15, 8, 15), "А": (6, 9, 15, 9, 9), "Б": (15, 8, 14, 9, 14),
    "H": (9, 9, 15, 9, 9), "O": (6, 9, 9, 9, 6), "N": (9, 13, 15, 11, 9),
    "D": (14, 9, 9, 9, 14), "A": (6, 9, 15, 9, 9)
}


def _labels(draw):
    for text, (left, width) in _LABELS.items():
        logo = text == "HONDA"
        bg, fg = ("#952232", "#ffe9da") if logo else ("#fff1bf", "#171d29")
        draw.rectangle((left,96,left+width-1,127), fill=bg)
        step = 2 if logo else 3
        start = left + (width-(5*len(text)-1)*step)//2
        for i, char in enumerate(text):
            for row, bits in enumerate(_GLYPHS[char]):
                for j in range(4):
                    if bits & (8 >> j):
                        x, y = start+(5*i+j)*step, 102+row*4
                        draw.rectangle((x,y,x+step-1,y+3), fill=fg)


def _swatch(color):
    i = list(_PALETTE).index(color)
    return i % 8, i // 8


def _uv(color, n):
    col, row = _swatch(color)
    return [((col+.5+.14*cos(tau*i/n))/8, 1-(row+.5+.14*sin(tau*i/n))/4)
            for i in range(n)]


def _vadd(p, q):
    return tuple(a+b for a, b in zip(p, q))


def _cross(p, q):
    x, y, z = p
    a, b, c = q
    return y*c-z*b, z*a-x*c, x*b-y*a


def _unit(v):
    length = hypot(*v)
    return tuple(c/length for c in v)


class _Body:
    """Polygon construction helpers. All profile rings are wound CCW."""

    def __init__(self):
        self.tris = []

    def face(self, color, ring):
        pts = [(*point, *coord) for point, coord in zip(ring, _uv(color, len(ring)))]
        self.tris.extend((pts[0], pts[i], pts[i+1]) for i in range(1, len(pts)-1))

    def sign(self, text, x, y, z, dx, dy, height):
        left, width = _LABELS[text]
        uv = [((left+3+i*(width-6))/256, (3+26*j)/128) for i,j in
              ((0,0),(1,0),(1,1),(0,1))]
        pts = [(x+sx*dx/2,y+sx*dy/2,z+sz*height/2,*t)
               for (sx,sz),t in zip(((-1,-1),(1,-1),(1,1),(-1,1)),uv)]
        self.tris.extend([(pts[0],pts[1],pts[2]), (pts[0],pts[2],pts[3])])

    def hull(self, color, rings):
        self.face(color, rings[0][::-1])
        for lower, upper in zip(rings, rings[1:]):
            for i in range(len(lower)):
                self.face(color, [lower[i-1], lower[i], upper[i], upper[i-1]])
        self.face(color, rings[-1])

    def shell(self, color, *levels, x=0):
        """Each horizontal slice gives (z, width, back, front, bevel)."""
        rings = []
        for z, w, back, front, r in levels:
            a, b = x-w/2, x+w/2
            r = min(r, w*.45, (front-back)*.45)
            rings.append([(a+r, back, z), (b-r, back, z), (b, back+r, z),
                          (b, front-r, z), (b-r, front, z), (a+r, front, z),
                          (a, front-r, z), (a, back+r, z)])
        self.hull(color, rings)

    def box(self, color, x, y, z, w, d, h):
        self.hull(color, [
            [(x+i*w/2, y+j*d/2, z+k*h/2) for i, j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            for k in (-1, 1)
        ])

    def tube(self, color, start, end, radius, end_radius=None, n=8):
        axis = _unit(tuple(b-a for a, b in zip(start, end)))
        u = _unit(_cross(axis, (1, 0, 0) if abs(axis[0]) < .9 else (0, 1, 0)))
        v = _cross(axis, u)
        def ring(point, r):
            return [_vadd(point, tuple(r*(a*cos(tau*i/n) + b*sin(tau*i/n))
                                       for a, b in zip(u, v))) for i in range(n)]
        self.hull(color, [ring(start, radius), ring(end, end_radius or radius)])


def _wheel(radius, width):
    w = _Body()
    side = width/2
    w.tube("tire", (-side, 0, 0), (side, 0, 0), radius, n=18)
    for sign in (-1, 1):
        def disk(color, offset, size):
            w.tube(color, ((side-.008)*sign, 0, 0), ((side+offset)*sign, 0, 0),
                   radius*size, n=14)
        disk("metal", .002, .655)
        disk("black", .004, .54)
        x = (side+.007)*sign
        for i in range(5):
            t = tau*i/5
            w.tube("chrome", (x, 0, 0), (x, .56*radius*cos(t), .56*radius*sin(t)),
                   radius*.087, radius*.055, n=5)
        disk("rubber", .014, .24)
        disk("metal", .018, .145)
    return w


def _rider(b):
    """Seated driver with a two-tone jacket, reflective seams and visor."""
    b.shell("ink", (.735,.30,-.32,.01,.08), (.885,.34,-.30,-.04,.06))
    b.shell("rust", (.835,.34,-.308,-.01,.06), (1.145,.391,-.233,.093,.064),
            (1.21,.336,-.175,.079,.063))
    b.shell("orange", (1.095,.397,-.237,.103,.068), (1.186,.414,-.21,.096,.071),
            (1.248,.179,-.112,.042,.041))
    b.shell("ink", (.915,.26,-.333,-.26,.026), (1.127,.268,-.283,-.18,.031),
            (1.165,.218,-.259,-.169,.027))
    b.box("gold", 0,-.316,1.004,.204,.017,.033)
    for s in (-1, 1):
        # Hip to knee, knee to ankle, shoe on the footboard.
        b.tube("denim", (s*.108,-.19,.788), (s*.166,.234,.604), .102,.081)
        b.tube("ink", (s*.166,.234,.614), (s*.118,.113,.344), .081,.051)
        b.shell("black", (.271,.115,.067,.287,.026), (.327,.127,.048,.275,.023),
                (.377,.099,.071,.172,.021), x=s*.119)
        b.box("pearl", s*.119,.171,.284,.129,.227,.019)
        shoulder, elbow, grip = (s*.184,-.064,1.132), (s*.299,.082,.934), (s*.253,.35,.886)
        b.tube("orange", shoulder, elbow, .094, .077)
        b.tube("rust", elbow, grip, .076, .048)
        b.tube("cuff", (s*.278,.188,.917), (s*.274,.216,.911), .071)
        b.tube("black", (s*.26,.311,.89), (s*.25,.395,.882), .052,.046)
    b.tube("ink", (0,-.038,1.178), (0,.004,1.34), .081)
    b.shell("pearl", (1.254,.231,-.116,.108,.055), (1.376,.298,-.145,.174,.083),
            (1.49,.247,-.105,.158,.074), (1.528,.147,-.055,.111,.037))
    b.shell("visor", (1.289,.268,.006,.172,.032), (1.36,.303,-.023,.197,.044),
            (1.426,.274,-.012,.181,.051))
    b.box("sky", 0,.192,1.391,.184,.012,.016)
    b.box("red", 0,-.14,1.382,.108,.018,.023)


def _tact(ridden):
    """Compact step-through scooter, modelled here from simple profiles."""
    b = _Body()
    # Lower engine fairing, tail panels, saddle, step and apron.
    b.shell("rubber", (.199,.309,-.429,-.004,.048), (.27,.394,-.515,-.026,.051),
            (.422,.387,-.761,-.159,.049))
    b.shell("marine", (.292,.373,-.52,-.051,.045), (.458,.423,-.778,-.065,.043),
            (.563,.441,-.777,-.14,.068), (.663,.413,-.682,-.143,.062))
    b.shell("silver", (.345,.335,-.147,-.035,.026), (.594,.431,-.36,.025,.042),
            (.664,.421,-.361,.042,.046))
    b.shell("red", (.262,.247,-.09,.109,.035), (.379,.207,-.08,-.012,.022))
    b.shell("black", (.64,.433,-.707,.043,.059), (.722,.454,-.669,.048,.074),
            (.757,.346,-.669,-.097,.081))
    b.shell("graphite", (.214,.376,-.024,.35,.034), (.269,.39,-.015,.341,.029))
    b.shell("rubber", (.202,.321,.25,.391,.024), (.405,.393,.293,.541,.041),
            (.751,.402,.262,.418,.031))
    b.shell("rubber", (.404,.341,.35,.766,.12), (.444,.421,.345,.774,.123))
    b.shell("petrol", (.44,.421,.331,.782,.163), (.587,.423,.31,.543,.058),
            (.744,.348,.269,.435,.046), (.795,.203,.266,.405,.031))
    b.box("black", 0,.565,.582,.144,.042,.039)
    b.box("marine", 0,.589,.585,.161,.01,.01)
    b.tube("metal", (0,.349,.684), (0,.341,.882), .043)
    b.shell("petrol", (.795,.294,.28,.407,.042), (.864,.376,.279,.463,.04),
            (.934,.326,.285,.427,.045))
    b.box("black", 0,.446,.872,.22,.038,.093)
    b.box("lamp", 0,.469,.874,.194,.012,.072)
    b.tube("rubber", (-.326,.349,.874), (.326,.349,.874), .025)
    # Forks, engine, mirrors and amber tail lenses.
    for s in (-1, 1):
        x = s*.084
        b.tube("metal", (x,.562,.205), (x,.444,.454), .021)
        b.tube("metal", (x,-.53,.205), (x,-.356,.383), .029)
        b.tube("black", (s*.177,.362,.91), (s*.29,.387,1.038), .009)
        b.box("rubber", s*.301,.393,1.044,.103,.025,.068)
        b.box("chrome", s*.301,.376,1.044,.08,.011,.046)
        b.box("chrome", s*.139,.444,.87,.045,.025,.068)
        b.box("amber", s*.139,-.762,.527,.071,.051,.078)
        b.box("black", s*.217,-.479,.597,.012,.182,.024)
        b.sign("HONDA", s*.223,-.546,.519,0,s*.224,.042)
    b.box("amber", 0,-.771,.519,.228,.032,.083)
    b.box("black", 0,-.746,.387,.148,.037,.123)
    b.box("pearl", 0,-.768,.394,.136,.019,.087)
    b.box("blue", -.055,-.782,.392,.022,.016,.085)
    b.tube("rubber", (.11,-.719,.228), (.117,-.158,.172), .052,.037)
    b.tube("metal", (.114,-.729,.231), (.122,-.49,.204), .043)
    b.box("rubber", -.118,-.422,.209,.072,.346,.114)
    if ridden:
        _rider(b)
    return b, [(0, y, .205, .204, .097) for y in (-.53, .562)]


def _patrol():
    b = _Body()
    b.shell("ink", (.094,.79,-.97,1,.066), (.186,.868,-1.014,1.02,.087))
    b.shell("white", (.149,.868,-1.01,1.001,.079), (.331,.91,-1.003,1,.064),
            (.438,.847,-.954,.965,.078))
    b.shell("glass", (.435,.78,-.731,.612,.055), (.663,.672,-.458,.328,.064))
    b.shell("white", (.648,.69,-.476,.351,.057), (.695,.643,-.423,.298,.05))
    b.box("ink", 0,.992,.277,.75,.041,.116)
    b.box("rubber", 0,-1,.284,.804,.034,.095)
    b.box("pearl", 0,-1.023,.283,.194,.014,.081)
    b.box("blue", 0,.792,.44,.403,.315,.014)
    b.box("yellow", 0,.79,.451,.066,.253,.014)
    for s in (-1, 1):
        b.box("blue", s*.452,0,.321,.021,1.81,.093)
        b.box("gold", s*.462,0,.325,.01,1.757,.018)
        b.box("lamp", s*.278,1.019,.299,.172,.027,.064)
        b.box("tail", s*.285,-1.023,.296,.19,.018,.071)
        b.tube("white", (s*.39,-.135,.436), (s*.341,-.135,.662), .024)
        b.box("ink", s*.458,.393,.478,.117,.08,.043)
        b.tube("white", (s*.36,-.706,.443), (s*.304,-.424,.669), .026)
        b.tube("white", (s*.36,.556,.443), (s*.3,.283,.669), .024)
    b.box("black", 0,0,.71,.586,.146,.043)
    b.box("flash", -.129,0,.758,.259,.129,.062)
    b.box("tail", .129,0,.758,.259,.129,.062)
    return b, [(x, y, .158, .157, .098) for x in (-.414,.414) for y in (-.64,.64)]


def _tram():
    """Two-door red and cream streetcar with a diamond pantograph."""
    b = _Body()
    b.shell("rubber", (.052,.47,-1.45,1.45,.068), (.197,.53,-1.59,1.59,.09))
    b.shell("red", (.132,.578,-1.627,1.627,.089), (.288,.645,-1.682,1.682,.104),
            (.398,.645,-1.661,1.661,.108))
    b.shell("pearl", (.385,.649,-1.666,1.666,.11), (.679,.628,-1.588,1.588,.093),
            (.727,.56,-1.532,1.532,.097))
    b.shell("metal", (.72,.588,-1.566,1.566,.109), (.767,.46,-1.491,1.491,.109))
    for s in (-1, 1):
        # Cab, bumper, route blind, headlights / tail lights.
        y = s*1.646
        b.tube("rubber", (-.219,y,.153), (.219,y,.153), .023)
        b.tube("lamp" if s>0 else "tail", (-.151,y,.275), (-.151,s*1.688,.275), .027)
        b.tube("lamp" if s>0 else "tail", (.151,y,.275), (.151,s*1.688,.275), .027)
        b.box("ink", 0,s*1.598,.653,.251,.037,.057)
        b.box("yellow", -.079*s,s*1.62,.655,.044,.012,.036)
        for i in range(3):
            b.box("pearl", .025*s,s*1.62,.641+i*.012,.113,.011,.004)
        for j in (-1, 1):
            # Two-raked window panels, right and left of the central pillar.
            a, d = sorted((s*j*.013,s*j*.209))
            b.face("glass", [(a,s*1.661,.417), (a,s*1.607,.618),
                             (d,s*1.607,.618), (d,s*1.661,.417)][::s])
        # Rounded corners and rubber mid-body strip continue around the side.
        b.box("ink", s*.321,0,.379,.013,3.096,.017)
        for i in range(11):
            station = (i-5)*.272
            x = .319*s
            if s == 1 and i in (0,10):
                b.box("rubber", x,station,.38,.019,.26,.486)
                for j in range(4):
                    y = station+(j-1.5)*.063
                    b.box("pearl", .331,y,.384,.013,.051,.461)
                    b.box("glass", .34,y,.472,.011,.034,.233)
                    b.box("red", .34,y,.26,.011,.039,.146)
            else:
                b.box("ink", x,station,.52,.018,.246,.221)
                b.box("glass", x+s*.01,station,.498,.008,.223,.145)
                b.box("sky", x+s*.01,station,.6,.008,.223,.031)
        b.box("graphite", .208*s,.035,.773,.059,2.386,.051)
    for y in (-1.181,-.774,-.323,.257,1.183):
        b.box("chrome", 0,y,.779,.302,.213,.052)
    b.box("ink", 0,.753,.794,.356,.403,.048)
    for side in (-.141,.141):
        for s in (-1,1):
            hinge = (side,.749+s*.399,1.023)
            b.tube("rubber", (side,.749+s*.129,.796), hinge, .011)
            b.tube("rubber", hinge, (side,.751,1.266), .011)
    b.tube("graphite", (-.251,.751,1.266), (.251,.751,1.266), .014)
    return b, [(x, y, .096, .096, .042)
               for x in (-.214,.214) for y in (-1.095,-.676,.676,1.095)]


def _bus(line):
    """The route numbers are part of the geometry and remain legible in the HAK."""
    b = _Body()
    color, stripe = ("yellow","marine") if line == "22А" else ("amber","red")
    b.shell("rubber", (.059,.44,-.741,.749,.051), (.128,.47,-.774,.78,.058))
    b.shell(color, (.094,.505,-.772,.781,.046), (.279,.525,-.788,.802,.041),
            (.58,.525,-.788,.783,.041), (.657,.48,-.747,.741,.042))
    b.box("pearl", 0,0,.655,.409,1.326,.027)
    for y in (-.36,.36):
        b.box("metal", 0,y,.683,.232,.164,.042)
        for i in (-2,-1,0,1,2):
            b.box("rubber", 0,y+i*.025,.708,.192,.012,.011)
    b.box("rubber", 0,.798,.222,.281,.018,.063)
    b.box("chrome", 0,.81,.224,.268,.012,.012)
    for s in (-1,1):
        b.box("rubber", 0,s*.784,.119,.511,.054,.061)
        b.box("pearl", 0,s*.817,.123,.128,.014,.033)
        b.box("lamp", s*.186,.792,.213,.082,.029,.038)
        b.box("tail", s*.186,-.794,.225,.043,.022,.094)
        b.box("black", s*.282,.719,.525,.081,.024,.019)
        b.box("rubber", s*.311,.731,.486,.043,.032,.088)
        b.box("black", 0,s*.784,.432,.46,.031,.283)
        b.box("glass", 0,s*.8,.432,.438,.021,.25)
        b.box("sky", 0,s*.812,.509,.433,.01,.075)
        b.box(stripe, s*.259,0,.253,.019,1.492,.042)
        b.box("pearl", s*.26,0,.224,.019,1.497,.012)
        b.box("rubber", 0,s*.78,.583,.325,.069,.121)
        b.sign(line, 0,s*.818,.583,-s*.285,0,.106)
        for i in range(6):
            y = (i-2.5)*.241
            if s==1 and i in (0,4):
                b.box("black", .269,y,.333,.017,.235,.454)
                for dy in (-.052,.052):
                    b.box(color,.281,y+dy,.33,.012,.086,.425)
                    b.box("glass",.291,y+dy,.402,.012,.069,.27)
            else:
                b.box("rubber",s*.262,y,.432,.015,.24,.283)
                b.box("glass",s*.273,y,.412,.012,.214,.215)
                b.box("sky",s*.273,y,.534,.012,.214,.049)
        b.sign(line, s*.283,0,.417,0,s*.333,.151)
    return b, [(x,y,.105,.105,.057) for x in (-.268,.268) for y in (-.468,.468)]


def _animation(name, nodes, action, duration, turns):
    """The S-type NWN controller selects cpause1, cwalk and crun."""
    yield from (f"newanim {action} {name}", f"  length {_fmt(duration)}",
                "  transtime 0.1", f"  animroot {name}")
    for node, parent in nodes:
        yield f"  node dummy {node}"
        yield f"    parent {parent}"
        if node.startswith("wheel"):
            if turns:
                # Subdivide the rotation to ensure interpolation takes the short arc.
                yield "    orientationkey"
                for i in range(4*turns+1):
                    yield f"      {_fmt(duration*i/(4*turns))} -1 0 0 {_fmt(tau*i/4)}"
                yield "    endlist"
            else:
                yield "    orientation 1 0 0 0"
        yield "  endnode"
    yield f"doneanim {action} {name}"


def write_creature(out_dir, name, meshes, *, wheels=(), scale=1, height=1):
    """Write a rigid-body simple creature, optional independently spinning tyres."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = _name(name)
    lines = _base(name, "CHARACTER")
    nodes = [(name, "NULL")]
    for node, z in [("headconjure", height+.1), ("handconjure", height*.67),
                    ("head", height*.9), ("impact", height*.55)]:
        lines += _node("dummy", node, name, (0,0,z)) + ["endnode"]
        nodes.append((node, name))

    def component(node, tex, tri, offset):
        scaled = [[(x*scale,y*scale,z*scale,u,v) for x,y,z,u,v in corners]
                  for corners in tri]
        lines.extend(_mesh(node, name, tex, scaled, shadow=True,
                           offset=tuple(t*scale for t in offset)))
        nodes.append((node, name))

    for i, (tex, triangles) in enumerate(meshes.items()):
        component(f"body{i}", tex, triangles, (0,0,0))
    for i, (x, y, z, radius, width) in enumerate(wheels):
        component(f"wheel{i}", "dkauto", _wheel(radius, width).tris, (x,y,z))
    lines += [f"endmodelgeom {name}"]
    for action, duration, turns in (("cpause1",3,0), ("cwalk",1.2,2), ("crun",.8,4)):
        lines += _animation(name, nodes, action, duration, turns)
    _save(out / f"{name}.mdl", [*lines, f"donemodel {name}"])


def write_cars(out_dir):
    """Provide original geometry for the six appearance slots in the HAK."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    atlas = Image.new("RGB", (256,128), "#222222")
    draw = ImageDraw.Draw(atlas)
    for key, value in _PALETTE.items():
        col, row = _swatch(key)
        draw.rectangle((col*32, row*32, col*32+31, row*32+31), fill=value)
    _labels(draw)
    atlas.save(out / "dkauto.tga")
    for resref, (body, wheels), scale, height in (
        ("c_a_cow", _tact(False), .798, .87),
        ("c_a_deer", _tact(True), .798, 1.23),
        ("c_a_deerwhite", _patrol(), .78, .64),
        ("c_direbadg", _tram(), 1, 1.27),
        ("c_boar", _bus("22А"), 1, .72),
        ("c_badger", _bus("22Б"), 1, .72)
    ):
        write_creature(out, resref, {"dkauto": body.tris}, wheels=wheels,
                       scale=scale, height=height)
