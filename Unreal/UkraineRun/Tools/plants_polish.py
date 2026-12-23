"""Second pass over the Poly Haven plants of plants_import.py.

The source colour maps have a black background, so the smaller mips mixed black
into the thin blades: from a few metres every tuft looked like dark thorns. The
background is filled with the nearest leaf colour, and the masks keep their
coverage in the mips so that grass does not thin out with distance.

1. .venv/Scripts/python Unreal/UkraineRun/Tools/plants_polish.py   (writes data/plants/<asset>/padded)
2. UnrealEditor-Cmd <uproject> -run=pythonscript -script=Tools/plants_polish.py   (imports them)
"""
import glob
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace('\\', '/')
SRC = ROOT + '/data/plants'
DST = '/Game/Plants'


def pad():
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    from concurrent.futures import ThreadPoolExecutor

    def one(path):
        folder = os.path.dirname(path)
        name = os.path.basename(folder.replace('\\', '/').rsplit('/', 1)[0])
        masks = glob.glob(folder + '/' + name + '_alpha_2k.*')
        if not masks:
            return path + ' no mask'
        c = np.asarray(Image.open(path).convert('RGB'))
        a = np.asarray(Image.open(masks[0]).convert('L').resize((c.shape[1], c.shape[0])))
        leaf = ndimage.binary_erosion(a > 200) & (c.max(2) > 34)
        if leaf.sum() < 1000:
            return path + ' too few leaf pixels'
        near = ndimage.distance_transform_edt(~leaf, return_distances=False, return_indices=True)
        out = c[near[0], near[1]]
        keep = (a > 200) & (c.max(2) > 34)
        out[keep] = c[keep]
        os.makedirs(os.path.dirname(folder) + '/padded', exist_ok=True)
        Image.fromarray(out).save(os.path.dirname(folder) + '/padded/' + os.path.basename(path), quality=95)
        return '%s leaf=%s' % (os.path.basename(path), c[keep].mean(0).round())

    with ThreadPoolExecutor(6) as pool:
        for line in pool.map(one, sorted(glob.glob(SRC + '/*/textures/*_diff_2k.jpg'))):
            print(line)


def thicken(unreal, master):
    # A blade is four texels wide. Its mask averages away in the mips and whole
    # clumps used to fall apart into thorns, so the mask gains with distance.
    ed, prop = unreal.MaterialEditingLibrary, unreal.MaterialProperty.MP_OPACITY_MASK
    alpha = ed.get_material_property_input_node(master, prop)
    if isinstance(alpha, unreal.MaterialExpressionCustom):
        return
    code = 'return A * (1. + .55 * log2(max(1., distance(World, Eye) / 90.)));'
    pins = []
    for name in ('A', 'World', 'Eye'):
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    node = ed.create_material_expression(master, unreal.MaterialExpressionCustom, -500, -60)
    for k, v in dict(inputs=pins, description='Blades keep their width with distance', code=code,
                     output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1).items():
        node.set_editor_property(k, v)
    world = ed.create_material_expression(master, unreal.MaterialExpressionWorldPosition, -900, -60)
    eye = ed.create_material_expression(master, unreal.MaterialExpressionCameraPositionWS, -900, 60)
    ok = (ed.connect_material_expressions(alpha, 'R', node, 'A') and
          ed.connect_material_expressions(world, '', node, 'World') and
          ed.connect_material_expressions(eye, '', node, 'Eye') and
          ed.connect_material_property(node, '', prop))
    unreal.log('DNIPRO_POLISH mask %s' % ok)


GREEN = '''
float d = saturate(Dry + Inst);
// The scans were made in a dull autumn field. Leaves gain a summer green;
// petals, stalks and straw (more red than green) keep their colour.
float3 g = Green.rgb;
float leafy = saturate((1.5 - g.r / max(g.g, .001)) * 2.5);
g = lerp(g, g * float3(.98, 1.36, .74) * 1.2, leafy);
float3 c = lerp(g, Straw.rgb * 1.2, d);
c *= lerp(.55, 1., ARM.r);
return c;'''


def freshen(unreal, master):
    node = unreal.MaterialEditingLibrary.get_material_property_input_node(
        master, unreal.MaterialProperty.MP_BASE_COLOR)
    if isinstance(node, unreal.MaterialExpressionCustom):
        node.set_editor_property('code', GREEN)
        unreal.log('DNIPRO_POLISH green True')


def load():
    import unreal
    # Interchange asks the content browser for a refresh, which a commandlet has not got.
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Enable 0')
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    lib = unreal.EditorAssetLibrary
    for path in sorted(glob.glob(SRC + '/*/padded/*.jpg')):
        path = path.replace('\\', '/')
        name = path.split('/')[-3]
        folder = '%s/%s/Textures' % (DST, name)
        asset = folder + '/' + os.path.basename(path)[:-4]
        if not lib.does_asset_exist(asset):
            continue
        task = unreal.AssetImportTask()
        for k, v in dict(filename=path, destination_path=folder, automated=True, replace_existing=True,
                         replace_existing_settings=False, save=False).items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        ok = lib.save_asset(asset, False)
        mask = lib.load_asset('%s/%s_alpha_2k' % (folder, name))
        if mask:
            mask.set_editor_property('do_scale_mips_for_alpha_coverage', True)
            mask.set_editor_property('alpha_coverage_thresholds', unreal.Vector4(.42, 0., 0., 0.))
            ok = lib.save_loaded_asset(mask, False) and ok
        unreal.log('DNIPRO_POLISH %s saved=%s' % (asset, ok))
    # The clumps are Nanite meshes: without the flag a packaged game draws them grey.
    master = lib.load_asset(DST + '/M_Foliage')
    if master:
        master.set_editor_property('used_with_nanite', True)
        thicken(unreal, master)
        freshen(unreal, master)
        unreal.MaterialEditingLibrary.recompile_material(master)
        lib.save_loaded_asset(master, False)
    unreal.log('DNIPRO_POLISH DONE')


try:
    import unreal  # noqa: F401
except ImportError:
    pad()
else:
    load()
