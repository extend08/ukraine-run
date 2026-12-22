"""What the game shows of a city beyond its geometry: world.json "city".

Angles in the city's files are compass degrees. The game reads them
counterclockwise from east, like every other angle of world.json.
"""
from math import atan2, degrees, dist

from shapely import LineString, Point

from .city import CityError, bearing, verify
from .district import BOUNDS, HERE, INFO, PLACES, POIS, ROADS, START

PITCH = -.109           # the usual tilt of a photo view, radians
FOV = 60
PACE = 7.               # metres a second for the delivery's time


def along(x, y):
    """Direction of the nearest street, for places without a heading."""
    lines = [LineString(r['pts']) for r in ROADS if r['width'] >= 5 and r['kind'] != 'tram' and len(r['pts']) > 1]
    if not lines:
        return 0.
    p = Point(x, y)
    line = min(lines, key=lambda q: q.distance(p))
    t = line.project(p)
    a, b = line.interpolate(max(0, t-2)), line.interpolate(min(line.length, t+2))
    return round(degrees(atan2(b.y-a.y, b.x-a.x)) % 360, 3)


def view(place):
    """Heading of the vehicle, then the view of a photo place or null: look, pitch, fov, back."""
    x, y = HERE.point(place)
    ride = bearing(place['heading']) if 'heading' in place else along(x, y)
    look = bearing(place['look']) if 'look' in place else None
    return [ride, look, place.get('pitch', PITCH), place.get('fov', FOV), place.get('back', 0)]


def numbers(key, default):
    """A list of place numbers, counted from 1 as on the map screen."""
    value = PLACES.get(key, default)
    if any(not 1 <= n <= len(POIS) for n in value):
        raise CityError(f'cities/{HERE.slug}/places.json: "{key}" names a place that is not in the list')
    return value


def delivery():
    job = PLACES.get('delivery', {})
    stops = job.get('stops', list(range(1, min(len(POIS), 4)+1)))
    if any(not 1 <= n <= len(POIS) for n in stops):
        raise CityError(f'cities/{HERE.slug}/places.json: "delivery" names a place that is not in the list')
    seconds = job.get('seconds')
    if not seconds:
        route = [START[:2], *(POIS[n-1][:2] for n in stops)]
        # Streets are longer than the straight line.
        seconds = [max(42, round(20+1.5*dist(a, b)/PACE)) for a, b in zip(route, route[1:])]
    if len(seconds) != len(stops):
        raise CityError(f'cities/{HERE.slug}/places.json: "delivery" needs as many "seconds" as "stops"')
    name = POIS[stops[0]-1][3] if stops else ''
    return dict(stops=stops, seconds=seconds, hint=job.get('hint', f'Забери замовлення: {name}'))


def tour():
    data = PLACES.get('tour')
    if not data or not data.get('points'):
        return None
    for number, p in enumerate(data['points'], 1):
        verify(f'cities/{HERE.slug}/places.json: point {number} of "tour"', p)
    points = [[*HERE.point(p), p.get('radius', 9), p.get('hint', data.get('name', ''))] for p in data['points']]
    place = data.get('place', 1)
    if not 1 <= place <= len(POIS):
        raise CityError(f'cities/{HERE.slug}/places.json: "tour" starts at a place that is not in the list')
    heading = bearing(data['heading']) if 'heading' in data else along(*POIS[place-1][:2])
    return dict(place=place, heading=heading, name=data.get('name', 'Коло'), done=data.get('done', 'Коло завершено'), points=points)


def describe():
    x0, y0, x1, y1 = BOUNDS
    name, town = INFO['name'], INFO.get('city', '')
    nearest = min(range(len(POIS)), key=lambda i: dist(POIS[i][:2], START[:2]), default=0)+1
    result = dict(
        slug=HERE.slug, title=HERE.title, name=name, authors=INFO.get('authors', []),
        caption=INFO.get('caption', town.upper()),
        greeting=INFO.get('greeting', HERE.title.replace(' • ', '  /  ')),
        radio=INFO.get('radio', f'{name} FM'),
        views=[view(p) for p in PLACES['places']],
        start=PLACES.get('start', nearest),
        shortcuts=numbers('shortcuts', list(range(1, min(len(POIS), 7)+1))),
        labels=numbers('labels', list(range(1, len(POIS)+1))),
        delivery=delivery(),
        areas=INFO.get('areas', [dict(name=name, label=[(x0+x1)/2, y1-60])]),
        keepClear=INFO.get('keep_clear', []), beach=INFO.get('beach'),
        models=INFO.get('models', []), filmSet=INFO.get('film_set', False))
    if 'verges' in INFO:      # grass grows here only, by default on the whole map
        result['verges'] = INFO['verges']
    loop = tour()
    if loop:
        result['tour'] = loop
    return result
