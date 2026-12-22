"""Build the MetaHuman passers-by of Ukraine Run (summer 2010 street look).

Each cast member is a copy of a MetaHuman Creator preset with its own hair,
facial hair, body shape and the default garment (T-shirt and shorts) in
plain, faded colours. The face rig (joints only) and the skin textures come
from Epic's MetaHuman cloud services under the signed-in Epic account (the
user agreed on 2026-12-14); the optimised assembly lands in /Game/MetaHumans.

The assembly crashes in a commandlet, so run the full editor, ideally on a
hidden desktop (scratch hidden_run.py):
  UnrealEditor.exe UkraineRun.uproject -ExecutePythonScript=Tools/mh_cast.py -unattended
with DNIPRO_MH_QUIT=1 to close afterwards and DNIPRO_MH_ONLY=Name for one.
Members already rigged and textured are only rebuilt, not sent to the cloud.
"""
import os
import time
import unreal

SUB = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
ASSETS = unreal.EditorAssetLibrary
ROOT = '/Game/MetaHumans/Cast'
GROOM = '/MetaHumanCharacter/Optional/Grooms/Bindings/%s/WI_%s.WI_%s'
GARMENT = '/MetaHumanCharacter/Optional/Clothing/WI_DefaultGarment.WI_DefaultGarment'

DENIM, KHAKI, BLACK, GREY = (0.11, 0.16, 0.27), (0.32, 0.28, 0.19), (0.04, 0.04, 0.045), (0.3, 0.3, 0.31)
# name, preset, hair (or candidates), beard, moustache, shirt, shorts, (height cm, fat,
# muscularity), extras: face_tex (older skin), gray / melanin (hair), scale (face)
CAST = [
    ('Petrovych', 'Walter', 'Hair_S_BaldingStubble', None, 'Mustache_L_Full', (0.42, 0.45, 0.5), KHAKI, (171, 1.4, -.6)),
    ('Sashko', 'Victor', 'Hair_S_BuzzCut', 'Beard_S_Stubble', None, BLACK, DENIM, (178, .2, .6)),
    ('Vova', 'Bruce', 'Hair_S_BrushCut', 'Beard_M_Stubble', None, (0.55, 0.56, 0.58), BLACK, (182, .9, .3)),
    ('Dimon', 'Lorenzo', 'Hair_S_Casual', None, None, (0.75, 0.75, 0.73), DENIM, (176, -.4, .2)),
    ('Mykola', 'Orlando', 'Hair_S_HairLoss', 'Beard_S_Stubble', 'Mustache_L_Stubble', (0.2, 0.26, 0.2), GREY, (169, 1.8, -.4),
     dict(face_tex=121, gray=.55)),
    ('Halyna', 'Jelena', 'Hair_S_UpdoBuns', None, None, (0.5, 0.18, 0.22), BLACK, (161, 1.5, -.8),
     dict(face_tex=121, gray=.8, scale=(1.05, 1.07, .96))),
    ('Olena', 'Jelena', 'Hair_M_BobStraight', None, None, (0.85, 0.83, 0.78),
     DENIM, (166, .1, -.3), dict(melanin=.55)),
    ('Natasha', 'Vivian', 'Hair_S_LowPonytail', None, None, (0.08, 0.1, 0.18), (0.7, 0.68, 0.62), (168, -.6, -.4)),
    ('Tania', 'Grace', 'Hair_S_BobLayered', None, None, (0.22, 0.35, 0.5), KHAKI, (163, .8, -.6)),
    ('Ira', 'Celeste', 'Hair_S_PulledBack', None, None, (0.6, 0.12, 0.12), DENIM, (170, -.3, -.2)),
]


def log(msg):
    unreal.log('DNIPRO_MH ' + msg)


def make_key(path):
    """Key of a wardrobe item the collection already holds (try_add then
    returns None, and the preset's own choice would stay selected)."""
    key = unreal.MetaHumanPaletteItemKey()
    key.import_text('(Variation="",PrincipalAssetOrExternalWardrobeItem="%s",bReferencesExternalWardrobeItem=True)' % path)
    return key


def choose(ch, slot, path):
    """Make path (or the first of a list that works) the only item in the
    slot, or empty the slot."""
    inst = ch.internal_collection.default_instance
    if isinstance(path, list):
        path = path[0]
    if path is None:
        try:
            inst.set_single_slot_selection(slot, unreal.MetaHumanPaletteItemKey())
        except Exception as e:
            log('cannot clear %s: %s' % (slot, e))
        return None
    item = unreal.load_asset(path)
    if item is None:
        log('missing wardrobe item ' + path)
        return None
    key = ch.internal_collection.try_add_item_from_wardrobe_item(slot, item)
    if key is None:
        key = make_key(path)
        log('%s: made a key for %s' % (slot, key.to_asset_name_string()))
    try:
        inst.set_single_slot_selection(slot, key)
    except Exception as e:
        log('cannot select %s in %s: %s' % (path, slot, e))
    return key


def shape(ch, body):
    values = dict(zip(('height', 'fat', 'muscularity'), body))
    cs = SUB.get_body_constraints(ch)
    for c in cs:
        n = str(c.name).lower()
        if n in values:
            c.is_active = True
            c.target_measurement = values[n]
    SUB.set_body_constraints(ch, cs)
    SUB.commit_body_state(ch)


def extras(ch, name, more):
    if 'face_tex' in more:
        st = ch.skin_settings
        st.skin.face_texture_index = more['face_tex']
        SUB.commit_skin_settings(ch, st)
    if 'scale' in more:
        marks = SUB.get_face_landmarks(character=ch)
        c = unreal.Vector(0, 0, 0)
        for v in marks:
            c = c + v
        c = c * (1./len(marks))
        sx, sy, sz = more['scale']
        deltas = [unreal.Vector((v.x-c.x)*(sx-1), (v.y-c.y)*(sy-1), (v.z-c.z)*(sz-1)) for v in marks]
        SUB.translate_face_landmarks(character=ch, landmark_indices=list(range(len(marks))), deltas=deltas)
        SUB.commit_face_state(character=ch)
    log('%s extras %s' % (name, more))


def tint_hair(ch, name, key, more):
    params = ch.internal_collection.default_instance.get_instance_parameters(
        item_path=unreal.MetaHumanPaletteItemPath(item_key=key))
    log('%s hair params %s' % (name, ' '.join(str(p.name) for p in params)))
    for p in params:
        n = str(p.name).lower()
        try:
            if 'gray' in more and ('white' in n or 'gray' in n or 'grey' in n):
                p.set_float(value=more['gray'])
            elif 'melanin' in more and n == 'melanin':
                p.set_float(value=more['melanin'])
        except Exception as e:
            log('%s hair param %s: %s' % (name, n, e))


def cloud(ch, name, hair, beard, moustache, shirt, pants, body, t0, more=None):
    more = more or {}
    hairs = [GROOM % ('Hair', h, h) for h in hair] if isinstance(hair, list) else GROOM % ('Hair', hair, hair)
    hair_key = choose(ch, 'Hair', hairs)
    choose(ch, 'Beard', GROOM % ('Beards', beard, beard) if beard else None)
    choose(ch, 'Mustache', GROOM % ('Mustaches', moustache, moustache) if moustache else None)
    key = choose(ch, 'Outfits', GARMENT)
    try:
        shape(ch, body)
    except Exception as e:
        log('%s body not shaped: %s' % (name, e))
    if more:
        try:
            extras(ch, name, more)
        except Exception as e:
            log('%s extras failed: %s' % (name, e))
    rig = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    rig.blocking = True
    rig.report_progress = False
    rig.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
    SUB.request_auto_rigging(ch, rig)
    log('%s rigged in %.0f s' % (name, time.time()-t0))
    tex = unreal.MetaHumanCharacterTextureRequestParams()
    tex.blocking = True
    tex.report_progress = False
    SUB.request_texture_sources(ch, tex)
    log('%s textures hires=%s in %.0f s' % (name, ch.has_high_resolution_textures, time.time()-t0))
    SUB.assemble_for_preview(character=ch)
    if hair_key is not None and ('gray' in more or 'melanin' in more):
        tint_hair(ch, name, hair_key, more)
    if key is not None:
        params = ch.internal_collection.default_instance.get_instance_parameters(
            item_path=unreal.MetaHumanPaletteItemPath(item_key=key))
        for p in params:
            n = str(p.name)
            if n == 'PrimaryColorShirt':
                p.set_color(value=unreal.LinearColor(*shirt, 1.))
            elif n == 'PrimaryColorShort':
                p.set_color(value=unreal.LinearColor(*pants, 1.))
    ASSETS.save_loaded_asset(ch, False)


def build(name, preset, hair, beard, moustache, shirt, pants, body, more=None):
    path = '%s/%s' % (ROOT, name)
    fresh = not ASSETS.does_asset_exist(path)
    if fresh:
        src = unreal.load_asset('/MetaHumanCharacter/Optional/Presets/%s.%s' % (preset, preset))
        made = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, ROOT, src)
        ASSETS.save_loaded_asset(made, False)
    ch = unreal.load_asset(path)
    t0 = time.time()
    if not SUB.try_add_object_to_edit(ch):
        raise RuntimeError('cannot edit ' + name)
    try:
        ready = not fresh and ch.has_high_resolution_textures and SUB.can_build_meta_human(character=ch)
        if not ready:
            cloud(ch, name, hair, beard, moustache, shirt, pants, body, t0, more)
        bp = unreal.MetaHumanCharacterEditorBuildParameters()
        kind = os.environ.get('DNIPRO_MH_PIPELINE', 'OPTIMIZED')
        bp.pipeline_type = getattr(unreal.MetaHumanDefaultPipelineType, kind)
        if kind == 'OPTIMIZED':
            bp.pipeline_quality = getattr(unreal.MetaHumanQualityLevel, os.environ.get('DNIPRO_MH_QUALITY', 'MEDIUM'))
        bp.absolute_build_path = '/Game/MetaHumans'
        bp.common_folder_path = '/Game/MetaHumans/Common'
        bp.enable_wardrobe_item_validation = False
        SUB.build_meta_human(character=ch, params=bp)
        log('%s built in %.0f s' % (name, time.time()-t0))
    finally:
        if SUB.is_object_added_for_editing(ch):
            SUB.remove_object_to_edit(ch)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)


only = os.environ.get('DNIPRO_MH_ONLY')
for row in CAST:
    if only and row[0] not in only.split(','):
        continue
    try:
        build(*row)
    except Exception as e:
        log('FAILED %s: %s' % (row[0], e))
log('DONE')
if os.environ.get('DNIPRO_MH_QUIT'):
    unreal.SystemLibrary.quit_editor()
