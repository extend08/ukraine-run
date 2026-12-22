"""Locomotion from Epic's Game Animation Sample (UE 5.7, free on Fab; Epic
content for Unreal Engine projects) for the MetaHuman bodies of the game.

Run INSIDE the sample project (C:/ai/Unreal/GameAnimationSample), whose
MetaHuman skeleton has the same path as the game's
(/Game/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel):
    UnrealEditor-Cmd GameAnimationSample.uproject -run=pythonscript -script=<this>
or a full editor with -ExecutePythonScript (DNIPRO_QUIT=1 closes it).
1. Batch-retarget the clips picked in the game's DniproData/gasp_clips.json
   with Epic's own retargeter RTG_UEFN_to_Metahuman_nrw onto the sample's
   MetaHuman body, into /Game/Characters/GASP/MH/MH_<game name>.
2. Strip their notifies (sample blueprints the game does not have), lock
   the root (the game moves the bodies itself) and save.
3. Measure each for the game: length, ground speed and turn of the root,
   and the foot plants as stride knots [time, phase] (left plants on whole
   numbers, right ones on halves) -> the game's DniproData/gaits.json.
Then copy Content/Characters/GASP/MH into the game (C:/ai/build/gasp_copy.sh).
"""
import json
import math
import os
import unreal

GAME = os.environ.get('DNIPRO_GAME', 'C:/ai/Unreal/UkraineRun')
DATA = os.path.join(GAME, 'Content', 'DniproData')
PICK = json.load(open(os.path.join(DATA, 'gasp_clips.json'), encoding='utf-8'))
DST = '/Game/Characters/GASP/MH'
ASSETS = unreal.EditorAssetLibrary


def log(s):
    unreal.log('DNIPRO_GASP ' + s)


source_mesh = unreal.load_asset(PICK['mesh'])
target_mesh = unreal.load_asset(PICK['target'])
rtg = unreal.load_asset(PICK['rtg'])
log('source %s target %s rtg %s' % (source_mesh, target_mesh, rtg))
clips = PICK['clips']
only = os.environ.get('DNIPRO_CLIPS')
if only:
    clips = {k: v for k, v in clips.items() if k in only.split(',')}

MEASURE_ONLY = bool(os.environ.get('DNIPRO_MEASURE_ONLY'))
data = []
for name, path in ([] if MEASURE_ONLY else clips.items()):
    d = ASSETS.find_asset_data(path)
    if d.is_valid():
        data.append(d)
    else:
        log('missing %s' % path)
made = [] if MEASURE_ONLY else unreal.IKRetargetBatchOperation.duplicate_and_retarget(
    data, source_mesh, target_mesh, rtg, '', '', 'DNIPROMH_', '', False, True)
by_source = {}
for d in made:
    a = d.get_asset()
    if isinstance(a, unreal.AnimSequence):
        by_source[a.get_name()[len('DNIPROMH_'):]] = a
log('retargeted %d' % len(by_source))
if not ASSETS.does_directory_exist(DST):
    ASSETS.make_directory(DST)

LEG = ['pelvis', 'thigh_%s', 'calf_%s', 'foot_%s']


def foot(anim, side, t):
    """The ankle relative to the root: foot * calf * thigh * pelvis (local poses)."""
    parts = [unreal.AnimationLibrary.get_bone_pose_for_time(anim, (bn % side if '%' in bn else bn), t, False)
             for bn in LEG]
    total = parts[-1]
    for p in reversed(parts[:-1]):
        total = total * p
    return total.translation


def plants(anim, n):
    """When each ankle comes down from a swing, as knots [time, phase]."""
    steps = max(30, int(n * 90))
    times = [n * i / steps for i in range(steps + 1)]
    events = []
    for side in ('l', 'r'):
        z = [foot(anim, side, t).z for t in times]
        lo, hi = min(z), max(z)
        if hi - lo < 4:
            continue
        mark = lo + .22 * (hi - lo)
        armed = z[0] > lo + .6 * (hi - lo)
        for i in range(1, len(z)):
            if z[i] > lo + .6 * (hi - lo):
                armed = True
            if armed and z[i - 1] > mark >= z[i]:
                f = (z[i - 1] - mark) / max(z[i - 1] - z[i], 1e-6)
                events.append((times[i - 1] + f * (times[i] - times[i - 1]), side))
                armed = False
    events.sort()
    knots = []
    for t, side in events:
        if not knots:
            p = 0.0 if side == 'l' else 0.5
        else:
            p = knots[-1][1] + 0.5
            if (side == 'l') != (abs(p - round(p)) < .01):
                p += 0.5
        knots.append([round(t, 4), p])
    return knots


gaits_path = os.path.join(DATA, 'gaits.json')
out = json.load(open(gaits_path, encoding='utf-8')) if only and os.path.exists(gaits_path) else {}
for name, path in clips.items():
    src = path.split('/')[-1].split('.')[0]
    target = DST + '/MH_' + name
    if MEASURE_ONLY:
        a = unreal.load_asset(target)
        if not a:
            log('no asset for %s' % name)
            continue
        a.set_editor_property('force_root_lock', False)
    else:
        a = by_source.get(src)
        if not a:
            log('no result for %s' % name)
            continue
        if ASSETS.does_asset_exist(target):
            ASSETS.delete_asset(target)
        if not ASSETS.rename_asset(a.get_path_name(), target):
            log('rename failed %s' % name)
            continue
        a = unreal.load_asset(target)
    n = a.get_play_length()
    p0 = unreal.AnimationLibrary.get_bone_pose_for_time(a, 'root', 0.0, False)
    p1 = unreal.AnimationLibrary.get_bone_pose_for_time(a, 'root', n, False)
    r0, r1 = p0.translation, p1.translation
    dist = math.hypot(r1.x - r0.x, r1.y - r0.y)
    turn = p1.rotation.rotator().yaw - p0.rotation.rotator().yaw
    turn = (turn + 180.) % 360. - 180.
    # Root path length (cm) and heading (deg) over time, for matching starts
    # and stops to the distance and turns on the spot to the angle.
    path_len, yaw_curve, last, walked, y0 = [], [], r0, 0.0, p0.rotation.rotator().yaw
    for i in range(61):
        t = n * i / 60
        pose = unreal.AnimationLibrary.get_bone_pose_for_time(a, 'root', t, False)
        r = pose.translation
        walked += math.hypot(r.x - last.x, r.y - last.y)
        last = r
        path_len.append([round(t, 4), round(walked, 2)])
        yaw_curve.append([round(t, 4), round((pose.rotation.rotator().yaw - y0 + 180.) % 360. - 180., 2)])
    out[name] = {'length': round(n, 4), 'speed': round(dist / max(n, .01) / 100., 3),
                 'travel': [round(r1.x - r0.x, 1), round(r1.y - r0.y, 1)], 'turn': round(turn, 1),
                 'knots': plants(a, n), 'path': path_len, 'yaw': yaw_curve}
    try:
        unreal.AnimationLibrary.remove_all_animation_notify_tracks(a)
    except Exception as e:
        log('notifies %s: %s' % (name, e))
    # The game has neither the sample's MetaHuman body (as retarget source the
    # bones would be drawn twice their length) nor its curve compression
    # settings.
    a.set_editor_property('retarget_source', '')
    a.set_editor_property('retarget_source_asset', None)
    a.set_editor_property('curve_compression_settings', unreal.load_asset(
        '/Engine/Animation/DefaultAnimCurveCompressionSettings.DefaultAnimCurveCompressionSettings'))
    a.set_editor_property('force_root_lock', True)
    ASSETS.save_loaded_asset(a, False)
    log('clip %s %s' % (name, json.dumps(out[name])))

# What the copies still need from the sample (should be only the skeleton).
reg = unreal.AssetRegistryHelpers.get_asset_registry()
opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False,
                                             include_hard_package_references=True)
need = set()
for name in out:
    for d in reg.get_dependencies(DST + '/MH_' + name, opts) or []:
        if str(d).startswith('/Game/') and not str(d).startswith(DST):
            need.add(str(d))
log('needs %s' % sorted(need))
with open(gaits_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, indent=1)
log('DONE %d' % len(out))
if os.environ.get('DNIPRO_QUIT'):
    unreal.SystemLibrary.quit_editor()
