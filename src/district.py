"""One continuous OSM area (metres east, north). IDs are OSM ways except custom props."""
import json
from pathlib import Path
from shapely import LineString, Polygon
from .school import missing_school
from .geodata import BOUNDS

ROOT=Path(__file__).resolve().parents[1]
CITY=json.loads((ROOT/'data/city.json').read_text(encoding='utf8'))
SIZE=32
SCALE=7
SPAN=SIZE*10*SCALE
START=(1846.5,316.0,106.3)
# Last number is the approximate radius of an objective in the full-scale preview.
POIS=[
    (1802,538,'Dunaiska stop / ATB','Зупинка «Дунайська» • АТБ і ринок',15),
    (1910,624.6,'Nikopolska 36','Нікопольська, 36',14),
    (1451,376,'School 19','Школа №19',15),
    (1846.5,316,'Dunaiska 45','Дунайська, 45',14),
    (1925,591,'School 42','Школа №42',15),
    (1849,694,'Kindergarten 29','Садік №29 «Світлячок»',15),
    (1835,467,'BAM / 14 floors','14-поверхівка • 41-А',13),
    (1802,566,'ATB BAM','АТБ • БАМ',13),
    (1887.3,313.44,'Parapet','Парапет за 45-м',12),
    (746,1034,'KYUT','КЮТ • Київська, 7',15),
    (649,1337,'Music School 3','ДМШ №3',16),
    (620,848,'Tupik / Tram 2','Тупік • трамвай №2',16),
    (400,1804,'Uralska','Уральська',14),
    (478,1825,'Sotsmisto','Социк • Соцмісто',16),
    (450,1874,'ATB Sotsmisto','АТБ • Соцмісто',13),
    (1978.3,642.4,'School 42 stadium','Стадіон 42-ї школи',12),
    (1917.5,666,'No.36 courtyard','Під’їзди №36 • садок',10),
    (1437.65,420.85,'School 19 yard','Подвір’я школи №19',11),
    (1785.48,589.73,'ATB junction','П’ятачок біля АТБ',9),
    (1851.6,287.45,'Arch 45','Арка в 45-му',7),
    (1813,425,'Dunaiska view','14-поверхівка й 45-й',9),
    (1643.13,531.16,'Garage row','Гаражі до школи №19',10),
    (1448.6,358.4,'School 19 facade','Фасад №19 з Волзької',9),
    (1578.9,395.2,'St Olga','Храм святої Ольги',9),
    (1747.78,445.02,'Volzka','Волзька • стоянка',11),
    (1802.7,454.9,'BAM stop','Зупинка на БАМі',10),
    (1774.1,561.42,'Dunaiska bend','Поворот колії • №39',10),
    (1794.25,591.89,'Market stalls','Проїзд уздовж АТБ',7),
    (1457.47,479.73,'School 19 gate','Задні ворота №19',8),
    (1414.32,467.51,'School 19 rear','Невська • корпус №19',8),
    (1355.08,351.58,'Podolska','Подільська • спортмайданчик',9),
    (1383.69,338.89,'School 19 corner','Волзька • кут школи',8),
    (1681.2,540.5,'Workshop','Майстерня на Невській',9),
    (1925.64,383.49,'Dunaiska 43','Дунайська, 43 • під’їзди',7),
    (1931.2,364.7,'Courtyard of No.43','Дунайська, 43 • двір',7),
    (1990.65,403.59,'East end of No.43','Уздовж 43-го',7),
    (2027,660,'East end of No.36','Торець Нікопольської, 36',8),
    (2009,653.55,'Fence by No.36','Від 36-го вздовж стадіону',7),
    (2027.8,669.2,'Lane to No.38','Проїзд між 36-м і 38-м',7),
    (2050,671.8,'Recycling','Контейнери біля 38-го',7),
    (1980,631,'No.36 balconies','Балкони 36-го зі стадіону',8),
    (1912.94,432.05,'School side of No.43','43-й з боку школи №42',8),
    # The wider map: west and north of the original square.
    (1272.3,979.3,'School 14','Школа №14 • Подільська, 89',14),
    (1185.5,470.4,'Koshovoho lanes','Провулки Олега Кошового',14),
    (615.1,1977,'Khimik','ДК «Хімік»',16),
    (445.7,1890.4,'Pool ruins','Руїни басейну',12),
    (650.8,2300.7,'Rozarii','Розарій',16),
    (316.1,2407.5,'Polyclinic 2','2-га поліклініка',14),
    (216.5,2339.1,'Pivdenna','Південна',14),
    (114.4,2340.4,'Vodolikarnia','Водолікарня • навпроти «Південної»',12),
    (683.2,1936.4,'NLO','Клуб «НЛО» • біля «Хіміка»',12),
    (506.2,1344,'Idalnia 5','Зупинка «Їдальня №5» • ДМШ №3',12),
]
LANDMARKS={
    44280546:('Дунайська, 43',9,30,13,'dk43'),
    44280543:('Дунайська, 45',9,30,12,'dk45'),
    44280553:('Нікопольська, 36',9,30,13,'dk36'),
    44280548:('Дунайська, 41-А к2',14,45,14,'dk14'),
    324333739:('Дунайська, 41-А к1',14,45,14,'dk14'),
    324333736:('Школа №42',2,10,15,'dk42'),
    324333733:('Школа №42 • корпус',2,10,15,'dk42'),
    324345385:('Школа №19',4,14,1,'dk19'),
    324330163:('Садік №29 «Світлячок»',2,8.2,8,'dkkid'),
    42714875:('КЮТ',2,8,2,'dkkut'),
    44003852:('ДМШ №3',2,9,0,'dkdm'),
    34208088:('АТБ',1,7,6,'dkatb'),
    34208087:('БК «Хімік»',3,15,0,'dkhim'),
    42067500:('Водолікарня',2,8.4,0,'dkvodo'),
    41359678:('Клуб «НЛО»',1,4.4,0,'dknlo'),
}
# The supermarket is mapped only as a POI (node 392086868). Footprint estimated.
def rect(x,y,w,d,theta=0):
    from math import sin,cos
    return [(x+a*cos(theta)-b*sin(theta),y+a*sin(theta)+b*cos(theta))
            for a,b in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2),(-w/2,-d/2)]]

def extra_buildings():
    for n,(x,y,w,d,angle,sign) in enumerate([
        (1827.80,570.38,36.8,39.3,.28,'dkatb'),(1820,540,10,6,.282,'dkson')]):
        LANDMARKS[-1-n]=(sign,1,8.3 if not n else 3.6,16,sign)
        yield dict(id=-1-n,pts=rect(x,y,w,d,angle),kind='commercial',height=0,floors=0,name='',address='')
    # The market stalls stand on the sunken forecourt below the hedge
    # (src/terrace.py), so from the street the 2010 panoramas miss them.
    for i,(u,v,w,sign) in enumerate([(-20.7,-10.36,6.7,'dkfood'),(-20.75,-17.14,5.9,'dkbread'),
                   (-21.55,-25.94,4.03,'dkkiosk'),(-21.41,-30.39,4.06,'dkmarket'),(-21.75,-35.1,4.46,'dkgoods')]):
        import math as m
        x,y=1806.78+u*m.cos(.28)-v*m.sin(.28),595.71+u*m.sin(.28)+v*m.cos(.28)
        LANDMARKS[-5-i]=(sign,1,2.55,16,sign)
        yield dict(id=-5-i,pts=rect(x,y,3.55,w,.28),kind='commercial',height=2.55,floors=1,name='',address='')
    yield dict(id=-100,pts=rect(1890.6,315,.62,66,.285),kind='parapet',height=1.0,floors=0,name='Парапет',address='')

BUILDINGS=CITY['buildings']+list(extra_buildings())+missing_school()
ROADS=CITY['roads']

def _private_lanes():
    """Narrow the lanes of the private sector: no centre line, no pavement,
    no street lamps, as on the Rizdvyany lanes. A lane is a residential way
    that mostly runs more than 45 m from any block of flats or school."""
    from shapely import LineString, Polygon, STRtree
    # Anything bigger than a cottage: the two-storey Stalin blocks of
    # Sotsmisto keep their pavements and lamps too.
    blocks=[q for q in (Polygon(b['pts']).buffer(0) for b in BUILDINGS if len(b['pts'])>2 and
            ((b.get('floors') or 0)>=2 or b.get('kind') in ('apartments','school','kindergarten')
             or Polygon(b['pts']).area>320)) if not q.is_empty]
    index=STRtree(blocks)
    for r in ROADS:
        if r['kind'] not in ('residential','unclassified','living_street') or r['width']<8:continue
        line=LineString(r['pts'])
        n=max(2,int(line.length/15))
        far=0
        for i in range(n+1):
            p=line.interpolate(i/n,normalized=True)
            if not any(blocks[j].distance(p)<45 for j in index.query(p.buffer(45))):far+=1
        if far/(n+1)>.7:
            r['width']=6.0
            r['lane']=True
_private_lanes()
# Nikopolska and the street along No. 30 and No. 32 are narrow cracked lanes:
# no centre line, no pavement and no street lamps (Street View, July 2015).
for _r in ROADS:
    if _r['id'] in (473539755,151769580):
        _r['width']=5.2
        _r['lane']=True
TRACK={r['id']:r['pts'] for r in ROADS if r['kind']=='tram'}
# The outer BAM loop and the original Sotsmisto return circle share an approach.
TRAM=(TRACK[120294377]+TRACK[28560716][1:]+TRACK[338143916][1:]+
      TRACK[338143915][1:4]+TRACK[43251512][:-2]+[TRACK[120294377][0]])

def tram_route():
    return list(LineString(TRAM).simplify(2.5).coords)[:-1]

def buses():
    """Playable local circuits on OSM roads. The DMK branch is off this map."""
    from math import ceil, dist
    ways = {r['id']: [tuple(p) for p in r['pts']] for r in ROADS}

    def circuit(ids):
        # Clip each way at its junctions with the previous and the next road.
        # Some ways run in the opposite direction to the vehicle.
        paths = [ways[i] for i in ids]
        junctions = []
        for before, after in zip(paths[-1:] + paths[:-1], paths):
            shared = set(before).intersection(after)
            if len(shared) != 1:
                raise ValueError(f"Expected exactly one shared bus junction, got {shared}")
            junctions.append(shared.pop())
        route = []
        for path, a, b in zip(paths, junctions, junctions[1:] + junctions[:1]):
            i, j = path.index(a), path.index(b)
            step = 1 if i < j else -1
            route.extend(path[k] for k in range(i, j, step))
        points = list(LineString(route + [route[0]]).simplify(1.45, preserve_topology=False).coords)
        # Give Aurora short legs even on long avenues, and keep to the right.
        lane = []
        for a, b, c in zip(points[-2:-1] + points[:-2], points[:-1], points[1:]):
            tx, ty = (c[0] - a[0]) / dist(a, c), (c[1] - a[1]) / dist(a, c)
            lane.append((b[0] + 1.45 * ty, b[1] - 1.45 * tx))
        result = []
        for a, b in zip(lane, lane[1:] + lane[:1]):
            count = ceil(dist(a, b) / 115)
            for k in range(count):
                result.append(tuple(round(p + (q - p) * k / count, 2) for p,q in zip(a,b)))
        return result

    # Both serve Dunaiska, the old tram terminus and the Chornovola market.
    # 22A uses Puzyrova northbound, 22B takes Konstytutsii and Honchara.
    # Starting 22B at the opposite end keeps the services staggered.
    return [
        circuit([27158205, 27158201, 43103845, 27158207, 27250566, 27099726,
                 43170354, 44792961, 476021984, 27158197, 27277581, 27107514, 27158204]),
        circuit([27099726, 27250566, 32028165, 43103843, 43103845, 27277581,
                 27107514, 27158204, 27158205, 27158201, 43103845, 27277581,
                 27158197, 43103847, 44792961, 43170354])
    ]
