"""BAM and Sotsmisto by hand: what OpenStreetMap does not show.

src/district.py, src/scene.py, src/materials.py and src/build.py call the
functions below by name. Every one of them is optional, so another city needs
only those it has something for. cities/README.md lists them.
"""
from math import cos, dist, sin

from shapely import Polygon

from src.district import BUILDINGS, LANDMARKS, MARKED
from src.kit import rect

from . import terrace
from .church import church_textures, custom_church
from .d43 import d43, d43_textures, yard43
from .dunaiska import custom_dunaiska, dunaiska_footprints, dunaiska_textures
from .fences import GARDEN, yards
from .garages import custom_garage, garages
from .idalnia import idalnia
from .junction import corner_building, corner_textures, junction, zabava
from .landmarks import custom_landmark, landmark_textures
from .lanes import custom_lane, lane_textures, lanes
from .nik36 import nik36, nik36_textures
from .nikyard import PANEL_BLOCKS, nikyard, nikyard_textures, water_tank
from .school import custom_school, missing_school, school_textures
from .school19 import custom_school19, school19_textures
from .stop import stop, stop_textures
from .volzka import home, volzka
from .yard import FIELD, details

STALLS = (-5, -6, -7, -8, -9)


def buildings():
    """Structures that the map lacks. Their IDs are negative."""
    return extra_buildings() + missing_school()


def extra_buildings():
    result = []

    def add(key, pts, sign, height, floors, tall, **mark):
        LANDMARKS[key] = (sign, 1, tall, 16, sign)
        MARKED[key] = mark
        result.append(dict(id=key, pts=pts, kind='commercial', height=height, floors=floors, name='', address=''))

    add(-1, rect(1827.80, 570.38, 36.8, 39.3, .28), 'dkatb', 0, 0, 8.3, roof='dkred')
    add(-2, rect(1820, 540, 10, 6, .282), 'dkson', 0, 0, 3.6, roof='dkgreen', kiosk=True)
    # The market stalls stand on the sunken forecourt below the hedge
    # (terrace.py), so from the street the 2010 panoramas miss them.
    for i, (u, v, w, sign) in enumerate([
            (-20.7, -10.36, 6.7, 'dkfood'), (-20.75, -17.14, 5.9, 'dkbread'), (-21.55, -25.94, 4.03, 'dkkiosk'),
            (-21.41, -30.39, 4.06, 'dkmarket'), (-21.75, -35.1, 4.46, 'dkgoods')]):
        x, y = 1806.78+u*cos(.28)-v*sin(.28), 595.71+u*sin(.28)+v*cos(.28)
        add(-5-i, rect(x, y, 3.55, w, .28), sign, 2.55, 1, 2.55, roof='dkgreen', kiosk=True)
    result.append(dict(id=-100, pts=rect(1890.6, 315, .62, 66, .285), kind='parapet', height=1.0, floors=0,
                       name='Парапет', address=''))
    return result


for _key in PANEL_BLOCKS:       # All four walls are detailed in nikyard.panel_block.
    MARKED.setdefault(_key, {})['walls'] = False


def tram(track):
    """The outer BAM loop and the original Sotsmisto return circle share an approach."""
    return (track[120294377]+track[28560716][1:]+track[338143916][1:] +
            track[338143915][1:4]+track[43251512][:-2]+[track[120294377][0]])


def outline(g, b, p):
    """Buildings that add their own footprint: the blocks along Dunaiska."""
    return custom_dunaiska(g, b, p)


def building(g, b, p):
    """Buildings with geometry of their own."""
    for key, make in ((1450785218, water_tank), (324333738, zabava), (44280553, nik36), (44280546, d43)):
        if b['id'] == key:
            make(g, b, p)
            return True
    return any(make(g, b, p) for make in (custom_landmark, custom_garage, custom_church, custom_lane, home,
                                          custom_school, custom_school19, corner_building))


def ground(g):
    """Surfaced squares, crossings, street signs, shelters and the market sunflowers."""
    for x, y, w, d, a in [(1829, 562, 49, 64, .282), (537, 1860, 130, 44, .28), (385, 1883, 64, 123, .28),
                          (597, 842, 33, 41, .28), (1938, 549, 99, 108, .28)]:
        g.ground['dkpave'].append(Polygon(rect(x, y, w, d, a)))
    for x, y in [(1872, 621), (1884, 625), (1906, 631), (1942, 642), (1952, 644), (1978, 654), (1991, 655)]:
        g.trees.append((x, y, 7+(x % 4)*.66, (1, 4, 2, 0)[x % 4]))
    for x, y, a in [(411, 1807, .28), (649, 1332, 1.85), (345, 1788, .28), (1253, 701, 1.85), (1847.7, 302, 1.85)]:
        g.crossing(x, y, a)
    for x, y, mat in [(1810, 496, 'dkbam'), (602, 851, 'dktup'), (486, 1836, 'dksoc'), (416, 1816, 'dkural')]:
        g.sign((x, y), mat, .28)
    for x, y, a in [(626, 886, 1.84), (1422, 365, .29), (399, 1815, .28)]:
        g.shelter(x, y, a)
    for flower in [(1811.9, 539, 3.55, 1.04, .18), (1810.9, 542.4, 4.14, 1.21, .25)]:
        sunflower(g, *flower)
    for x, y, h, c in [(1851, 332, 8.7, 2), (1846, 352, 7.5, 1), (1844, 366, 8.5, 4), (1859, 305, 9.6, 0),
                       (1822, 440, 7, 2)]:
        g.trees.append((x, y, h, c))


def sunflower(g, x, y, z, r, theta):
    """A steel sunflower of the BAM market. Folded yellow blades, dark disc, green stem."""
    import math as m
    g.solid(rect(x+.42, y, .16, .16), 0, z, 'dkgreen')
    g.solid(rect(x+.34, y, .44, .17), z-.08, z+.08, 'dkgreen')
    for side in [-1, 1]:
        q = [(x+.42, y, 2.2), (x+.29, y+side*.74, 2.72), (x+.15, y+side*1.25, 1.77), (x+.30, y+side*.6, 1.89)]
        g.quad('dkgreen', *q)
        g.quad('dkgreen', *q[::-1])

    def petal(a, d, t):
        return (x-t-m.sin(theta)*d*m.cos(a), y+m.cos(theta)*d*m.cos(a), z+d*m.sin(a))

    for i in range(22):
        a = i*m.tau/22
        edge = [petal(a+j*m.tau/22, r, 0) for j in [0, 1]]
        rear = [petal(a+j*m.tau/22, r*.97, -.28) for j in [0, 1]]
        g.meshes['dkbase'].append(((*edge[0], .5+.5*m.cos(a), .5+.5*m.sin(a)), (x-.07, y, z, .5, .5),
                                   (*edge[1], .5+.5*m.cos(a+m.tau/22), .5+.5*m.sin(a+m.tau/22))))
        g.meshes['dkgreen'].append(((*rear[1], 1, 1), (x+.28, y, z, .5, .5), (*rear[0], 0, 0)))
        g.quad('dkgreen', edge[0], edge[1], rear[1], rear[0])
        q = [edge[0], petal(a+.105, r*1.4, .29), petal(a+.19, r*1.27, .3), edge[1]]
        g.quad('dkyellow', *q)
        g.quad('dkyellow', *q[::-1])


def scene(g):
    """Yards, streets and shops, before the private houses are laid out."""
    for make in (details, yards, junction, garages, lanes, volzka, stop, nikyard, yard43):
        make(g)


def after_houses(g):
    idalnia(g)
    g.poles = [p for p in g.poles if dist(p[:2], (1817.17, 425.8)) > 2]


def relief(g):
    """The ATB forecourt lies a metre below the street."""
    terrace.floor(g)
    terrace.sink(g)
    terrace.finish(g)


def textures():
    """The first group comes before the tiles for private houses, the rest after them."""
    return (school_textures, school19_textures), \
           (corner_textures, ), \
           (dunaiska_textures, church_textures, stop_textures, lane_textures, nik36_textures, nikyard_textures,
            d43_textures, landmark_textures)


def stall_spots():
    """The ATB market stalls face the forecourt and the shop: their fronts
    look along +u of their .28 frame."""
    spots = []
    ux, uy = cos(.28), sin(.28)
    for b in BUILDINGS:
        if b['id'] in STALLS:
            p = Polygon(b['pts'])
            cx, cy = p.centroid.x, p.centroid.y
            # The front edge: as far along +u as the stall reaches.
            reach = max((x-cx)*ux+(y-cy)*uy for x, y in p.exterior.coords)
            spots.append(['stall', round(cx+ux*reach, 2), round(cy+uy*reach, 2), .28])
    return spots


def world():
    """Values for the game, on top of those from the map."""
    return dict(props=stall_spots(), stadium=FIELD, holes=terrace.hole())


def map_data():
    """Everything added to the map here, for the published copy of the data."""
    structures = buildings()
    for structure in structures:
        if structure['id'] == -100:
            footprint = dunaiska_footprints(structure, None)[0]
            structure['pts'] = list(footprint.exterior.coords)
    return dict(structures=structures, stadium42=FIELD, kindergarten29=GARDEN)


def depth(x, y):
    """How far below the street a parked car stands."""
    return terrace.depth(x, y)


def street_sites():
    # Imported on request: props.py needs tools/unreal/street_detail.py.
    from . import props
    return props.street_sites()


def street_extras(m, world):
    from . import props
    props.street_extras(m, world)
