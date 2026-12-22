"""Ready-made animations for the hero and the passers-by: the Quaternius
Universal Animation Library (CC0, https://quaternius.com), retargeted onto
the MetaHuman body with the engine's own IK Rig and IK Retargeter.

Source: C:/ai/data/anims/ual1/.../UAL1_Standard.glb (root motion off).
1. Import the GLB into /Game/Characters/UAL (mannequin-like rig, 43 clips).
2. Auto-generate IK Rigs for that rig and for the MetaHuman body
   (retarget chains + full-body IK), and an IK Retargeter between them with
   the default op stack, fuzzy-mapped chains and auto-aligned retarget poses.
3. Batch-retarget the clips the game uses onto the MetaHuman skeleton with
   the prefix MH_ (driving, sitting, talking, hits, falls, jump).
Run in a full editor (Interchange needs Slate), e.g. on a hidden desktop:
    UnrealEditor <uproject> -ExecutePythonScript=Tools/hero_retarget.py
"""
import os
import unreal

ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SRC = 'C:/ai/data/anims/ual1/x/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'
DST = '/Game/Characters/UAL'
HERO = '/Game/Characters/Hero'
MH_MESH = '/Game/MetaHumans/Sashko/Body/SKM_Sashko_BodyMesh.SKM_Sashko_BodyMesh'
WANT = ['Driving_Loop', 'Sitting_Idle_Loop', 'Sitting_Talking_Loop', 'Sitting_Enter', 'Sitting_Exit',
        'Idle_Talking_Loop', 'Hit_Chest', 'Hit_Head', 'Death01', 'Jump_Start', 'Jump_Loop', 'Jump_Land',
        'Push_Loop', 'Interact', 'Roll']
# Retarget only these when set (comma separated), e.g. a later batch of clips.
if os.environ.get('DNIPRO_CLIPS'):
    WANT = os.environ['DNIPRO_CLIPS'].split(',')


def log(s):
    unreal.log('DNIPRO_RETARGET ' + s)


def loaded(folder, cls):
    out = []
    if not ASSETS.does_directory_exist(folder):
        return out
    for path in ASSETS.list_assets(folder, recursive=True, include_folder=False):
        a = ASSETS.load_asset(path)
        if isinstance(a, cls):
            out.append(a)
    return out


if not loaded(DST, unreal.SkeletalMesh):
    task = unreal.AssetImportTask()
    task.set_editor_property('filename', SRC)
    task.set_editor_property('destination_path', DST)
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', True)
    task.set_editor_property('save', True)
    TOOLS.import_asset_tasks([task])
source_mesh = loaded(DST, unreal.SkeletalMesh)[0]
clips = [a for a in loaded(DST, unreal.AnimSequence) if not a.get_name().startswith('MH_')]
log('source %s, %d clips' % (source_mesh.get_path_name(), len(clips)))
target_mesh = unreal.load_asset(MH_MESH)


def make(name, folder, cls, factory):
    path = folder + '/' + name
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    return TOOLS.create_asset(name, folder, cls, factory)


def rig(name, mesh):
    r = make(name, HERO, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(r)
    c.set_skeletal_mesh(mesh)
    log('%s chains=%s fbik=%s' % (name, c.apply_auto_generated_retarget_definition(), c.apply_auto_fbik()))
    ASSETS.save_loaded_asset(r, False)
    return r


source_rig = rig('IK_UAL', source_mesh)
target_rig = rig('IK_MetaHuman', target_mesh)
rtg = make('RTG_UAL_to_MetaHuman', HERO, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
SOURCE, TARGET = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
rc.set_ik_rig(SOURCE, source_rig)
rc.set_ik_rig(TARGET, target_rig)
rc.set_preview_mesh(SOURCE, source_mesh)
rc.set_preview_mesh(TARGET, target_mesh)
if rc.get_num_retarget_ops() == 0:
    rc.add_default_ops()
rc.assign_ik_rig_to_all_ops(SOURCE, source_rig)
rc.assign_ik_rig_to_all_ops(TARGET, target_rig)
rc.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
for side in (SOURCE, TARGET):
    try:
        rc.auto_align_all_bones(side)
    except Exception as e:
        log('auto align %s: %s' % (side, e))
ASSETS.save_loaded_asset(rtg, False)
log('retargeter ops=%d' % rc.get_num_retarget_ops())

picked = [a for a in clips if any(a.get_name().endswith(w) or a.get_name() == w for w in WANT)]
log('retargeting %s' % [a.get_name() for a in picked])
data = [unreal.EditorAssetLibrary.find_asset_data(a.get_path_name()) for a in picked]
made = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
    data, source_mesh, target_mesh, rtg, '', '', 'MH_', '', False, True)
for d in made:
    a = d.get_asset()
    if isinstance(a, unreal.AnimSequence):
        a.set_editor_property('force_root_lock', True)
        ASSETS.save_loaded_asset(a, False)
        log('made %s %.2f s skeleton %s' % (a.get_path_name(), a.get_play_length(), a.get_skeleton().get_name()))
log('DONE %d' % len(made))
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
