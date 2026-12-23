"""Materials for the nineties: broken asphalt and neglected windows.

M_Asphalt takes the same Albedo, SurveyNormal and Channels maps as M_Scanned
and adds, in world space, potholes with standing water, a network of cracks
and darker repair patches. M_WindowOld is M_WindowPane with grimy glass,
smashed panes and windows boarded up with plywood. Both are created only if
missing; delete them to rebuild.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
CT = unreal.CustomMaterialOutputType
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
WHITE = unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture')

# Shared HLSL. Custom nodes cannot declare functions, so the hash and the
# pothole field are written out as macros on top of each node's code.
HASH = '''
#ifndef DNIPRO_H21
#define DNIPRO_H21
#define H21(p) frac(sin(dot(p,float2(127.1,311.7)))*43758.5453)
#define H22(p) frac(sin(float2(dot(p,float2(127.1,311.7)),dot(p,float2(269.5,183.3))))*43758.5453)
#endif
'''

# Pothole depth 0..1 at world point q (cm). Cells of 3.8 m; about a third
# hold a hole of 25-95 cm with a ragged, noise-bent outline.
POT = HASH + '''
#ifndef DNIPRO_POTHOLE
#define DNIPRO_POTHOLE
#define POTHOLE(q,outv) { \\
  float2 _c=floor((q)/380.); outv=0.; \\
  for(int _j=-1;_j<=1;_j++) for(int _i=-1;_i<=1;_i++){ \\
    float2 _g=_c+float2(_i,_j); float _h=H21(_g); \\
    if(_h<.22){ float2 _o=(H22(_g)*.7+.15)*380.; float2 _d=(q)-(_g*380.+_o); \\
      float _r=25.+70.*H21(_g+17.3); \\
      float _a=atan2(_d.y,_d.x); \\
      float _b=1.+.22*sin(_a*3.+_h*40.)+.12*sin(_a*7.+_h*90.); \\
      float _t=1.-length(_d)/(_r*_b); outv=max(outv,saturate(_t*3.)); } } }
#endif
'''


def connect(src, target, pin, output=''):
    if not LIB.connect_material_expressions(src, output, target, pin):
        raise RuntimeError('Material pin failed ' + pin)


def build(name, body):
    path = '/Game/Dnipro'
    if ASSETS.does_asset_exist(path + '/' + name):
        unreal.log('Keeping ' + name)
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

    def fx(label, code, y, kind=CT.CMOT_FLOAT3, **sources):
        pins = []
        for key in sources:
            pin = unreal.CustomInput()
            pin.set_editor_property('input_name', key)
            pins.append(pin)
        n = node(unreal.MaterialExpressionCustom, -500, y, inputs=pins, description=label,
                 code=code, output_type=kind)
        for key, obj in sources.items():
            if isinstance(obj, tuple):
                connect(obj[0], n, key, obj[1])
            else:
                connect(obj, n, key)
        return n

    def texture(label, y):
        return node(unreal.MaterialExpressionTextureSampleParameter2D, -1600, y,
                    texture=WHITE, parameter_name=label)

    outputs = body(graph, node, fx, texture)
    for prop, expr in outputs.items():
        if not LIB.connect_material_property(expr, '', prop):
            raise RuntimeError('Output failed ' + str(prop))
    LIB.recompile_material(graph)
    if not ASSETS.save_loaded_asset(graph, False):
        raise RuntimeError(name)
    unreal.log('Saved ' + name)


NOISE = HASH + '''
#ifndef DNIPRO_VNOISE
#define DNIPRO_VNOISE
#define VNOISE(pp,outv) { float2 _p=(pp); float2 _i=floor(_p); float2 _f=frac(_p); \\
  float2 _u=_f*_f*(3.-2.*_f); \\
  outv=lerp(lerp(H21(_i),H21(_i+float2(1,0)),_u.x),lerp(H21(_i+float2(0,1)),H21(_i+float2(1,1)),_u.x),_u.y); }
#endif
'''

# Damage field shared by colour, roughness and normal:
# x pothole depth, y sealed crack, z repair patch, w alligator cracking.
DAMAGE = POT + NOISE + '''
float2 q=Here.xy;
float pot; POTHOLE(q,pot);
float wx,wy; VNOISE(q/900.,wx); VNOISE(q/900.+17.,wy);
float j1,j2; VNOISE(q/45.,j1); VNOISE(q/45.+7.,j2);
float2 w=q+float2(wx,wy)*600.+float2(j1,j2)*38.;
float n1,n2,n3; VNOISE(w/420.,n1); VNOISE(w/160.+5.,n2); VNOISE(q/2600.+9.,n3);
// Long meandering cracks run along the zero lines of smooth noise. Dividing by
// the slope turns the noise into a distance in centimetres, so a crack stays
// hair-thin to a finger wide instead of swelling where the noise is flat.
float gate; VNOISE(q/230.+31.,gate);
float ax,ay,bx,by; VNOISE((w+float2(8.,0.))/420.,ax); VNOISE((w+float2(0.,8.))/420.,ay);
VNOISE((w+float2(5.,0.))/160.+5.,bx); VNOISE((w+float2(0.,5.))/160.+5.,by);
float s1=length(float2(ax,ay)-n1),s2=length(float2(bx,by)-n2);
float d1=abs(n1-.5)*8./max(s1,.004);
float d2=abs(n2-.5)*5./max(s2,.006);
float rag; VNOISE(q/5.+3.,rag); rag=(rag-.5)*1.5;
float open=smoothstep(.44,.72,gate);
float crack=(1.-smoothstep(.1+.6*open,.7+1.3*open,d1+rag))*smoothstep(.42,.52,gate)*smoothstep(.005,.011,s1);
crack=max(crack,.8*smoothstep(.008,.016,s2)*(1.-smoothstep(.1+.35*open,.6+.9*open,d2+rag))*smoothstep(.5,.66,n3)*smoothstep(.48,.58,gate));
// Alligator cracking: small Voronoi cells, only in fatigued stretches.
float2 c=floor(q/38.); float2 f=q/38.-c; float best=9., second=9.;
for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
  float2 g=float2(i,j); float2 o=H22(c+g); float d=length(g+o-f);
  if(d<best){second=best;best=d;} else if(d<second){second=d;} }
float patchy; VNOISE(q/700.+41.,patchy);
float fatigue=smoothstep(.72,.8,n3)*smoothstep(.55,.7,patchy)*(1.-smoothstep(.03,.06,second-best));
// Patches of newer, darker asphalt cut square into the old surface.
float2 pc=floor(q/650.); float2 pf=frac(q/650.);
float2 lo=H22(pc)*.45+.05; float2 hi=lo+.18+.35*H22(pc+9.);
float patch=(H21(pc+3.1)<.34)?(step(lo.x,pf.x)*step(pf.x,hi.x)*step(lo.y,pf.y)*step(pf.y,hi.y)):0.;
return float4(pot,crack,patch,fatigue);
'''


def asphalt(graph, node, fx, texture):
    # World-space normal output: the scan detail is brought to world space
    # with the vertex tangent frame, then holes and cracks bend it.
    graph.set_editor_property('tangent_space_normal', False)
    sample = texture('Albedo', -700)
    tint = node(unreal.MaterialExpressionVertexColor, -1600, -330)
    normal = texture('SurveyNormal', 120)
    arm = texture('Channels', 520)
    pos = node(unreal.MaterialExpressionWorldPosition, -1600, 900)
    damage = fx('Potholes, cracks, patches, fatigue', DAMAGE, 900, CT.CMOT_FLOAT4, Here=pos)
    base = fx('Old asphalt', NOISE + '''
float3 col=Tex*Tint;
// Old asphalt of 2010: grey-brown binder, dusty, stone barely showing.
float lum=dot(col,float3(.3,.59,.11));
col=lerp(col,float3(.25,.24,.225)*(.8+.6*lum),.4);
col*=lerp(1.,.6,Damage.z);
col=lerp(col,col*.38,Damage.y);
col=lerp(col,col*.8,Damage.w);
// Inside a hole: loose grit and dust, a darker crumbled rim.
float pot=Damage.x;
float g1,g2,g3; VNOISE(Here.xy/1.9,g1); VNOISE(Here.xy/6.3+3.,g2); VNOISE(Here.xy/31.+9.,g3);
float3 grit=float3(.125,.115,.1)*(.55+.55*g1+.35*g2)*lerp(.8,1.25,g3);
col=lerp(col,col*.7,smoothstep(.0,.15,pot)*(1.-smoothstep(.15,.4,pot)));
col=lerp(col,grit,smoothstep(.2,.45,pot));
return col;
''', -560, Tex=sample, Tint=tint, Damage=damage, Here=pos)
    rough = fx('Asphalt roughness', '''
float r=clamp(1.055*pow(max(Arm.g,1e-7),1./2.4)-.055,.55,.97);
r=lerp(r,.72,Damage.y);
return lerp(r,.95,saturate(Damage.x*2.));
''', 260, CT.CMOT_FLOAT1, Arm=arm, Damage=damage)
    occlusion = fx('Crevices and holes',
        'return (.3+.7*sqrt(saturate(Arm.r)))*(1.-.35*Damage.y)*(1.-.25*Damage.w)*(1.-.3*smoothstep(.0,.3,Damage.x));',
        420, CT.CMOT_FLOAT1, Arm=arm, Damage=damage)
    world_normal = fx('Detail and pothole rims in world space', POT + '''
float3 m=max(Detail,0.);
float3 unit=lerp(12.92*m,1.055*pow(max(m,1e-7),1./2.4)-.055,step(.0031308,m));
float3 n=unit*2.-1.;
n=normalize(float3(n.xy*.8,max(n.z,.28)));
float3 w=normalize(mul(n,(float3x3)Parameters.TangentToWorld));
// Wall slope of the hole from the depth field, sampled 5 cm apart.
float a,b,c0; float2 q=Here.xy; POTHOLE(q,c0); POTHOLE(q+float2(5.,0.),a); POTHOLE(q+float2(0.,5.),b);
float2 slope=float2(a-c0,b-c0)*1.6;
return normalize(w+float3(-slope,0.));
''', 120, Detail=normal, Here=pos)
    return {MP.MP_BASE_COLOR: base, MP.MP_ROUGHNESS: rough,
            MP.MP_AMBIENT_OCCLUSION: occlusion, MP.MP_NORMAL: world_normal}


def window(graph, node, fx, texture):
    sample = texture('Albedo', -570)
    tint = node(unreal.MaterialExpressionVertexColor, -1600, -200)
    base0 = node(unreal.MaterialExpressionMultiply, -1120, -400)
    connect(sample, base0, 'A')
    connect(tint, base0, 'B')
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1580, 25)
    eye = node(unreal.MaterialExpressionCameraVectorWS, -1580, 270)
    pos = node(unreal.MaterialExpressionWorldPosition, -1580, 480)
    edge = node(unreal.MaterialExpressionFresnel, -1040, 220, exponent=3.1, base_reflect_fraction=0.035)
    # State per window: x glass mask, y smashed, z boarded, w grime.
    state = fx('Which panes are glass, smashed, boarded or filthy', HASH + '''
float2 p=frac(MapUV*4.);
float4 rim=float4(p,1.-p);
float inside=smoothstep(.022,.055,min(min(rim.x,rim.y),min(rim.z,rim.w)));
float glass=inside*(1.-smoothstep(.35,.58,dot(Tone,float3(.22,.71,.07))));
float3 bay=floor(float3(Here.xy*.0022,Here.z*.00342)+.021);
float s=frac(sin(dot(bay,float3(41.7,12.9,77.3)))*5137.9);
float ground=1.-smoothstep(380.,700.,Here.z);
// Lived-in blocks around 2010: a rare broken pane, the odd boarded
// basement or ground-floor window.
float boarded=step(1.-(.004+.025*ground),s);
float smashed=step(s,.008+.012*ground)*(1.-boarded);
float grime=.35+.65*frac(s*13.7);
return float4(glass,smashed,boarded,grime);
''', 660, CT.CMOT_FLOAT4, MapUV=uv, Tone=sample, Here=pos)
    base = fx('Interiors, cracks and plywood', HASH + '''
float2 p=frac(MapUV*4.);
float glass=State.x, smashed=State.y, boarded=State.z, grime=State.w;
float3 bay=floor(float3(Here.xy*.0022,Here.z*.00342)+.021);
float seed=frac(sin(dot(bay,float3(17.271,61.812,22.135)))*3786.41);
// Dim rooms behind net curtains; a few bare bulbs.
float3 interior=ColorIn*lerp(float3(.22,.21,.19),float3(.55,.52,.44),seed);
float horizon=smoothstep(-.23,.48,-EyeDir.z);
float3 sky=lerp(float3(.03,.035,.037),float3(.11,.12,.125),horizon);
float gloss=(.1+.4*Edge)*(1.-.6*grime);
float3 pane=lerp(interior,sky,gloss);
pane=lerp(pane,pane*.72+float3(.045,.042,.035),grime*.6);
// Smashed: a dark hole with jagged shards and radial cracks around it.
float2 hit=float2(.3,.3)+.4*float2(frac(seed*7.3),frac(seed*3.1));
float2 d=p-hit; float a=atan2(d.y,d.x); float r=length(d);
float rays=pow(abs(sin(a*7.+seed*20.)),40.)*(1.-smoothstep(.05,.5,r));
float hole=1.-smoothstep(.07,.16+.06*sin(a*5.+seed*9.),r);
float3 broken=lerp(pane,float3(.6,.62,.6),rays*.7);
broken=lerp(broken,float3(.012,.011,.01),hole);
pane=lerp(pane,broken,smashed);
// Plywood nailed over the frame, grey with weather and rain streaks.
float plank=frac(p.y*4.+.37*seed);
float3 ply=float3(.36,.3,.22)*(.85+.15*sin(p.x*90.+seed*40.))*(.8+.2*smoothstep(.0,.05,plank));
ply*=.75+.25*smoothstep(1.,.2,p.y);
float3 result=lerp(ColorIn,pane,glass);
return lerp(result,ply,boarded*step(.02,min(min(p.x,p.y),min(1.-p.x,1.-p.y))));
''', -475, ColorIn=base0, Here=pos, MapUV=uv, Edge=edge, EyeDir=eye, State=state)
    rough = fx('Glass, shards and wood', '''
float g=State.x*(1.-State.z);
float r=lerp(.62,.12+.45*State.w,g);
r=lerp(r,.85,State.y*g*.6);
return lerp(r,.82,State.z);
''', 220, CT.CMOT_FLOAT1, State=state)
    spec = fx('Reflectance',
        'return lerp(.3,lerp(.7,.35,State.y),State.x*(1.-State.z));', 455, CT.CMOT_FLOAT1, State=state)
    return {MP.MP_BASE_COLOR: base, MP.MP_ROUGHNESS: rough, MP.MP_SPECULAR: spec}


unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
build('M_Asphalt', asphalt)
build('M_WindowOld', window)
unreal.log('DNIPRO_NINETIES_MAT_OK')
