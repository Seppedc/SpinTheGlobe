"""DetectiveDesk: beveled walnut/mahogany tabletop with recessed scuffed dark-leather
blotter inlay and aged-brass perimeter trim matching ConceptArt_CleanStand.jpg.
Preserves exact 2.8 x 1.15 x 0.105m footprint so no scene props shift.
"""
from pathlib import Path
import os
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE))).resolve()
OUT.mkdir(parents=True, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

col = bpy.data.collections.new('ART_DetectiveDesk')
scene.collection.children.link(col)
root = bpy.data.objects.new('ROOT_DetectiveDesk', None)
col.objects.link(root)


def make_mat(name, color, metal=0.0, rough=0.38):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*color, 1.0)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*color, 1.0)
    return m


wood = make_mat('DD01_Walnut', (0.14, 0.055, 0.024), 0.0, 0.34)
dark = make_mat('DD01_Endgrain', (0.075, 0.028, 0.013), 0.0, 0.42)
brass = make_mat('DD01_AgedBrass', (0.58, 0.40, 0.16), 0.88, 0.30)
leather = make_mat('DD01_LeatherBlotter', (0.11, 0.052, 0.026), 0.0, 0.56)

texdir = OUT / 'Textures'
texdir.mkdir(exist_ok=True)


def save_image(name, rgb, non_color=False):
    h, w, _ = rgb.shape
    im = bpy.data.images.new(name, width=w, height=h, alpha=True)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(texdir / (name + '.png'))
    im.file_format = 'PNG'
    if non_color:
        im.colorspace_settings.name = 'Non-Color'
    im.save()
    im.pack()
    return im


# 1) Rich walnut wood grain maps
N = 1024
y, x = np.mgrid[0:N, 0:N].astype(np.float32)
x /= N
y /= N
rng = np.random.default_rng(701)
warp = y + 0.012 * np.sin(x * 18.0) + 0.006 * np.sin(x * 41.0 + y * 8.0)
grain = np.sin(warp * 820.0 + np.sin(x * 14.0) * 2.1) * 0.038 + np.sin(warp * 210.0 + np.sin(x * 7.0) * 3.0) * 0.06
cloud = 0.07 * np.sin(x * 9.0 + y * 4.0) * np.sin(y * 16.0)
v = np.clip(0.56 + grain + cloud + rng.normal(0, 0.009, (N, N)), 0.24, 0.88)

w_base = save_image('DD01_Walnut_BaseColor', v[..., None] * np.array([0.52, 0.25, 0.11], dtype=np.float32))
w_rough = save_image('DD01_Walnut_Roughness', np.repeat(np.clip(0.32 + grain * 0.75, 0.22, 0.52)[..., None], 3, axis=2), non_color=True)

bs_wood = wood.node_tree.nodes.get('Principled BSDF')
for im, sock in [(w_base, 'Base Color'), (w_rough, 'Roughness')]:
    n = wood.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = im
    wood.node_tree.links.new(n.outputs['Color'], bs_wood.inputs[sock])

# 2) Scuffed dark-brown antique leather blotter maps
l_pebble = (
    np.sin(x * 380.0 + np.sin(y * 95.0) * 1.4) * np.cos(y * 360.0 + np.sin(x * 88.0) * 1.4) * 0.045
    + rng.normal(0, 0.020, (N, N))
)
l_cloud = 0.08 * np.sin(x * 7.0 + y * 5.0) * np.cos(y * 11.0 - x * 3.0)
scuffs = np.zeros((N, N), dtype=np.float32)
for _ in range(120):
    px = int(rng.integers(20, N - 90))
    py = int(rng.integers(20, N - 20))
    ln = int(rng.integers(12, 85))
    scuffs[py:py + 1, px:px + ln] = rng.uniform(0.03, 0.11)
# Soft center wear polish (slightly brighter/smoother where detective's hands & globe sit)
rad = np.sqrt(((x - 0.5) * 1.8) ** 2 + ((y - 0.5) * 2.1) ** 2)
center_wear = np.clip(1.0 - rad, 0.0, 1.0) ** 1.4
lv = np.clip(0.46 + l_pebble + l_cloud + scuffs + center_wear * 0.12, 0.18, 0.85)
l_base = save_image('DD01_Leather_BaseColor', lv[..., None] * np.array([0.44, 0.22, 0.11], dtype=np.float32))
l_rough = save_image('DD01_Leather_Roughness', np.repeat(np.clip(0.62 - center_wear * 0.22 + l_pebble * 0.9, 0.34, 0.78)[..., None], 3, axis=2), non_color=True)

bs_leather = leather.node_tree.nodes.get('Principled BSDF')
for im, sock in [(l_base, 'Base Color'), (l_rough, 'Roughness')]:
    n = leather.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = im
    leather.node_tree.links.new(n.outputs['Color'], bs_leather.inputs[sock])


def box(name, at, dim, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object
    o.name = 'DD01_' + name
    o.dimensions = dim
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    o.parent = root
    o.data.materials.append(mat)
    uv = o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap')
    for p in o.data.polygons:
        for li in p.loop_indices:
            co = o.data.vertices[o.data.loops[li].vertex_index].co
            if abs(p.normal.z) > 0.5:
                uv.data[li].uv = (co.x / dim[0] + 0.5, co.y / dim[1] + 0.5)
            elif abs(p.normal.y) > 0.5:
                uv.data[li].uv = (co.x / dim[0] + 0.5, co.z / max(0.01, dim[2]) + 0.5)
            else:
                uv.data[li].uv = (co.y / dim[1] + 0.5, co.z / max(0.01, dim[2]) + 0.5)
    if bevel:
        m = o.modifiers.new('Crafted edge radius', 'BEVEL')
        m.width = bevel
        m.segments = 4
        o.modifiers.new('Face weighted normals', 'WEIGHTED_NORMAL')
    return o


# Exact preserved tabletop footprint (2.8 x 1.15m, top surface at Z = 0.105m)
box('Walnut_ThickTop', (0, 0, 0.0575), (2.80, 1.15, 0.095), wood, 0.012)
box('Lower_OgeeStep', (0, 0, 0.0075), (2.74, 1.09, 0.015), dark, 0.005)
box('Leather_BlotterInlay', (0, 0, 0.1056), (2.48, 0.90, 0.0012), leather, 0.0004)

# Aged-brass gold-tooled double border trim framing the leather blotter (zero Z-fighting)
for s in (-1, 1):
    # Outer brass inlay around blotter
    box(f'Brass_OuterLong_{s}', (0, s * 0.456, 0.1064), (2.51, 0.009, 0.0016), brass, 0.0005)
    box(f'Brass_OuterEnd_{s}', (s * 1.251, 0, 0.1064), (0.009, 0.92, 0.0016), brass, 0.0005)
    # Subtle inner gold-tooled pinstripe on blotter
    box(f'Brass_InnerLong_{s}', (0, s * 0.422, 0.1066), (2.40, 0.004, 0.0008), brass, 0.0002)
    box(f'Brass_InnerEnd_{s}', (s * 1.200, 0, 0.1066), (0.004, 0.844, 0.0008), brass, 0.0002)
    # Brass edge fascia along tabletop front/back
    box(f'Brass_Fascia_{s}', (0, s * 0.573, 0.053), (2.76, 0.0025, 0.007), brass, 0.0006)

source = Path(__file__).read_text(encoding='utf-8-sig')
t = bpy.data.texts.new('GENERATE_DetectiveDesk.py')
t.write(source)
(OUT / 'build_asset.py').write_text(source, encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'DetectiveDesk.blend'))
print('DetectiveDesk tabletop build finished')
