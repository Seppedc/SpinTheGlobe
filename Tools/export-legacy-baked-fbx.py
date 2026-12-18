"""Export canonical .blend collection with bake_space_transform=True to match existing Unity prefab axis conventions."""
import sys
from pathlib import Path
import bpy

args = sys.argv[sys.argv.index('--') + 1:]
asset = args[args.index('--asset') + 1]
out = Path(args[args.index('--output') + 1])

col = bpy.data.collections.get('ART_' + asset)
assert col, f'Missing ART_{asset}'
bpy.ops.object.select_all(action='DESELECT')
for obj in col.all_objects:
    obj.select_set(True)
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.fbx(
    filepath=str(out.resolve()),
    use_selection=True,
    object_types={'MESH', 'EMPTY'},
    apply_unit_scale=True,
    axis_forward='-Z',
    axis_up='Y',
    global_scale=1.0,
    bake_space_transform=True,
    mesh_smooth_type='FACE',
    add_leaf_bones=False,
    bake_anim=False,
    use_mesh_modifiers=True,
    path_mode='RELATIVE',
)
print(f'Exported baked FBX: {out}')
