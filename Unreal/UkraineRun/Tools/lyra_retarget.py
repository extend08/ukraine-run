"""Pistol handling from Epic's Lyra Starter Game (UE 5.7, free on Fab; Epic
content for Unreal Engine projects), retargeted onto the MetaHuman body.

The Lyra mannequin skeleton, SKM_Manny and the picked MM_Pistol_* clips are
copied from C:/ai/Unreal/LyraStarterGame/Content with their paths kept
(/Game/Characters/Heroes/Mannequin/...). Run in a full editor (hidden
desktop, -ExecutePythonScript; DNIPRO_QUIT=1 closes it):
1. auto-generate an IK Rig for SKM_Manny (IK_Lyra) and an IK Retargeter onto
   the MetaHuman rig of hero_retarget.py (RTG_Lyra_to_MetaHuman);
2. batch-retarget the clips into /Game/Characters/Lyra/MH/MH_<game name>,
   drop their notifies and retarget source, lock the root;
3. delete the copied Lyra sources again (they are not shipped).
"""
import os
import unreal

ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
HERO = '/Game/Characters/Hero'
DST = '/Game/Characters/Lyra/MH'
SRC = '/Game/Characters/Heroes'
MANNY = SRC + '/Mannequin/Meshes/SKM_Manny.SKM_Manny'
MH_MESH = '/Game/MetaHumans/Sashko/Body/SKM_Sashko_BodyMesh.SKM_Sashko_BodyMesh'
A = SRC + '/Mannequin/Animations/'
CLIPS = {
    'PistolAim': A + 'Locomotion/Pistol/MM_Pistol_Idle_ADS',
    'PistolHip': A + 'Locomotion/Pistol/MM_Pistol_Idle_Hipfire',
    'PistolScan': A + 'Locomotion/Pistol/MM_Pistol_IdleBreak_Scan',
    'PistolFire': A + 'Actions/MM_Pistol_Fire',
    'PistolReload': A + 'Actions/MM_Pistol_Reload',
    'PistolEquip': A + 'Actions/MM_Pistol_Equip',
}


def log(s):
    unreal.log('DNIPRO_LYRA ' + s)


def make(name, folder, cls, factory):
    path = folder + '/' + name
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    return TOOLS.create_asset(name, folder, cls, factory)


source_mesh = unreal.load_asset(MANNY)
target_mesh = unreal.load_asset(MH_MESH)
log('source %s target %s' % (source_mesh, target_mesh))
rig = make('IK_Lyra', HERO, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
c = unreal.IKRigController.get_controller(rig)
c.set_skeletal_mesh(source_mesh)
log('IK_Lyra chains=%s fbik=%s' % (c.apply_auto_generated_retarget_definition(), c.apply_auto_fbik()))
ASSETS.save_loaded_asset(rig, False)
target_rig = unreal.load_asset(HERO + '/IK_MetaHuman')
rtg = make('RTG_Lyra_to_MetaHuman', HERO, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
SOURCE, TARGET = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
rc.set_ik_rig(SOURCE, rig)
rc.set_ik_rig(TARGET, target_rig)
rc.set_preview_mesh(SOURCE, source_mesh)
rc.set_preview_mesh(TARGET, target_mesh)
if rc.get_num_retarget_ops() == 0:
    rc.add_default_ops()
rc.assign_ik_rig_to_all_ops(SOURCE, rig)
rc.assign_ik_rig_to_all_ops(TARGET, target_rig)
rc.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
for side in (SOURCE, TARGET):
    try:
        rc.auto_align_all_bones(side)
    except Exception as e:
        log('auto align %s: %s' % (side, e))
ASSETS.save_loaded_asset(rtg, False)

data = [ASSETS.find_asset_data(p) for p in CLIPS.values()]
data = [d for d in data if d.is_valid()]
made = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
    data, source_mesh, target_mesh, rtg, '', '', 'DNIPROMH_', '', False, True)
by_source = {}
for d in made:
    a = d.get_asset()
    if isinstance(a, unreal.AnimSequence):
        by_source[a.get_name()[len('DNIPROMH_'):]] = a
if not ASSETS.does_directory_exist(DST):
    ASSETS.make_directory(DST)
for name, path in CLIPS.items():
    a = by_source.get(path.split('/')[-1])
    if not a:
        log('no result for %s' % name)
        continue
    target = DST + '/MH_' + name
    if ASSETS.does_asset_exist(target):
        ASSETS.delete_asset(target)
    ASSETS.rename_asset(a.get_path_name(), target)
    a = unreal.load_asset(target)
    try:
        unreal.AnimationLibrary.remove_all_animation_notify_tracks(a)
    except Exception as e:
        log('notifies %s: %s' % (name, e))
    a.set_editor_property('retarget_source', '')
    a.set_editor_property('retarget_source_asset', None)
    a.set_editor_property('force_root_lock', True)
    ASSETS.save_loaded_asset(a, False)
    log('made %s %.2f s' % (target, a.get_play_length()))
if not os.environ.get('DNIPRO_KEEP'):
    log('deleted sources %s' % ASSETS.delete_directory(SRC))
log('DONE %d' % len(by_source))
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
