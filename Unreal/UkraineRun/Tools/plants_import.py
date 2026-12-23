"""Ready-made CC0 plants from Poly Haven for the lawns, verges and cracks.

Source: C:/ai/data/plants/<asset>/ (glTF 2K plus the Alpha, nor_dx and, for
grass_medium_01, dry_diff maps), downloaded from https://polyhaven.com
(CC0). Each glTF holds several clump variants; every variant becomes a
static mesh in /Game/Plants/<asset>. The importer's own glTF materials are
replaced by instances of M_Plant: alpha-masked, two-sided foliage lighting,
the summer-to-August dryness per instance (PerInstanceCustomData 0) and a
breeze. LODs are reduced by the engine (100 / 40 / 12 % of the triangles).
Credits go to DniproData/Plants-CC0.txt. Run in the editor:
    UnrealEditor-Cmd <uproject> -run=pythonscript -script=Tools/plants_import.py
"""
import os
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MESHES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
SRC = 'C:/ai/data/plants'
DST = '/Game/Plants'
# M_Plant (the first try) failed to compile: parameter samplers need a default
# texture. M_Foliage uses grass_medium_01's own maps as the defaults.
MASTER = DST + '/M_Foliage'
DEFAULTS = DST + '/grass_medium_01/Textures/grass_medium_01_'
PLANTS = ['grass_medium_01', 'grass_medium_02', 'grass_bermuda_01', 'weed_plant_02', 'nettle_plant',
          'dandelion_01', 'shrub_sorrel_01', 'flower_gazania', 'flower_ursinia', 'celandine_01', 'shrub_01',
          'shrub_03', 'shrub_04']
RELINK = bool(os.environ.get('DNIPRO_RELINK'))
if os.environ.get('DNIPRO_PLANTS'):
    PLANTS = os.environ['DNIPRO_PLANTS'].split(',')


def log(s):
    unreal.log('DNIPRO_PLANTS ' + s)


def master():
    if ASSETS.does_asset_exist(MASTER):
        return ASSETS.load_asset(MASTER)
    m = TOOLS.create_asset(MASTER.split('/')[-1], DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property('opacity_mask_clip_value', .42)
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('used_with_nanite', True)
    m.set_editor_property('dithered_lod_transition', True)

    def node(cls, x, y, **props):
        n = LIB.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def tex(name, y, sampler, default):
        t = node(unreal.MaterialExpressionTextureSampleParameter2D, -1400, y, parameter_name=name,
                 sampler_type=sampler, texture=ASSETS.load_asset(DEFAULTS + default))
        return t

    def fx(label, code, y, out=CT.CMOT_FLOAT3, **src):
        pins = []
        for k in src:
            p = unreal.CustomInput()
            p.set_editor_property('input_name', k)
            pins.append(p)
        n = node(unreal.MaterialExpressionCustom, -500, y, inputs=pins, description=label, code=code, output_type=out)
        for k, (o, pin) in src.items():
            LIB.connect_material_expressions(o, pin, n, k)
        return n

    color = tex('Color', -600, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, 'diff_2k')
    dry = tex('DryColor', -350, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, 'dry_diff_2k')
    alpha = tex('Alpha', -100, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, 'alpha_2k')
    normal = tex('Normal', 150, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, 'nor_dx_2k')
    arm = tex('ARM', 400, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, 'arm_2k')
    inst = node(unreal.MaterialExpressionPerInstanceCustomData, -1400, 650, data_index=0)
    dryness = node(unreal.MaterialExpressionScalarParameter, -1400, 800, parameter_name='Dryness', default_value=0.)
    pos = node(unreal.MaterialExpressionWorldPosition, -1400, 950)
    local = node(unreal.MaterialExpressionLocalPosition, -1400, 1100)
    clock = node(unreal.MaterialExpressionTime, -1400, 1250)

    base = fx('Green to August straw', '''
float d = saturate(Dry + Inst);
float3 c = lerp(Green.rgb, Straw.rgb, d);
c *= lerp(.55, 1., ARM.r);
return c;''', -500, Green=(color, ''), Straw=(dry, ''), Dry=(dryness, ''), Inst=(inst, ''), ARM=(arm, ''))
    LIB.connect_material_property(base, '', MP.MP_BASE_COLOR)
    through = fx('Light through the blades', 'return Base * float3(.85, 1., .45);', -250, Base=(base, ''))
    LIB.connect_material_property(through, '', MP.MP_SUBSURFACE_COLOR)
    LIB.connect_material_property(alpha, 'R', MP.MP_OPACITY_MASK)
    LIB.connect_material_property(normal, '', MP.MP_NORMAL)
    rough = fx('Roughness', 'return lerp(.55, .9, ARM.g);', 0, out=CT.CMOT_FLOAT1, ARM=(arm, ''))
    LIB.connect_material_property(rough, '', MP.MP_ROUGHNESS)
    ao = fx('Occlusion', 'return ARM.r;', 250, out=CT.CMOT_FLOAT1, ARM=(arm, ''))
    LIB.connect_material_property(ao, '', MP.MP_AMBIENT_OCCLUSION)
    wind = fx('Breeze, stronger toward the tips', '''
float3 p = World * .01;
float gust = sin(dot(p.xy, float2(.31, -.13)) - T * 1.5) + .5 * sin(dot(p.xy, float2(-.17, .29)) * 1.7 - T * 2.2);
float flutter = sin(dot(p, float3(4.1, 3.7, 2.3)) - T * 5.1);
float bend = saturate(Local.z / 60.);
bend *= bend;
return float3(gust * 5. + flutter * .9, gust * 2.2 + flutter * .8, -abs(gust) * 1.2) * bend;''', 500,
               World=(pos, ''), Local=(local, ''), T=(clock, ''))
    LIB.connect_material_property(wind, '', MP.MP_WORLD_POSITION_OFFSET)
    LIB.recompile_material(m)
    ASSETS.save_loaded_asset(m, False)
    log('master ' + MASTER)
    return m


def texture(path, folder, kind):
    name = os.path.splitext(os.path.basename(path))[0]
    asset = folder + '/' + name
    if not ASSETS.does_asset_exist(asset):
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', path)
        task.set_editor_property('destination_path', folder)
        task.set_editor_property('automated', True)
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('save', True)
        TOOLS.import_asset_tasks([task])
    t = ASSETS.load_asset(asset)
    if kind == 'normal':
        t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('srgb', False)
    elif kind in ('alpha', 'masks'):
        t.set_editor_property('compression_settings',
                              unreal.TextureCompressionSettings.TC_GRAYSCALE if kind == 'alpha'
                              else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property('srgb', False)
    ASSETS.save_loaded_asset(t, False)
    return t


def plant(name, parent):
    folder = DST + '/' + name
    src = SRC + '/' + name
    tdir = src + '/textures/'
    before = set(ASSETS.list_assets(folder, recursive=True, include_folder=False)) if ASSETS.does_directory_exist(folder) else set()
    if not any(p.endswith('_MI') or '/SM_' in p for p in before) and not RELINK:
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', src + '/' + name + '.gltf')
        task.set_editor_property('destination_path', folder + '/Import')
        task.set_editor_property('automated', True)
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('save', True)
        TOOLS.import_asset_tasks([task])
    color = texture(tdir + name + '_diff_2k.jpg', folder + '/Textures', 'color')
    dry_path = tdir + name + '_dry_diff_2k.jpg'
    dry = texture(dry_path, folder + '/Textures', 'color') if os.path.exists(dry_path) else color
    alpha_path = tdir + name + '_alpha_2k.png'
    if not os.path.exists(alpha_path):
        alpha_path = tdir + name + '_alpha_2k.jpg'
    alpha = texture(alpha_path, folder + '/Textures', 'alpha')
    normal = texture(tdir + name + '_nor_dx_2k.jpg', folder + '/Textures', 'normal')
    arm = texture(tdir + name + '_arm_2k.jpg', folder + '/Textures', 'masks')
    mi_path = folder + '/' + name + '_MI'
    if ASSETS.does_asset_exist(mi_path):
        mi = ASSETS.load_asset(mi_path)
    else:
        mi = TOOLS.create_asset(name + '_MI', folder, unreal.MaterialInstanceConstant,
                                unreal.MaterialInstanceConstantFactoryNew())
    LIB.set_material_instance_parent(mi, parent)
    for p, t in (('Color', color), ('DryColor', dry), ('Alpha', alpha), ('Normal', normal), ('ARM', arm)):
        LIB.set_material_instance_texture_parameter_value(mi, p, t)
    ASSETS.save_loaded_asset(mi, False)
    if RELINK:
        log('%s relinked' % name)
        return
    count = 0
    for path in ASSETS.list_assets(folder + '/Import', recursive=True, include_folder=False):
        asset = ASSETS.load_asset(path)
        if not isinstance(asset, unreal.StaticMesh):
            continue
        for i in range(len(asset.get_editor_property('static_materials'))):
            asset.set_material(i, mi)
        options = unreal.StaticMeshReductionOptions()
        options.set_editor_property('auto_compute_lod_screen_size', False)
        settings = []
        for keep, screen in ((1., 1.), (.4, .22), (.12, .07)):
            s = unreal.StaticMeshReductionSettings()
            s.set_editor_property('percent_triangles', keep)
            s.set_editor_property('screen_size', screen)
            settings.append(s)
        options.set_editor_property('reduction_settings', settings)
        MESHES.set_lods(asset, options)
        ASSETS.save_loaded_asset(asset, False)
        count += 1
        log('%s %s %d LODs' % (name, asset.get_name(), MESHES.get_lod_count(asset)))
    log('%s meshes=%d' % (name, count))


parent = master()
for name in PLANTS:
    plant(name, parent)
log('DONE')
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
