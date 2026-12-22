"""Create /Game/Dnipro/M_River with UnrealEditor-Cmd -run=pythonscript.

The opaque lake shares the dkwater Albedo parameter used by ADniproDistrict.
The normal is computed in world space so the survey tiles and the generated
far bank agree, including along UV seams. No displacement at the beach or pier.
"""

import unreal


FOLDER = "/Game/Dnipro"
NAME = "M_River"
PATH = f"{FOLDER}/{NAME}"
WHITE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"


# Analytic slopes avoid extra texture lookups. Intersect two gentle swells
# with wind-driven ripples, and fade out shorter wavelengths at a distance.
NORMAL = r"""
float2 p = LakePosition.xy * 0.01;
float d = length(LakeEye - LakePosition) * 0.01;
float t = LakeSeconds;
float fine = 1.0 - smoothstep(8.0, 32.0, d);
float medium = 1.0 - smoothstep(23.0, 97.0, d);
float broad = 1.0 - 0.86 * smoothstep(58.0, 240.0, d);
float2 wind = float2(0.84, 0.54259);
float2 q = float2(dot(p, wind), dot(p, float2(-wind.y, wind.x)));

// Slowly drifting, irregular patches of smooth and choppy water.
float2 lattice = q * float2(0.41, 0.27) - float2(0.146, 0.034) * t;
float2 cell = floor(lattice);
float2 blend = frac(lattice);
blend = blend * blend * (3.0 - 2.0 * blend);
float4 seed = (cell.x + float4(0,1,0,1)) * 0.1031
            + (cell.y + float4(0,0,1,1)) * 0.11369;
float4 h = frac(seed);
h = frac((h + 17.13) * h * (h + 11.37));
float2 rows = lerp(h.xz, h.yw, blend.x);
float gust = lerp(rows.x, rows.y, blend.y);

float swellA = dot(q, float2(2.54, 0.94)) - 1.92*t + 2.3*gust;
float swellB = dot(q, float2(4.73,-2.51)) - 2.88*t + 0.75*sin(swellA);
float2 slope = float2(0.036,0.013) * cos(swellA)
             + float2(0.029,-0.016) * cos(swellB);
float2 w = q + float2(0.067*sin(swellB), 0.082*cos(swellA));
float a = dot(w, float2(12.7, 3.67)) - 5.04*t;
float b = dot(w, float2(18.9,-7.52)) - 6.26*t + 1.51*gust;
float c = dot(w, float2(-8.6,15.38)) + 4.65*t;
float2 chop = float2(0.052,0.015)*sin(a) + float2(0.038,-0.015)*sin(b)
            + float2(-0.017,0.031)*cos(c);
float2 capillary = float2(0.027,0.011)*cos(dot(w,float2(43.2,17.6)) - 9.16*t + sin(b))
                 + float2(0.014,-0.018)*sin(dot(w,float2(37.3,-46.1)) - 11.45*t + cos(c));
slope = slope*broad + (medium*chop + fine*capillary)*(0.51 + 0.88*gust);
float2 gradient = wind*slope.x + float2(-wind.y,wind.x)*slope.y;
return normalize(float3(-gradient, 1.0));
"""


# The lit material supplies the sun glints and real screen-space reflections.
# A muted grazing tint gives continuity where the reflected sky is off screen.
COLOUR = r"""
float2 p = LakePosition.xy * 0.01;
float bank = 0.5 + 0.28*sin(dot(p, float2(0.209,0.122)))
                 + 0.22*cos(dot(p, float2(-0.112,0.302)) + LakeSeconds*0.097);
float3 scatter = lerp(float3(0.012,0.054,0.076), float3(0.032,0.122,0.106), bank);
float3 source = clamp(LakeAlbedo.rgb / float3(0.049,0.268,0.290), 0.68, 1.32);
scatter *= lerp(float3(1.0,1.0,1.0), source, 0.31);
float ndv = saturate(dot(LakeWaves, LakeSight));
float fresnel = 0.0204 + 0.9796 * pow(1.0 - ndv, 5.0);
float reflectedZ = saturate(reflect(-LakeSight, LakeWaves).z);
float3 sky = lerp(float3(0.142,0.211,0.265), float3(0.045,0.107,0.195),
                  smoothstep(0.015, 0.49, reflectedZ));
return lerp(scatter, sky, 0.66*fresnel);
"""


ROUGHNESS = r"""
float slope = saturate(length(LakeWaves.xy)*6.0);
float distanceM = length(LakeEye - LakePosition)*0.01;
return 0.132 + 0.077*slope + 0.066*smoothstep(19.0, 111.0, distanceM);
"""


def water_material():
    unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    lib = unreal.MaterialEditingLibrary
    prop = unreal.MaterialProperty
    output = unreal.CustomMaterialOutputType

    def require(value, message):
        if not value:
            raise RuntimeError(f"{PATH} {message}")
        return value

    def check(material):
        require(isinstance(material, unreal.Material), "is not a parent material.")
        params = {str(p).lower() for p in lib.get_texture_parameter_names(material)}
        require("albedo" in params, "requires a texture parameter named Albedo.")
        require(not material.get_editor_property("tangent_space_normal"), "needs world normals.")

    if assets.does_asset_exist(PATH):
        check(assets.load_asset(PATH))
        unreal.log(f"DNIPRO_WATER_OK keeping {PATH}")
        return

    white = require(unreal.load_asset(WHITE), "cannot load the default white texture.")
    if not assets.does_directory_exist(FOLDER):
        require(assets.make_directory(FOLDER), "cannot create the parent folder.")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = require(tools.create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew()),
                       "could not be created.")
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("tangent_space_normal", False)

    def node(kind, x, y, **settings):
        obj = require(lib.create_material_expression(material, kind, x, y),
                      f"cannot create {kind.__name__}.")
        for key, value in settings.items():
            obj.set_editor_property(key, value)
        return obj

    def custom(label, code, kind, x, y, **sources):
        inputs = []
        for pin in sources:
            entry = unreal.CustomInput()
            entry.set_editor_property("input_name", pin)
            inputs.append(entry)
        expr = node(unreal.MaterialExpressionCustom, x, y, description=label,
                    output_type=kind, inputs=inputs, code=code.strip())
        for pin, source in sources.items():
            require(lib.connect_material_expressions(source, "", expr, pin),
                    f"cannot connect {pin} on {label}.")
        return expr

    position = node(unreal.MaterialExpressionWorldPosition, -1670, -320)
    eye = node(unreal.MaterialExpressionCameraPositionWS, -1670, 0)
    seconds = node(unreal.MaterialExpressionTime, -1670, 285)
    sight = node(unreal.MaterialExpressionCameraVectorWS, -1130, -610)
    albedo = node(unreal.MaterialExpressionTextureSampleParameter2D, -1130, -995,
                  texture=white, parameter_name="Albedo")
    waves = custom("River - wind and crossing ripples", NORMAL, output.CMOT_FLOAT3,
                   -1060, -245, LakePosition=position, LakeEye=eye, LakeSeconds=seconds)
    colour = custom("River - body and sky", COLOUR, output.CMOT_FLOAT3,
                    -545, -675, LakeAlbedo=albedo, LakeSight=sight, LakeWaves=waves,
                    LakePosition=position, LakeSeconds=seconds)
    roughness = custom("River - wave roughness", ROUGHNESS, output.CMOT_FLOAT1,
                       -500, 100, LakeWaves=waves, LakeEye=eye, LakePosition=position)
    # Default Lit uses F0 = specular * 0.08. Fresh water has F0 close to 0.02.
    specular = node(unreal.MaterialExpressionConstant, -385, -220, r=0.255)
    for expr, pin in ((colour, prop.MP_BASE_COLOR), (waves, prop.MP_NORMAL),
                      (roughness, prop.MP_ROUGHNESS), (specular, prop.MP_SPECULAR)):
        require(lib.connect_material_property(expr, "", pin), f"cannot connect {pin}.")
    lib.recompile_material(material)
    check(material)
    require(assets.save_loaded_asset(material, False), "could not be saved.")
    unreal.log(f"DNIPRO_WATER_OK saved {PATH}")


water_material()
