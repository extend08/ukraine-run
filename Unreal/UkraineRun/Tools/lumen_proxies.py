"""Bake hidden static copies of the city blocks for Lumen (no ray tracing).

The game draws the city with procedural meshes, which have no distance
fields. UDniproBake cuts every road tile into 35 m cells, saves them in
/Game/Dnipro/Lumen and writes DniproData/lumen.json. Only missing cells are
built; delete Content/Dnipro/Lumen to rebuild after the world data changes.
"""
import unreal

unreal.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
cells = unreal.DniproBake.bake_lumen_proxies(True)
if cells < 0:
    raise RuntimeError('Dnipro Lumen cells failed. See DNIPRO_LUMEN_FAIL in the log.')
unreal.log('DNIPRO_LUMEN_OK cells=%d' % cells)
