import unreal
L = lambda s: unreal.log('DNIPRO_MH ' + s)
ch = unreal.load_asset('/Game/MetaHumans/Cast/Olena.Olena')
for d in ch.internal_collection.default_instance.get_slot_selection_data():
    k = d.selection.selected_item
    L('sel %s -> %s | %s' % (d.selection.slot_name, k.export_text(), k.to_asset_name_string()))
