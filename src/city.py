"""The city being built: everything in cities/<folder>.

    city.json     name, author, centre, size, start, exceptions for the map
    map.json      buildings, roads and water from OpenStreetMap (src/geodata.py)
    places.json   places on the map, the delivery and the tour
    parking.json  optional: parked cars; without it they are put along streets
    details/      optional: a Python package for what the map cannot show

The folder is chosen with UKRAINE_CITY, set by the --city option of the tools.
Places can be written as "at": [latitude, longitude], copied from any map site,
or as "x" and "y" in the local metres of the game.
"""
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CITIES = ROOT / 'cities'
DEFAULT = 'kamianske-bam'
MID = 1120              # local coordinates of the centre, on both axes
TILE = 140              # the ground is streamed in squares of this side


SIZES = (840, 1120, 1400, 1680, 1960, 2240)


class CityError(SystemExit):
    """A mistake in a city's files, reported without a traceback."""


def slugs():
    return sorted(p.parent.name for p in CITIES.glob('*/city.json'))


def load(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except json.JSONDecodeError as error:
        raise CityError(f'{path.relative_to(ROOT)}, line {error.lineno}: {error.msg}') from None


def pair(value):
    return isinstance(value, list) and len(value) == 2 and all(isinstance(v, (int, float)) for v in value)


def verify(where, item):
    """The numbers of one place, car or stop, before anything is built from them."""
    if not isinstance(item, dict):
        raise CityError(f'{where} must be written in braces: {{"at": [49.5894, 34.5514]}}')
    if 'at' in item and not pair(item['at']):
        raise CityError(f'{where}: "at" must be [latitude, longitude], for example [49.5894, 34.5514]')
    if 'at' not in item and not ('x' in item and 'y' in item):
        raise CityError(f'{where} has no "at": [latitude, longitude]')
    for key in ('x', 'y', 'heading', 'look', 'pitch', 'fov', 'back', 'radius', 'lift'):
        if key in item and not isinstance(item[key], (int, float)):
            raise CityError(f'{where}: "{key}" must be a number')


def metres_per_degree(latitude):
    """North and east metres in one degree (WGS 84)."""
    a = math.radians(latitude)
    return (111132.954 - 559.822*math.cos(2*a) + 1.175*math.cos(4*a),
            111412.84*math.cos(a) - 93.5*math.cos(3*a) + .118*math.cos(5*a))


class City:
    def __init__(self, slug):
        self.slug = slug
        self.folder = CITIES / slug
        if not (self.folder / 'city.json').is_file():
            raise CityError(f'There is no cities/{slug}/city.json. Known cities: {", ".join(slugs())}')
        self.info = load(self.folder / 'city.json')
        if not isinstance(self.info.get('name'), str) or not pair(self.info.get('center')):
            raise CityError(f'cities/{slug}/city.json needs "name": "Центр" and "center": [latitude, longitude]')
        self.latitude, self.longitude = self.info['center']
        self.scale = self.info.get('metres_per_degree') or metres_per_degree(self.latitude)
        if 'bounds' in self.info:
            self.bounds = tuple(self.info['bounds'])
        else:
            self.check(slug, self.info)
            half = self.info.get('size', 1400) // 2
            self.bounds = (MID-half, MID-half, MID+half, MID+half)

    @staticmethod
    def check(slug, info):
        if info.get('size', 1400) not in SIZES:
            raise CityError(f'cities/{slug}/city.json: "size" must be one of {", ".join(map(str, SIZES))} metres')

    @property
    def title(self):
        name, city = self.info['name'], self.info.get('city', '')
        return f'{city} • {name}' if city and city != name else name

    def local(self, latitude, longitude):
        return ((longitude-self.longitude)*self.scale[1]+MID, (latitude-self.latitude)*self.scale[0]+MID)

    def degrees(self, x, y):
        return (y-MID)/self.scale[0]+self.latitude, (x-MID)/self.scale[1]+self.longitude

    def point(self, item):
        if 'at' in item:
            x, y = self.local(*item['at'])
            return round(x, 2), round(y, 2)
        return item['x'], item['y']

    def map(self):
        path = self.folder / 'map.json'
        if not path.is_file():
            raise CityError(f'cities/{self.slug}/map.json is missing. Download it: Add-City.cmd {self.slug}')
        return load(path)

    def places(self):
        data = load(self.folder / 'places.json')
        x0, y0, x1, y1 = self.bounds
        for number, place in enumerate(data['places'], 1):
            where = f'cities/{self.slug}/places.json: place {number}'
            verify(where, place)
            if not isinstance(place.get('name'), str):
                raise CityError(f'{where} has no "name"')
            x, y = self.point(place)
            if not (x0+3 < x < x1-3 and y0+3 < y < y1-3):
                raise CityError(f'{where} "{place["name"]}" is outside the map')
        return data

    def details(self):
        """The optional package cities/<slug>/details, or an empty one."""
        name, folder = 'city_details', self.folder / 'details'
        if name not in sys.modules:
            path = folder / '__init__.py'
            if path.is_file():
                spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=[str(folder)])
            else:
                spec = importlib.util.spec_from_loader(name, None, is_package=True)
            module = sys.modules[name] = importlib.util.module_from_spec(spec)
            if spec.loader:
                spec.loader.exec_module(module)
        return sys.modules[name]


def bearing(compass):
    """Compass degrees to the angle counterclockwise from east."""
    return round((90-compass) % 360, 3)


def choose(slug):
    """Select the city for this process, before src.district is imported."""
    if 'src.district' in sys.modules:
        raise RuntimeError('Choose the city before importing src.district')
    os.environ['UKRAINE_CITY'] = slug
    return City(slug)


def current():
    return City(os.environ.get('UKRAINE_CITY') or DEFAULT)
