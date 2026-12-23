"""M_Tread: rubber that a sliding tyre leaves on the road (UArcadeFX::TyreSmoke).

A thin translucent strip lying on the asphalt. The vertex alpha says how much
rubber there is; UV runs across the tyre (0..1) and along the road in metres.
Created only if missing; delete it to rebuild.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
MP = unreal.MaterialProperty
PATH, NAME = '/Game/Dnipro', 'M_Tread'

# Darker toward the shoulders of the tyre, broken by the grain of the road.
RUBBER = '''
float x=saturate(Strip.x),edge=smoothstep(0.,.12,x)*smoothstep(0.,.12,1.-x);
float2 c=Here.xy*.55; float2 i=floor(c),f=frac(c); f=f*f*(3.-2.*f);
#define HT(p) frac(sin(dot(p,float2(127.1,311.7)))*43758.5453)
float n=lerp(lerp(HT(i),HT(i+float2(1,0)),f.x),lerp(HT(i+float2(0,1)),HT(i+float2(1,1)),f.x),f.y);
float ribs=.72+.28*cos(x*25.13);
return saturate(Amount*edge*ribs*(.55+.75*n));
'''

if ASSETS.does_asset_exist(PATH + '/' + NAME):
    unreal.log('Keeping ' + NAME)
else:
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('two_sided', True)
    mat.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE)

    def node(kind, x, y, **settings):
        obj = LIB.create_material_expression(mat, kind, x, y)
        for key, value in settings.items():
            obj.set_editor_property(key, value)
        return obj

    pins = []
    for key in ('Strip', 'Here', 'Amount'):
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', key)
        pins.append(pin)
    rubber = node(unreal.MaterialExpressionCustom, -400, 200, inputs=pins, code=RUBBER,
                  description='Rubber', output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    sources = {'Strip': (node(unreal.MaterialExpressionTextureCoordinate, -900, 100), ''),
               'Here': (node(unreal.MaterialExpressionWorldPosition, -900, 250), ''),
               'Amount': (node(unreal.MaterialExpressionVertexColor, -900, 400), 'A')}
    for key, (src, out) in sources.items():
        if not LIB.connect_material_expressions(src, out, rubber, key):
            raise RuntimeError(key)
    colour = node(unreal.MaterialExpressionConstant3Vector, -400, -100,
                  constant=unreal.LinearColor(.012, .012, .013, 1.))
    rough = node(unreal.MaterialExpressionConstant, -400, 60, r=.62)
    for src, prop in ((colour, MP.MP_BASE_COLOR), (rough, MP.MP_ROUGHNESS), (rubber, MP.MP_OPACITY)):
        if not LIB.connect_material_property(src, '', prop):
            raise RuntimeError(str(prop))
    LIB.recompile_material(mat)
    if not ASSETS.save_loaded_asset(mat, False):
        raise RuntimeError(NAME)
    unreal.log('Saved ' + NAME)
unreal.log('DNIPRO_TREAD_OK')
