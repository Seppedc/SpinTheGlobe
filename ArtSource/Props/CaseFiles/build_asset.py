"""CaseFiles: metric manila detective folder with layered leaves, formed steel clip,
aged typography, and a clipped monochrome harbor evidence photograph.
"""
from pathlib import Path
import os
import math
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE)))


def make_city_photo_texture(out_dir: Path):
    """Generate a subtle monochrome noir waterfront evidence photo texture for the cover."""
    tex_dir = out_dir / 'Textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    path = tex_dir / 'EvidencePhoto_BW.png'
    w, h = 512, 320
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h  # 0=bottom, 1=top in Blender image pixels
    rng = np.random.default_rng(404)

    # Moody overcast sky gradient
    sky = 0.72 - 0.28 * np.abs(ny - 0.72) + 0.04 * np.sin(nx * 11.0 + ny * 3.0)
    img = sky.copy()

    # Distant European skyline silhouette with spire & dome
    horizon = np.full(w, 0.36, dtype=np.float32)
    buildings = [
        (0.02, 0.10, 0.50), (0.10, 0.18, 0.46), (0.18, 0.24, 0.62),
        (0.24, 0.34, 0.44), (0.34, 0.42, 0.52), (0.42, 0.54, 0.42),
        (0.54, 0.64, 0.56), (0.64, 0.72, 0.47), (0.72, 0.80, 0.60),
        (0.80, 0.90, 0.45), (0.90, 0.98, 0.50),
    ]
    for x0, x1, top in buildings:
        i0, i1 = int(x0 * w), int(x1 * w)
        horizon[i0:i1] = np.maximum(horizon[i0:i1], top)
    # Central spire / bell tower
    sx = int(0.38 * w)
    for dx in range(-12, 13):
        t = 1.0 - abs(dx) / 12.0
        horizon[sx + dx] = max(horizon[sx + dx], 0.52 + 0.24 * t)
    # Dome right-of-center
    cx = int(0.60 * w)
    for dx in range(-24, 25):
        t = max(0.0, 1.0 - (dx / 24.0) ** 2)
        horizon[cx + dx] = max(horizon[cx + dx], 0.52 + 0.14 * math.sqrt(t))

    is_bldg = ny < horizon[None, :]
    img = np.where(is_bldg & (ny >= 0.33), 0.14 + 0.08 * np.sin(nx * 90.0), img)
    # Faint warm-grey lit windows
    win_mask = is_bldg & (ny > 0.35) & (ny < 0.56) & (((xx.astype(int) % 10) < 3) & ((yy.astype(int) % 12) < 4))
    win_rand = rng.random((h, w)) > 0.62
    img = np.where(win_mask & win_rand, 0.68, img)

    # Dark harbor water with vertical blurred reflections
    water = ny < 0.33
    ripple = 0.04 * np.sin(ny * 260.0 + nx * 12.0)
    water_val = 0.20 + 0.12 * (ny / 0.33) + ripple
    refl = np.where(((xx.astype(int) % 18) < 4) & (rng.random((h, w)) > 0.45), 0.22, 0.0)
    img = np.where(water, water_val + refl * (ny / 0.33), img)

    # Silver-gelatin print grain + subtle sepia tint + vignette
    img += rng.normal(0.0, 0.028, (h, w))
    vx = (nx - 0.5) * 2.0
    vy = (ny - 0.5) * 2.0
    vig = np.clip(1.0 - 0.35 * (vx * vx + vy * vy), 0.55, 1.0)
    img = np.clip(img * vig, 0.04, 0.94)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(img * 1.02, 0, 1)
    rgba[..., 1] = np.clip(img * 0.99, 0, 1)
    rgba[..., 2] = np.clip(img * 0.91, 0, 1)

    im = bpy.data.images.new('EvidencePhoto_BW', width=w, height=h, alpha=True)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(path)
    im.file_format = 'PNG'
    im.save()
    im.pack()
    return im


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    collection = bpy.data.collections.new('ART_CaseFiles')
    scene.collection.children.link(collection)
    root = bpy.data.objects.new('ROOT_CaseFiles', None)
    collection.objects.link(root)

    def mat(name, color, rough=0.72, metal=0.0):
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*color, 1)
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (*color, 1)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        return m

    kraft = mat('Folder_AgedManila', (0.50, 0.34, 0.16), 0.80, 0.0)
    paper = mat('Paper_WarmIvory', (0.84, 0.79, 0.65), 0.82, 0.0)
    ink = mat('Ink_Charcoal', (0.045, 0.038, 0.031), 0.70, 0.0)
    red = mat('Ink_Oxblood', (0.32, 0.035, 0.03), 0.68, 0.0)
    brass = mat('Clip_AgedBrass', (0.58, 0.41, 0.17), 0.30, 0.90)
    photo_border = mat('Photo_PrintBorder', (0.90, 0.87, 0.80), 0.55, 0.0)

    photo_img = make_city_photo_texture(OUT)
    photo_mat = mat('Photo_EvidenceBW', (0.7, 0.7, 0.7), 0.32, 0.0)
    bsdf = photo_mat.node_tree.nodes['Principled BSDF']
    tex_node = photo_mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex_node.image = photo_img
    photo_mat.node_tree.links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])

    def finish(obj, name, material):
        obj.name = name
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)
        obj.parent = root
        obj.data.materials.append(material)
        if obj.type == 'MESH' and not obj.data.uv_layers:
            obj.data.uv_layers.new(name='UVMap')
        return obj

    def box(name, loc, size, material, bevel=0.0, rot_z=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        obj = bpy.context.object
        obj.dimensions = size
        if rot_z:
            obj.rotation_euler = (0.0, 0.0, rot_z)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        finish(obj, name, material)
        if bevel:
            mod = obj.modifiers.new('Soft paper edges', 'BEVEL')
            mod.width = bevel
            mod.segments = 2
            obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
        return obj

    box('Folder_BackCover', (0, 0, 0.0006), (0.245, 0.325, 0.0012), kraft, 0.0004)
    box('Folder_IndexTab', (0.078, 0.168, 0.0006), (0.065, 0.018, 0.0012), kraft, 0.001)
    # Six individually editable paper leaves inside the folder
    for i in range(6):
        box(
            f'Paper_Layer_{i + 1:02d}',
            ((i % 3 - 1) * 0.0007, -0.001 + i * 0.0004, 0.0015 + i * 0.00045),
            (0.218, 0.294, 0.0003),
            paper,
            0.0001,
        )
    # Slightly thicker front cover
    box('Folder_FrontCover', (0, -0.028, 0.0052), (0.245, 0.269, 0.0012), kraft, 0.0004)
    box('Folder_SpineFold', (0, -0.1618, 0.0028), (0.245, 0.0016, 0.0044), kraft, 0.0003)
    for y in (-0.150, -0.146):
        box(f'Scored_Fold_{y}', (0, y, 0.00584), (0.232, 0.00035, 0.00007), ink)

    def text(name, body, loc, size, material):
        curve = bpy.data.curves.new(name, 'FONT')
        curve.body = body
        curve.size = size
        curve.extrude = 0.000008
        obj = bpy.data.objects.new(name, curve)
        collection.objects.link(obj)
        obj.location = loc
        obj.parent = root
        curve.materials.append(material)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        obj.select_set(False)
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name='UVMap')

    bpy.ops.object.select_all(action='DESELECT')
    text('Cover_CaseNumber', 'CASE FILE', (-0.068, 0.066, 0.0059), 0.021, ink)
    text('Cover_Confidential', 'CONFIDENTIAL', (-0.068, 0.036, 0.0059), 0.011, red)
    text('Tab_Index', '017', (0.060, 0.165, 0.00125), 0.006, ink)
    text('Sheet_Header', 'DETECTIVE BUREAU', (-0.092, 0.130, 0.004), 0.007, ink)
    for i in range(2):
        y = 0.028 - i * 0.004
        box(f'Cover_StampRule_{i:02d}', (0.0, y, 0.00588), (0.142, 0.0006, 0.00005), red)

    # Clipped monochrome evidence photo matching ConceptArt_CleanStand.jpg
    photo_angle = math.radians(-3.5)
    box('EvidencePhoto_Border', (0.004, -0.056, 0.0062), (0.172, 0.112, 0.00035), photo_border, 0.0001, rot_z=photo_angle)
    # Photo print plane with clean 0..1 UVs
    pw, ph = 0.160, 0.100
    me = bpy.data.meshes.new('EvidencePhoto_PrintMesh')
    verts = [(-pw / 2, -ph / 2, 0.0), (pw / 2, -ph / 2, 0.0), (pw / 2, ph / 2, 0.0), (-pw / 2, ph / 2, 0.0)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UVMap')
    for li, uv_co in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = uv_co
    me.update()
    photo_obj = bpy.data.objects.new('EvidencePhoto_Print', me)
    photo_obj.location = (0.004, -0.056, 0.00642)
    photo_obj.rotation_euler = (0.0, 0.0, photo_angle)
    finish(photo_obj, 'EvidencePhoto_Print', photo_mat)

    # Two small aged-brass wire paperclips securing photo & folder margin
    def make_clip(name, loc, rot_z=0.0):
        points = []
        for cx, cy, r, a0, a1 in [
            (0, 0.014, 0.004, 0, 180),
            (0, -0.014, 0.004, 180, 360),
            (0, 0.010, 0.0026, 0, 180),
            (0, -0.010, 0.0026, 180, 310),
        ]:
            for j in range(17):
                a = math.radians(a0 + (a1 - a0) * j / 16)
                points.append((cx + r * math.cos(a), cy + r * math.sin(a), 0))
        curve = bpy.data.curves.new(name + '_Path', 'CURVE')
        curve.dimensions = '3D'
        curve.bevel_depth = 0.00065
        curve.bevel_resolution = 4
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for p, co in zip(spline.points, points):
            p.co = (*co, 1)
        obj = bpy.data.objects.new(name, curve)
        collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (0.0, 0.0, rot_z)
        obj.parent = root
        curve.materials.append(brass)
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target='MESH')
        obj.select_set(False)
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name='UVMap')

    make_clip('PaperClip_Brass_01', (0.082, 0.102, 0.0067))
    make_clip('PaperClip_Brass_02', (-0.072, -0.004, 0.0068), rot_z=math.radians(8))

    source = Path(__file__).read_text(encoding='utf-8-sig')
    (OUT / 'build_asset.py').write_text(source, encoding='utf-8')
    block = bpy.data.texts.new('GENERATE_CaseFiles.py')
    block.write(source)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'CaseFiles.blend'))


if __name__ == '__main__':
    build()
