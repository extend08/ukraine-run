"""Repairs the baked occlusion of the default MetaHuman garment.

The lining inside the sleeves is baked almost black, most of all in A and B.
With the arms down it comes through the sleeve as a dark hole. The shorts are
black where the thighs met in the bind pose, a stain once the person runs.
The lining gets the brightness of the cloth, the hollows keep a soft shade.

1. UnrealEditor-Cmd <uproject> -run=pythonscript -script=Tools/garment_ao.py   (exports the originals)
2. .venv/Scripts/python Unreal/UkraineRun/Tools/garment_ao.py                  (writes data/garment/fixed)
3. the command of step 1 again                                                 (imports them)
"""
import glob
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace('\\', '/')
SRC = ROOT + '/data/garment'
SET = '/Game/MetaHumans/Common/Optional/Clothing/DefaultGarment/ClothAssets'
# Darker than this is the inside of the shirt: no outer panel goes so low.
LINING = {'DG_bodyShapeA_Shirt_AO': 26, 'DG_bodyShapeB_Shirt_AO': 26,
          'DG_bodyShapeC_Shirt_AO': 26, 'DG_bodyShapeDE_Shirt_AO': 6}


def paint():
    import numpy as np
    from PIL import Image
    os.makedirs(SRC + '/fixed', exist_ok=True)
    for path in sorted(glob.glob(SRC + '/*.png')):
        name = os.path.basename(path)[:-4]
        image = np.asarray(Image.open(path).convert('RGB')).copy()
        shade = image[..., 0].astype(np.float32)
        floor = 150 if 'Short' in name else 105
        out = floor + shade * (255 - floor) / 255
        out = np.where(shade < LINING.get(name, 0), 238, out)
        image[..., 0] = np.clip(out + .5, 0, 255)
        Image.fromarray(image).save('%s/fixed/%s.png' % (SRC, name))
        print(name)


def editor():
    import unreal
    lib = unreal.EditorAssetLibrary
    names = [a.split('.')[0] for a in lib.list_assets(SET, True) if a.endswith('_AO')]
    if not glob.glob(SRC + '/fixed/*.png'):
        for asset in names:
            task = unreal.AssetExportTask()
            for k, v in dict(object=lib.load_asset(asset), filename='%s/%s.png' % (SRC, asset.split('/')[-1]),
                             automated=True, prompt=False, replace_identical=True,
                             exporter=unreal.TextureExporterPNG()).items():
                task.set_editor_property(k, v)
            unreal.log('DNIPRO_GARMENT export %s %s' % (asset, unreal.Exporter.run_asset_export_task(task)))
        return
    # Interchange asks the content browser for a refresh, which a commandlet has not got.
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Enable 0')
    for asset in names:
        path = '%s/fixed/%s.png' % (SRC, asset.split('/')[-1])
        if not os.path.exists(path):
            continue
        task = unreal.AssetImportTask()
        for k, v in dict(filename=path, destination_path=asset.rsplit('/', 1)[0], automated=True,
                         replace_existing=True, replace_existing_settings=False, save=False).items():
            task.set_editor_property(k, v)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        t = lib.load_asset(asset)
        ok = lib.save_asset(asset, False)
        unreal.log('DNIPRO_GARMENT %s saved=%s srgb=%s %s' % (asset, ok, t.srgb, t.compression_settings))


try:
    import unreal  # noqa: F401
except ImportError:
    paint()
else:
    editor()
