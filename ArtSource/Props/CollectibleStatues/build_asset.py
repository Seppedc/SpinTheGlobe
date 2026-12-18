"""Deterministic classical noir collectible busts set (2 busts on ornate square plinths).

Closely matches the two sculpted busts on stepped square aged-brass & dark-walnut
plinths with raised front compass-rose medallions in ConceptArt_CleanStand.jpg.

Conventions:
- Metric (1 unit = 1 meter), standalone, deterministic.
- Front faces Blender -Y.
- Collection: ART_CollectibleStatues
- Embedded generator text block: GENERATE_CollectibleStatues.py
- Root empty: ROOT_CollectibleStatues
- Assemblies: Detective_Assembly (left, dark bronze/patina), Archivist_Assembly (right, pale antique marble)
- Every mesh has a UVMap layer and smooth normals where organic.
"""
from pathlib import Path
import math
import os
import shutil
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SLUG = 'CollectibleStatues'
COLLECTION_NAME = f'ART_{SLUG}'
HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('DETECTIVEDESK_ASSET_OUTPUT', str(HERE))).resolve()


def sstep(edge0, edge1, x):
    """Smooth Hermite interpolation between 0 and 1."""
    if edge1 == edge0:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, mu, sigma):
    d = (x - mu) / max(sigma, 1e-6)
    return math.exp(-0.5 * d * d)


def gauss2(x, mx, sx, y, my, sy):
    dx = (x - mx) / max(sx, 1e-6)
    dy = (y - my) / max(sy, 1e-6)
    return math.exp(-0.5 * (dx * dx + dy * dy))


def ang_diff(a, b):
    d = (a - b + math.pi) % (2.0 * math.pi) - math.pi
    return d


def make_material(name, color, metal, rough, coat=0.0, bump_scale=0.0, bump_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat, do_unlink=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    # Keep direct scalar defaults on Principled BSDF so FBX export preserves exact PBR values.
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bsdf.inputs and coat > 0.0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.22
    if bump_scale > 0.0 and bump_strength > 0.0:
        tex_coord = nt.nodes.new('ShaderNodeTexCoord')
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = bump_scale
        noise.inputs['Detail'].default_value = 5.0
        noise.inputs['Roughness'].default_value = 0.55
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = bump_strength
        bump.inputs['Distance'].default_value = 0.001
        nt.links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
        nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def ensure_box_uv(bm, scale=12.0):
    """Assign a clean deterministic box-projected UVMap layer to every face loop."""
    uv_layer = bm.loops.layers.uv.get('UVMap')
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def finalize_bmesh(name, bm, mat, parent, collection, smooth=True, uv_scale=12.0, loc=(0, 0, 0), rot=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ensure_box_uv(bm, scale=uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.parent = parent
    collection.objects.link(obj)
    return obj


def make_empty(name, loc, parent, collection, rot=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    obj.location = loc
    obj.rotation_euler = rot
    obj.parent = parent
    collection.objects.link(obj)
    return obj


def build_beveled_box(bm, center, size, bevel_width=0.001, bevel_segments=2):
    cx, cy, cz = center
    sx, sy, sz = size
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret['verts']
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_width,
            segments=bevel_segments,
            affect='EDGES',
            clamp_overlap=True,
        )


def build_lathe(bm, profile_rz, segments=48, cap_bottom=True, cap_top=True, z_offset=0.0):
    """Revolve a list of (radius, z) tuples around Z axis."""
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segments):
            th = (2.0 * math.pi * i) / segments
            v = bm.verts.new((r * math.cos(th), r * math.sin(th), z + z_offset))
            ring.append(v)
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0 = rings[j]
        r1 = rings[j + 1]
        for i in range(segments):
            i2 = (i + 1) % segments
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))
    if cap_bottom and profile_rz[0][0] > 1e-6:
        c = bm.verts.new((0.0, 0.0, profile_rz[0][1] + z_offset))
        r0 = rings[0]
        for i in range(segments):
            i2 = (i + 1) % segments
            bm.faces.new((r0[i2], r0[i], c))
    if cap_top and profile_rz[-1][0] > 1e-6:
        c = bm.verts.new((0.0, 0.0, profile_rz[-1][1] + z_offset))
        rn = rings[-1]
        for i in range(segments):
            i2 = (i + 1) % segments
            bm.faces.new((rn[i], rn[i2], c))


def build_plinth_and_socle(label, assembly, mats, collection):
    """Stepped square dark-walnut & aged-brass plinth with front compass-rose medallion + waisted brass socle."""
    brass = mats['brass']
    walnut = mats['walnut']
    dark = mats['patina']

    # 1. Stepped square plinth foot & brass moldings (total plinth height = 0.032 m)
    bm_brass = bmesh.new()
    # Bottom flared brass foot
    build_beveled_box(bm_brass, (0.0, 0.0, 0.0022), (0.074, 0.074, 0.0044), 0.0010, 2)
    # Lower brass molding collar
    build_beveled_box(bm_brass, (0.0, 0.0, 0.0056), (0.068, 0.068, 0.0026), 0.0007, 2)
    # Upper brass cornice base lip
    build_beveled_box(bm_brass, (0.0, 0.0, 0.0258), (0.069, 0.069, 0.0028), 0.0007, 2)
    # Upper brass top deck plate
    build_beveled_box(bm_brass, (0.0, 0.0, 0.0294), (0.073, 0.073, 0.0046), 0.0010, 2)
    # Final small square riser under socle
    build_beveled_box(bm_brass, (0.0, 0.0, 0.0326), (0.056, 0.056, 0.0020), 0.0005, 2)
    # Corner brass vertical pilaster strips on the walnut body
    for sx in (-1, 1):
        for sy in (-1, 1):
            build_beveled_box(
                bm_brass,
                (sx * 0.0308, sy * 0.0308, 0.0157),
                (0.0052, 0.0052, 0.0185),
                0.0006,
                2,
            )
    # Thin brass frame molding around the front (-Y) recessed panel
    fy = -0.0323
    build_beveled_box(bm_brass, (0.0, fy, 0.0234), (0.054, 0.0014, 0.0015), 0.0003, 1)
    build_beveled_box(bm_brass, (0.0, fy, 0.0080), (0.054, 0.0014, 0.0015), 0.0003, 1)
    build_beveled_box(bm_brass, (-0.0262, fy, 0.0157), (0.0015, 0.0014, 0.0168), 0.0003, 1)
    build_beveled_box(bm_brass, (0.0262, fy, 0.0157), (0.0015, 0.0014, 0.0168), 0.0003, 1)
    finalize_bmesh(f'{label}_PlinthBrass', bm_brass, brass, assembly, collection, smooth=True, uv_scale=18.0)

    # 2. Dark walnut plinth body
    bm_wood = bmesh.new()
    build_beveled_box(bm_wood, (0.0, 0.0, 0.0157), (0.064, 0.064, 0.0188), 0.0008, 2)
    finalize_bmesh(f'{label}_Plinth', bm_wood, walnut, assembly, collection, smooth=True, uv_scale=14.0)

    # 3. Front (-Y) circular compass-rose medallion
    med_y = -0.0326
    med_z = 0.0157
    # Dark recessed backing disc
    bm_disc = bmesh.new()
    build_lathe(
        bm_disc,
        [(0.0074, 0.0), (0.0074, 0.0010), (0.0068, 0.0012)],
        segments=36,
        cap_bottom=True,
        cap_top=True,
    )
    bmesh.ops.rotate(bm_disc, verts=bm_disc.verts, cent=(0, 0, 0), matrix=Euler((math.pi * 0.5, 0, 0)).to_matrix())
    bmesh.ops.translate(bm_disc, verts=bm_disc.verts, vec=(0.0, med_y, med_z))
    finalize_bmesh(f'{label}_MedallionBacking', bm_disc, dark, assembly, collection, smooth=True, uv_scale=40.0)

    # Raised brass outer ring + 8-point compass rose + center boss
    bm_rose = bmesh.new()
    ring_segs = 40
    inner_r = 0.0066
    outer_r = 0.0080
    depth = 0.0019
    for i in range(ring_segs):
        a0 = (2.0 * math.pi * i) / ring_segs
        a1 = (2.0 * math.pi * (i + 1)) / ring_segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p = [
            bm_rose.verts.new((inner_r * c0, 0.0, inner_r * s0)),
            bm_rose.verts.new((outer_r * c0, 0.0, outer_r * s0)),
            bm_rose.verts.new((outer_r * c1, 0.0, outer_r * s1)),
            bm_rose.verts.new((inner_r * c1, 0.0, inner_r * s1)),
            bm_rose.verts.new((inner_r * c0, -depth, inner_r * s0)),
            bm_rose.verts.new((outer_r * c0, -depth, outer_r * s0)),
            bm_rose.verts.new((outer_r * c1, -depth, outer_r * s1)),
            bm_rose.verts.new((inner_r * c1, -depth, inner_r * s1)),
        ]
        bm_rose.faces.new((p[4], p[5], p[6], p[7]))  # front
        bm_rose.faces.new((p[1], p[5], p[6], p[2]))  # outer
        bm_rose.faces.new((p[4], p[0], p[3], p[7]))  # inner
        bm_rose.faces.new((p[0], p[1], p[2], p[3]))  # back

    # 8-point compass star (4 cardinal long points, 4 diagonal shorter points)
    num_pts = 8
    tip_y = -0.0026
    base_y = -0.0006
    inner_star = 0.0018
    for i in range(num_pts):
        ang = (2.0 * math.pi * i) / num_pts
        ang_l = ang - math.pi / num_pts
        ang_r = ang + math.pi / num_pts
        r_tip = 0.0064 if (i % 2 == 0) else 0.0046
        vc = bm_rose.verts.new((0.0, tip_y - 0.0005, 0.0))
        vt = bm_rose.verts.new((r_tip * math.cos(ang), tip_y * 0.85, r_tip * math.sin(ang)))
        vl = bm_rose.verts.new((inner_star * math.cos(ang_l), base_y, inner_star * math.sin(ang_l)))
        vr = bm_rose.verts.new((inner_star * math.cos(ang_r), base_y, inner_star * math.sin(ang_r)))
        bm_rose.faces.new((vc, vl, vt))
        bm_rose.faces.new((vc, vt, vr))
    bmesh.ops.translate(bm_rose, verts=bm_rose.verts, vec=(0.0, med_y, med_z))
    finalize_bmesh(f'{label}_CompassRose', bm_rose, brass, assembly, collection, smooth=False, uv_scale=40.0)

    # 4. Crisp short waisted brass socle / pedestal (z = 0.0334 to 0.0525)
    socle_profile = [
        (0.0225, 0.0334),
        (0.0225, 0.0352),
        (0.0205, 0.0365),
        (0.0170, 0.0382),
        (0.0132, 0.0402),
        (0.0108, 0.0422),
        (0.0102, 0.0440),  # crisp waist
        (0.0110, 0.0458),
        (0.0138, 0.0475),
        (0.0175, 0.0492),
        (0.0195, 0.0504),
        (0.0190, 0.0516),
        (0.0168, 0.0526),
    ]
    bm_socle = bmesh.new()
    build_lathe(bm_socle, socle_profile, segments=48, cap_bottom=True, cap_top=True)
    finalize_bmesh(f'{label}_Pedestal', bm_socle, brass, assembly, collection, smooth=True, uv_scale=22.0)


def build_torso(label, bust_parent, mat, collection, z_base=0.0512, shoulder_w=0.031, chest_depth=0.0155, draped=False):
    """Smoothly sculpted classical tapered torso/shoulders/collarbone base."""
    bm = bmesh.new()
    rings_n = 30
    segs_n = 56
    z_top = z_base + 0.0365  # flows cleanly into lower neck

    verts_grid = []
    for j in range(rings_n):
        t = j / (rings_n - 1)  # 0 at socle seat, 1 at lower neck
        z = z_base + t * (z_top - z_base)

        # Classical bust silhouette: narrow stem at socle -> sweeping concave flare -> broad shoulders -> crisp trapezius slope to neck
        if t < 0.08:
            w = 0.0128 + (t / 0.08) * 0.0022
        elif t < 0.58:
            u = (t - 0.08) / 0.50
            # Concave-to-convex classical scoop out to the shoulder caps
            su = u * u * (3.0 - 2.0 * u)
            w = 0.0150 + (shoulder_w - 0.0150) * (su ** 0.92)
        elif t < 0.72:
            u = (t - 0.58) / 0.14
            w = shoulder_w * (1.0 - 0.14 * (u * u))
        else:
            u = (t - 0.72) / 0.28
            su = u * u * (3.0 - 2.0 * u)
            w = (shoulder_w * 0.86) * (1.0 - su) + 0.0068 * su

        # Depth profile (flatter across the front chest plane than an onion!)
        if t < 0.62:
            u = t / 0.62
            d_front = 0.0095 + 0.0052 * (u ** 0.75)
            d_back = 0.0092 + 0.0046 * (u ** 0.80)
        else:
            u = (t - 0.62) / 0.38
            su = u * u * (3.0 - 2.0 * u)
            d_front = 0.0147 * (1.0 - su) + 0.0074 * su
            d_back = 0.0138 * (1.0 - su) + 0.0078 * su

        ring = []
        for i in range(segs_n):
            th = (2.0 * math.pi * i) / segs_n
            cx = math.cos(th)
            sy = math.sin(th)

            # Subtle squaring across the shoulder caps
            shoulder_env = gauss(t, 0.60, 0.14)
            p_exp = 0.90 - 0.12 * shoulder_env
            sx_pow = math.copysign(abs(cx) ** p_exp, cx)
            sy_pow = math.copysign(abs(sy) ** 0.92, sy)

            x = sx_pow * w
            y = sy_pow * (d_back if sy >= 0.0 else d_front)

            if sy < 0.0:
                front_w = (-sy) ** 1.25
                bust_full = 0.0024 * gauss(t, 0.44, 0.15) * (0.35 + 0.65 * gauss(abs(cx), 0.36, 0.28))
                sternum_dip = -0.0012 * gauss(t, 0.68, 0.10) * gauss(cx, 0.0, 0.18)
                clav_t = 0.715 + 0.025 * abs(cx)
                clav_ridge = 0.0011 * gauss(t, clav_t, 0.026) * sstep(0.08, 0.22, abs(cx)) * (1.0 - sstep(0.66, 0.88, abs(cx)))
                y -= front_w * (bust_full + clavicle_val(clav_ridge) + sternum_dip)

                if draped:
                    v_edge = 0.42 + 0.44 * abs(cx)
                    fold = 0.0011 * gauss(t, v_edge, 0.036) * (1.0 - sstep(0.75, 0.95, abs(cx)))
                    fold2 = 0.0007 * gauss(t, v_edge - 0.10, 0.032) * (1.0 - sstep(0.65, 0.90, abs(cx)))
                    y -= front_w * (fold + fold2)
            else:
                back_w = sy ** 1.2
                spine = -0.0008 * gauss(cx, 0.0, 0.16) * gauss(t, 0.55, 0.24)
                scap = 0.0010 * gauss(abs(cx), 0.42, 0.24) * gauss(t, 0.58, 0.20)
                y += back_w * (spine + scap)

            v = bm.verts.new((x, y, z))
            ring.append(v)
        verts_grid.append(ring)

    for j in range(rings_n - 1):
        r0 = verts_grid[j]
        r1 = verts_grid[j + 1]
        for i in range(segs_n):
            i2 = (i + 1) % segs_n
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))

    cb = bm.verts.new((0.0, 0.0, z_base))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((verts_grid[0][i2], verts_grid[0][i], cb))
    ct = bm.verts.new((0.0, 0.0, z_top))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((verts_grid[-1][i], verts_grid[-1][i2], ct))

    return finalize_bmesh(f'{label}_Shoulders', bm, mat, bust_parent, collection, smooth=True, uv_scale=18.0)


def clavicle_val(v):
    return v


def build_neck(label, bust_parent, mat, collection, z_base=0.079, z_top=0.112):
    """Graceful slender classical neck blending seamlessly up inside the jaw/occiput."""
    bm = bmesh.new()
    rings_n = 18
    segs_n = 40
    grid = []
    for j in range(rings_n):
        t = j / (rings_n - 1)
        z = z_base + t * (z_top - z_base)
        # Flared at trapezius bottom, dignified classical mid-neck, tapering softly inside head
        top_tuck = 1.0 - 0.14 * sstep(0.75, 1.0, t)
        rx = (0.0090 - 0.0010 * math.sin(t * math.pi) + 0.0018 * (1.0 - t) ** 2.2) * top_tuck
        ry = (0.0094 - 0.0009 * math.sin(t * math.pi) + 0.0016 * (1.0 - t) ** 2.2) * top_tuck
        # Slightly shifted back so the chin cleanly overhangs the front of the throat!
        y_center = 0.0022 * t + 0.0004 * (1.0 - t)
        ring = []
        for i in range(segs_n):
            th = (2.0 * math.pi * i) / segs_n
            cx, sy = math.cos(th), math.sin(th)
            x = cx * rx
            y = y_center + sy * ry
            if sy < 0.0:
                tendon = 0.00035 * gauss(abs(cx), 0.42 + 0.16 * t, 0.14)
                y -= (-sy) * tendon
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

    for j in range(rings_n - 1):
        r0, r1 = grid[j], grid[j + 1]
        for i in range(segs_n):
            i2 = (i + 1) % segs_n
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))
    cb = bm.verts.new((0.0, 0.0004, z_base))
    ct = bm.verts.new((0.0, 0.0022, z_top))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((grid[0][i2], grid[0][i], cb))
        bm.faces.new((grid[-1][i], grid[-1][i2], ct))
    return finalize_bmesh(f'{label}_Neck', bm, mat, bust_parent, collection, smooth=True, uv_scale=24.0)


def build_classical_head(label, bust_parent, mat, collection, z_center=0.118, head_h=0.036, head_w=0.0265, head_d=0.0315, head_rot=(0, 0, 0)):
    """Subdivided, smoothly sculpted anatomical classical head (cranium, jaw, chin, brow, orbits, nose, lips)."""
    bm = bmesh.new()
    rings_n = 52
    segs_n = 64

    z_bot = -head_h * 0.50
    z_top = head_h * 0.50

    grid = []
    # Avoid degenerate poles by sampling strictly inside (0, 1) and capping neatly
    for j in range(rings_n):
        u = (j + 0.45) / (rings_n + 0.10)  # ~0.008 .. 0.992
        t = u  # 0 = chin tip bottom, 1 = top of crown
        # Use smooth sinusoidal latitude for even density at chin and crown
        z = z_bot + t * head_h

        # Width rx(t): classical egg-ovoid narrower at chin, softly full at cheeks & temples
        sin_env = math.sin(t * math.pi)
        base_rx = (head_w * 0.5) * (sin_env ** 0.54)
        chin_pinch = 1.0 - 0.24 * (1.0 - sstep(0.0, 0.34, t))
        cheek_swell = 1.0 + 0.05 * gauss(t, 0.48, 0.14)
        cranium_swell = 1.0 + 0.08 * gauss(t, 0.72, 0.16)
        rx = max(0.0008, base_rx * chin_pinch * cheek_swell * cranium_swell)

        # Depth ry(t): dignified classical facial plane vs fuller back occiput
        base_ry = (head_d * 0.5) * (sin_env ** 0.52)
        ry_front = max(0.0008, base_ry * (0.90 + 0.12 * gauss(t, 0.34, 0.22) + 0.06 * gauss(t, 0.72, 0.18)))
        ry_back = max(0.0008, base_ry * (0.90 + 0.18 * gauss(t, 0.62, 0.22)))

        y_shift = 0.0022 * gauss(t, 0.66, 0.24) - 0.0014 * (1.0 - sstep(0.0, 0.35, t))

        ring = []
        for i in range(segs_n):
            th = (2.0 * math.pi * i) / segs_n
            d_front = ang_diff(th, -math.pi * 0.5)
            abs_df = abs(d_front)
            cx = math.cos(th)
            sy = math.sin(th)

            ry = ry_back if sy >= 0.0 else ry_front
            x = cx * rx
            y = y_shift + sy * ry

            # Restrained, smooth classical anatomical relief
            if abs_df < math.pi * 0.60:
                chin = 0.0019 * gauss2(d_front, 0.0, 0.28, t, 0.12, 0.068)
                mentolabial = -0.0007 * gauss2(d_front, 0.0, 0.24, t, 0.195, 0.032)
                lip_low = 0.0011 * gauss2(d_front, 0.0, 0.25, t, 0.244, 0.025)
                lip_part = -0.00065 * gauss2(d_front, 0.0, 0.25, t, 0.273, 0.013)
                cupid = 0.0002 * gauss2(abs_df, 0.08, 0.07, t, 0.306, 0.016)
                lip_up = 0.00105 * gauss2(d_front, 0.0, 0.23, t, 0.304, 0.022) + cupid
                mouth_corner = -0.00045 * gauss2(abs_df, 0.32, 0.09, t, 0.275, 0.026)
                nose_len_env = sstep(0.355, 0.40, t) * (1.0 - sstep(0.58, 0.64, t))
                nose_ridge_w = 0.105 + 0.032 * (1.0 - (t - 0.36) / 0.28)
                nose_proj = 0.0038 * nose_len_env * gauss(d_front, 0.0, nose_ridge_w)
                nose_tip = 0.0016 * gauss2(d_front, 0.0, 0.11, t, 0.405, 0.032)
                nose_wing = 0.00095 * gauss2(abs_df, 0.15, 0.065, t, 0.392, 0.025)
                subnasale = -0.00065 * gauss2(d_front, 0.0, 0.16, t, 0.348, 0.020)
                brow_y = 0.618 + 0.014 * gauss(abs_df, 0.38, 0.20)
                brow = 0.00095 * gauss2(abs_df, 0.26, 0.30, t, brow_y, 0.042)
                orbit = -0.00135 * gauss2(abs_df, 0.36, 0.17, t, 0.552, 0.052)
                eyeball = 0.00065 * gauss2(abs_df, 0.36, 0.095, t, 0.550, 0.028)
                cheek = 0.0010 * gauss2(abs_df, 0.56, 0.22, t, 0.470, 0.072)
                temple = -0.0005 * gauss2(abs_df, 0.96, 0.18, t, 0.64, 0.09)
                jaw_side = -0.0006 * gauss2(abs_df, 0.72, 0.22, t, 0.22, 0.08)

                disp = (
                    chin + mentolabial + lip_low + lip_part + lip_up + mouth_corner
                    + nose_proj + nose_tip + nose_wing + subnasale
                    + brow + orbit + eyeball + cheek + temple + jaw_side
                )
                y -= disp * (0.85 + 0.15 * max(0.0, -sy))
                x += math.copysign(1.0, cx) * (cheek * 0.40 + jaw_side * 0.25 + temple * 0.25)

            if t < 0.24 and abs_df > 0.75:
                jaw_tuck = 0.0009 * (1.0 - sstep(0.06, 0.24, t)) * gauss(abs_df, 1.35, 0.45)
                x *= (1.0 - jaw_tuck * 24.0)

            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

    for j in range(rings_n - 1):
        r0, r1 = grid[j], grid[j + 1]
        for i in range(segs_n):
            i2 = (i + 1) % segs_n
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))

    cb = bm.verts.new((0.0, -0.0012, z_bot - 0.0004))
    ct = bm.verts.new((0.0, 0.0022, z_top + 0.0004))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((grid[0][i2], grid[0][i], cb))
        bm.faces.new((grid[-1][i], grid[-1][i2], ct))

    head_obj = finalize_bmesh(
        f'{label}_Head',
        bm,
        mat,
        bust_parent,
        collection,
        smooth=True,
        uv_scale=24.0,
        loc=(0.0, -0.0015, z_center),
        rot=head_rot,
    )
    return head_obj


def build_ears(label, head_parent, mat, collection, head_w=0.0265):
    """Subtle sculpted classical ears tucked cleanly against the head."""
    for side in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        bmesh.ops.scale(bm, vec=(0.0018, 0.0036, 0.0054), verts=bm.verts)
        # Flatten inner face slightly and angle outward gently
        rot_m = Euler((0.12, 0.0, side * 0.34)).to_matrix()
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=rot_m)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(side * (head_w * 0.49), 0.0018, -0.0002))
        finalize_bmesh(f'{label}_Ear_{side}', bm, mat, head_parent, collection, smooth=True, uv_scale=40.0)


def build_hair_bronze_chignon(label, head_parent, mat, collection, head_h=0.036, head_w=0.0265, head_d=0.0315):
    """Sleek classical swept-back coiffure with subtle parted waves and low sculpted chignon bun."""
    bm = bmesh.new()
    rings_n = 28
    segs_n = 52
    grid = []
    for j in range(rings_n):
        u = j / (rings_n - 1)
        t = 0.24 + u * 0.78  # wraps from nape up over the crown
        if t > 0.992:
            t = 0.992
        z = -head_h * 0.50 + t * head_h + 0.0005
        sin_env = math.sin(max(0.05, min(0.995, t)) * math.pi)
        rx = (head_w * 0.535) * (sin_env ** 0.55) * (1.0 + 0.09 * gauss(t, 0.72, 0.16))
        ry_front = (head_d * 0.515) * (sin_env ** 0.55) * (0.94 + 0.08 * gauss(t, 0.74, 0.16))
        ry_back = (head_d * 0.545) * (sin_env ** 0.54) * (1.00 + 0.18 * gauss(t, 0.62, 0.22))
        y_shift = 0.0028 * gauss(t, 0.68, 0.24)

        ring = []
        for i in range(segs_n):
            th = (2.0 * math.pi * i) / segs_n
            d_front = ang_diff(th, -math.pi * 0.5)
            abs_df = abs(d_front)
            cx, sy = math.cos(th), math.sin(th)
            ry = ry_back if sy >= 0.0 else ry_front

            # Hairline rises gracefully on the forehead and sweeps back over the ears
            hairline_t = 0.75 - 0.18 * sstep(0.28, 1.05, abs_df) - 0.26 * sstep(1.10, 2.25, abs_df)
            cov = sstep(hairline_t - 0.04, hairline_t + 0.05, t)
            # Subtle sculpted waves flowing backward from the center part
            wave = 0.00075 * math.sin(abs_df * 8.5 + t * 5.0) * cov * sstep(0.05, 0.25, abs_df)
            radial_scale = 0.90 + 0.125 * cov

            x = cx * (rx * radial_scale + wave)
            y = y_shift + sy * (ry * radial_scale + wave)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

    for j in range(rings_n - 1):
        r0, r1 = grid[j], grid[j + 1]
        for i in range(segs_n):
            i2 = (i + 1) % segs_n
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))
    ct = bm.verts.new((0.0, 0.0025, head_h * 0.522))
    cb = bm.verts.new((0.0, 0.0040, -head_h * 0.26))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((grid[-1][i], grid[-1][i2], ct))
        bm.faces.new((grid[0][i2], grid[0][i], cb))

    # Classical low chignon bun at the back occiput
    bun_ret = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    bun_verts = bun_ret['verts']
    bmesh.ops.scale(bm, vec=(0.0085, 0.0072, 0.0075), verts=bun_verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0172, -0.0025), verts=bun_verts)

    # Subtle sculpted headband tucked snugly against the upper hair crown
    band_segs = 44
    band_minor = 10
    r_maj_x = 0.0126
    r_maj_y = 0.0138
    r_min = 0.00115
    band_rings = []
    for i in range(band_segs):
        th = (2.0 * math.pi * i) / band_segs
        cx, sy = math.cos(th), math.sin(th)
        px = cx * r_maj_x
        py = 0.0022 + sy * r_maj_y
        pz = 0.0092 - 0.0052 * sy
        nx, ny = cx, sy
        br = []
        for k in range(band_minor):
            ph = (2.0 * math.pi * k) / band_minor
            rad = r_min * (1.0 + 0.12 * math.sin(th * 14.0))
            vx = px + nx * rad * math.cos(ph)
            vy = py + ny * rad * math.cos(ph)
            vz = pz + rad * math.sin(ph)
            br.append(bm.verts.new((vx, vy, vz)))
        band_rings.append(br)
    for i in range(band_segs):
        i2 = (i + 1) % band_segs
        for k in range(band_minor):
            k2 = (k + 1) % band_minor
            bm.faces.new((band_rings[i][k], band_rings[i2][k], band_rings[i2][k2], band_rings[i][k2]))

    return finalize_bmesh(f'{label}_SweptHair', bm, mat, head_parent, collection, smooth=True, uv_scale=28.0)


def build_hair_marble_waves(label, head_parent, mat, collection, head_h=0.0355, head_w=0.0265, head_d=0.0315):
    """Voluminous classical wavy swept-back hair framing the face, inspired by the pale marble bust."""
    bm = bmesh.new()
    rings_n = 30
    segs_n = 56
    grid = []
    for j in range(rings_n):
        u = j / (rings_n - 1)
        t = 0.20 + u * 0.80
        if t > 0.992:
            t = 0.992
        z = -head_h * 0.50 + t * head_h + 0.0008
        sin_env = math.sin(max(0.05, min(0.995, t)) * math.pi)
        rx = (head_w * 0.56) * (sin_env ** 0.52) * (1.0 + 0.14 * gauss(t, 0.70, 0.18))
        ry_front = (head_d * 0.53) * (sin_env ** 0.54) * (0.94 + 0.10 * gauss(t, 0.74, 0.18))
        ry_back = (head_d * 0.57) * (sin_env ** 0.52) * (1.02 + 0.22 * gauss(t, 0.56, 0.24))
        y_shift = 0.0028 * gauss(t, 0.66, 0.24)

        ring = []
        for i in range(segs_n):
            th = (2.0 * math.pi * i) / segs_n
            d_front = ang_diff(th, -math.pi * 0.5)
            abs_df = abs(d_front)
            cx, sy = math.cos(th), math.sin(th)
            ry = ry_back if sy >= 0.0 else ry_front

            hairline_t = 0.74 - 0.16 * sstep(0.24, 0.95, abs_df) - 0.28 * sstep(1.00, 2.15, abs_df)
            cov = sstep(hairline_t - 0.05, hairline_t + 0.06, t)
            # Soft, dignified classical side waves tightly framing the face
            side_billow = 0.0008 * gauss2(abs_df, 1.38, 0.45, t, 0.60, 0.18)
            wave = 0.00075 * math.sin(abs_df * 7.5 + t * 6.2) * cov * sstep(0.04, 0.28, abs_df)
            radial_scale = 0.92 + 0.10 * cov

            x = cx * (rx * radial_scale + side_billow + wave)
            y = y_shift + sy * (ry * radial_scale + wave * 0.5)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        grid.append(ring)

    for j in range(rings_n - 1):
        r0, r1 = grid[j], grid[j + 1]
        for i in range(segs_n):
            i2 = (i + 1) % segs_n
            bm.faces.new((r0[i], r0[i2], r1[i2], r1[i]))
    ct = bm.verts.new((0.0, 0.0025, head_h * 0.528))
    cb = bm.verts.new((0.0, 0.0040, -head_h * 0.30))
    for i in range(segs_n):
        i2 = (i + 1) % segs_n
        bm.faces.new((grid[-1][i], grid[-1][i2], ct))
        bm.faces.new((grid[0][i2], grid[0][i], cb))

    # Gathered soft nape waves at the back
    for sx in (-1, 0, 1):
        ret = bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=14, radius=1.0)
        vts = ret['verts']
        scale = (0.0068, 0.0062, 0.0078) if sx == 0 else (0.0056, 0.0055, 0.0072)
        bmesh.ops.scale(bm, vec=scale, verts=vts)
        bmesh.ops.translate(bm, vec=(sx * 0.0068, 0.0155, -0.0060 + abs(sx) * 0.0012), verts=vts)

    return finalize_bmesh(f'{label}_SweptHair', bm, mat, head_parent, collection, smooth=True, uv_scale=28.0)


def build_necklace(label, bust_parent, mat, collection, z_drop=0.0725):
    """Delicate brass/gold necklace chain with tiny central pendant resting visibly along the collarbone."""
    bm = bmesh.new()
    segs = 30
    r_minor = 0.00075
    minor_n = 8
    rings = []
    for i in range(segs):
        t = (i / (segs - 1)) * 2.0 - 1.0  # -1 .. 1 left to right
        ang = t * 1.06
        x = math.sin(ang) * 0.0124
        y = -0.0164 + 0.0072 * (t * t)
        z = z_drop + 0.0110 * (t * t)
        ring = []
        for k in range(minor_n):
            ph = (2.0 * math.pi * k) / minor_n
            vx = x + math.sin(ang) * r_minor * math.cos(ph)
            vy = y - math.cos(ang) * r_minor * math.cos(ph)
            vz = z + r_minor * math.sin(ph)
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
    for i in range(segs - 1):
        for k in range(minor_n):
            k2 = (k + 1) % minor_n
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]))
    # Tiny central teardrop pendant
    ret = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
    pv = ret['verts']
    bmesh.ops.scale(bm, vec=(0.0018, 0.0012, 0.0028), verts=pv)
    bmesh.ops.translate(bm, vec=(0.0, -0.0168, z_drop - 0.0022), verts=pv)
    return finalize_bmesh(f'{label}_Necklace', bm, mat, bust_parent, collection, smooth=True, uv_scale=40.0)


def main():
    if not bpy.data.filepath:
        for name in ('Cube', 'Camera', 'Light'):
            obj = bpy.data.objects.get(name)
            if obj:
                bpy.data.objects.remove(obj, do_unlink=True)

    # Remove old collections if rerunning in an open session
    for cname in (COLLECTION_NAME, f'Collection_{SLUG}'):
        old = bpy.data.collections.get(cname)
        if old:
            for obj in list(old.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(old)

    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    # Refined noir materials matching ConceptArt_CleanStand.jpg
    mats = {
        'bronze': make_material(
            'Statues_AgedBronze',
            (0.20, 0.132, 0.074),
            metal=0.86,
            rough=0.31,
            coat=0.16,
            bump_scale=180.0,
            bump_strength=0.035,
        ),
        'patina': make_material(
            'Statues_DarkPatina',
            (0.038, 0.036, 0.032),
            metal=0.75,
            rough=0.46,
            bump_scale=160.0,
            bump_strength=0.045,
        ),
        'brass': make_material(
            'Statues_PolishedBrass',
            (0.62, 0.41, 0.16),
            metal=0.92,
            rough=0.25,
            coat=0.12,
            bump_scale=220.0,
            bump_strength=0.025,
        ),
        'walnut': make_material(
            'Statues_WalnutPlinth',
            (0.088, 0.046, 0.024),
            metal=0.02,
            rough=0.38,
            coat=0.22,
            bump_scale=95.0,
            bump_strength=0.05,
        ),
        'marble': make_material(
            'Statues_AntiqueMarble',
            (0.79, 0.75, 0.68),
            metal=0.0,
            rough=0.33,
            coat=0.14,
            bump_scale=120.0,
            bump_strength=0.025,
        ),
    }

    root = make_empty(f'ROOT_{SLUG}', (0.0, 0.0, 0.0), None, collection)

    # Two refined classical busts side-by-side matching the left desk in ConceptArt_CleanStand.jpg
    # Left: Dark bronze/patina bust (slightly taller ~0.138 m)
    # Right: Warm pale antique stone/marble bust (~0.132 m)
    specs = [
        {
            'label': 'Detective',
            'x': -0.056,
            'y': 0.002,
            'mat': mats['bronze'],
            'hair_fn': build_hair_bronze_chignon,
            'head_z': 0.1110,
            'head_h': 0.0375,
            'head_rot': (0.03, 0.0, -0.08),
            'draped': False,
            'necklace_z': 0.0725,
        },
        {
            'label': 'Archivist',
            'x': 0.056,
            'y': -0.002,
            'mat': mats['marble'],
            'hair_fn': build_hair_marble_waves,
            'head_z': 0.1078,
            'head_h': 0.0360,
            'head_rot': (0.04, 0.0, 0.10),
            'draped': True,
            'necklace_z': 0.0715,
        },
    ]

    for spec in specs:
        label = spec['label']
        assembly = make_empty(f'{label}_Assembly', (spec['x'], spec['y'], 0.0), root, collection)
        build_plinth_and_socle(label, assembly, mats, collection)

        bust = make_empty(f'{label}_BustModule', (0.0, 0.0, 0.0), assembly, collection)
        build_torso(
            label,
            bust,
            spec['mat'],
            collection,
            z_base=0.0512,
            shoulder_w=0.0315 if not spec['draped'] else 0.0305,
            draped=spec['draped'],
        )
        build_neck(label, bust, spec['mat'], collection, z_base=0.0790, z_top=spec['head_z'] - 0.005)
        head_obj = build_classical_head(
            label,
            bust,
            spec['mat'],
            collection,
            z_center=spec['head_z'],
            head_h=spec['head_h'],
            head_w=0.0258,
            head_d=0.0308,
            head_rot=spec['head_rot'],
        )
        build_ears(label, head_obj, spec['mat'], collection, head_w=0.0258)
        spec['hair_fn'](label, head_obj, spec['mat'], collection, head_h=spec['head_h'], head_w=0.0258, head_d=0.0308)
        build_necklace(label, bust, mats['brass'], collection, z_drop=spec['necklace_z'])

    OUT.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).read_text(encoding='utf-8')
    text_block = bpy.data.texts.get(f'GENERATE_{SLUG}.py') or bpy.data.texts.new(f'GENERATE_{SLUG}.py')
    text_block.clear()
    text_block.write(source)
    if OUT != HERE:
        shutil.copyfile(__file__, OUT / 'build_asset.py')

    blend_path = OUT / f'{SLUG}.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Print quick summary for verification
    total_tris = 0
    mesh_names = []
    for obj in collection.all_objects:
        if obj.type == 'MESH':
            mesh_names.append(obj.name)
            total_tris += sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    print(f'SAVED: {blend_path}')
    print(f'COLLECTION: {COLLECTION_NAME} | MESHES: {len(mesh_names)} | TRIS: {total_tris}')
    print('OBJECTS:', ', '.join(sorted(mesh_names)))


if __name__ == '__main__':
    main()
