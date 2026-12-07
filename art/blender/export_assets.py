"""Export GLB models (with normals, UVs, semantic nodes and extras) and save the editable sources.

blender -b -P art/blender/export_assets.py -- <glb_out_dir> <blend_out_dir>
"""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).parent))
import drone  # noqa: E402
import kit  # noqa: E402
import vehicles  # noqa: E402
import world  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
glb_dir, blend_dir = Path(args[0]), Path(args[1])
glb_dir.mkdir(parents=True, exist_ok=True)
blend_dir.mkdir(parents=True, exist_ok=True)


def merge_tree(node):
    """One mesh per node: vehicles keep their body and wheels separate so they can move."""
    for child in list(node.children):
        if child.type == "EMPTY":
            merge_tree(child)
    kit.merge_children(node, f"{node.name}_mesh")


def export(name, blend=True):
    bpy.context.view_layer.update()
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_dir / f"{name}.blend"), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(glb_dir / f"{name}.glb"), export_format="GLB", export_apply=True,
                              export_normals=True, export_texcoords=True, export_extras=True,
                              export_lights=False, export_cameras=False, export_yup=True)


kit.reset()
drone.build()
export("drone")

kit.reset()
for name, kwargs in (("van", {}), ("courier", {"length": 1.85, "height": 0.9, "accent": "peach"})):
    root = vehicles.van(name=name, **kwargs)
    bpy.context.view_layer.update()
    merge_tree(root)
box = vehicles.parcel(name="parcel")
bpy.context.view_layer.update()
merge_tree(box)
stand = vehicles.plinth(name="plinth")
bpy.context.view_layer.update()
merge_tree(stand)
export("vehicles")

# the loading bay: a low-detail depot front, apron, road and planting. Blender -Y faces the viewer.
kit.reset()
env = kit.empty("bay")
world.slab("apron", -9, 9, -5.2, 4.4, 0.0, "paving", env, thickness=0.30, bevel=0.06)
for i in range(-8, 9, 2):
    world.slab("joint", i, i + 0.02, -5.1, 4.3, 0.004, "composite_grey", env, thickness=0.005, bevel=0)
world.road([(-9, -2.6), (-4, -2.7), (3, -2.5), (9, -2.7)], 2.4, env, z=0.012)
kit.box("depot", (9.0, 1.2, 2.5), (-1.2, 3.5, 1.25), "stucco", env, bevel=0.08)
kit.box("depot_roof", (9.7, 1.9, 0.20), (-1.2, 3.25, 2.6), "composite_white", env, bevel=0.07)
kit.box("roof_edge", (9.5, 0.05, 0.05), (-1.2, 2.31, 2.55), "peach", env, bevel=0.01)
for k in range(5):
    x = -4.6 + k * 1.7
    kit.box("door_frame", (1.30, 0.06, 1.75), (x, 2.89, 0.875), "composite_grey", env, bevel=0.02)
    kit.box("door", (1.14, 0.06, 1.62), (x, 2.86, 0.81), "petrol_structure", env, bevel=0.015)
    for z in (0.4, 0.8, 1.2):
        kit.box("slat", (1.14, 0.02, 0.025), (x, 2.82, z), "composite_grey", env, bevel=0.004, segments=1)
for x in (-6.0, -5.3, 4.3, 5.0):
    vehicles.parcel(name="stack", size=(0.55, 0.45, 0.4), location=(x, 3.0, 0.0), parent=env)
vehicles.parcel(name="stack2", size=(0.5, 0.42, 0.36), location=(4.65, 3.0, 0.4), parent=env)
palms = world.Palms()
for x, y, h in ((-7.6, 2.6, 2.7), (-6.7, 3.7, 2.1), (7.4, 2.4, 2.9), (6.4, 3.8, 2.2)):
    palms.add(x, y, h, env)
tufts = [world.tuft_mesh(1), world.tuft_mesh(3, "leaf")]
for i, (x, y) in enumerate(((-8.3, 1.2), (-7.9, 1.9), (-8.2, 3.2), (8.2, 1.1), (7.9, 1.8), (8.3, 3.4), (6.0, 3.0),
                            (-8.4, -4.4), (8.4, -4.5))):
    world.instance(tufts[i % 2], "tuft", (x, y, 0), env, scale=1.0, yaw=i)
bpy.context.view_layer.update()
static = [o for o in bpy.data.objects if o.type == "MESH" and o.data.users == 1]
kit.apply_modifiers(static)
bpy.ops.object.select_all(action="DESELECT")
for o in static:
    o.select_set(True)
bpy.context.view_layer.objects.active = static[0]
bpy.ops.object.join()
joined = bpy.context.view_layer.objects.active
joined.name = "bay_static"
kit.box_uv(joined)
for o in bpy.data.objects:
    if o.type == "MESH" and not o.data.uv_layers:
        kit.box_uv(o)
export("bay")
print("EXPORTED")
