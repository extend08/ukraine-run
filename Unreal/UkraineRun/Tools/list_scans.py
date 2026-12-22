"""List the scanned static meshes under /Game/Fab with their size and Nanite state."""
import json
import unreal

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
out = []
for data in reg.get_assets_by_path('/Game/Fab', recursive=True):
    if str(data.asset_class_path.asset_name) != 'StaticMesh':
        continue
    mesh = data.get_asset()
    box = mesh.get_bounding_box()
    size = box.max - box.min
    nanite = mesh.get_editor_property('nanite_settings').enabled
    out.append({'path': str(data.package_name) + '.' + str(data.asset_name),
                'size': [round(size.x, 1), round(size.y, 1), round(size.z, 1)], 'nanite': nanite,
                'tris': mesh.get_num_triangles(0) if hasattr(mesh, 'get_num_triangles') else -1})
open(unreal.Paths.project_saved_dir() + 'scans_list.json', 'w').write(json.dumps(out, indent=1))
unreal.log('DNIPRO_SCANLIST %d' % len(out))
