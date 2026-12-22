"""A summer breeze in the tree crowns (M_Leaves).

The verge grass (M_Canopy) already sways; the street trees did not. The leaf
cards get the same slow gusts travelling across the district plus a quick
flutter of their own, growing with height so the crown tops move most and
the lower leaves stay close to the branches. Re-running is safe: a material
whose World Position Offset is already connected is left as it is.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
PATH = '/Game/Dnipro/M_Leaves'

material = ASSETS.load_asset(PATH)
if material is None:
    raise RuntimeError('Missing ' + PATH)
if LIB.get_material_property_input_node(material, MP.MP_WORLD_POSITION_OFFSET):
    unreal.log('DNIPRO_WIND keeping ' + PATH)
else:
    position = LIB.create_material_expression(material, unreal.MaterialExpressionWorldPosition, -1040, 1500)
    seconds = LIB.create_material_expression(material, unreal.MaterialExpressionTime, -1040, 1700)
    wind = LIB.create_material_expression(material, unreal.MaterialExpressionCustom, -530, 1520)
    pins = []
    for name in ('WindPosition', 'ClockSeconds'):
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    wind.set_editor_property('inputs', pins)
    wind.set_editor_property('description', 'Gusts and leaf flutter')
    wind.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    wind.set_editor_property('code', """
float3 p = WindPosition * .01;
float gust = dot(p.xy, float2(.21, -.09)) - ClockSeconds * .9;
float sway = sin(gust) * (.6 + .4 * sin(gust * .37 + 1.3));
float flutter = sin(dot(p, float3(3.1, 4.3, 2.7)) - ClockSeconds * 6.2) * sin(ClockSeconds * 2.3 + p.x * 1.7);
float reach = saturate((p.z + 1.5) / 12.);
return float3(sway * 7. * reach + flutter * 1.1, sway * 3. * reach + flutter * .9, flutter * 1.3) * (.35 + .65 * reach);
""")
    LIB.connect_material_expressions(position, '', wind, 'WindPosition')
    LIB.connect_material_expressions(seconds, '', wind, 'ClockSeconds')
    LIB.connect_material_property(wind, '', MP.MP_WORLD_POSITION_OFFSET)
    LIB.recompile_material(material)
    ASSETS.save_loaded_asset(material, False)
    unreal.log('DNIPRO_WIND added to ' + PATH)
