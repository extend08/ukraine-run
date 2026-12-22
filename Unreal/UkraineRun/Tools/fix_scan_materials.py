"""Give the scanned Megascans a project copy of their master material.

The game places the scans with instanced static mesh components. The master
material shipped in the Fab plugin lacks that usage flag (the engine then
draws them grey) and lives in an editor-only plugin. A copy in /Game with the
flag set becomes the parent of every scanned material instance. Run after
importing new scans.
"""
import unreal

LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
copies = {}
moved = 0
for data in reg.get_assets_by_path('/Game/Fab', recursive=True):
    if str(data.asset_class_path.asset_name) != 'MaterialInstanceConstant':
        continue
    mi = data.get_asset()
    parent = mi.get_editor_property('parent')
    if parent is None:
        continue
    path = parent.get_path_name().split('.')[0]
    if path.startswith('/Game/'):
        continue
    if path not in copies:
        name = path.rsplit('/', 1)[1] + '_Dnipro'
        dst = '/Game/Fab/Materials/' + name
        if not ASSETS.does_asset_exist(dst):
            ASSETS.duplicate_asset(path, dst)
        mat = unreal.load_asset(dst)
        mat.set_editor_property('used_with_instanced_static_meshes', True)
        mat.set_editor_property('used_with_nanite', True)
        LIB.recompile_material(mat)
        ASSETS.save_loaded_asset(mat, False)
        copies[path] = mat
    LIB.set_material_instance_parent(mi, copies[path])
    ASSETS.save_loaded_asset(mi, False)
    moved += 1
unreal.log('DNIPRO_SCANMAT_OK masters=%d instances=%d' % (len(copies), moved))
