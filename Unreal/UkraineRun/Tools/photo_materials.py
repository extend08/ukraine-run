"""Create the courtyard, car, window and wardrobe parent materials for 0.3."""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
WHITE = unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture')


def connect(src, target, pin, output=''):
    if not LIB.connect_material_expressions(src, output, target, pin):
        raise RuntimeError('Material pin failed ' + pin)


def parent(name):
    path = '/Game/Dnipro'
    if ASSETS.does_asset_exist(path + '/' + name):
        return
    graph = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, path, unreal.Material, unreal.MaterialFactoryNew())
    graph.set_editor_property('two_sided', True)
    graph.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    def node(cls, x, y, **props):
        obj = LIB.create_material_expression(graph, cls, x, y)
        for prop, value in props.items():
            obj.set_editor_property(prop, value)
        return obj

    def fx(label, code, y, scalar=False, **sources):
        pins = []
        for key in sources:
            pin = unreal.CustomInput()
            pin.set_editor_property('input_name', key)
            pins.append(pin)
        n = node(unreal.MaterialExpressionCustom, -500, y, inputs=pins, description=label,
                 code=code, output_type=CT.CMOT_FLOAT1 if scalar else CT.CMOT_FLOAT3)
        for key, obj in sources.items():
            if isinstance(obj, tuple):
                connect(obj[0], n, key, obj[1])
            else:
                connect(obj, n, key)
        return n

    def texture(label, y):
        return node(unreal.MaterialExpressionTextureSampleParameter2D, -1600, y,
                    texture=WHITE, parameter_name=label)

    sample = texture('Albedo', -570)
    tint = node(unreal.MaterialExpressionVertexColor, -1600, -200)
    base = node(unreal.MaterialExpressionMultiply, -1120, -400)
    connect(sample, base, 'A')
    connect(tint, base, 'B')
    outputs = {MP.MP_BASE_COLOR:base}
    if name in ('M_Lacquer','M_WindowPane','M_Textile'):
        edge = node(unreal.MaterialExpressionFresnel, -1040, 220, exponent=3.1,
                    base_reflect_fraction=0.035)

    if name == 'M_Lacquer':
        alpha = (tint,'A')
        outputs[MP.MP_ROUGHNESS] = fx('Clearcoat and sidewall wear',
            'return clamp(Ra, .095, .93);', -100, True, Ra=alpha)
        outputs[MP.MP_METALLIC] = fx('Metal trim and body finish', '''
return .69*(1.-smoothstep(.022,.052,abs(Ra-.19)))+.15*(1.-smoothstep(.27,.54,Ra));
''', 110, True, Ra=alpha)
        outputs[MP.MP_SPECULAR] = fx('Glass F0',
            'return .48+.18*(1.-smoothstep(.09,.15,Ra));', 325, True, Ra=alpha)
        outputs[MP.MP_BASE_COLOR] = fx('Grazing skylight', '''
float glass=1.-smoothstep(.105,.164,Ra);
float tint=(.053+.3*Edge)*glass;
return Paint*(1.-.16*glass) + tint*float3(.15,.24,.35);
''', -435, Ra=alpha, Edge=edge, Paint=base)
    elif name == 'M_Textile':
        outputs[MP.MP_BASE_COLOR] = fx('Soft diffuse fabric', '''
return ColorIn * (.97+.18*Edge) + float3(.013,.012,.011)*Edge;
''', -470, ColorIn=base, Edge=edge)
        outputs[MP.MP_ROUGHNESS] = node(unreal.MaterialExpressionConstant, -420, -135, r=.83)
        outputs[MP.MP_SPECULAR] = node(unreal.MaterialExpressionConstant, -410, 150, r=.22)
    elif name == 'M_Scanned':
        # Runtime Albedo, SurveyNormal and Channels use the same sRGB decoder.
        # Undo the transfer on the two data textures before normalizing.
        normal = texture('SurveyNormal', 170)
        arm = texture('Channels', 590)
        outputs[MP.MP_NORMAL] = fx('DirectX tangent detail', '''
float3 m = max(Detail,0.);
float3 unit = lerp(12.92*m, 1.055*pow(max(m,1e-7),1./2.4)-.055,step(.0031308,m));
float3 n = unit*2.-1.;
return normalize(float3(n.xy*.72,max(n.z,.28)));
''', 40, Detail=normal)
        outputs[MP.MP_ROUGHNESS] = fx('Scanned roughness',
            'return clamp(1.055*pow(max(DataIn.g,1e-7),1./2.4)-.055,.245,.96);',
            240, True, DataIn=arm)
        outputs[MP.MP_AMBIENT_OCCLUSION] = fx('Crevices',
            'return .24+.76*sqrt(saturate(DataIn.r));', 434, True, DataIn=arm)
        outputs[MP.MP_METALLIC] = fx('Bare metal',
            'return .74*sqrt(saturate(DataIn.b));', 650, True, DataIn=arm)
    elif name == 'M_WindowPane':
        uv = node(unreal.MaterialExpressionTextureCoordinate, -1580, 25)
        eye = node(unreal.MaterialExpressionCameraVectorWS, -1580, 270)
        pos = node(unreal.MaterialExpressionWorldPosition,-1580,480)
        frame = fx('Separate frames from the glass atlas', '''
float2 p=frac(MapUV*4.);
float4 rim=float4(p,1.-p);
float inside=smoothstep(.022,.055,min(min(rim.x,rim.y),min(rim.z,rim.w)));
return inside*(1.-smoothstep(.35,.58,dot(Tone,float3(.22,.71,.07))));
''', 662, True, MapUV=uv, Tone=sample)
        outputs[MP.MP_ROUGHNESS] = fx('Glass with painted mullions',
            'return lerp(.61,.134,Glass);', 220, True, Glass=frame)
        outputs[MP.MP_SPECULAR] = fx('Window reflections',
            'return lerp(.3,.74,Glass);', 455, True, Glass=frame)
        outputs[MP.MP_BASE_COLOR] = fx('Different interiors with a moving horizon', '''
float2 p=frac(MapUV*4.);
float3 bay=floor(float3(Here.xy*.0022,Here.z*.00342)+.021);
float seed=frac(sin(dot(bay,float3(17.271,61.812,22.135)))*3786.41);
float3 interior=ColorIn*lerp(float3(.51,.49,.43),float3(.89,.91,.99),seed);
float slats=sin((p.x+EyeDir.y*.027)*93.)*.034;
float horizon=smoothstep(-.23,.48,-EyeDir.z);
float3 sky=lerp(float3(.021,.034,.045),float3(.098,.148,.196),horizon);
float gloss=.17+.52*Edge;
float3 pane=lerp(interior*(1.+slats),sky,gloss);
return lerp(ColorIn,pane,Glass);
''', -475, ColorIn=base, Here=pos, MapUV=uv, Edge=edge, EyeDir=eye, Glass=frame)
    else:
        pos=node(unreal.MaterialExpressionWorldPosition,-1400,270)
        outputs[MP.MP_BASE_COLOR]=fx('Water marks and dust at the base of a wall', '''
float u=(Here.x+Here.y)*.074;
float z=Here.z;
float drip=sin(u+.13*sin(z*.029))*.5+sin(2.1*u)*.23+sin(u*.31)*.36;
float age=saturate(.43+.27*drip+.23*sin(z*.023+u*.18));
float ground=1.-smoothstep(0.,124.+age*52.,z);
// Rain streaks in metres: narrow dark columns run down from the eaves and
// from every slab edge, fading and returning at irregular heights.
float m=(Here.x+Here.y)*.01, h=z*.01;
float col=sin(m*2.9+2.3*sin(m*.61))*.55+sin(m*7.3+1.7+sin(m*1.9))*.3+sin(m*.83+2.1)*.35;
float streak=smoothstep(.3,.95,col)*(.55+.45*sin(h*.19+m*.37));
// Damp and soot blotches a few metres across, and lighter patched brick.
float b=sin(m*.41+h*.23)*sin(m*.17-h*.31+1.3)+.5*sin(m*1.13+h*.7);
float blotch=smoothstep(.2,1.,b);
float patch=smoothstep(.82,.97,sin(m*.29+1.1)*sin(h*.37+m*.11+.4));
float tone=1.-.12*age-.27*ground-.17*streak-.11*blotch+.07*patch;
float3 grime=float3(tone+.023,tone+.013,tone)-float3(0.,.004,.018)*streak;
return Wall*grime;
''', -380, Here=pos, Wall=base)
        outputs[MP.MP_ROUGHNESS] = node(unreal.MaterialExpressionConstant,-570,80,r=.84)
        outputs[MP.MP_NORMAL]=fx('Worn mineral grain', '''
float h=sqrt(max(dot(Tone,float3(.22,.71,.07)),1e-6));
float2 d=clamp(float2(ddx(h),ddy(h))*1.35,-.16,.16);
return normalize(float3(-d.x,d.y,1.));
''', 275, Tone=sample)

    for prop, expr in outputs.items():
        if not LIB.connect_material_property(expr,'',prop):
            raise RuntimeError('Output failed ' + str(prop))
    LIB.recompile_material(graph)
    if not ASSETS.save_loaded_asset(graph,False):
        raise RuntimeError(name)


unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
for label in ['M_Lacquer','M_WindowPane','M_Textile','M_Scanned','M_RenderedWall']:
    parent(label)
unreal.log('DNIPRO_PHOTO_OK')
