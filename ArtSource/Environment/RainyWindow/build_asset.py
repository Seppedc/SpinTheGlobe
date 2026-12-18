"""RainyWindow: rich dark-walnut deeply recessed window with stepped casing,
beveled projecting sill, thinner beveled interior mullions, and antique-brass sash hardware.
Outer envelope preserved: 1.36 x 0.30 x 1.84 m. Front faces toward -Y; base Z = 0.
No glass or rain shader (provided in Unity). Deterministic Blender 5.2 generator.
"""
from pathlib import Path
import os
import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent


def ensure_box_uv(bm, scale=1.0):
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            elif ay >= ax and ay >= az:
                u, v = co.x * scale, co.z * scale
            else:
                u, v = co.x * scale, co.y * scale
            loop[uv_layer].uv = (u, v)


def finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=1.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ensure_box_uv(bm, scale=uv_scale)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    return obj


def make_beveled_box(name, center, size, collection, parent, mat, bevel=0.003, segments=2, uv_scale=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x = v.co.x * sx
        v.co.y = v.co.y * sy
        v.co.z = v.co.z * sz
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=bm.edges[:],
            offset=min(bevel, min(sx, sy, sz) * 0.35),
            segments=segments,
            profile=0.55,
            affect='EDGES',
            clamp_overlap=True,
        )
    obj = finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)
    obj.location = Vector(center)
    return obj


def make_profile_extrusion_x(name, profile_yz, x_min, x_max, collection, parent, mat, uv_scale=1.0):
    """Extrude a closed 2D (y, z) polygon along X from x_min to x_max."""
    bm = bmesh.new()
    ring0 = [bm.verts.new((x_min, y, z)) for (y, z) in profile_yz]
    ring1 = [bm.verts.new((x_max, y, z)) for (y, z) in profile_yz]
    n = len(profile_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
    bm.faces.new(list(reversed(ring0)))
    bm.faces.new(ring1)
    return finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)


def make_mitered_casing(name, profile_dy, x_inner, z_top_inner, z_bottom, collection, parent, mat, uv_scale=1.0):
    """Build a continuous mitered 3-sided window casing (left jamb, head, right jamb).
    profile_dy is a list of (offset_outward, y) points in CCW/CW order forming a closed cross-section.
    offset_outward = 0 sits at the inner opening edge (±x_inner, z_top_inner).
    """
    bm = bmesh.new()
    n = len(profile_dy)

    # Four stations along the U-shape:
    # 0: left bottom, 1: left top miter, 2: right top miter, 3: right bottom
    rings = [[], [], [], []]
    for off, y in profile_dy:
        rings[0].append(bm.verts.new((-x_inner - off, y, z_bottom)))
        rings[1].append(bm.verts.new((-x_inner - off, y, z_top_inner + off)))
        rings[2].append(bm.verts.new((x_inner + off, y, z_top_inner + off)))
        rings[3].append(bm.verts.new((x_inner + off, y, z_bottom)))

    for s in range(3):
        r0 = rings[s]
        r1 = rings[s + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[3])
    return finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)


def make_beveled_mullion_y(name, center, size, collection, parent, mat, chamfer=0.006, uv_scale=1.5):
    """Thin beveled muntin/mullion bar with classic angled glazing bevels on front & back."""
    cx, cy, cz = center
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    bmesh.ops.bevel(
        bm,
        geom=bm.edges[:],
        offset=min(chamfer, sx * 0.32, sy * 0.32, sz * 0.32),
        segments=2,
        profile=0.5,
        affect='EDGES',
        clamp_overlap=True,
    )
    obj = finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)
    obj.location = Vector((cx, cy, cz))
    return obj


def set_bsdf_input(bsdf, name, value):
    sock = bsdf.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def build():
    out = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE))).resolve()
    out.mkdir(parents=True, exist_ok=True)

    # Clean only our own collections (current or legacy name).
    for old_name in ('ART_RainyWindow', 'Collection_RainyWindow'):
        old = bpy.data.collections.get(old_name)
        if old:
            for obj in list(old.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(old)
    for obj in list(bpy.context.scene.objects):
        if obj.name in {'Cube', 'Camera', 'Light'}:
            bpy.data.objects.remove(obj, do_unlink=True)

    col = bpy.data.collections.new('ART_RainyWindow')
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new('ROOT_RainyWindow', None)
    col.objects.link(root)

    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    # Materials matching existing Unity material names + new antique brass hardware
    materials = {}
    mat_specs = [
        ('Mahogany', (0.058, 0.026, 0.014, 1.0), 0.32, 0.0, 0.18),   # Rich dark walnut body
        ('Recess', (0.018, 0.009, 0.006, 1.0), 0.50, 0.0, 0.05),     # Deep recessed reveal shadow
        ('EdgeWood', (0.105, 0.048, 0.023, 1.0), 0.28, 0.0, 0.24),   # Warm walnut trim/sill highlight
        ('Brass', (0.64, 0.46, 0.19, 1.0), 0.26, 0.96, 0.0),         # Antique brass sash hardware
    ]
    for short, color, rough, metallic, coat in mat_specs:
        m = bpy.data.materials.new('RainyWindow_' + short)
        m.use_nodes = True
        m.diffuse_color = color
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            set_bsdf_input(bsdf, 'Base Color', color)
            set_bsdf_input(bsdf, 'Roughness', rough)
            set_bsdf_input(bsdf, 'Metallic', metallic)
            set_bsdf_input(bsdf, 'Coat Weight', coat)
            set_bsdf_input(bsdf, 'Coat Roughness', 0.26)
        materials[short] = m

    # Outer Envelope preserved: X in [-0.68, 0.68] (1.36 m), Y in [-0.15, 0.15] (0.30 m), Z in [0.0, 1.84] (1.84 m).
    # Clear opening: X in [-0.54, 0.54] (1.08 m), Z in [0.115, 1.70] (1.585 m).

    # 1. Deeply recessed dark-walnut jambs, head, and shadow liners
    for side, sgn in (('Left', -1.0), ('Right', 1.0)):
        make_beveled_box(
            f'Jamb_{side}',
            (sgn * 0.60, 0.055, 0.9775),
            (0.12, 0.19, 1.725),
            col, root, materials['Mahogany'], bevel=0.0025, segments=2,
        )
        # Inner recessed reveal liner (adds dark architectural depth)
        make_beveled_box(
            f'JambLiner_{side}',
            (sgn * 0.533, 0.042, 0.910),
            (0.014, 0.162, 1.59),
            col, root, materials['Recess'], bevel=0.001, segments=1,
        )
        # Narrow sash stop bead near front edge of the deep reveal
        make_beveled_box(
            f'JambStop_{side}',
            (sgn * 0.536, -0.022, 0.910),
            (0.020, 0.026, 1.59),
            col, root, materials['EdgeWood'], bevel=0.002, segments=2,
        )

    make_beveled_box('Head', (0.0, 0.055, 1.77), (1.08, 0.19, 0.14), col, root, materials['Mahogany'], bevel=0.0025, segments=2)
    make_beveled_box('HeadLiner', (0.0, 0.042, 1.693), (1.06, 0.162, 0.014), col, root, materials['Recess'], bevel=0.001, segments=1)
    make_beveled_box('HeadStop', (0.0, -0.022, 1.692), (1.06, 0.026, 0.020), col, root, materials['EdgeWood'], bevel=0.002, segments=2)

    # 2. Stepped mitered outer trim casing (Left, Head, Right)
    # Cross-section (outward_offset, y): runs from inner opening edge (off=0) to outer backband (off=0.135)
    casing_profile = [
        (0.000, -0.036),  # flush with front of jamb
        (0.000, -0.062),  # inner reveal lip
        (0.006, -0.068),  # inner chamfer
        (0.018, -0.068),  # inner bead flat
        (0.022, -0.055),  # crisp shadow step inward
        (0.040, -0.055),  # recessed flute flat
        (0.045, -0.064),  # mid bevel rise
        (0.098, -0.064),  # wide walnut fascia
        (0.104, -0.077),  # outer backband rise
        (0.128, -0.077),  # bold outer backband face
        (0.135, -0.070),  # outer chamfer
        (0.135, -0.036),  # back return to wall
    ]
    make_mitered_casing(
        'OuterCasing_Stepped',
        casing_profile,
        x_inner=0.540,
        z_top_inner=1.700,
        z_bottom=0.115,
        collection=col,
        parent=root,
        mat=materials['EdgeWood'],
        uv_scale=1.2,
    )

    # Dark recess inner trim shadow fillet right inside the casing lip
    fillet_profile = [
        (0.000, -0.038),
        (0.000, -0.054),
        (0.010, -0.054),
        (0.010, -0.038),
    ]
    make_mitered_casing(
        'OuterCasing_ShadowFillet',
        fillet_profile,
        x_inner=0.534,
        z_top_inner=1.694,
        z_bottom=0.115,
        collection=col,
        parent=root,
        mat=materials['Recess'],
        uv_scale=1.2,
    )

    # Subtle outer crown cap strip along the very top of the head casing (stays within Z <= 1.84)
    head_cap_profile = [
        (-0.036, 1.806),
        (-0.088, 1.806),
        (-0.094, 1.814),
        (-0.094, 1.834),
        (-0.088, 1.840),
        (-0.036, 1.840),
    ]
    make_profile_extrusion_x('HeadCrownCap', head_cap_profile, -0.680, 0.680, col, root, materials['Mahogany'], uv_scale=1.2)

    # 3. Beveled projecting window sill & profiled apron (Z = 0.00 to 0.115, X = ±0.68, Y down to -0.150)
    sill_profile = [
        (0.150, 0.068),   # back bottom
        (-0.140, 0.068),  # drip underside front
        (-0.150, 0.078),  # lower nose bevel
        (-0.150, 0.098),  # front bullnose face
        (-0.138, 0.110),  # upper nose bevel
        (-0.045, 0.113),  # gentle interior/exterior slope
        (0.150, 0.115),   # back top
    ]
    make_profile_extrusion_x('Sill_Projecting', sill_profile, -0.680, 0.680, col, root, materials['EdgeWood'], uv_scale=1.0)

    # Recessed cove molding under sill overhang
    sill_cove_profile = [
        (-0.035, 0.048),
        (-0.105, 0.048),
        (-0.115, 0.056),
        (-0.125, 0.068),
        (-0.035, 0.068),
    ]
    make_profile_extrusion_x('Sill_UnderCove', sill_cove_profile, -0.652, 0.652, col, root, materials['Mahogany'], uv_scale=1.2)

    # Apron board beneath the sill (Z = 0.000 to 0.048)
    apron_profile = [
        (-0.035, 0.000),
        (-0.062, 0.000),
        (-0.070, 0.010),
        (-0.070, 0.048),
        (-0.035, 0.048),
    ]
    make_profile_extrusion_x('Sill_Apron', apron_profile, -0.610, 0.610, col, root, materials['Mahogany'], uv_scale=1.2)

    # 4. Crisp double-hung inner sash frames (dark walnut, recessed deep at Y = +0.025..+0.085)
    # Upper sash sits slightly farther back (+Y) than lower sash for authentic overlap shadow.
    # Lower sash frame (Z = 0.115 to 0.960)
    make_beveled_box('LowerSash_BottomRail', (0.0, 0.028, 0.155), (1.06, 0.052, 0.080), col, root, materials['Mahogany'], bevel=0.003, segments=2)
    for side, sgn in (('Left', -1.0), ('Right', 1.0)):
        make_beveled_box(f'LowerSash_Stile_{side}', (sgn * 0.512, 0.028, 0.538), (0.036, 0.052, 0.845), col, root, materials['Mahogany'], bevel=0.0025, segments=2)
    make_beveled_box('LowerSash_MeetingRail', (0.0, 0.026, 0.946), (1.06, 0.056, 0.034), col, root, materials['EdgeWood'], bevel=0.003, segments=2)

    # Upper sash frame (Z = 0.945 to 1.690)
    make_beveled_box('UpperSash_TopRail', (0.0, 0.066, 1.668), (1.06, 0.048, 0.044), col, root, materials['Mahogany'], bevel=0.0025, segments=2)
    for side, sgn in (('Left', -1.0), ('Right', 1.0)):
        make_beveled_box(f'UpperSash_Stile_{side}', (sgn * 0.512, 0.066, 1.318), (0.036, 0.048, 0.745), col, root, materials['Mahogany'], bevel=0.0025, segments=2)
    make_beveled_box('UpperSash_MeetingRail', (0.0, 0.068, 0.964), (1.06, 0.052, 0.034), col, root, materials['Mahogany'], bevel=0.003, segments=2)

    # 5. Crisp thinner beveled interior mullions (muntins) — 2x4 feel simplified to refined 6-light (2x3 + meeting rail)
    # Central vertical mullion: slim 0.020 m wide with chamfered glazing bead
    make_beveled_mullion_y('Mullion_Lower_V', (0.0, 0.028, 0.562), (0.020, 0.038, 0.735), col, root, materials['Mahogany'], chamfer=0.0055)
    make_beveled_mullion_y('Mullion_Upper_V', (0.0, 0.066, 1.314), (0.020, 0.038, 0.668), col, root, materials['Mahogany'], chamfer=0.0055)

    # Thin horizontal muntins (one dividing lower sash, one dividing upper sash)
    make_beveled_mullion_y('Mullion_Lower_H', (0.0, 0.028, 0.560), (0.990, 0.034, 0.018), col, root, materials['Mahogany'], chamfer=0.005)
    make_beveled_mullion_y('Mullion_Upper_H', (0.0, 0.066, 1.312), (0.990, 0.034, 0.018), col, root, materials['Mahogany'], chamfer=0.005)

    # Narrow front edge highlights along mullions so light catches them crisply
    make_beveled_box('Mullion_Lower_V_Bead', (0.0, 0.008, 0.562), (0.009, 0.006, 0.735), col, root, materials['EdgeWood'], bevel=0.001, segments=1)
    make_beveled_box('Mullion_Upper_V_Bead', (0.0, 0.046, 1.314), (0.009, 0.006, 0.668), col, root, materials['EdgeWood'], bevel=0.001, segments=1)
    make_beveled_box('Mullion_Lower_H_Bead', (0.0, 0.008, 0.560), (0.990, 0.006, 0.008), col, root, materials['EdgeWood'], bevel=0.001, segments=1)
    make_beveled_box('Mullion_Upper_H_Bead', (0.0, 0.046, 1.312), (0.990, 0.006, 0.008), col, root, materials['EdgeWood'], bevel=0.001, segments=1)

    # 6. Subtle antique-brass sash lock/latch hardware & finger lifts
    # Center cam lock on meeting rail
    make_beveled_box('Brass_SashLock_Base', (0.0, 0.024, 0.966), (0.064, 0.030, 0.006), col, root, materials['Brass'], bevel=0.0015, segments=2, uv_scale=6.0)
    make_beveled_box('Brass_SashLock_Keeper', (0.0, 0.056, 0.984), (0.050, 0.018, 0.006), col, root, materials['Brass'], bevel=0.0015, segments=2, uv_scale=6.0)
    make_beveled_box('Brass_SashLock_Lever', (0.014, 0.024, 0.976), (0.038, 0.012, 0.010), col, root, materials['Brass'], bevel=0.0025, segments=2, uv_scale=6.0)

    # Small brass knob tip on the cam lever
    bm_knob = bmesh.new()
    bmesh.ops.create_uvsphere(bm_knob, u_segments=12, v_segments=8, radius=0.0075)
    knob = finalize_bmesh_object(bm_knob, 'Brass_SashLock_Knob', col, root, materials['Brass'], smooth=True, uv_scale=8.0)
    knob.location = Vector((0.033, 0.024, 0.977))

    # Two subtle antique-brass sash lifts on the bottom rail
    for side, sgn in (('Left', -1.0), ('Right', 1.0)):
        lx = sgn * 0.255
        make_beveled_box(f'Brass_SashLift_Plate_{side}', (lx, 0.001, 0.148), (0.056, 0.005, 0.024), col, root, materials['Brass'], bevel=0.0012, segments=2, uv_scale=6.0)
        make_beveled_box(f'Brass_SashLift_Handle_{side}', (lx, -0.010, 0.141), (0.034, 0.016, 0.006), col, root, materials['Brass'], bevel=0.0015, segments=2, uv_scale=6.0)

    bpy.context.view_layer.update()

    # Embed generator source in .blend
    source = Path(__file__).read_text(encoding='utf-8')
    txt = bpy.data.texts.get('GENERATE_RainyWindow.py') or bpy.data.texts.new('GENERATE_RainyWindow.py')
    txt.clear()
    txt.write(source)
    if (out / 'build_asset.py').resolve() != Path(__file__).resolve():
        (out / 'build_asset.py').write_text(source, encoding='utf-8')

    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'RainyWindow.blend'))

    bpy.ops.object.select_all(action='DESELECT')
    for obj in col.all_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(
        filepath=str(out / 'RainyWindow.fbx'),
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


if __name__ == '__main__':
    build()
