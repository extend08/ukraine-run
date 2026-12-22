"""Import the world's runtime textures (Content/DniproData/Textures) as
engine texture assets in /Game/DniproTex: BC7-compressed, with mipmaps and
streaming, instead of the single-level uncompressed images the game made
at startup (those shimmered and swam in the distance).

Everything keeps the sRGB flag, as the materials decode the normal and
channel maps by hand (Tools/photo_materials.py). Only files whose size
changed since the last run are reimported; Content/DniproData/
texture_assets.json records the sizes, and the game falls back to the raw
file for any texture whose size no longer matches. Run after
sync_world.sh / surfaces_hd.py / import_cars.py, in a full editor (image
import goes through Interchange):
    UnrealEditor <uproject> -ExecutePythonScript=Tools/import_world_textures.py
"""
import json
import os
import unreal

SRC = 'C:/ai/Unreal/UkraineRun/Content/DniproData/Textures'
DST = '/Game/DniproTex'
MANIFEST = 'C:/ai/Unreal/UkraineRun/Content/DniproData/texture_assets.json'
ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def log(s):
    unreal.log('DNIPRO_TEX ' + s)


done = {}
if os.path.exists(MANIFEST):
    done = json.load(open(MANIFEST, encoding='utf-8'))
files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(('.jpg', '.png')))
stems = {}
for f in files:
    stem = os.path.splitext(f)[0]
    # A slug may exist as both: the game prefers the .jpg.
    if stem in stems and stems[stem].endswith('.jpg'):
        continue
    stems[stem] = f
todo = []
for stem, f in stems.items():
    size = os.path.getsize(os.path.join(SRC, f))
    if done.get(stem) == size and ASSETS.does_asset_exist('%s/%s' % (DST, stem)):
        continue
    todo.append((stem, f, size))
log('%d textures, %d to import' % (len(stems), len(todo)))
tasks = []
for stem, f, size in todo:
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', os.path.join(SRC, f))
    t.set_editor_property('destination_path', DST)
    t.set_editor_property('destination_name', stem)
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', False)
    tasks.append(t)
for i in range(0, len(tasks), 40):
    TOOLS.import_asset_tasks(tasks[i:i+40])
for stem, f, size in todo:
    path = '%s/%s' % (DST, stem)
    tex = ASSETS.load_asset(path)
    if not isinstance(tex, unreal.Texture2D):
        log('FAILED %s' % f)
        continue
    tex.set_editor_property('srgb', True)
    tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property('address_x', unreal.TextureAddress.TA_WRAP)
    tex.set_editor_property('address_y', unreal.TextureAddress.TA_WRAP)
    ASSETS.save_loaded_asset(tex, False)
    done[stem] = size
for stem in list(done):
    if stem not in stems:
        del done[stem]
json.dump(done, open(MANIFEST, 'w', encoding='utf-8'), indent=0, sort_keys=True)
log('DONE %d in manifest' % len(done))
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
