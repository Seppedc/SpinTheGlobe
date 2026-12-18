"""Render a quick studio noir preview PNG of a .blend asset so agents can visually verify geometry, proportions, and materials."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background foo.blend --python render-asset-preview.py -- --output preview.png [--angle 3q|front|side]")
    args = argv[argv.index("--") + 1 :]
    out = None
    angle = "3q"
    i = 0
    while i < len(args):
        if args[i] == "--output" and i + 1 < len(args):
            out = Path(args[i + 1])
            i += 2
        elif args[i] == "--angle" and i + 1 < len(args):
            angle = args[i + 1]
            i += 2
        else:
            i += 1
    if not out:
        raise SystemExit("--output is required")
    return out, angle


def scene_bounds():
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    found = False
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
            found = True
    if not found:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    center = (min_v + max_v) * 0.5
    size = max_v - min_v
    return center, size


def add_area_light(name, loc, target, energy, color, size):
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.color = color
    data.size = size
    obj = bpy.data.objects.new(name=name, object_data=data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj


def main():
    out_path, angle = parse_args()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    # Remove existing cameras/lights in preview session only (we never save the .blend!)
    for obj in list(scene.objects):
        if obj.type in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(obj, do_unlink=True)

    center, size = scene_bounds()
    radius = max(size.length * 0.5, 0.08)

    # Dark moody slate background matching DetectiveOffice noir vibe
    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.055, 0.068, 1.0)
        bg.inputs[1].default_value = 0.7

    # Camera placement
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 48
    cam_data.clip_start = 0.005
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    dist = radius * 3.1
    if angle == "front":
        offset = Vector((0.0, -dist, size.z * 0.12))
    elif angle == "side":
        offset = Vector((dist, -dist * 0.15, size.z * 0.18))
    else:
        offset = Vector((dist * 0.62, -dist * 0.85, radius * 0.55))
    cam.location = center + offset
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    # Subtle ground plane right under lowest point so contact & shadows read clearly
    bpy.ops.mesh.primitive_plane_add(size=radius * 12, location=(center.x, center.y, center.z - size.z * 0.5))
    floor = bpy.context.active_object
    floor_mat = bpy.data.materials.new("PreviewFloor")
    floor_mat.use_nodes = True
    bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.055, 0.038, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.58
    floor.data.materials.append(floor_mat)

    # Warm amber key (right, like banker's lamp) + cool slate fill (left, like rainy window) + rim
    add_area_light("KeyWarm", center + Vector((radius * 2.2, -radius * 1.4, radius * 1.8)), center, 18 * (radius ** 2), (1.0, 0.80, 0.52), radius * 1.4)
    add_area_light("FillCool", center + Vector((-radius * 2.4, -radius * 1.2, radius * 1.2)), center, 8 * (radius ** 2), (0.58, 0.72, 0.95), radius * 1.8)
    add_area_light("RimBack", center + Vector((-radius * 0.8, radius * 2.4, radius * 1.5)), center, 14 * (radius ** 2), (0.95, 0.82, 0.60), radius * 1.2)

    # Prefer Cycles CPU for accurate glass/brass/wood preview, fallback to EEVEE
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_path)
    scene.view_settings.view_transform = "AgX"

    bpy.ops.render.render(write_still=True)
    print(f"Rendered preview: {out_path}")


if __name__ == "__main__":
    main()
