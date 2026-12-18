"""BackWall: three straight architectural bays with multi-step beveled raised-panel
dark-mahogany wainscoting, crisp profiled chair rail, subtle vertical wall pilasters,
and matching upper crown molding strip.
Outer envelope preserved: 6.0 x 0.24 x 3.0 m. Front faces negative Y; base Z = 0.
Deterministic Blender 5.2 generator.
"""
from pathlib import Path
import os
import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent


def ensure_box_uv(bm, scale=0.6):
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


def finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=0.6):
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


def make_beveled_box(name, center, size, collection, parent, mat, bevel=0.003, segments=2, uv_scale=0.6):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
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


def make_profile_extrusion_x(name, profile_yz, x_min, x_max, collection, parent, mat, uv_scale=0.7):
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


def make_mitered_frame(name, profile_dy, half_w, half_h, center_x, center_z, collection, parent, mat, uv_scale=1.0):
    """Create a closed 4-sided mitered rectangular molding frame in the XZ plane.
    profile_dy is a list of (offset_inward, y) points. offset=0 is outer edge.
    """
    bm = bmesh.new()
    n = len(profile_dy)

    # 4 corner stations around the rectangle
    corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    rings = []
    for sx, sz in corners:
        ring = []
        for off, y in profile_dy:
            x = center_x + sx * (half_w - off)
            z = center_z + sz * (half_h - off)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for s in range(4):
        r0 = rings[s]
        r1 = rings[(s + 1) % 4]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    return finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)


def make_raised_panel(name, center_x, center_z, half_w, half_h, y_back, y_tongue, y_face, bevel_w, collection, parent, mat, uv_scale=1.0):
    """Build a multi-step beveled raised wood panel with chamfered perimeter slope."""
    bm = bmesh.new()

    def rect_ring(hw, hh, y):
        return [
            bm.verts.new((center_x - hw, y, center_z - hh)),
            bm.verts.new((center_x + hw, y, center_z - hh)),
            bm.verts.new((center_x + hw, y, center_z + hh)),
            bm.verts.new((center_x - hw, y, center_z + hh)),
        ]

    # Outer backing -> tongue edge -> inner chamfer slope -> crisp raised plateau
    r_back = rect_ring(half_w, half_h, y_back)
    r_tongue = rect_ring(half_w, half_h, y_tongue)
    r_step = rect_ring(half_w - 0.012, half_h - 0.012, y_tongue - 0.004)
    r_face = rect_ring(half_w - bevel_w, half_h - bevel_w, y_face)
    r_inner_bevel = rect_ring(half_w - bevel_w - 0.006, half_h - bevel_w - 0.006, y_face - 0.003)

    rings = [r_back, r_tongue, r_step, r_face, r_inner_bevel]
    for s in range(len(rings) - 1):
        a = rings[s]
        b = rings[s + 1]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))

    bm.faces.new(list(reversed(r_back)))
    bm.faces.new(r_inner_bevel)
    return finalize_bmesh_object(bm, name, collection, parent, mat, smooth=False, uv_scale=uv_scale)


def set_bsdf_input(bsdf, name, value):
    sock = bsdf.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def build():
    out = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE))).resolve()
    out.mkdir(parents=True, exist_ok=True)

    # Clean only our own collections (current or legacy name).
    for old_name in ('ART_BackWall', 'Collection_BackWall'):
        old = bpy.data.collections.get(old_name)
        if old:
            for obj in list(old.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(old)
    for obj in list(bpy.context.scene.objects):
        if obj.name in {'Cube', 'Camera', 'Light'}:
            bpy.data.objects.remove(obj, do_unlink=True)

    collection = bpy.data.collections.new('ART_BackWall')
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new('ROOT_BackWall', None)
    collection.objects.link(root)

    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    def material(name, color, roughness, coat=0.0):
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*color, 1.0)
        m.use_nodes = True
        p = m.node_tree.nodes.get('Principled BSDF')
        if p:
            set_bsdf_input(p, 'Base Color', (*color, 1.0))
            set_bsdf_input(p, 'Roughness', roughness)
            set_bsdf_input(p, 'Coat Weight', coat)
            set_bsdf_input(p, 'Coat Roughness', 0.28)
        return m

    # Preserved material names matching Unity asset folder, tuned to ConceptArt_CleanStand.jpg
    wood = material('BackWall_Mahogany_Frame', (0.068, 0.025, 0.015), 0.32, coat=0.20)
    inset = material('BackWall_Mahogany_Inset', (0.108, 0.042, 0.022), 0.36, coat=0.16)
    plaster = material('BackWall_Warm_Umber_Plaster', (0.115, 0.118, 0.098), 0.88, coat=0.0)
    shadow = material('BackWall_Recess_Shadow', (0.020, 0.010, 0.007), 0.62, coat=0.0)

    # Outer envelope preserved: 3 bays of 2m -> X in [-3.0, 3.0] (6.0 m), Y in [-0.12, 0.12] (0.24 m), Z in [0.0, 3.0] (3.0 m).
    # Profiled wainscoting frame molding (outer edge at offset=0 sits against stiles/rails).
    panel_frame_profile = [
        (0.000, -0.056),  # seated against backing
        (0.000, -0.098),  # outer frame edge
        (0.007, -0.104),  # outer bevel rise
        (0.022, -0.104),  # proud outer bolection face
        (0.028, -0.094),  # crisp step down
        (0.042, -0.094),  # mid fillet
        (0.048, -0.082),  # inner ogee slope
        (0.056, -0.072),  # inner tongue lip
        (0.056, -0.056),  # return to backing
    ]

    # Profiled chair rail (Z = 1.075 to 1.168, max front extent Y = -0.120)
    chair_rail_profile = [
        (-0.040, 1.075),
        (-0.094, 1.075),
        (-0.100, 1.084),
        (-0.100, 1.096),
        (-0.114, 1.112),
        (-0.120, 1.124),
        (-0.120, 1.142),
        (-0.112, 1.150),
        (-0.096, 1.150),
        (-0.086, 1.162),
        (-0.040, 1.168),
    ]

    # Profiled baseboard / plinth (Z = 0.0 to 0.155)
    baseboard_profile = [
        (-0.040, 0.000),
        (-0.116, 0.000),
        (-0.116, 0.024),
        (-0.108, 0.032),
        (-0.108, 0.122),
        (-0.102, 1.000 * 0.130),
        (-0.102, 0.146),
        (-0.092, 0.155),
        (-0.040, 0.155),
    ]

    # Matching upper crown molding strip (Z = 2.835 to 3.000, max front extent Y = -0.120)
    crown_profile = [
        (-0.040, 2.835),
        (-0.054, 2.835),
        (-0.060, 2.845),
        (-0.060, 2.862),
        (-0.072, 2.874),
        (-0.078, 2.890),
        (-0.096, 2.918),
        (-0.108, 2.948),
        (-0.118, 2.958),
        (-0.120, 2.968),
        (-0.120, 3.000),
        (-0.040, 3.000),
    ]

    for bay, x in enumerate((-2.0, 0.0, 2.0), 1):
        prefix = f'Bay_{bay:02d}'
        x_min, x_max = x - 1.0, x + 1.0

        # Upper plaster wall
        make_beveled_box(
            f'{prefix}_Wall',
            (x, 0.04, 1.5),
            (2.0, 0.16, 3.0),
            collection, root, plaster, bevel=0.001, segments=1, uv_scale=0.35,
        )

        # Dark recess backing behind wainscoting
        make_beveled_box(
            f'{prefix}_WainscotBacking',
            (x, -0.050, 0.56),
            (2.0, 0.020, 1.12),
            collection, root, shadow, bevel=0.001, segments=1, uv_scale=0.5,
        )

        # Continuous profiled baseboard, chair rail, and crown molding per bay
        make_profile_extrusion_x(f'{prefix}_Baseboard', baseboard_profile, x_min, x_max, collection, root, wood, uv_scale=0.7)
        make_profile_extrusion_x(f'{prefix}_ChairRail', chair_rail_profile, x_min, x_max, collection, root, wood, uv_scale=0.7)
        make_profile_extrusion_x(f'{prefix}_CrownMolding', crown_profile, x_min, x_max, collection, root, wood, uv_scale=0.7)

        # Lower & upper wainscot rails tying stiles cleanly
        make_beveled_box(f'{prefix}_LowerRail', (x, -0.072, 0.180), (2.0, 0.052, 0.052), collection, root, wood, bevel=0.0025, segments=2)
        make_beveled_box(f'{prefix}_UpperRail', (x, -0.072, 1.045), (2.0, 0.052, 0.064), collection, root, wood, bevel=0.0025, segments=2)

        # Three vertical stiles per bay
        for j, dx in enumerate((-0.96, 0.0, 0.96)):
            make_beveled_box(
                f'{prefix}_Stile_{j}',
                (x + dx, -0.072, 0.612),
                (0.080, 0.056, 0.865),
                collection, root, wood, bevel=0.0025, segments=2,
            )

        # Two multi-step beveled raised panels per bay
        for panel, dx in enumerate((-0.48, 0.48), 1):
            px = x + dx
            make_mitered_frame(
                f'{prefix}_Panel_{panel}_MoldingFrame',
                panel_frame_profile,
                half_w=0.440,
                half_h=0.406,
                center_x=px,
                center_z=0.612,
                collection=collection,
                parent=root,
                mat=wood,
                uv_scale=0.9,
            )
            make_raised_panel(
                f'{prefix}_Panel_{panel}_Raised',
                center_x=px,
                center_z=0.612,
                half_w=0.390,
                half_h=0.356,
                y_back=-0.056,
                y_tongue=-0.068,
                y_face=-0.094,
                bevel_w=0.056,
                collection=collection,
                parent=root,
                mat=inset,
                uv_scale=0.85,
            )

        # Subtle vertical wall pilasters on upper plaster wall (frame bay edges cleanly)
        # Terminated cleanly under Wall_PictureRail_Crown (Z=2.195) so nothing pierces the crown frieze.
        # Skip Bay_03 right-edge pilaster (bay==3, side_idx==1) because RightWall_Pilaster_1 (px=2.90) replaces it cleanly.
        for side_idx, dx in enumerate((-0.96, 0.96)):
            if bay == 3 and side_idx == 1:
                continue
            px = x + dx
            # Pilaster shaft (Z = 1.168..2.195)
            make_beveled_box(
                f'{prefix}_Pilaster_{side_idx}_Shaft',
                (px, -0.056, 1.6815),
                (0.076, 0.036, 1.027),
                collection, root, wood, bevel=0.002, segments=2,
            )
            # Subtle recessed vertical flute inset strip on the pilaster face
            make_beveled_box(
                f'{prefix}_Pilaster_{side_idx}_Inset',
                (px, -0.073, 1.6815),
                (0.036, 0.008, 0.865),
                collection, root, shadow, bevel=0.001, segments=1,
            )
            # Pilaster base plinth resting cleanly on chair rail
            make_beveled_box(
                f'{prefix}_Pilaster_{side_idx}_Base',
                (px, -0.064, 1.196),
                (0.080, 0.050, 0.058),
                collection, root, wood, bevel=0.003, segments=2,
            )
            # Pilaster stepped capital meeting Wall_PictureRail_Crown underside cleanly
            make_beveled_box(
                f'{prefix}_Pilaster_{side_idx}_Cap',
                (px, -0.066, 2.164),
                (0.080, 0.054, 0.062),
                collection, root, wood, bevel=0.003, segments=2,
            )

    # Camera-visible upper picture rail / crown frieze (z_b = 2.20..2.31 -> Unity Y = 4.43..4.69)
    # Frames the top of the office wall cleanly above both WorldMapFrame (Y<=4.50) and Hoop Score (Y~3.47).
    picture_rail_profile = [
        (-0.040, 2.195),
        (-0.058, 2.195),
        (-0.066, 2.208),
        (-0.066, 2.226),
        (-0.084, 2.244),
        (-0.098, 2.266),
        (-0.114, 2.286),
        (-0.118, 2.318),
        (-0.040, 2.318),
    ]
    make_profile_extrusion_x('Wall_PictureRail_Crown', picture_rail_profile, -3.0, 3.0, collection, root, wood, uv_scale=0.7)

    # Right-wall framing pilasters flanking the banker's lamp & basketball hoop cleanly:
    # WorldMapFrame right edge is X=4.20 (x_b=1.80); Hoop spans X=5.43..6.48 (x_b=2.33..2.78).
    for r_idx, px in enumerate((1.88, 2.90)):
        # Tall paneled mahogany pilaster shaft from chair rail (1.168) to picture rail crown (2.195)
        make_beveled_box(
            f'RightWall_Pilaster_{r_idx}_Shaft',
            (px, -0.066, 1.682),
            (0.118, 0.052, 1.028),
            collection, root, wood, bevel=0.004, segments=2,
        )
        # Raised inset face with chamfered highlight
        make_beveled_box(
            f'RightWall_Pilaster_{r_idx}_Inset',
            (px, -0.092, 1.682),
            (0.062, 0.012, 0.870),
            collection, root, inset, bevel=0.002, segments=2,
        )
        # Base plinth resting on chair rail
        make_beveled_box(
            f'RightWall_Pilaster_{r_idx}_Base',
            (px, -0.078, 1.198),
            (0.138, 0.076, 0.064),
            collection, root, wood, bevel=0.004, segments=2,
        )
        # Stepped capital meeting picture rail crown
        make_beveled_box(
            f'RightWall_Pilaster_{r_idx}_Cap',
            (px, -0.082, 2.164),
            (0.144, 0.084, 0.064),
            collection, root, wood, bevel=0.004, segments=2,
        )

    bpy.context.view_layer.update()

    # Embed generator source in .blend
    source = Path(__file__).read_text(encoding='utf-8')
    text = bpy.data.texts.get('GENERATE_BackWall.py') or bpy.data.texts.new('GENERATE_BackWall.py')
    text.clear()
    text.write(source)
    if (out / 'build_asset.py').resolve() != Path(__file__).resolve():
        (out / 'build_asset.py').write_text(source, encoding='utf-8')

    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'BackWall.blend'))

    bpy.ops.object.select_all(action='DESELECT')
    for obj in collection.all_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(
        filepath=str(out / 'BackWall.fbx'),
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
