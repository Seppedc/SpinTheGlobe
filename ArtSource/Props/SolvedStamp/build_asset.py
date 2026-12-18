"""Deterministic hero desk prop: SolvedStamp (aged brass, dark mahogany, walnut dome handle, compass-rose plaque).
Matches ConceptArt_CleanStand.jpg (far right under the green banker's lamp).
Metric units (1 Blender unit = 1m). Resting flat at Z = 0. Front face is -Y.
"""
from pathlib import Path
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
SLUG = "SolvedStamp"
COL_NAME = f"ART_{SLUG}"


def make_pbr_material(name, base_color, metallic=0.0, roughness=0.4, coat=0.0, bump_strength=0.0):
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
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Coat Roughness" in bsdf.inputs and coat > 0.0:
            bsdf.inputs["Coat Roughness"].default_value = 0.14

        if bump_strength > 0.0:
            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 180.0
            noise.inputs["Detail"].default_value = 6.0
            noise.inputs["Roughness"].default_value = 0.55
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.0005
            nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_wood_material(name, color_a, color_b, roughness=0.28, coat=0.35, scale_vec=(6.0, 28.0, 6.0)):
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
        mapping.inputs["Scale"].default_value = scale_vec
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 18.0
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Distortion"].default_value = 1.6
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (*color_b, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (*color_a, 1.0)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.04
        bump.inputs["Distance"].default_value = 0.0004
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
    """Create a clean box-projected UVMap on every mesh."""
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
                uv_layer[li].uv = (v.x * 8.0 + 0.5, v.y * 8.0 + 0.5)
            elif ax >= ay:
                uv_layer[li].uv = (v.y * 8.0 + 0.5, v.z * 8.0 + 0.5)
            else:
                uv_layer[li].uv = (v.x * 8.0 + 0.5, v.z * 8.0 + 0.5)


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


def make_beveled_box(name, size_x, size_y, size_z, z_bottom, bevel_width, bevel_segments, mat, col, parent):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size_x, size_y, size_z), verts=bm.verts)
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=bevel_width,
        segments=bevel_segments,
        affect="EDGES",
        clamp_overlap=True,
    )
    bmesh.ops.translate(bm, vec=(0.0, 0.0, z_bottom + size_z * 0.5), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    return finalize_object(obj, col, parent, mat, smooth=True)


def make_lathe(name, profile, mat, col, parent, segments=64, smooth=True):
    """profile: list of (z, radius). Closes bottom and top cleanly."""
    bm = bmesh.new()
    rings = []
    for z, r in profile:
        ring = []
        if r <= 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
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

    # Cap ends if open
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


def make_compass_medallion(col, parent, brass_mat, polished_mat, dark_mat, front_y, center_z):
    """Raised circular compass-rose medallion plaque on the front (-Y) face."""
    # Outer brass bezel ring
    bm = bmesh.new()
    segs = 48
    r_out = 0.0112
    r_in = 0.0086
    depth = 0.0018
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        for (a, r) in [(a0, r_out), (a1, r_out), (a1, r_in), (a0, r_in)]:
            bm.verts.new((r * math.cos(a), 0.0, r * math.sin(a)))
    bm.verts.ensure_lookup_table()
    # Create clean ring via spin/bridge instead:
    bm.free()

    bm = bmesh.new()
    outer_f, inner_f, outer_b, inner_b = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        cx, cz = math.cos(a), math.sin(a)
        outer_f.append(bm.verts.new((r_out * cx, -depth, r_out * cz)))
        inner_f.append(bm.verts.new((r_in * cx, -depth, r_in * cz)))
        outer_b.append(bm.verts.new((r_out * cx, 0.0005, r_out * cz)))
        inner_b.append(bm.verts.new((r_in * cx, 0.0005, r_in * cz)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((outer_f[i], outer_f[ni], inner_f[ni], inner_f[i]))
        bm.faces.new((outer_b[i], outer_f[i], outer_f[ni], outer_b[ni]))
        bm.faces.new((inner_f[i], inner_b[i], inner_b[ni], inner_f[ni]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2], offset=0.00035, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, vec=(0.0, front_y, center_z), verts=bm.verts)
    mesh = bpy.data.meshes.new("Medallion_OuterRing")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    finalize_object(bpy.data.objects.new("Medallion_OuterRing", mesh), col, parent, brass_mat, smooth=True)

    # Dark recessed backing disc
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=48, radius1=r_in + 0.0004, radius2=r_in + 0.0004, depth=0.0012
    )
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, front_y - 0.0004, center_z), verts=bm.verts)
    mesh = bpy.data.meshes.new("Medallion_Backing")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    finalize_object(bpy.data.objects.new("Medallion_Backing", mesh), col, parent, dark_mat, smooth=True)

    # Sculpted 8-point compass rose star (4 long cardinal + 4 shorter diagonal points)
    bm = bmesh.new()
    y_back = front_y - 0.0009
    y_peak = front_y - 0.0022
    y_valley = front_y - 0.0013
    center_v = bm.verts.new((0.0, y_peak, 0.0 + center_z))
    pts = []
    for k in range(16):
        a = math.pi * 0.5 - k * (2.0 * math.pi / 16.0)
        if k % 4 == 0:
            r = 0.0080  # cardinal tip
            y = y_valley
        elif k % 2 == 0:
            r = 0.0053  # diagonal tip
            y = y_valley
        else:
            r = 0.0021  # inner valley
            y = y_back
        pts.append(bm.verts.new((r * math.cos(a), y, r * math.sin(a) + center_z)))
    for k in range(16):
        bm.faces.new((center_v, pts[k], pts[(k + 1) % 16]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Medallion_CompassRose")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    finalize_object(bpy.data.objects.new("Medallion_CompassRose", mesh), col, parent, polished_mat, smooth=False)

    # Tiny center boss pin
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.00135)
    bmesh.ops.scale(bm, vec=(1.0, 0.55, 1.0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, front_y - 0.0020, center_z), verts=bm.verts)
    mesh = bpy.data.meshes.new("Medallion_CenterPin")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    finalize_object(bpy.data.objects.new("Medallion_CenterPin", mesh), col, parent, polished_mat, smooth=True)


def build():
    out_dir = Path(os.environ.get("DETECTIVEDESK_ASSET_OUTPUT", str(HERE)))
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clear default starter objects if creating fresh file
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

    # Materials matching warm banker's-lamp noir concept art
    mat_rubber = make_pbr_material("SolvedStamp_StampRubber", (0.045, 0.036, 0.032), metallic=0.0, roughness=0.88, bump_strength=0.06)
    mat_brass = make_pbr_material("SolvedStamp_AgedBrass", (0.56, 0.36, 0.115), metallic=0.92, roughness=0.28, bump_strength=0.025)
    mat_polished_brass = make_pbr_material("SolvedStamp_PolishedBrass", (0.76, 0.54, 0.21), metallic=0.96, roughness=0.17, bump_strength=0.01)
    mat_mahogany = make_wood_material("SolvedStamp_Mahogany", (0.16, 0.062, 0.026), (0.075, 0.024, 0.010), roughness=0.30, coat=0.45, scale_vec=(8.0, 22.0, 8.0))
    mat_walnut = make_wood_material("SolvedStamp_DarkWalnut", (0.145, 0.058, 0.022), (0.055, 0.018, 0.008), roughness=0.22, coat=0.65, scale_vec=(12.0, 12.0, 4.0))
    mat_plaque_dark = make_pbr_material("SolvedStamp_PlaqueRecess", (0.07, 0.04, 0.02), metallic=0.35, roughness=0.62)

    # 1. Dark rubber stamp pad (bottom resting at Z = 0.000)
    make_beveled_box(
        "Base_RubberPad", 0.094, 0.094, 0.006, 0.000, bevel_width=0.0012, bevel_segments=2,
        mat=mat_rubber, col=col, parent=root
    )

    # 2. Lower aged-brass stepped plinth trim
    make_beveled_box(
        "Base_BrassPlinth", 0.102, 0.102, 0.007, 0.005, bevel_width=0.0015, bevel_segments=3,
        mat=mat_brass, col=col, parent=root
    )

    # 3. Main dark-mahogany body block
    make_beveled_box(
        "Base_MahoganyBlock", 0.093, 0.093, 0.025, 0.011, bevel_width=0.0022, bevel_segments=3,
        mat=mat_mahogany, col=col, parent=root
    )

    # 4. Raised compass-rose medallion plaque on front (-Y) face
    make_compass_medallion(
        col=col, parent=root,
        brass_mat=mat_brass, polished_mat=mat_polished_brass, dark_mat=mat_plaque_dark,
        front_y=-0.0465, center_z=0.0235
    )

    # 5. Upper stepped aged-brass cap tiers
    make_beveled_box(
        "Base_UpperBrassTrim", 0.101, 0.101, 0.006, 0.035, bevel_width=0.0015, bevel_segments=3,
        mat=mat_brass, col=col, parent=root
    )
    make_beveled_box(
        "Base_UpperBrassStep", 0.088, 0.088, 0.005, 0.040, bevel_width=0.0018, bevel_segments=3,
        mat=mat_polished_brass, col=col, parent=root
    )

    # 6. Stepped circular brass ferrule collar rising cleanly from top plate
    ferrule_profile = [
        (0.044, 0.0245),
        (0.045, 0.0245),
        (0.047, 0.0225),
        (0.049, 0.0210),
        (0.050, 0.0190),
        (0.0525, 0.0192),
        (0.0545, 0.0172),
        (0.056, 0.0145),
        (0.0585, 0.0128),
        (0.060, 0.0138),
        (0.0615, 0.0144),
        (0.063, 0.0135),
        (0.0635, 0.0120),
    ]
    make_lathe("Handle_BrassFerrule", ferrule_profile, mat_brass, col, root, segments=64, smooth=True)

    # 7. Turned dark-walnut mushroom/dome handle (total height ~0.114m)
    handle_profile = [
        (0.0615, 0.0112),
        (0.064, 0.0122),
        (0.068, 0.0135),
        (0.0725, 0.0156),
        (0.0775, 0.0192),
        (0.083, 0.0228),
        (0.0885, 0.0252),
        (0.0935, 0.0260),
        (0.0985, 0.0253),
        (0.103, 0.0231),
        (0.107, 0.0193),
        (0.1102, 0.0142),
        (0.1125, 0.0080),
        (0.1137, 0.0030),
        (0.1140, 0.0),
    ]
    make_lathe("Handle_WalnutDome", handle_profile, mat_walnut, col, root, segments=64, smooth=True)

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
