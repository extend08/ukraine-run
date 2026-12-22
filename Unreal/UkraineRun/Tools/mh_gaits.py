"""Copy the MetaHuman Creator locomotion loops (idle, walk, run) into
/Game/Characters/MetaHuman, lock them in place and let the built MetaHumans'
skeleton play them. Prints each loop's ground speed for StreetLife.cpp."""
import unreal

ASSETS = unreal.EditorAssetLibrary
SRC = '/MetaHumanCharacter/Optional/Animation/UEFNAnimPreset/Locomotion/'
DST = '/Game/Characters/MetaHuman'
GAME = unreal.load_asset('/Game/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel.metahuman_base_skel')
tools = unreal.AssetToolsHelpers.get_asset_tools()
for name in ['AS_MH_Neutral_Stand_Idle_Loop', 'AS_MH_Neutral_Walk_Loop_F', 'AS_MH_Neutral_Run_Loop_F']:
    src = unreal.load_asset(SRC + name + '.' + name)
    path = DST + '/' + name
    anim = unreal.load_asset(path) if ASSETS.does_asset_exist(path) else tools.duplicate_asset(name, DST, src)
    skel = anim.get_skeleton()
    if skel != GAME:
        GAME.add_compatible_skeleton(skel)
        skel_note = 'compatible with ' + skel.get_path_name()
    else:
        skel_note = 'same skeleton'
    L = anim.get_play_length()
    a = unreal.AnimationLibrary.get_bone_pose_for_time(anim, 'root', 0., False)
    b = unreal.AnimationLibrary.get_bone_pose_for_time(anim, 'root', L, False)
    d = (b.translation - a.translation).length()
    unreal.log('DNIPRO_GAIT %s %.2f s root %.1f cm = %.2f m/s, root motion %s, %s' % (
        name, L, d, d/100./max(L, 1e-3), anim.get_editor_property('enable_root_motion'), skel_note))
    anim.set_editor_property('force_root_lock', True)
    ASSETS.save_loaded_asset(anim, False)
ASSETS.save_loaded_asset(GAME, False)
unreal.log('DNIPRO_GAIT DONE')
