"""M_Skin: faces of the pedestrians with subsurface scattering.

The face atlas (dr_hairFace) keeps its alpha cut-out like M_Masked. Light
scatters through the skin with a warm, reddish colour; a fine procedural
pore and crease normal breaks up the plastic sheen. Delete the asset and
run again to rebuild it.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
WHITE = unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture')
PATH = '/Game/Dnipro/M_Skin'


def connect(src, dst, pin, out=''):
    if not LIB.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError('pin ' + pin)


def build():
    if ASSETS.does_asset_exist(PATH):
        unreal.log('Keeping ' + PATH)
        return
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_Skin', '/Game/Dnipro', unreal.Material,
                                                                unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property('opacity_mask_clip_value', 0.34)
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_SUBSURFACE)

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

    tex = node(unreal.MaterialExpressionTextureSampleParameter2D, -1500, -400, texture=WHITE, parameter_name='Albedo')
    tint = node(unreal.MaterialExpressionVertexColor, -1500, -100)
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1500, 150)
    base = node(unreal.MaterialExpressionMultiply, -1100, -300)
    connect(tex, base, 'A')
    connect(tint, base, 'B')
    color = fx('Skin tone: a little warmth in the shadows of a worn face', '''
float l=dot(C,float3(.3,.59,.11));
return lerp(C, C*float3(1.04,.97,.94), saturate(1.-l*1.4));
''', -420, C=base)
    LIB.connect_material_property(color, '', MP.MP_BASE_COLOR)
    sss = fx('Blood under the skin', 'return C*float3(.95,.38,.28)+float3(.05,.0,.0);', -220, C=base)
    LIB.connect_material_property(sss, '', MP.MP_SUBSURFACE_COLOR)
    # For the Subsurface model Opacity sets how much light scatters.
    LIB.connect_material_property(node(unreal.MaterialExpressionConstant, -500, -60, r=.72), '', MP.MP_OPACITY)
    LIB.connect_material_property(tex, 'A', MP.MP_OPACITY_MASK)
    rough = fx('Oily T-zone, dry cheeks', '''
float n=frac(sin(dot(floor(UV*900.),float2(12.9898,78.233)))*43758.5453);
return .48+.12*n;
''', 40, True, UV=uv)
    LIB.connect_material_property(rough, '', MP.MP_ROUGHNESS)
    LIB.connect_material_property(node(unreal.MaterialExpressionConstant, -500, 180, r=.34), '', MP.MP_SPECULAR)
    normal = fx('Pores and fine creases', '''
float2 p=UV*1400.;
float2 c=floor(p); float2 f=frac(p)-.5;
float h=frac(sin(dot(c,float2(127.1,311.7)))*43758.5453);
float pore=exp(-dot(f,f)*18.)*(h>.55?1.:0.);
float2 g=-f*pore*1.6;
float crease=sin(UV.y*2600.+sin(UV.x*900.)*2.)*.035;
return normalize(float3(g.x,g.y+crease,1.));
''', 300, UV=uv)
    LIB.connect_material_property(normal, '', MP.MP_NORMAL)
    LIB.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, False):
        raise RuntimeError('save M_Skin')
    unreal.log('DNIPRO_SKIN_OK')


build()
