"""Deterministic hero desk prop: JewelerHammer (slender turned dark-hardwood shaft & weighted aged-brass mallet head).
Matches ConceptArt_CleanStand.jpg (resting horizontally on the left desk blotter next to the busts).
Metric units (1 Blender unit = 1m). Lying flat along X with bottom contact grounded at Z = 0.
"""
from pathlib import Path
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
SLUG = "JewelerHammer"
COL_NAME = f"ART_{SLUG}"


def make_pbr_material(name, base_color, metallic=0.0, roughness=0.35, bump_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat, do_unlink=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base_color, 1.0)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if bump_strength > 0.0:
            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 220.0
            noise.inputs["Detail"].default_value = 6.0
            noise.inputs["Roughness"].default_value = 0.55
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.0004
            nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_wood_material(name, color_a, color_b, roughness=0.28, coat=0.45):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat, do_unlink=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color_a, 1.0)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (3.5, 26.0, 26.0)
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 18.0
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Distortion"].default_value = 1.4
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (*color_b, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (*color_a, 1.0)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.035
        bump.inputs["Distance"].default_value = 0.0003
        nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = roughness
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.16
    return mat


def ensure_uv(obj):
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    else:
        mesh.uv_layers[0].name = "UVMap"
    uv_layer = mesh.uv_layers["UVMap"].data
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv_layer[li].uv = (v.x * 6.0 + 0.5, v.y * 6.0 + 0.5)
            elif ax >= ay:
                uv_layer[li].uv = (v.y * 6.0 + 0.5, v.z * 6.0 + 0.5)
            else:
                uv_layer[li].uv = (v.x * 6.0 + 0.5, v.z * 6.0 + 0.5)


def finalize_object(obj, col, parent, mat, smooth=True):
    col.objects.link(obj)
    obj.parent = parent
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = smooth
    ensure_uv(obj)
    return obj


def make_lathe(name, profile, mat, col, parent, axis="X", center=(0.0, 0.0, 0.0), segments=64, smooth=True):
    """profile: list of (pos_along_axis, radius). Closed cleanly."""
    bm = bmesh.new()
    rings = []
    for pos, r in profile:
        if r <= 1e-6:
            if axis == "X":
                co = (pos + center[0], center[1], center[2])
            elif axis == "Y":
                co = (center[0], pos + center[1], center[2])
            else:
                co = (center[0], center[1], pos + center[2])
            rings.append([bm.verts.new(co)])
        else:
            ring = []
            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                ca, sa = math.cos(a), math.sin(a)
                if axis == "X":
                    co = (pos + center[0], r * ca + center[1], r * sa + center[2])
                elif axis == "Y":
                    co = (r * ca + center[0], pos + center[1], r * sa + center[2])
                else:
                    co = (r * ca + center[0], r * sa + center[1], pos + center[2])
                ring.append(bm.verts.new(co))
            rings.append(ring)

    for j in range(len(rings) - 1):
        r0 = rings[j]
        r1 = rings[j + 1]
        if len(r0) == 1 and len(r1) > 1:
            for i in range(segments):
                bm.faces.new((r0[0], r1[(i + 1) % segments], r1[i]))
        elif len(r0) > 1 and len(r1) == 1:
            for i in range(segments):
                bm.faces.new((r0[i], r0[(i + 1) % segments], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    return finalize_object(obj, col, parent, mat, smooth=smooth)


def build():
    out_dir = Path(os.environ.get("DETECTIVEDESK_ASSET_OUTPUT", str(HERE)))
    out_dir.mkdir(parents=True, exist_ok=True)

    if not bpy.data.filepath:
        for obj_name in ("Cube", "Camera", "Light"):
            ob = bpy.data.objects.get(obj_name)
            if ob:
                bpy.data.objects.remove(ob, do_unlink=True)

    prev = bpy.data.collections.get(COL_NAME)
    if prev:
        for obj in list(prev.all_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(prev)

    col = bpy.data.collections.new(COL_NAME)
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new(f"ROOT_{SLUG}", None)
    col.objects.link(root)

    # Rich noir materials matching the concept art
    mat_wood = make_wood_material("JewelerHammer_DarkHardwood", (0.14, 0.055, 0.022), (0.05, 0.017, 0.008), roughness=0.26, coat=0.55)
    mat_brass = make_pbr_material("JewelerHammer_AgedBrass", (0.58, 0.375, 0.125), metallic=0.92, roughness=0.26, bump_strength=0.022)
    mat_face = make_pbr_material("JewelerHammer_PolishedBrassFaces", (0.78, 0.56, 0.22), metallic=0.96, roughness=0.16, bump_strength=0.008)

    head_x = 0.098
    butt_x = -0.122
    # Total shaft length ~0.22m, mallet head ~0.036m diameter -> total X span ~0.24m

    # 1. Slender turned dark-hardwood shaft along X axis with ergonomic grip swell and turned butt beads
    shaft_profile = [
        (butt_x - 0.006, 0.0),
        (butt_x - 0.0055, 0.0045),
        (butt_x - 0.004, 0.0082),
        (butt_x - 0.0015, 0.0108),
        (butt_x + 0.002, 0.0120),
        (butt_x + 0.007, 0.0122),
        # First turned decorative groove near butt
        (butt_x + 0.010, 0.0106),
        (butt_x + 0.0125, 0.0120),
        (butt_x + 0.0155, 0.0121),
        # Second turned groove
        (butt_x + 0.018, 0.0103),
        (butt_x + 0.0205, 0.0117),
        (butt_x + 0.025, 0.0119),
        # Smooth ergonomic grip swell tapering gently toward the neck
        (butt_x + 0.048, 0.0114),
        (butt_x + 0.082, 0.0104),
        (butt_x + 0.120, 0.0094),
        (butt_x + 0.158, 0.0086),
        (butt_x + 0.186, 0.0084),
        # Slight flare into brass neck collar & through-tenon inside head
        (head_x - 0.024, 0.0089),
        (head_x - 0.014, 0.0094),
        (head_x + 0.012, 0.0090),
        (head_x + 0.019, 0.0080),
        (head_x + 0.0195, 0.0),
    ]
    make_lathe("Handle_HardwoodShaft", shaft_profile, mat_wood, col, root, axis="X", segments=64, smooth=True)

    # 2. Fine turned brass collar rings near the butt/grip transition
    for idx, rx in enumerate([butt_x + 0.010, butt_x + 0.018, butt_x + 0.032]):
        ring_r = 0.0124 if idx < 2 else 0.0121
        ring_profile = [
            (rx - 0.0018, ring_r - 0.0018),
            (rx - 0.0012, ring_r),
            (rx + 0.0012, ring_r),
            (rx + 0.0018, ring_r - 0.0018),
        ]
        make_lathe(f"Handle_TrimRing_{idx:02d}", ring_profile, mat_brass, col, root, axis="X", segments=64, smooth=True)

    # 3. Crisp aged-brass ferrule collar band where the shaft enters the mallet head
    ferrule_profile = [
        (head_x - 0.030, 0.0086),
        (head_x - 0.029, 0.0102),
        (head_x - 0.026, 0.0105),
        (head_x - 0.023, 0.0105),
        (head_x - 0.018, 0.0114),
        (head_x - 0.013, 0.0126),
        (head_x - 0.010, 0.0126),
    ]
    make_lathe("Handle_HeadCollar", ferrule_profile, mat_brass, col, root, axis="X", segments=64, smooth=True)

    # 4. Weighted cylindrical aged-brass mallet head oriented along Y (perpendicular to shaft)
    half_len = 0.0285
    head_profile = [
        (-half_len, 0.0148),
        (-half_len + 0.0022, 0.0172),
        (-half_len + 0.0045, 0.0178),
        (-half_len + 0.0080, 0.0178),
        # Fine turned decorative groove near left face
        (-half_len + 0.0092, 0.0168),
        (-half_len + 0.0104, 0.0176),
        # Subtle waist transitioning to crisp center collar band
        (-0.0115, 0.0168),
        (-0.0095, 0.0184),
        (0.0095, 0.0184),
        (0.0115, 0.0168),
        # Fine turned decorative groove near right face
        (half_len - 0.0104, 0.0176),
        (half_len - 0.0092, 0.0168),
        (half_len - 0.0080, 0.0178),
        (half_len - 0.0045, 0.0178),
        (half_len - 0.0022, 0.0172),
        (half_len, 0.0148),
    ]
    make_lathe("Head_BrassMallet", head_profile, mat_brass, col, root, axis="Y", center=(head_x, 0.0, 0.0), segments=64, smooth=True)

    # 5. Beveled polished brass striking faces on both ends of the mallet head
    for sign, label in ((-1.0, "Left"), (1.0, "Right")):
        y0 = sign * half_len
        y1 = sign * (half_len + 0.0014)
        prof = [(y0, 0.0148), (y1, 0.0138), (y1, 0.0)] if sign > 0 else [(y1, 0.0), (y1, 0.0138), (y0, 0.0148)]
        make_lathe(f"Head_StrikingFace_{label}", prof, mat_face, col, root, axis="Y", center=(head_x, 0.0, 0.0), segments=64, smooth=True)

    # 6. Ground the hammer naturally so BOTH the butt end (r=0.0122) and mallet head (r=0.0184) rest on Z = 0
    r_butt = 0.0122
    r_head = 0.0184
    tilt_rad = math.atan2(r_head - r_butt, head_x - (butt_x + 0.005))
    # Rotate by -tilt_rad around +Y so +X (head) lifts higher and -X (butt) sits lower
    rot_mat = Matrix.Rotation(-tilt_rad, 4, "Y")

    min_z = 1e9
    for obj in col.objects:
        if obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            world_v = rot_mat @ v.co
            v.co = world_v
            if v.co.z < min_z:
                min_z = v.co.z
        obj.data.update()

    # Shift up so lowest vertex rests cleanly at Z = 0.0
    for obj in col.objects:
        if obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            v.co.z -= min_z
        obj.data.update()
        ensure_uv(obj)

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    # Embed generator source
    source_path = Path(__file__).resolve()
    source_text = source_path.read_text(encoding="utf-8")
    txt = bpy.data.texts.get(f"GENERATE_{SLUG}.py") or bpy.data.texts.new(f"GENERATE_{SLUG}.py")
    txt.clear()
    txt.write(source_text)

    blend_path = out_dir / f"{SLUG}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Saved {blend_path}")


if __name__ == "__main__":
    build()
