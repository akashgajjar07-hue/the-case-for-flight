"""Two schematic campus kits for later pages: a compact city campus and a spread-out industrial campus.
Fictional layouts: no real place, route, coordinate or landmark. Low detail, for small use.

blender -b -P art/blender/export_campus.py -- <glb_out_dir> <blend_out_dir> <preview_dir>
"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import kit  # noqa: E402
import stage  # noqa: E402
import vehicles  # noqa: E402
import world  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
glb_dir, blend_dir, preview_dir = (Path(a) for a in args[:3])
for d in (glb_dir, blend_dir, preview_dir):
    d.mkdir(parents=True, exist_ok=True)


def plant(env, palm_spots, tuft_spots):
    palms = world.Palms()
    for x, y, h in palm_spots:
        palms.add(x, y, h, env)
    tuft = world.tuft_mesh(2)
    for i, (x, y) in enumerate(tuft_spots):
        world.instance(tuft, "tuft", (x, y, 0), env, scale=1.0, yaw=i)


def compact_city(env):
    """Short hops between tightly packed blocks around one hub."""
    world.slab("ground", -12, 12, -9, 9, 0.0, "paving", env, thickness=0.4, bevel=0.1)
    for y in (-3.2, 3.2):
        world.road([(-12, y), (0, y), (12, y)], 1.3, env)
    for x in (-4.4, 4.4):
        world.road([(x, -9), (x, 0), (x, 9)], 1.3, env, z=0.014)
    blocks = [(-8.6, 6.0, 4.4, 3.2, 3.4, 4), (-1.8, 6.1, 3.0, 3.0, 4.6, 5), (1.9, 6.0, 3.0, 3.2, 3.0, 3),
              (8.4, 6.0, 4.6, 3.2, 3.8, 4), (-8.7, 0.0, 4.2, 3.8, 2.6, 3), (8.5, 0.1, 4.4, 3.6, 2.9, 3),
              (-8.6, -6.2, 4.4, 3.4, 2.0, 2), (-1.7, -6.3, 3.2, 3.0, 1.7, 2), (2.0, -6.2, 3.0, 3.2, 2.3, 2),
              (8.4, -6.2, 4.6, 3.4, 1.8, 2)]
    for i, (x, y, w, d, h, floors) in enumerate(blocks):
        world.office(env, (x, y), (w, d, h), floors=floors, material="stucco_warm" if i % 3 == 1 else "stucco")
    vehicles.plinth(name="hub", radius=1.1, location=(0, 0, 0), parent=env)
    plant(env, ((-2.6, 1.8, 2.0), (2.6, 1.8, 2.3), (-2.6, -1.8, 2.2), (2.6, -1.8, 1.9)),
          ((-3.3, 0.6), (3.3, -0.5), (-1.2, 2.1), (1.4, -2.1)))


def industrial(env):
    """Long runs between sheds spread over open ground."""
    world.slab("ground", -18, 18, -13, 13, 0.0, "sand", env, thickness=0.4, bevel=0.1)
    world.road([(-18, -3), (-9, -1), (0, -3.5), (9, -1.5), (18, -3.5)], 1.7, env)
    world.road([(-6, -2), (-8, 4), (-10, 8)], 1.2, env, z=0.014)
    world.road([(7, -2), (9, -6), (11, -9)], 1.2, env, z=0.016)
    for centre, size in (((-11.5, 8.8), (7.0, 4.0, 2.0)), ((9.5, 7.5), (8.0, 4.6, 2.3)), ((12.5, -9.5), (6.6, 3.6, 1.8))):
        world.slab("yard", centre[0] - size[0] / 2 - 0.8, centre[0] + size[0] / 2 + 0.8,
                   centre[1] - size[1] / 2 - 1.2, centre[1] + size[1] / 2 + 0.6, 0.008, "paving", env, thickness=0.012)
        world.shed(env, centre, size)
    for x, y, r, h in ((-12.5, -8.0, 1.1, 2.4), (-9.8, -8.4, 0.9, 1.9), (1.0, 8.5, 0.8, 1.6)):
        world.tank(env, (x, y), radius=r, height=h)
    vehicles.plinth(name="hub", radius=1.2, location=(-1.0, 1.0, 0), parent=env)
    plant(env, ((-15.5, 2.0, 2.0), (15.0, 1.0, 2.2), (4.0, -10.5, 1.8)),
          tuple((x, y) for x, y in ((-14, -2.0), (-4, 9), (3, 4), (5, -7), (-3, -8), (14, 3), (-15, 11), (2, 11), (16, -6))))


for name, build, distance in (("campus-city", compact_city, 46), ("campus-industrial", industrial, 66)):
    kit.reset()
    env = kit.empty(name)
    build(env)
    bpy.context.view_layer.update()
    static = [o for o in bpy.data.objects if o.type == "MESH" and o.data.users == 1]
    kit.apply_modifiers(static)
    bpy.ops.object.select_all(action="DESELECT")
    for o in static:
        o.select_set(True)
    bpy.context.view_layer.objects.active = static[0]
    bpy.ops.object.join()
    bpy.context.view_layer.objects.active.name = f"{name}_static"
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.data.uv_layers:
            kit.box_uv(o)
    kit.box_uv(bpy.data.objects[f"{name}_static"])
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_dir / f"{name}.blend"), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(glb_dir / f"{name}.glb"), export_format="GLB", export_apply=True,
                              export_normals=True, export_texcoords=True, export_extras=True,
                              export_lights=False, export_cameras=False, export_yup=True)
    stage.gradient_world(zenith="#BFE2F8", horizon="#F8F9F6", ground="#EDEDE8", warm="#FBEDE3", strength=0.8)
    stage.sun(elevation=38, azimuth=-34, strength=3.2)
    bpy.context.scene.render.film_transparent = True
    stage.camera(-35, 38, distance, Vector((0, 0, 0.5)), lens=70)
    stage.render(preview_dir / f"{name}.png", 1280, 860, 32)
print("EXPORTED")
