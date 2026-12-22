"""Bootstrap UkraineRun in UnrealEditor-Cmd using -run=pythonscript -script=...

The game module supplies the city, vehicles and pawn at runtime. This editor
pass creates only the two parent materials and the daylight level they need.
Re-running preserves existing materials and level edits, and adds any missing
actors if a previous commandlet stopped after creating the blank map.
"""

from pathlib import Path

import unreal

ROOT = "/Game/Dnipro"
LEVEL = ROOT + "/BAM"
WHITE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"
LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty


def require(value, message):
    if not value:
        raise RuntimeError("UkraineRun setup failed. " + message)
    return value


def check_material(material, mode):
    require(isinstance(material, unreal.Material), "Expected a parent material.")
    path = material.get_path_name()
    params = {str(key).lower() for key in LIB.get_texture_parameter_names(material)}
    require("albedo" in params, f"{path} needs an Albedo texture parameter.")
    require(material.get_editor_property("blend_mode") == mode, f"Check blend mode in {path}.")
    require(material.get_editor_property("two_sided"), f"Enable Two Sided in {path}.")


def make_material(assets, tools, white, name, masked):
    path = f"{ROOT}/{name}"
    mode = unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE
    if assets.does_asset_exist(path):
        check_material(assets.load_asset(path), mode)
        unreal.log(f"Keeping {path}")
        return

    material = require(
        tools.create_asset(name, ROOT, unreal.Material, unreal.MaterialFactoryNew()),
        f"Cannot create {path}.",
    )
    material.set_editor_property("two_sided", True)
    material.set_editor_property("blend_mode", mode)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    material.set_editor_property("used_with_instanced_static_meshes", True)
    if masked:
        material.set_editor_property("opacity_mask_clip_value", 0.34)

    def node(kind, x, y):
        return require(
            LIB.create_material_expression(material, kind, x, y),
            f"Cannot create {kind.__name__} in {path}.",
        )

    texture = node(unreal.MaterialExpressionTextureSampleParameter2D, -820, -320)
    texture.set_editor_property("texture", white)
    texture.set_editor_property("parameter_name", "Albedo")
    tint = node(unreal.MaterialExpressionVertexColor, -820, 80)
    color = node(unreal.MaterialExpressionMultiply, -400, -155)
    roughness = node(unreal.MaterialExpressionConstant, -400, 20)
    roughness.set_editor_property("r", 0.83 if masked else 0.74)

    # The first outputs of TextureSampleParameter2D and VertexColor are RGB.
    # A dedicated alpha wire prevents black foliage cards from drawing as quads.
    require(LIB.connect_material_expressions(texture, "", color, "A"), f"{path} texture pin.")
    require(LIB.connect_material_expressions(tint, "", color, "B"), f"{path} vertex tint pin.")
    require(LIB.connect_material_property(color, "", MP.MP_BASE_COLOR), f"{path} base color.")
    require(LIB.connect_material_property(roughness, "", MP.MP_ROUGHNESS), f"{path} roughness.")
    if masked:
        require(LIB.connect_material_property(texture, "A", MP.MP_OPACITY_MASK), f"{path} mask.")
    if name in ("M_Leaves","M_Canopy"):
        # The normal of a leaf card describes the crown. Keep this smooth
        # normal when the renderer flips the back of a double-sided card.
        sign = node(unreal.MaterialExpressionTwoSidedSign, -800, 480)
        axis = node(unreal.MaterialExpressionConstant3Vector, -800, 680)
        axis.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
        normal = node(unreal.MaterialExpressionMultiply, -350, 560)
        require(LIB.connect_material_expressions(sign, "", normal, "A"), "Leaf sign")
        require(LIB.connect_material_expressions(axis, "", normal, "B"), "Leaf axis")
        require(LIB.connect_material_property(normal, "", MP.MP_NORMAL), "Leaf normal")
        ambient = node(unreal.MaterialExpressionConstant, -380, 810)
        ambient.set_editor_property("r", 0.18)
        tint_light = node(unreal.MaterialExpressionMultiply, -110, 800)
        require(LIB.connect_material_expressions(ambient, "", tint_light, "A"), "Leaf shade")
        require(LIB.connect_material_expressions(color, "", tint_light, "B"), "Leaf tint")
        require(LIB.connect_material_property(tint_light, "", MP.MP_EMISSIVE_COLOR), "Leaf fill")
    if name == "M_Canopy":
        position = node(unreal.MaterialExpressionWorldPosition,-1040,1080)
        seconds = node(unreal.MaterialExpressionTime,-1040,1280)
        wind = node(unreal.MaterialExpressionCustom,-530,1090)
        pins = []
        for pin in ["WindPosition","ClockSeconds"]:
            data=unreal.CustomInput()
            data.set_editor_property("input_name",pin)
            pins.append(data)
        wind.set_editor_property("inputs",pins)
        wind.set_editor_property("output_type",unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        wind.set_editor_property("code","""
float3 p = WindPosition * .01;
float phase = dot(p.xy,float2(.44,-.17)) - ClockSeconds*1.7;
float breeze = sin(phase) + .42*sin(phase*1.94 + p.z*1.2);
float flutter = sin(dot(p,float3(2.1,3.4,1.7)) - ClockSeconds*4.25);
float strength = min(p.z*7.8, 1.1) + smoothstep(1., 14., p.z)*6.7;
return float3(breeze, .32*breeze+.18*flutter, .094*flutter)*strength;
""")
        require(LIB.connect_material_expressions(position,"",wind,"WindPosition"),"Canopy location")
        require(LIB.connect_material_expressions(seconds,"",wind,"ClockSeconds"),"Wind time")
        require(LIB.connect_material_property(wind,"",MP.MP_WORLD_POSITION_OFFSET),"Foliage movement")
    LIB.recompile_material(material)
    check_material(material, mode)
    require(assets.save_loaded_asset(material, False), f"Could not save {path}.")
    unreal.log(f"Saved {path}")


def make_level(content):
    levels = require(unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), "No level editor.")
    actors = require(
        unreal.get_editor_subsystem(unreal.EditorActorSubsystem), "No actor subsystem."
    )
    if (content / "BAM.umap").is_file():
        require(levels.load_level(LEVEL), f"Could not open existing {LEVEL}.")
    else:
        # Explicitly create a non-partitioned blank level. No template floor,
        # default sun, sky mesh, baked lighting, or duplicate pawn.
        require(levels.new_level(LEVEL, False), f"Could not create {LEVEL}.")
    existing = actors.get_all_level_actors()
    changed = False

    def add(kind, label, location=(0, 0, 0), pitch=0.0, yaw=0.0):
        nonlocal changed
        if any(isinstance(actor, kind) for actor in existing):
            return None
        position = unreal.Vector(*location)
        rotation = unreal.Rotator(pitch=pitch, yaw=yaw)
        actor = require(
            actors.spawn_actor_from_class(kind, position, rotation, False),
            f"Could not spawn {label}.",
        )
        actor.set_actor_label(label)
        actor.set_actor_location_and_rotation(position, rotation, False, True)
        changed = True
        return actor

    # The source start is (1846.5 east, 316 north, 106.3 degrees from east).
    add(unreal.PlayerStart, "Dnipro Start", (-80400, 72650, 110), yaw=-16.3)
    add(unreal.SkyAtmosphere, "Dnipro Atmosphere")
    add(unreal.VolumetricCloud, "Dnipro Clouds")
    sun = add(unreal.DirectionalLight, "Dnipro Sun", (0, 0, 1200), pitch=-53.75, yaw=-19.7)
    if sun:
        component = sun.get_component_by_class(unreal.DirectionalLightComponent)
        component.set_mobility(unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("atmosphere_sun_light", True)
        component.set_editor_property("cast_shadows", True)
        component.set_editor_property("dynamic_shadow_distance_movable_light", 24000.0)
        component.set_editor_property("intensity", 10.0)
        component.set_editor_property("use_temperature", True)
        component.set_editor_property("temperature", 5700.0)
    sky = add(unreal.SkyLight, "Dnipro Sky Light", (0, 0, 800))
    if sky:
        component = sky.get_component_by_class(unreal.SkyLightComponent)
        component.set_mobility(unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("intensity", 1.15)
        component.set_editor_property("real_time_capture", True)
    fog = add(unreal.ExponentialHeightFog, "Dnipro Haze")
    if fog:
        component = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
        component.set_editor_property("fog_density", 0.015)
        component.set_editor_property("fog_height_falloff", 0.2)
        component.set_editor_property("start_distance", 4400.0)
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight) and actor.get_actor_label()=="Dnipro Sun":
            light = actor.get_component_by_class(unreal.DirectionalLightComponent)
            light.set_editor_property("light_source_angle", 0.82)
            light.set_editor_property("contact_shadow_length", .012)
            light.set_editor_property("dynamic_shadow_cascades", 4)
            light.set_editor_property("cascade_distribution_exponent", 3.2)
            changed = True
        if isinstance(actor, unreal.SkyLight) and actor.get_actor_label()=="Dnipro Sky Light":
            light = actor.get_component_by_class(unreal.SkyLightComponent)
            light.set_editor_property("intensity", 1.48)
            changed = True
    if changed:
        require(levels.save_current_level(), f"Could not save {LEVEL}.")
    unreal.log(f"Daylight level ready at {LEVEL}")


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
    assets = require(
        unreal.get_editor_subsystem(unreal.EditorAssetSubsystem), "No asset subsystem."
    )
    content = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    folder = content / "Dnipro"
    if not folder.is_dir():
        require(assets.make_directory(ROOT), f"Could not make {ROOT}.")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    white = require(unreal.load_asset(WHITE), f"Engine white texture unavailable at {WHITE}.")
    make_material(assets, tools, white, "M_Base", False)
    make_material(assets, tools, white, "M_Masked", True)
    make_material(assets, tools, white, "M_Leaves", True)
    make_material(assets, tools, white, "M_Canopy", True)
    make_level(folder)
    for filename in ("M_Base.uasset", "M_Masked.uasset", "M_Leaves.uasset", "BAM.umap"):
        path = folder / filename
        require(path.is_file() and path.stat().st_size > 0, f"Missing saved asset {path}.")
    import runpy
    runpy.run_path(str(content.parent / "Tools" / "fx_assets.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "water_assets.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "street_materials.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "photo_materials.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "skin_material.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "transit_glass.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "bark_material.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "foliage_light.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "leaf_wind.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "nineties_materials.py"), run_name="__main__")
    runpy.run_path(str(content.parent / "Tools" / "lumen_proxies.py"), run_name="__main__")
    unreal.log("DNIPRO_SETUP_OK")


main()
