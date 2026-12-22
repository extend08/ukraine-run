"""Scanned surface sets for the ground and walls of Ukraine Run: 4K Quixel
Megascans from Fab (Standard License; downloaded through the user's
Chrome into C:/ai/data/fab/surfaces) and 2K Poly Haven (CC0).

Run after export_world.py has copied the world textures:
    python -B tools/unreal/surfaces_hd.py
For each slug it writes Textures/<slug>.jpg (colour), <slug>_nor_dx.jpg and
<slug>_arm.jpg into DniproData, overriding the 1K colour the pipeline
copies. Downloads are cached in C:/ai/data/surfaces_hd. Walls whose tile
spans several metres get the texture repeated 2x2 inside one image so the
bricks keep their real size. Credits go to Materials-HD-CC0.txt.
"""
from pathlib import Path
import json
import sys
import urllib.request

from PIL import Image, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from car_detail import DATA  # noqa: E402

CACHE = Path('C:/ai/data/surfaces_hd')
FAB = Path('C:/ai/data/fab/surfaces')
UA = {'User-Agent': 'UkraineRun-texture-fetch/1.0'}
RES = '2k'

# slug: (Poly Haven asset, repeat inside the image, colour adjust (saturation, brightness))
# The sidewalks of BAM are old asphalt, not slabs; lawns are trodden grass
# with bare earth; under the trees, earth and last year's leaves.
# 'fab:<folder>' takes a Megascans 4K texture set instead.
SETS = {
    'dkroad': ('fab:cracked_asphalt_sivodcfa_4k', 1, (.85, .95)),
    'dkcourt': ('fab:cracked_asphalt_vizbcj2_4k', 1, (.85, .97)),
    'dkpath': ('fab:dried_asphalt_tkdhffqaw_4k', 1, (.75, 1.0)),
    'dkgrass': ('fab:grass_patchy_pjvta0_4k', 1, (1., 1.)),
    'dkearth': ('forest_ground_04', 1, (1., 1.)),
    # Grey silicate brick of the five- and nine-storeys, sooty after
    # forty years by the chemical works (2010 panoramas).
    'dkmason': ('fab:gray_brick_wall_ucelcacfw_4k', 1, (.6, 1.0)),
    # Lime-washed plaster of the private houses, cracked.
    'dkstucco': ('fab:cracked_painted_plaster_tlphcdbfw_4k', 1, (.8, 1.0)),
    # Panel and plinth concrete with rain streaks.
    'dkcon': ('fab:stained_concrete_wall_vcrhdja_4k', 1, (.9, 1.0)),
    # Concrete slabs of the covered row and the yards.
    'dkpave': ('fab:concrete_slab_pavement_vcigehr_4k', 1, (.85, 1.0)),
}


def megascans(folder):
    """BaseColor, a DirectX normal (Megascans ship OpenGL: flip green) and
    AO/Roughness/Metal packed like Poly Haven's ARM."""
    d = FAB/folder
    pick = {k: next(d.glob('*_%s.jpg' % k)) for k in ('BaseColor', 'Normal', 'AO', 'Roughness')}
    nor = Image.open(pick['Normal']).convert('RGB')
    r, g, b = nor.split()
    nor = Image.merge('RGB', (r, g.point(lambda v: 255-v), b))
    ao = Image.open(pick['AO']).convert('L')
    rough = Image.open(pick['Roughness']).convert('L').resize(ao.size)
    metal = Image.new('L', ao.size, 0)
    arm = Image.merge('RGB', (ao, rough, metal))
    return tuple(square(im) for im in (Image.open(pick['BaseColor']).convert('RGB'), nor, arm))


def square(im):
    """A 2:1 scan stacked twice: square like the world's texture tiles,
    seamless, the slabs and streaks keeping their proportions."""
    w, h = im.size
    if w == h:
        return im
    n = max(w, h)
    out = Image.new(im.mode, (n, n))
    for k in range(n//min(w, h)):
        out.paste(im, (0, k*h) if w > h else (k*w, 0))
    return out


def get(url, path):
    if path.exists() and path.stat().st_size > 1000:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
    path.write_bytes(data)
    return path


def files(asset):
    meta = json.loads(urllib.request.urlopen(urllib.request.Request(
        'https://api.polyhaven.com/files/%s' % asset, headers=UA), timeout=60).read())
    out = {}
    for kind, key in (('diff', 'Diffuse'), ('nor_dx', 'nor_dx'), ('arm', 'arm')):
        entry = meta[key][RES]['jpg']
        out[kind] = get(entry['url'], CACHE/asset/('%s_%s_%s.jpg' % (asset, kind, RES)))
    return out


def tiled(im, repeat):
    if repeat == 1:
        return im
    w, h = im.size
    big = Image.new('RGB', (w*repeat, h*repeat))
    for i in range(repeat):
        for j in range(repeat):
            big.paste(im, (i*w, j*h))
    return big.resize((w, h), Image.LANCZOS)


def main():
    lines = ['Ukraine Run    /    HD surfaces', '', 'Poly Haven (2K):',
             'Source assets under Creative Commons Zero 1.0 Universal',
             'https://polyhaven.com/license', '']
    fab = ['', 'Quixel Megascans surfaces from Fab (https://www.fab.com), Standard License:']
    for slug, (asset, repeat, (sat, bright)) in SETS.items():
        if asset.startswith('fab:'):
            diff, nor, arm = megascans(asset[4:])
            fab.append('%-14s %s' % (slug, asset[4:]))
        else:
            f = files(asset)
            diff, nor, arm = (Image.open(f[k]).convert('RGB') for k in ('diff', 'nor_dx', 'arm'))
            lines.append('%-14s https://polyhaven.com/a/%s' % (slug, asset))
        diff, nor, arm = (tiled(im, repeat) for im in (diff, nor, arm))
        diff = ImageEnhance.Brightness(ImageEnhance.Color(diff).enhance(sat)).enhance(bright)
        diff.save(DATA/'Textures'/(slug+'.jpg'), quality=92)
        nor.save(DATA/'Textures'/(slug+'_nor_dx.jpg'), quality=95)
        arm.save(DATA/'Textures'/(slug+'_arm.jpg'), quality=95)
        print(slug, asset, diff.size)
    lines += fab
    (DATA/'Materials-HD-CC0.txt').write_text('\n'.join(lines)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
