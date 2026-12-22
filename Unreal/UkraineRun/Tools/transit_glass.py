"""M_TransitGlass: the windows of the buses and trams.

Translucent and lit in the forward pass so the sky and the street reflect
in it while the seats and poles show through. Vertex colour is the tint,
vertex alpha the opacity; the runtime Albedo texture (ue_glass.png) is the
dust and rain grime, which also makes the glass less clear and less glossy.
Delete the asset and run again to rebuild it.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
WHITE = unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture')
PATH = '/Game/Dnipro/M_TransitGlass'


def connect(src, dst, pin, out=''):
    if not LIB.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError('pin ' + pin)


def build():
    if ASSETS.does_asset_exist(PATH):
        unreal.log('Keeping ' + PATH)
        return
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_TransitGlass', '/Game/Dnipro', unreal.Material,
                                                                unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    def node(cls, x, y, **props):
        n = LIB.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def fx(label, code, y, scalar=False, **src):
        pins = []
        for k in src:
            pin = unreal.CustomInput()
            pin.set_editor_property('input_name', k)
            pins.append(pin)
        n = node(unreal.MaterialExpressionCustom, -500, y, inputs=pins, description=label, code=code,
                 output_type=CT.CMOT_FLOAT1 if scalar else CT.CMOT_FLOAT3)
        for k, o in src.items():
            if isinstance(o, tuple):
                connect(o[0], n, k, o[1])
            else:
                connect(o, n, k)
        return n

    tex = node(unreal.MaterialExpressionTextureSampleParameter2D, -1500, -300, texture=WHITE, parameter_name='Albedo')
    tint = node(unreal.MaterialExpressionVertexColor, -1500, 0)
    color = fx('Tinted glass, dusty at the edges', 'return lerp(Tint, float3(.30,.28,.25), saturate(Dirt.r*1.3));',
               -300, Tint=tint, Dirt=tex)
    LIB.connect_material_property(color, '', MP.MP_BASE_COLOR)
    alpha = fx('Clear glass, frosted by dirt', 'return saturate(A + Dirt.r*.75);', -120, True, A=(tint, 'A'), Dirt=tex)
    LIB.connect_material_property(alpha, '', MP.MP_OPACITY)
    rough = fx('Polished glass, matt dust', 'return lerp(.03, .55, saturate(Dirt.r*1.4));', 60, True, Dirt=tex)
    LIB.connect_material_property(rough, '', MP.MP_ROUGHNESS)
    LIB.connect_material_property(node(unreal.MaterialExpressionConstant, -500, 220, r=.6), '', MP.MP_SPECULAR)
    LIB.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, False):
        raise RuntimeError(PATH)
    unreal.log('DNIPRO_GLASS_OK')


unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
build()
