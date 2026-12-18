"""WhiskeyGlass: deterministic metric cut-crystal rocks tumbler with amber whiskey,
melted ice cubes, and a turned dark-walnut coaster with a subtle aged-brass rim.
"""
from pathlib import Path
import os
import math
import bpy

S = 'WhiskeyGlass'


def main():
    out = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', Path(__file__).parent))
    out.mkdir(parents=True, exist_ok=True)
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1

    col = bpy.data.collections.new('ART_' + S)
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new('ROOT_' + S, None)
    col.objects.link(root)

    def mat_trans(name, c, r, t, ior):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (*c, 1)
        p.inputs['Roughness'].default_value = r
        p.inputs['Transmission Weight'].default_value = t
        p.inputs['IOR'].default_value = ior
        m.diffuse_color = (*c, 1)
        return m

    def mat_solid(name, c, rough=0.45, metal=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (*c, 1)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        m.diffuse_color = (*c, 1)
        return m

    glass = mat_trans('WG_HeavyCrystal', (0.90, 0.96, 0.98), 0.055, 1.0, 1.54)
    liquid = mat_trans('WG_AmberWhiskey', (0.64, 0.21, 0.022), 0.09, 0.86, 1.36)
    ice = mat_trans('WG_ClearIce', (0.82, 0.92, 0.96), 0.11, 0.90, 1.31)
    coaster_wood = mat_solid('WG_CoasterWalnut', (0.11, 0.055, 0.026), rough=0.42, metal=0.0)
    coaster_brass = mat_solid('WG_CoasterBrass', (0.62, 0.44, 0.18), rough=0.30, metal=0.92)

    def lathe(name, profile, n, material, facet_rows=(), facet_count=20):
        verts = []
        for j, (r, z) in enumerate(profile):
            for i in range(n):
                a = math.tau * i / n
                rr = r
                if j in facet_rows:
                    phase = math.pi / facet_count if (j % 2 == 0) else 0.0
                    sector = math.tau / facet_count
                    local = (a + phase) % sector - sector * 0.5
                    rr = r * math.cos(sector * 0.5) / math.cos(local)
                verts.append((rr * math.cos(a), rr * math.sin(a), z))
        faces = [
            (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
            for j in range(len(profile) - 1)
            for i in range(n)
        ]
        me = bpy.data.meshes.new(name + 'Mesh')
        me.from_pydata(verts, [], faces)
        me.update()
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        o.parent = root
        me.materials.append(material)
        return o

    # Turned dark-walnut coaster with recessed glass seat (Z = 0 .. 0.006m)
    coaster = lathe(
        'Coaster_Walnut',
        [
            (0.0, 0.0),
            (0.050, 0.0),
            (0.053, 0.0012),
            (0.054, 0.0042),
            (0.0525, 0.0060),
            (0.0455, 0.0060),
            (0.0445, 0.0046),
            (0.0, 0.0046),
        ],
        64,
        coaster_wood,
    )
    # Thin aged-brass inlay band on coaster rim
    lathe(
        'Coaster_BrassRim',
        [
            (0.0538, 0.0022),
            (0.0544, 0.0024),
            (0.0544, 0.0038),
            (0.0538, 0.0040),
        ],
        64,
        coaster_brass,
    )

    z0 = 0.0047  # glass rests cleanly in coaster seat
    # Closed heavy-base faceted crystal rocks glass with subtle diamond-cut lower band & rolled rim
    g = lathe(
        'CrystalRocksGlass',
        [
            (0.0, z0),
            (0.0345, z0),
            (0.0395, z0 + 0.0015),
            (0.0418, z0 + 0.005),
            (0.0422, z0 + 0.013),
            (0.0428, z0 + 0.025),
            (0.0434, z0 + 0.042),
            (0.0440, z0 + 0.060),
            (0.0446, z0 + 0.078),
            (0.0446, z0 + 0.090),
            (0.0442, z0 + 0.092),
            (0.0430, z0 + 0.0932),
            (0.0418, z0 + 0.0924),
            (0.0410, z0 + 0.0905),
            (0.0408, z0 + 0.072),
            (0.0385, z0 + 0.022),
            (0.0360, z0 + 0.015),
            (0.0, z0 + 0.015),
        ],
        80,
        glass,
        facet_rows=(4, 5, 6, 7, 8),
        facet_count=20,
    )
    bpy.context.view_layer.objects.active = g
    g.select_set(True)
    b = g.modifiers.new('Polished facet edges', 'BEVEL')
    b.width = 0.00028
    b.segments = 2
    bpy.ops.object.modifier_apply(modifier=b.name)
    g.select_set(False)

    # Rich amber whiskey volume with gentle meniscus
    lathe(
        'AmberWhiskey',
        [
            (0.0, z0 + 0.0158),
            (0.0354, z0 + 0.0158),
            (0.0376, z0 + 0.022),
            (0.0394, z0 + 0.056),
            (0.0391, z0 + 0.0572),
            (0.0378, z0 + 0.0562),
            (0.0, z0 + 0.0560),
        ],
        80,
        liquid,
    )

    # Three natural melted ice cubes floating in the whiskey
    for index, (loc, dim, rot) in enumerate([
        ((-0.014, -0.010, z0 + 0.058), (0.025, 0.026, 0.027), (0.18, 0.10, 0.30)),
        ((0.014, 0.010, z0 + 0.060), (0.026, 0.024, 0.028), (-0.14, 0.20, -0.24)),
        ((-0.008, 0.018, z0 + 0.053), (0.023, 0.022, 0.024), (0.09, -0.15, 0.44)),
    ]):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        o = bpy.context.object
        o.name = f'IceCube_{index + 1:02d}'
        o.dimensions = dim
        o.rotation_euler = rot
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.parent = root
        o.data.materials.append(ice)
        bmod = o.modifiers.new('Melted ice edges', 'BEVEL')
        bmod.width = 0.0032
        bmod.segments = 4
        bpy.ops.object.modifier_apply(modifier=bmod.name)

    # Assign basic cylindrical/box UVs on every mesh for clean Unity export
    for obj in col.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            obj.data.uv_layers.new(name='UVMap')

    source = Path(__file__).read_text(encoding='utf-8-sig')
    bpy.data.texts.new('GENERATE_' + S + '.py').write(source)
    (out / 'build_asset.py').write_text(source, encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(out / (S + '.blend')))

    bpy.ops.object.select_all(action='DESELECT')
    for o in col.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(
        filepath=str(out / (S + '.fbx')),
        use_selection=True,
        axis_forward='-Z',
        axis_up='Y',
        apply_unit_scale=True,
        bake_space_transform=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


if __name__ == '__main__':
    main()
