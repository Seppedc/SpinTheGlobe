"""WhiskeyBottle: vintage dark-amber whiskey bottle matching ConceptArt_CleanStand.jpg.
Deterministic metric geometry, base-origin root, blank aged-parchment label (no branding),
foil neck capsule, brass collar ring, inner whiskey volume, and turned walnut stopper.
"""
from pathlib import Path
import math
import os
import bpy

SLUG = 'WhiskeyBottle'
HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE)))


def make_mat(name, color, rough=0.35, metal=0.0, trans=0.0, ior=1.50):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Transmission Weight'].default_value = trans
    bsdf.inputs['IOR'].default_value = ior
    m.diffuse_color = (*color, 1.0)
    return m


def build_lathe(col, root, name, profile, mat, segs=64, pivot=0.0):
    verts = []
    for r, z in profile:
        for i in range(segs):
            a = math.tau * i / segs
            verts.append((r * math.cos(a), r * math.sin(a), z - pivot))
    faces = []
    for j in range(len(profile) - 1):
        for i in range(segs):
            nxt = (i + 1) % segs
            faces.append((j * segs + i, j * segs + nxt, (j + 1) * segs + nxt, (j + 1) * segs + i))
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            j = vi // segs
            i = vi % segs
            uv.data[li].uv = (i / segs, j / max(1, len(profile) - 1))
    me.update()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.parent = root
    obj.location.z = pivot
    me.materials.append(mat)
    return obj


def build_label(col, root, name, radius, z0, z1, arc_deg, mat, segs=40):
    """Curved parchment front label facing -Y (Game camera front)."""
    verts = []
    arc = math.radians(arc_deg)
    a_start = -math.pi * 0.5 - arc * 0.5
    rows = 4
    for r_idx in range(rows + 1):
        z = z0 + (z1 - z0) * (r_idx / rows)
        for i in range(segs + 1):
            a = a_start + arc * (i / segs)
            verts.append((radius * math.cos(a), radius * math.sin(a), z))
    faces = []
    stride = segs + 1
    for r_idx in range(rows):
        for i in range(segs):
            p0 = r_idx * stride + i
            faces.append((p0, p0 + 1, p0 + stride + 1, p0 + stride))
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            r_idx = vi // stride
            i = vi % stride
            uv.data[li].uv = (i / segs, r_idx / rows)
    me.update()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.parent = root
    me.materials.append(mat)
    return obj


def build():
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    col = bpy.data.collections.new('ART_' + SLUG)
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new('ROOT_' + SLUG, None)
    col.objects.link(root)

    # Materials matching ConceptArt_CleanStand.jpg
    glass = make_mat('WB_DarkAmberGlass', (0.28, 0.11, 0.03), rough=0.08, trans=0.82, ior=1.52)
    liquid = make_mat('WB_AmberWhiskey', (0.58, 0.18, 0.02), rough=0.10, trans=0.75, ior=1.36)
    foil = make_mat('WB_FoilCapsule', (0.06, 0.11, 0.07), rough=0.38, metal=0.65)
    brass = make_mat('WB_BrassCollar', (0.64, 0.45, 0.19), rough=0.28, metal=0.92)
    walnut = make_mat('WB_WalnutStopper', (0.12, 0.06, 0.028), rough=0.40, metal=0.0)
    label_mat = make_mat('WB_ParchmentLabel', (0.82, 0.75, 0.60), rough=0.82, metal=0.0)
    border_mat = make_mat('WB_LabelBorder', (0.34, 0.25, 0.15), rough=0.78, metal=0.0)

    # Classic vintage whiskey bottle profile (0.094m diameter, 0.268m total height)
    build_lathe(
        col,
        root,
        'Bottle_AmberGlass',
        [
            (0.0002, 0.0),
            (0.038, 0.0),
            (0.045, 0.002),
            (0.0475, 0.007),
            (0.0475, 0.015),
            (0.0468, 0.022),
            (0.0468, 0.138),
            (0.0455, 0.150),
            (0.0410, 0.163),
            (0.0300, 0.178),
            (0.0195, 0.192),
            (0.0172, 0.202),
            (0.0172, 0.244),
            (0.0192, 0.247),
            (0.0192, 0.253),
            (0.0170, 0.255),
            (0.0130, 0.255),
        ],
        glass,
        segs=72,
    )

    # Inner amber whiskey fill (~70% full)
    build_lathe(
        col,
        root,
        'Bottle_WhiskeyFill',
        [
            (0.0002, 0.016),
            (0.038, 0.016),
            (0.0432, 0.023),
            (0.0432, 0.128),
            (0.0422, 0.130),
            (0.0002, 0.130),
        ],
        liquid,
        segs=64,
    )

    # Blank aged-parchment front label + subtle dark sepia frame border behind it
    build_label(col, root, 'Bottle_LabelBorder', 0.0473, 0.034, 0.122, 118, border_mat)
    build_label(col, root, 'Bottle_ParchmentLabel', 0.0476, 0.037, 0.119, 112, label_mat)

    # Foil capsule on upper neck + crisp thin aged-brass collar ring
    build_lathe(
        col,
        root,
        'Bottle_FoilCapsule',
        [
            (0.0178, 0.208),
            (0.0182, 0.210),
            (0.0182, 0.243),
            (0.0200, 0.246),
            (0.0200, 0.254),
            (0.0180, 0.256),
            (0.0002, 0.256),
        ],
        foil,
        segs=64,
    )
    build_lathe(
        col,
        root,
        'Bottle_BrassCollar',
        [
            (0.0183, 0.205),
            (0.0191, 0.206),
            (0.0191, 0.211),
            (0.0183, 0.212),
        ],
        brass,
        segs=64,
    )

    # Turned dark walnut bar-top stopper
    stopper = build_lathe(
        col,
        root,
        'Stopper_WalnutCap',
        [
            (0.0002, 0.254),
            (0.0185, 0.254),
            (0.0212, 0.256),
            (0.0218, 0.264),
            (0.0204, 0.268),
            (0.0155, 0.270),
            (0.0002, 0.270),
        ],
        walnut,
        segs=64,
        pivot=0.254,
    )
    stopper['pivot_description'] = 'Extraction pivot at bottle mouth, Z=0.254m'

    OUT.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).read_text(encoding='utf-8-sig')
    (OUT / 'build_asset.py').write_text(source, encoding='utf-8')
    text = bpy.data.texts.get('GENERATE_' + SLUG + '.py') or bpy.data.texts.new('GENERATE_' + SLUG + '.py')
    text.clear()
    text.write(source)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (SLUG + '.blend')))


if __name__ == '__main__':
    build()
