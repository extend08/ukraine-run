"""Tidy the retargeted Quaternius clips (hero_retarget.py leaves them in
/Game as MH_UAL1_Standard<Name>) into /Game/Characters/UAL/MH/MH_<Name> and
print where the seated clips put the hips, feet and hands, so the game can
seat the hero in each vehicle with its feet on the floor.
    UnrealEditor-Cmd <uproject> -run=pythonscript -script=Tools/hero_clips_ual.py
"""
import unreal

A = unreal.EditorAssetLibrary
DST = '/Game/Characters/UAL/MH'


def log(s):
    unreal.log('DNIPRO_UAL ' + s)


for path in A.list_assets('/Game', recursive=False, include_folder=False):
    name = path.split('/')[-1].split('.')[0]
    if name.startswith('MH_UAL1_Standard'):
        new = '%s/MH_%s' % (DST, name[len('MH_UAL1_Standard'):])
        if not A.does_asset_exist(new):
            log('move %s -> %s %s' % (name, new, A.rename_asset(path.split('.')[0], new)))
reg = unreal.AssetRegistryHelpers.get_asset_registry()
tools = unreal.AssetToolsHelpers.get_asset_tools()
redirectors = [d.get_asset() for d in reg.get_assets_by_path('/Game', recursive=False)
               if d.asset_class_path.asset_name == 'ObjectRedirector']
if redirectors:
    tools.fixup_referencers(redirectors)

BONES = ['root', 'pelvis', 'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'foot_r', 'hand_l', 'hand_r', 'head', 'spine_05']
opts = unreal.AnimPoseEvaluationOptions()
for clip in ('Driving_Loop', 'Sitting_Idle_Loop', 'Sitting_Talking_Loop', 'Idle_Talking_Loop', 'Hit_Chest'):
    anim = unreal.load_asset('%s/MH_%s' % (DST, clip))
    if not anim:
        log('missing %s' % clip)
        continue
    for t in (0.0, anim.get_play_length()*.5):
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, opts)
        row = []
        for b in BONES:
            p = unreal.AnimPoseExtensions.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation
            row.append('%s=(%.1f,%.1f,%.1f)' % (b, p.x, p.y, p.z))
        log('%s t=%.2f %s' % (clip, t, ' '.join(row)))
unreal.EditorAssetLibrary.save_directory(DST)
