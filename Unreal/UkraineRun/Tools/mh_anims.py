"""Let the MetaHuman bodies play the UE mannequin's idle, walk, jog and falls.

The clips are copied from the engine's third-person template into
/Game/Characters/Mannequins (same paths as in a template project). The two
skeletons share bone names, so marking them compatible is enough; the clips
are locked in place because the game moves the people itself. Prints the
ground speed of the walk and jog for the play rates in StreetLife.cpp.
"""
import unreal

ASSETS = unreal.EditorAssetLibrary
MH = '/Game/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel.metahuman_base_skel'
MANNY = '/Game/Characters/Mannequins/Meshes/SK_Mannequin.SK_Mannequin'
CLIPS = ['Unarmed/MM_Idle', 'Unarmed/Walk/MF_Unarmed_Walk_Fwd', 'Unarmed/Jog/MF_Unarmed_Jog_Fwd',
         'Death/MM_Death_Front_01', 'Death/MM_Death_Back_01']


def log(s):
    unreal.log('DNIPRO_ANIM ' + s)


def compatible(a, b):
    try:
        a.add_compatible_skeleton(b)
        return 'add_compatible_skeleton'
    except Exception as e:
        cur = list(a.get_editor_property('compatible_skeletons'))
        if b not in cur:
            cur.append(b)
        a.set_editor_property('compatible_skeletons', cur)
        return 'property (%s)' % e


mh, manny = unreal.load_asset(MH), unreal.load_asset(MANNY)
log('skeletons %s %s' % (mh, manny))
log('mh<-manny via %s' % compatible(mh, manny))
log('manny<-mh via %s' % compatible(manny, mh))
ASSETS.save_loaded_asset(mh, False)
ASSETS.save_loaded_asset(manny, False)
for clip in CLIPS:
    path = '/Game/Characters/Mannequins/Anims/%s' % clip
    anim = unreal.load_asset(path)
    if anim is None:
        log('missing ' + path)
        continue
    length = anim.get_play_length()
    moved = []
    for bone in ('root', 'pelvis'):
        try:
            a = unreal.AnimationLibrary.get_bone_pose_for_time(anim, bone, 0., False)
            b = unreal.AnimationLibrary.get_bone_pose_for_time(anim, bone, length, False)
            d = b.translation - a.translation
            moved.append('%s %.1f cm (%.2f m/s)' % (bone, d.length(), d.length()/100./max(length, 1e-3)))
        except Exception as e:
            moved.append('%s ? %s' % (bone, e))
    log('%s %.2f s, root motion %s, %s' % (clip, length, anim.get_editor_property('enable_root_motion'), '; '.join(moved)))
    anim.set_editor_property('force_root_lock', True)
    ASSETS.save_loaded_asset(anim, False)
log('DONE')
