"""High-poly street props: Quixel Megascans 3D scans from Fab (Standard
License), downloaded through the user's Chrome as "high" GLB files into
C:/ai/data/fab/props, imported with Interchange.

Run in a full editor (Interchange needs Slate), e.g. on a hidden desktop:
    UnrealEditor <uproject> /Engine/Maps/Entry -ExecutePythonScript=Tools/props_import.py
1. Import each GLB into /Game/Fab/Megascans/GLB/<stem> (meshes, textures,
   glTF material instances); Nanite on.
2. The glTF materials hang under the Interchange plugin's master, which lacks
   the instanced-mesh usage flag and does not ship: copy every ancestor that
   lives outside /Game into /Game/Fab/Materials/GLB, set the flags on the
   master copy and re-link the chain.
3. Write each mesh's path and bounds (cm) to DniproData/props_import.json.
"""
import glob
import json
import os
import unreal

ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LIB = unreal.MaterialEditingLibrary
SRC = 'C:/ai/data/fab/props'
DST = '/Game/Fab/Megascans/GLB'
MATS = '/Game/Fab/Materials/GLB'
PROJECT = unreal.SystemLibrary.get_project_directory()


def log(s):
    unreal.log('DNIPRO_PROPS ' + s)


out = {}
for path in sorted(glob.glob(SRC + '/*.glb')):
    stem = os.path.splitext(os.path.basename(path))[0].replace('_high', '')
    folder = DST + '/' + stem
    if not ASSETS.does_directory_exist(folder) or not ASSETS.list_assets(folder):
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', path)
        task.set_editor_property('destination_path', folder)
        task.set_editor_property('automated', True)
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('save', True)
        TOOLS.import_asset_tasks([task])
    meshes = []
    for p in ASSETS.list_assets(folder, recursive=True, include_folder=False):
        a = ASSETS.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            meshes.append(a)
    out[stem] = []
    for m in meshes:
        ns = m.get_editor_property('nanite_settings')
        if not ns.enabled:
            ns.enabled = True
            m.set_editor_property('nanite_settings', ns)
            ASSETS.save_loaded_asset(m, False)
        box = m.get_bounding_box()
        out[stem].append({'mesh': m.get_path_name(), 'min': [round(box.min.x, 1), round(box.min.y, 1), round(box.min.z, 1)],
                          'max': [round(box.max.x, 1), round(box.max.y, 1), round(box.max.z, 1)],
                          'tris': m.get_num_triangles(0) if hasattr(m, 'get_num_triangles') else -1})
    log('%s meshes=%d %s' % (stem, len(meshes), json.dumps(out[stem])))

# Re-home the material chains.
copies = {}


def home(asset):
    """A /Game copy of asset (material or instance) whose ancestors are /Game too."""
    path = asset.get_path_name().split('.')[0]
    if path.startswith('/Game/'):
        return asset
    if path in copies:
        return copies[path]
    dst = MATS + '/' + path.rsplit('/', 1)[1] + '_Dnipro'
    if not ASSETS.does_asset_exist(dst):
        ASSETS.duplicate_asset(path, dst)
    copy = unreal.load_asset(dst)
    if isinstance(copy, unreal.Material):
        copy.set_editor_property('used_with_instanced_static_meshes', True)
        copy.set_editor_property('used_with_nanite', True)
        LIB.recompile_material(copy)
    else:
        parent = copy.get_editor_property('parent')
        if parent is not None:
            LIB.set_material_instance_parent(copy, home(parent))
    ASSETS.save_loaded_asset(copy, False)
    copies[path] = copy
    return copy


moved = 0
for p in ASSETS.list_assets(DST, recursive=True, include_folder=False):
    a = ASSETS.load_asset(p)
    if isinstance(a, unreal.MaterialInstanceConstant):
        parent = a.get_editor_property('parent')
        if parent is not None and not parent.get_path_name().startswith('/Game/'):
            LIB.set_material_instance_parent(a, home(parent))
            ASSETS.save_loaded_asset(a, False)
            moved += 1
log('materials re-homed=%d copies=%s' % (moved, sorted(copies)))
with open(os.path.join(PROJECT, 'Content', 'DniproData', 'props_import.json'), 'w', encoding='utf-8') as f:
    json.dump(out, f, indent=1)
log('DONE %d' % len(out))
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
