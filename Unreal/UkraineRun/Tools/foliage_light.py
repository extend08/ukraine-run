"""Light the canopy and verge cards as thin foliage instead of a glowing fill.

Two Sided Foliage lets the sun pass through the leaves, so crowns turn
yellow-green against the light and stay dark inside. Re-running is safe:
a material that already uses the foliage model is left as it is.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
FOLIAGE = unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE


def require(value, message):
    if not value:
        raise RuntimeError('Dnipro foliage setup failed. ' + message)
    return value


def upgrade(path):
    material = require(ASSETS.load_asset(path), 'Missing ' + path)
    if material.get_editor_property('shading_model') == FOLIAGE:
        unreal.log('Keeping foliage lighting in ' + path)
        return
    color = require(LIB.get_material_property_input_node(material, MP.MP_BASE_COLOR),
                    'No base colour in ' + path)

    def node(kind, x, y, **props):
        expr = require(LIB.create_material_expression(material, kind, x, y), kind.__name__)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr

    # Light passing through a leaf loses red and blue first.
    passing = node(unreal.MaterialExpressionConstant3Vector, -380, 1000,
                   constant=unreal.LinearColor(0.78, 0.92, 0.36, 1.0))
    through = node(unreal.MaterialExpressionMultiply, -120, 1000)
    require(LIB.connect_material_expressions(color, '', through, 'A'), 'Transmission colour')
    require(LIB.connect_material_expressions(passing, '', through, 'B'), 'Transmission tint')
    require(LIB.connect_material_property(through, '', MP.MP_SUBSURFACE_COLOR), 'Subsurface colour')

    # Keep a faint fill for the far side of dense crowns, a third of before.
    fill = node(unreal.MaterialExpressionConstant, -380, 1180, r=0.055)
    glow = node(unreal.MaterialExpressionMultiply, -120, 1180)
    require(LIB.connect_material_expressions(fill, '', glow, 'A'), 'Fill strength')
    require(LIB.connect_material_expressions(color, '', glow, 'B'), 'Fill colour')
    require(LIB.connect_material_property(glow, '', MP.MP_EMISSIVE_COLOR), 'Fill output')

    # Waxy leaves: a soft sheen, never a mirror.
    sheen = node(unreal.MaterialExpressionConstant, -380, 1320, r=0.62)
    require(LIB.connect_material_property(sheen, '', MP.MP_ROUGHNESS), 'Leaf roughness')

    material.set_editor_property('shading_model', FOLIAGE)
    LIB.recompile_material(material)
    require(ASSETS.save_loaded_asset(material, False), 'Could not save ' + path)
    unreal.log('Foliage lighting in ' + path)


unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
for name in ('M_Canopy', 'M_Leaves'):
    upgrade('/Game/Dnipro/' + name)
unreal.log('DNIPRO_FOLIAGE_OK')
