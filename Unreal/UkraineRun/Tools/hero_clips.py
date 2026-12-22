"""Jump, fall and landing clips for the hero and the passers-by.

The UE mannequin's unarmed jump set (MM_Jump, MM_Fall_Loop, MM_Land) is copied
as files from the engine's third-person template into
/Game/Characters/Mannequins/Anims/Unarmed/Jump before this runs (same package
paths as in a template project). Here the clips are locked in place, since
the game moves the bodies itself, and their lengths are printed for
HeroAnim.cpp. The MetaHuman skeleton is already compatible with the
mannequin's (Tools/mh_anims.py).
"""
import unreal

ASSETS = unreal.EditorAssetLibrary
for name in ('MM_Jump', 'MM_Fall_Loop', 'MM_Land'):
    path = '/Game/Characters/Mannequins/Anims/Unarmed/Jump/%s.%s' % (name, name)
    anim = unreal.load_asset(path)
    if anim is None:
        unreal.log_error('DNIPRO_HERO_CLIP missing ' + path)
        continue
    length = anim.get_play_length()
    a = unreal.AnimationLibrary.get_bone_pose_for_time(anim, 'pelvis', 0., False)
    top = max((unreal.AnimationLibrary.get_bone_pose_for_time(anim, 'pelvis', length*k/20., False).translation.z
               for k in range(21)))
    unreal.log('DNIPRO_HERO_CLIP %s %.2f s, pelvis rises %.1f cm, root motion %s' % (
        name, length, top - a.translation.z, anim.get_editor_property('enable_root_motion')))
    anim.set_editor_property('force_root_lock', True)
    ASSETS.save_loaded_asset(anim, False)
unreal.log('DNIPRO_HERO_CLIP DONE')
