import unreal
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
seen, todo = set(), ['/Fab/Materials/Standard/M_MS_Base']
while todo:
    p = todo.pop()
    if p in seen: continue
    seen.add(p)
    for d in reg.get_dependencies(p, opts) or []:
        d = str(d)
        if d.startswith('/Fab'): todo.append(d)
        unreal.log('DNIPRO_DEP %s -> %s' % (p, d))
