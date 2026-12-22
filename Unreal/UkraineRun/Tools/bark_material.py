"""M_Bark: tree trunks with the spring lime wash on the lower part.

Vertex colour tints the bark as in M_Base. tools/unreal/whitewash.py paints
the lower trunk a neutral lime and the runtime grove keeps that band near
white, while ordinary bark is tinted towards blue-brown (R well below B).
That difference is the mask: inside it the trunk is a chalky off-white
that keeps a trace of the bark relief. Delete the asset and run again to
rebuild it.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
WHITE = unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture')
PATH = '/Game/Dnipro/M_Bark'


def connect(src, dst, pin, out=''):
    if not LIB.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError('pin ' + pin)


def build():
    if ASSETS.does_asset_exist(PATH):
        unreal.log('Keeping ' + PATH)
        return
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_Bark', '/Game/Dnipro', unreal.Material,
                                                                unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_instanced_static_meshes', True)

    def node(cls, x, y, **props):
        n = LIB.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def fx(label, code, y, out=CT.CMOT_FLOAT3, **src):
        pins = []
        for k in src:
            pin = unreal.CustomInput()
            pin.set_editor_property('input_name', k)
            pins.append(pin)
        n = node(unreal.MaterialExpressionCustom, -500, y, inputs=pins, description=label, code=code,
                 output_type=out)
        for k, o in src.items():
            connect(o, n, k)
        return n

    tex = node(unreal.MaterialExpressionTextureSampleParameter2D, -1500, -300, texture=WHITE, parameter_name='Albedo')
    tint = node(unreal.MaterialExpressionVertexColor, -1500, 0)
    color = fx('Bark or lime wash', '''
float lime=saturate((Tint.r-Tint.b+.06)*14.);
float relief=dot(Tex.rgb,float3(.3,.59,.11));
float3 wash=float3(.87,.87,.84)*(.74+.5*relief)*(.82+.2*Tint.g);
return lerp(Tex.rgb*Tint.rgb,wash,lime);''', -300, Tex=tex, Tint=tint)
    LIB.connect_material_property(color, '', MP.MP_BASE_COLOR)
    rough = fx('Chalk is matt', 'return lerp(.78,.93,saturate((Tint.r-Tint.b+.06)*14.));', 0,
               out=CT.CMOT_FLOAT1, Tint=tint)
    LIB.connect_material_property(rough, '', MP.MP_ROUGHNESS)
    LIB.recompile_material(m)
    ASSETS.save_asset(PATH)
    unreal.log('DNIPRO_BARK_OK')


build()
