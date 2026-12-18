"""OfficeBookshelf: detailed antique mahogany bookcase with molded crown/base,
brass cage lantern, lathed glass hourglass with sand cone, rounded-spine hardcover books
with gold foil bands, and a trailing botanical ivy vine with pointed leaf blades.
Matches the exact gap between RainyWindow (x=-4.08) and WorldMapFrame (x=-3.10).
"""
from pathlib import Path
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

SLUG = 'OfficeBookshelf'
HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE))).resolve()


def make_mat(name, color, rough=0.45, metal=0.0, trans=0.0, emission=None, emit_str=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Transmission Weight'].default_value = trans
    if emission is not None:
        bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emit_str
    m.diffuse_color = (*color, 1.0)
    return m


def add_uv_box(col, root, name, loc, dim, mat, bevel=0.004, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = dim
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    o.parent = root
    o.data.materials.append(mat)
    if bevel > 0:
        mod = o.modifiers.new('Bevel', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if not o.data.uv_layers:
        o.data.uv_layers.new(name='UVMap')
    return o


def add_lathe(col, root, name, profile, mat, segs=32, loc=(0, 0, 0)):
    verts = []
    for r, z in profile:
        for i in range(segs):
            a = math.tau * i / segs
            verts.append((r * math.cos(a) + loc[0], r * math.sin(a) + loc[1], z + loc[2]))
    faces = [
        (j * segs + i, j * segs + (i + 1) % segs, (j + 1) * segs + (i + 1) % segs, (j + 1) * segs + i)
        for j in range(len(profile) - 1)
        for i in range(segs)
    ]
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = root
    me.materials.append(mat)
    return o


def add_book(col, root, name, loc, thick, height, depth, cover_mat, page_mat, gold_mat, tilt_deg=0.0, flat=False):
    """Hardcover vintage book baked directly under root (no intermediate Empty, avoids FBX 0.01 scale bug)."""
    if flat:
        # Horizontal stacked book: loc is bottom-center of stack layer
        rot = Matrix.Rotation(math.radians(tilt_deg), 4, 'Z')
        pivot = Vector(loc)
        parts = [
            ('_Pages', (0.0, 0.004, thick * 0.5), (height * 0.95, depth * 0.92, thick * 0.78), page_mat, 0.001),
            ('_BoardB', (0.0, 0.0, thick * 0.06), (height, depth, thick * 0.12), cover_mat, 0.0015),
            ('_BoardT', (0.0, 0.0, thick * 0.94), (height, depth, thick * 0.12), cover_mat, 0.0015),
            ('_Spine', (0.0, -depth * 0.48, thick * 0.5), (height, 0.014, thick), cover_mat, 0.004),
            ('_Band_24', (-height * 0.26, -depth * 0.49, thick * 0.5), (0.009, 0.006, thick * 0.94), gold_mat, 0.001),
            ('_Band_76', (height * 0.26, -depth * 0.49, thick * 0.5), (0.009, 0.006, thick * 0.94), gold_mat, 0.001),
        ]
    else:
        # Upright book: loc is bottom-center, spine faces -Y
        rot = Matrix.Rotation(math.radians(tilt_deg), 4, 'Y')
        pivot = Vector(loc)
        bt = thick * 0.11
        parts = [
            ('_Pages', (0.0, 0.004, height * 0.5), (thick * 0.80, depth * 0.92, height * 0.95), page_mat, 0.001),
            ('_BoardL', (-thick * 0.445, 0.0, height * 0.5), (bt, depth, height), cover_mat, 0.0015),
            ('_BoardR', (thick * 0.445, 0.0, height * 0.5), (bt, depth, height), cover_mat, 0.0015),
            ('_Spine', (0.0, -depth * 0.48, height * 0.5), (thick, 0.014, height), cover_mat, 0.004),
            ('_Band_24', (0.0, -depth * 0.492, height * 0.24), (thick * 0.96, 0.006, 0.010), gold_mat, 0.001),
            ('_Band_76', (0.0, -depth * 0.492, height * 0.76), (thick * 0.96, 0.006, 0.010), gold_mat, 0.001),
        ]
    for suffix, lpos, dim, mat, bevel in parts:
        world_pos = pivot + (rot @ Vector(lpos))
        eul = rot.to_euler()
        add_uv_box(col, root, name + suffix, world_pos, dim, mat, bevel=bevel, rot=eul)


def add_leaf_blade(col, root, name, loc, rot, scale, mat):
    """Pointed flat botanical ivy leaf blade (NOT a sphere)."""
    verts = [
        (0.0, 0.0, 0.0),          # stem base
        (-0.022, -0.012, 0.002),  # left lobe
        (-0.018, -0.036, 0.001),  # left taper
        (0.0, -0.056, -0.005),    # pointed tip drooping slightly
        (0.018, -0.036, 0.001),   # right taper
        (0.022, -0.012, 0.002),   # right lobe
        (0.0, -0.024, 0.004),     # subtle raised midrib
    ]
    faces = [
        (0, 1, 6), (1, 2, 6), (2, 3, 6),
        (6, 3, 4), (6, 4, 5), (0, 6, 5),
    ]
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata([(v[0] * scale, v[1] * scale, v[2] * scale) for v in verts], [], faces)
    uv_layer = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u = (co.x / (0.044 * scale)) + 0.5
            v = -co.y / (0.056 * scale)
            uv_layer.data[li].uv = (u, v)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = root
    o.location = loc
    o.rotation_euler = rot
    me.materials.append(mat)
    return o


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    col = bpy.data.collections.new('ART_' + SLUG)
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new('ROOT_' + SLUG, None)
    col.objects.link(root)

    wood = make_mat('OB_Mahogany', (0.14, 0.068, 0.034), rough=0.42)
    wood_dark = make_mat('OB_RecessPanel', (0.075, 0.038, 0.020), rough=0.58)
    brass = make_mat('OB_AgedBrass', (0.68, 0.48, 0.21), rough=0.30, metal=0.90)
    gold = make_mat('OB_GoldFoil', (0.82, 0.62, 0.24), rough=0.26, metal=0.92)
    lantern_glow = make_mat('OB_LanternAmber', (1.0, 0.72, 0.28), rough=0.18, emission=(1.0, 0.66, 0.22), emit_str=4.5)
    glass = make_mat('OB_ClearGlass', (0.86, 0.93, 0.96), rough=0.06, trans=0.92)
    sand = make_mat('OB_GoldenSand', (0.76, 0.60, 0.34), rough=0.88)
    pages = make_mat('OB_BookPages', (0.58, 0.50, 0.37), rough=0.86)
    ivy = make_mat('OB_IvyLeaf', (0.08, 0.17, 0.06), rough=0.58)
    covers = [
        make_mat('OB_Book_Oxblood', (0.18, 0.042, 0.036), rough=0.66),
        make_mat('OB_Book_Forest', (0.055, 0.11, 0.062), rough=0.68),
        make_mat('OB_Book_Navy', (0.045, 0.072, 0.14), rough=0.66),
        make_mat('OB_Book_Chestnut', (0.16, 0.082, 0.038), rough=0.62),
    ]

    # Exact cabinet dimensions matching DetectiveOffice gap (width=0.80m, height=3.22m, depth=0.24m)
    w, h, d = 0.80, 3.22, 0.24
    # Recessed back panel with 3 horizontal stiles
    add_uv_box(col, root, 'Cabinet_Back', (0, d * 0.44, h * 0.5), (w - 0.04, 0.025, h - 0.04), wood_dark, bevel=0.002)
    # Left & right side walls + front fluted pilasters
    for s in (-1, 1):
        add_uv_box(col, root, f'Cabinet_Side_{s}', (s * (w * 0.5 - 0.03), 0, h * 0.5), (0.06, d, h), wood, bevel=0.005)
        add_uv_box(col, root, f'Cabinet_Pilaster_{s}', (s * (w * 0.5 - 0.032), -d * 0.48, h * 0.5), (0.068, 0.024, h - 0.10), wood, bevel=0.006)
    # Stepped molded crown cornice at top
    add_uv_box(col, root, 'Crown_Lower', (0, -0.015, h + 0.015), (w + 0.05, d + 0.04, 0.045), wood, bevel=0.006)
    add_uv_box(col, root, 'Crown_Upper', (0, -0.030, h + 0.065), (w + 0.11, d + 0.09, 0.060), wood, bevel=0.008)
    # Stepped molded plinth base
    add_uv_box(col, root, 'Base_Plinth', (0, -0.015, 0.04), (w + 0.06, d + 0.05, 0.08), wood, bevel=0.007)

    # 3 interior shelves with front bullnose molding
    for sz in (0.82, 1.66, 2.48):
        add_uv_box(col, root, f'Shelf_{int(sz * 100)}', (0, 0, sz), (w - 0.08, d - 0.02, 0.038), wood, bevel=0.004)
        add_uv_box(col, root, f'ShelfLip_{int(sz * 100)}', (0, -d * 0.47, sz), (w - 0.06, 0.022, 0.052), wood, bevel=0.005)

    # Top shelf (z=2.50): Vintage hardcover books with gold spine bands + right-side horizontal stack
    top_z = 2.502
    books_top = [
        (-0.27, 0.058, 0.35, 0.18, 0, 0.0),
        (-0.21, 0.050, 0.31, 0.17, 1, 0.0),
        (-0.15, 0.062, 0.37, 0.18, 2, 0.0),
        (-0.085, 0.048, 0.29, 0.16, 3, 0.0),
        (-0.025, 0.056, 0.34, 0.17, 0, 0.0),
        (0.042, 0.052, 0.32, 0.17, 2, -11.0),
    ]
    for i, (bx, bw, bh, bd, ci, tilt) in enumerate(books_top):
        add_book(col, root, f'Book_Top_{i}', (bx, -0.02, top_z), bw, bh, bd, covers[ci], pages, gold, tilt)
    # Horizontal stacked pair on right side of top shelf (like concept art!)
    add_book(col, root, 'Book_TopStack_0', (0.20, -0.02, top_z), 0.056, 0.25, 0.18, covers[1], pages, gold, tilt_deg=4.0, flat=True)
    add_book(col, root, 'Book_TopStack_1', (0.19, -0.025, top_z + 0.056), 0.048, 0.22, 0.16, covers[3], pages, gold, tilt_deg=-6.0, flat=True)
    add_book(col, root, 'Book_TopStack_2', (0.20, -0.02, top_z + 0.104), 0.044, 0.20, 0.15, covers[0], pages, gold, tilt_deg=8.0, flat=True)

    # Middle shelf (z=1.685): Detailed vintage hexagonal brass cage lantern
    lz = 1.685
    lx, ly = 0.02, -0.025
    add_lathe(col, root, 'Lantern_Base', [(0.0, 0.0), (0.095, 0.0), (0.095, 0.022), (0.072, 0.048), (0.078, 0.060), (0.062, 0.065), (0.0, 0.065)], brass, segs=24, loc=(lx, ly, lz))
    add_lathe(col, root, 'Lantern_GlassCore', [(0.0, 0.064), (0.058, 0.064), (0.062, 0.17), (0.058, 0.29), (0.0, 0.29)], lantern_glow, segs=24, loc=(lx, ly, lz))
    add_lathe(col, root, 'Lantern_DomeCap', [(0.0, 0.285), (0.088, 0.285), (0.094, 0.300), (0.072, 0.340), (0.036, 0.375), (0.020, 0.405), (0.0, 0.415)], brass, segs=24, loc=(lx, ly, lz))
    # 6 slim brass cage ribs around glowing core
    for k in range(6):
        ang = math.tau * k / 6.0
        rx = lx + 0.070 * math.cos(ang)
        ry = ly + 0.070 * math.sin(ang)
        add_lathe(col, root, f'Lantern_Rib_{k}', [(0.005, 0.060), (0.005, 0.295)], brass, segs=8, loc=(rx, ry, lz))
    # Top carrying ring
    bpy.ops.mesh.primitive_torus_add(major_radius=0.026, minor_radius=0.0045, location=(lx, ly, lz + 0.432), rotation=(math.pi * 0.5, 0, 0))
    ring = bpy.context.object
    ring.name = 'Lantern_Ring'
    for c in list(ring.users_collection):
        c.objects.unlink(ring)
    col.objects.link(ring)
    ring.parent = root
    ring.data.materials.append(brass)
    if not ring.data.uv_layers:
        ring.data.uv_layers.new(name='UVMap')

    # Lower shelf (z=0.845): Detailed lathed glass & brass hourglass with golden sand cone + books
    hz = 0.845
    hx, hy = 0.16, -0.02
    add_lathe(col, root, 'Hourglass_Foot', [(0.0, 0.0), (0.070, 0.0), (0.068, 0.014), (0.056, 0.026), (0.0, 0.026)], brass, segs=28, loc=(hx, hy, hz))
    add_lathe(col, root, 'Hourglass_Cap', [(0.0, 0.274), (0.056, 0.274), (0.068, 0.286), (0.070, 0.300), (0.0, 0.300)], brass, segs=28, loc=(hx, hy, hz))
    add_lathe(col, root, 'Hourglass_Glass', [
        (0.0, 0.026), (0.048, 0.026), (0.052, 0.072), (0.036, 0.118), (0.009, 0.148),
        (0.009, 0.152), (0.036, 0.182), (0.052, 0.228), (0.048, 0.274), (0.0, 0.274),
    ], glass, segs=32, loc=(hx, hy, hz))
    add_lathe(col, root, 'Hourglass_SandPile', [(0.0, 0.028), (0.045, 0.028), (0.034, 0.056), (0.002, 0.092), (0.0, 0.092)], sand, segs=24, loc=(hx, hy, hz))
    for k in range(3):
        ang = math.tau * k / 3.0 + 0.5
        rx = hx + 0.056 * math.cos(ang)
        ry = hy + 0.056 * math.sin(ang)
        add_lathe(col, root, f'Hourglass_Pillar_{k}', [(0.005, 0.020), (0.007, 0.150), (0.005, 0.280)], brass, segs=10, loc=(rx, ry, hz))

    for i, (bx, bw, bh, ci) in enumerate([
        (-0.27, 0.056, 0.34, 2),
        (-0.21, 0.050, 0.30, 0),
        (-0.15, 0.058, 0.35, 3),
        (-0.09, 0.046, 0.28, 1),
    ]):
        add_book(col, root, f'Book_Low_{i}', (bx, -0.02, hz), bw, bh, 0.17, covers[ci], pages, gold, 0.0)

    # Lush double trailing botanical ivy vines draping down the front-left opening (facing camera)
    ivy_strands = [
        # (x_base, length, sway_amp, phase, leaf_count)
        (-0.23, 1.12, 0.068, 0.0, 26),
        (-0.15, 0.68, 0.045, 1.7, 16),
    ]
    leaf_idx = 0
    for s_idx, (x_base, length, sway_amp, phase, count) in enumerate(ivy_strands):
        for i in range(count):
            t = i / max(1, count - 1)
            vx = x_base + math.sin(i * 1.15 + phase) * sway_amp
            vy = -0.132 - math.cos(i * 0.85 + phase) * 0.018
            vz = 2.52 - t * length
            yaw = (i % 2 * 2 - 1) * math.radians(36 + (i * 17) % 30)
            # Tilt blades steeply downward & slightly toward camera (-Y) so they catch light & read clearly
            pitch = math.radians(-68 + math.sin(i * 1.3 + phase) * 18)
            roll = math.radians((i % 3 - 1) * 16)
            sc = 1.25 + 0.55 * (1.0 - t * 0.45)
            add_leaf_blade(col, root, f'Ivy_Leaf_{leaf_idx:02d}', (vx, vy, vz), (pitch, roll, yaw), sc, ivy)
            leaf_idx += 1

    source = Path(__file__).read_text(encoding='utf-8-sig')
    (OUT / 'build_asset.py').write_text(source, encoding='utf-8')
    text = bpy.data.texts.get('GENERATE_' + SLUG + '.py') or bpy.data.texts.new('GENERATE_' + SLUG + '.py')
    text.clear()
    text.write(source)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (SLUG + '.blend')))
    print(f'Built {SLUG}.blend')


if __name__ == '__main__':
    build()
