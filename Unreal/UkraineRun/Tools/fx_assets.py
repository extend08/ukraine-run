"""Create the two soft-particle parents used by UArcadeFX.

Run once with the Unreal Python commandlet or via setup_assets.py.
All particle texture data is synthesized by the game at startup.
"""

import unreal


def build_fx():
    root = "/Game/Dnipro"
    lib = unreal.MaterialEditingLibrary
    props = unreal.MaterialProperty
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture")
    if not white:
        raise RuntimeError("Cannot load the engine white texture.")

    def generate(name, blend, brightness, softness):
        path = f"{root}/{name}"
        if assets.does_asset_exist(path):
            existing = assets.load_asset(path)
            if (
                existing.get_editor_property("blend_mode") != blend
                or "atlas" not in {str(n).lower() for n in lib.get_texture_parameter_names(existing)}
            ):
                raise RuntimeError(f"{path} has incompatible material settings.")
            unreal.log(f"Keeping {path}")
            return

        material = tools.create_asset(name, root, unreal.Material, unreal.MaterialFactoryNew())
        if not material:
            raise RuntimeError(f"Failed to create {path}")
        material.set_editor_property("blend_mode", blend)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        material.set_editor_property("two_sided", True)

        def node(kind, x, y, **params):
            obj = lib.create_material_expression(material, kind, x, y)
            if not obj:
                raise RuntimeError(f"Failed to create {kind.__name__} in {path}")
            for key, value in params.items():
                obj.set_editor_property(key, value)
            return obj

        def wire(src, output, dst, pin):
            if not lib.connect_material_expressions(src, output, dst, pin):
                raise RuntimeError(f"Failed to connect {output} to {pin} in {path}")

        sample = node(unreal.MaterialExpressionTextureSampleParameter2D, -1080, -320,
                      texture=white, parameter_name="Atlas")
        vertex = node(unreal.MaterialExpressionVertexColor, -1080, 120)
        tint = node(unreal.MaterialExpressionMultiply, -680, -260)
        strength = node(unreal.MaterialExpressionConstant, -680, -80, r=brightness)
        energy = node(unreal.MaterialExpressionMultiply, -355, -190)
        alpha = node(unreal.MaterialExpressionMultiply, -680, 190)
        soft = node(unreal.MaterialExpressionDepthFade, -355, 190, fade_distance_default=softness)
        wire(sample, "", tint, "A")
        wire(vertex, "", tint, "B")
        wire(tint, "", energy, "A")
        wire(strength, "", energy, "B")
        wire(sample, "A", alpha, "A")
        wire(vertex, "A", alpha, "B")
        wire(alpha, "", soft, "Opacity")
        if not lib.connect_material_property(energy, "", props.MP_EMISSIVE_COLOR):
            raise RuntimeError(f"Missing color in {path}")
        if not lib.connect_material_property(soft, "", props.MP_OPACITY):
            raise RuntimeError(f"Missing opacity in {path}")
        lib.recompile_material(material)
        if not assets.save_loaded_asset(material, False):
            raise RuntimeError(f"Could not save {path}")
        unreal.log(f"Saved {path}")

    generate("M_ArcGlow", unreal.BlendMode.BLEND_ADDITIVE, 9.0, 8.0)
    generate("M_ArcMist", unreal.BlendMode.BLEND_TRANSLUCENT, 1.0, 26.0)
    unreal.log("DNIPRO_FX_OK")


build_fx()
