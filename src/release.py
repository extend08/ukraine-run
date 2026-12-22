"""Assemble the runnable ZIP, shareable source ZIP and data attribution."""
import json
import shutil
from zipfile import ZipFile, ZIP_DEFLATED
from .district import ROOT, START, POIS, LANDMARKS, TRAM, buses, extra_buildings
from .verify import verify
from .school import missing_school
from .dunaiska import dunaiska_footprints
from .fences import GARDEN
from .yard import FIELD

out = ROOT / 'package'
def archive(name, files, base):
    path = ROOT / name
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=7) as z:
        for f in sorted(files):
            z.write(f, f.relative_to(base).as_posix())
    with ZipFile(path) as z:
        assert z.testzip() is None
        print(name, len(z.namelist()), 'entries,', path.stat().st_size, 'bytes')

if __name__ == '__main__':
    verify(out)
    data=out/'map-data'
    data.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'data/city.json',data/'city.json')
    structures = list(extra_buildings()) + missing_school()
    for structure in structures:
        if structure['id'] == -100:
            footprint = dunaiska_footprints(structure, None)[0]
            structure['pts'] = list(footprint.exterior.coords)
    (data/'district.json').write_text(json.dumps(dict(
        attribution='© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
        projection='Local east/north metres. X = 1120 + (longitude - 34.6762)*73950. Y = 1120 + (latitude - 48.47092)*111200.',
        notes='Clipped ways in city.json. Estimated structures have negative IDs. Transit lines are short simulated loops. Landmarks specify display name, levels, height, facade index, sign ID. POIs specify X, Y, label, Ukrainian label, radius.',
        start=START,places=POIS,structures=structures,landmarks=LANDMARKS,
        stadium42=FIELD,kindergarten29=GARDEN,
        tram=TRAM,buses=buses()),ensure_ascii=False,indent=2),encoding='utf8')
    files=[f for f in out.rglob('*') if f.is_file() and f.suffix in {'.hak','.mod','.html','.cmd','.ps1','.png','.txt','.json'}]
    archive('Ukraine-Run.zip', files, out)
    sources=[ROOT/p for p in ['.gitignore','requirements.txt','package.json','package-lock.json','README.md','data/city.json','tools/module/test_package.py','tools/mesh/render.py']]
    for directory in ['src','scripts','tests','preview']:
        sources.extend(f for f in (ROOT/directory).iterdir() if f.is_file())
    sources.extend((ROOT/'data/surfaces').glob('*.jpg'))
    sources.append(ROOT/'data/surfaces/origin.json')
    sources.extend(f for f in out.iterdir() if f.suffix in {'.cmd','.ps1','.txt'})
    archive('Ukraine-Run-source.zip', sources, ROOT)
