"""Create opaque UE materials for vehicle finishes and the pavement."""
import unreal

LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
PROP = unreal.MaterialProperty
TYPE = unreal.CustomMaterialOutputType

RELIEF = """
float3 dx = ddx(Here), dy = ddy(Here);
float3 axis = cross(dx,dy);
float area = max(length(axis),0.00001);
float3 n = axis / area;
n = dot(n,EyeDir) < 0 ? -n:n;
float light = sqrt(max(dot(Finish,float3(.24,.62,.14)),0.0001));
float3 u = cross(dy,n), v = cross(n,dx);
float3 slope = (u*ddx(light) + v*ddy(light))*sign(dot(dx,u))/area;
float fade = 1.-smoothstep(4.,20.,area);
return normalize(n-slope*(.69*fade/(1.+length(slope))));
"""


def make(name, car):
    path='/Game/Dnipro'
    if ASSETS.does_asset_exist(path+'/'+name):
        return
    graph=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,path,unreal.Material,unreal.MaterialFactoryNew())
    graph.set_editor_property('two_sided',True)
    graph.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    graph.set_editor_property('tangent_space_normal',car)

    def node(kind,x,y,**settings):
        obj=LIB.create_material_expression(graph,kind,x,y)
        for k,v in settings.items(): obj.set_editor_property(k,v)
        return obj

    def shader(label,code,output,y,**args):
        pins=[]
        for key in args:
            slot=unreal.CustomInput()
            slot.set_editor_property('input_name',key)
            pins.append(slot)
        expr=node(unreal.MaterialExpressionCustom,-430,y,description=label,output_type=output,inputs=pins,code=code)
        for pin,obj in args.items():
            if not LIB.connect_material_expressions(obj,'',expr,pin): raise RuntimeError(pin)
        return expr

    uv=node(unreal.MaterialExpressionTextureSampleParameter2D,-1280,-370,parameter_name='Albedo',
            texture=unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture'))
    tint=node(unreal.MaterialExpressionVertexColor,-1280,-10)
    base=node(unreal.MaterialExpressionMultiply,-830,-210)
    LIB.connect_material_expressions(uv,'',base,'A')
    LIB.connect_material_expressions(tint,'',base,'B')
    outputs={PROP.MP_BASE_COLOR:base}
    if car:
        # Vertex colour identifies tyres, metal trim and lacquer. Damaged areas
        # become rougher as the simulation darkens and desaturates the paint.
        outputs[PROP.MP_ROUGHNESS]=shader('Paint and rubber',
            'float Y=dot(Tone,float3(.3,.6,.1)); return lerp(.78,.255,smoothstep(.025,.105,Y));',
            TYPE.CMOT_FLOAT1,10,Tone=tint)
        outputs[PROP.MP_METALLIC]=shader('Chrome trim',
            'return .18+.47*(1.-smoothstep(.012,.055,abs(Tone.g-.36)))*(1.-smoothstep(.01,.045,abs(Tone.g-Tone.r)));',
            TYPE.CMOT_FLOAT1,250,Tone=tint)
    else:
        pos=node(unreal.MaterialExpressionWorldPosition,-1210,330)
        view=node(unreal.MaterialExpressionCameraVectorWS,-1210,580)
        outputs[PROP.MP_NORMAL]=shader('Stone and asphalt relief',RELIEF,TYPE.CMOT_FLOAT3,260,Finish=base,Here=pos,EyeDir=view)
        outputs[PROP.MP_ROUGHNESS]=shader('Mineral roughness',
            'return .52+.31*saturate(dot(MapColor,float3(.47,.91,.19)));',TYPE.CMOT_FLOAT1,25,MapColor=base)
    for output,expr in outputs.items():
        if not LIB.connect_material_property(expr,'',output): raise RuntimeError(str(output))
    LIB.recompile_material(graph)
    if not ASSETS.save_loaded_asset(graph,False): raise RuntimeError(name)


make('M_Paint',True)
make('M_Grain',False)
unreal.log('DNIPRO_FINISH_OK')
