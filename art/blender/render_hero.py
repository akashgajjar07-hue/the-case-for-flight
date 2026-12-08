"""Desktop (16:9) and separately composed portrait (9:16) hero stills from the canonical assets.

blender -b -P art/blender/render_hero.py -- <desktop|portrait> <out.png> <width> <samples> [save.blend]
"""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import drone  # noqa: E402
import kit  # noqa: E402
import stage  # noqa: E402
import vehicles  # noqa: E402
import world  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
mode, out, width, samples = args[0], Path(args[1]), int(args[2]), int(args[3])
portrait = mode == "portrait"

LAYOUT = {
    # camera position, aim, lens; van (x, y, heading degrees); plinth (x, y); drone (x, y, z, scale, yaw)
    "desktop": dict(cam=(0.0, -15.0, 2.7), aim=(0.0, 0.0, 2.7), lens=33, shift=0.030,
                    van=(-4.5, -0.6, 140), plinth=(0.1, -3.7), drone=(2.55, -6.1, 3.86, 1.30, -31)),
    "portrait": dict(cam=(0.0, -18.0, 3.1), aim=(0.0, 0.0, 3.1), lens=40, shift=0.085,
                     van=(-0.9, 1.2, 128), plinth=(1.05, -7.0), drone=(0.10, -6.0, 4.55, 1.02, -22)),
}[mode]

kit.reset()
scene_root = kit.empty("scene")

# ---- ground, apron, road ----
world.slab("ground", -140, 140, -40, 170, -0.02, "sand", scene_root, thickness=0.2)
world.slab("apron", -11, 12, -13, 5.2, 0.0, "paving", scene_root, thickness=0.05)
for i in range(-11, 13, 2):
    world.slab("joint", i, i + 0.025, -13, 5.2, 0.003, "composite_grey", scene_root, thickness=0.004, bevel=0)
world.road([(-40, 4.0), (-14, 1.4), (-4, -0.2), (4, 2.6), (9, 7.0), (24, 8.2), (50, 7.0)], 3.4, scene_root)
for k, x in enumerate((-1.1, 0.9, 2.9)):
    world.slab("bay_line", x, x + 0.07, -3.4, -2.0, 0.006, "line_white", scene_root, thickness=0.004, bevel=0)

# ---- architecture ----
world.hall(scene_root, (8.4, 15.5), width=17.0, depth=8.0, height=3.4, bays=14, rise=1.7)
world.office(scene_root, (-13.5, 27), (8.0, 6.0, 3.4), floors=3)
world.office(scene_root, (-3.8, 34), (6.5, 6.0, 2.6), floors=2, material="stucco_warm")
world.office(scene_root, (22, 25), (6.0, 6.0, 5.2), floors=4)
world.shed(scene_root, (-27, 40), (12, 7, 3.0), teeth=5)
rnd = random.Random(5)
for i in range(46):  # distant anonymous low-rise skyline
    x = -120 + i * 5.4 + rnd.uniform(-1.5, 1.5)
    h = rnd.uniform(1.8, 6.5)
    kit.box("far", (rnd.uniform(2.5, 4.6), 3.0, h), (x, rnd.uniform(86, 118), h / 2), "sky_blue", scene_root,
            bevel=0.15, segments=1)

# ---- palms and planting ----
palms = world.Palms()
for x, y, h in ((-12.4, 7.5, 3.3), (-10.6, 10.0, 4.1), (-8.0, 13.5, 3.2), (-15.5, 14.0, 4.4), (-1.4, 13.0, 3.0),
                (17.8, 9.5, 4.6), (19.6, 13.0, 5.2), (14.6, 7.8, 3.4), (-6.0, 22.0, 3.8), (2.0, 24.0, 3.6)):
    palms.add(x, y, h, scene_root)
tufts = [world.tuft_mesh(s) for s in (1, 2)] + [world.tuft_mesh(3, "leaf")]
for _ in range(520):
    x, y = rnd.uniform(-24, 26), rnd.uniform(-9, 16)
    on_apron = -11.3 < x < 12.3 and y < 5.4
    on_road = -1.6 < y < 9.2
    in_hall = x > -1.0 and y > 9.5
    if (on_apron and not (x < -8.2 or x > 8.6)) or (on_road and abs(x) < 16 and not (x < -9 or x > 11)) or in_hall:
        continue
    world.instance(rnd.choice(tufts), "tuft", (x, y, 0), scene_root, scale=rnd.uniform(0.6, 1.25), yaw=rnd.uniform(0, 6))
for x, y in ((-6.9, -6.2), (-7.6, -5.4), (-7.2, -4.7), (6.9, -6.4), (7.7, -5.6), (-8.3, -6.8), (8.4, -7.0)):
    for _ in range(4):
        world.instance(rnd.choice(tufts), "tuft", (x + rnd.uniform(-0.5, 0.5), y + rnd.uniform(-0.5, 0.5), 0),
                       scene_root, scale=rnd.uniform(0.7, 1.3), yaw=rnd.uniform(0, 6))

# ---- the story: one van, one empty drone, one parcel on the plinth ----
van = vehicles.van()
vx, vy, heading = LAYOUT["van"]
van.location, van.rotation_euler = (vx, vy, 0.0), (0, 0, math.radians(heading))
px, py = LAYOUT["plinth"]
vehicles.plinth(radius=0.66, location=(px, py, 0.0))
box = vehicles.parcel(size=(0.74, 0.56, 0.44), location=(px, py, 0.36))
box.rotation_mode = "XYZ"
air, nodes = drone.build()
dx, dy, dz, scale, yaw = LAYOUT["drone"]
air.location, air.scale = (dx, dy, dz), (scale,) * 3
air.rotation_euler = (math.radians(10.0), math.radians(-4.0), math.radians(yaw))

# a faint spinning disc under each rotor, so the aircraft reads as flying (hero art only)
blur = bpy.data.materials.new("rotor_blur")
blur.use_nodes = True
shade = blur.node_tree.nodes["Principled BSDF"]
shade.inputs["Base Color"].default_value = kit.srgb("#8FA9BC")
shade.inputs["Roughness"].default_value = 0.35
shade.inputs["Alpha"].default_value = 0.30
for name, (mx, my) in drone.MOTOR_XY.items():
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=drone.BLADE_R, fill_type="NGON",
                                      location=(mx, my, drone.MOTOR_Z + 0.188))
    disc = bpy.context.object
    disc.name, disc.parent = f"blur_{name}", air
    disc.data.materials.append(blur)
    disc.visible_shadow = False

# warmer ground for the late-morning look
kit.mat("paving").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = kit.srgb("#E3D8C8")

# ---- late-morning light ----
stage.gradient_world(zenith="#1F63B8", horizon="#CDE9FB", ground="#CDBB9C", warm="#FFE4C8", strength=0.95)
stops = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "VALTORGB").color_ramp.elements
for element, position, colour in zip(stops, (0.0, 0.235, 0.252, 0.285, 0.40, 1.0), (None, None, None, None, "#6DB4EF", None)):
    element.position = position
    if colour:
        element.color = kit.srgb(colour)
w = bpy.context.scene.world.node_tree
bg = next(n for n in w.nodes if n.type == "BACKGROUND")
ramp = next(n for n in w.nodes if n.type == "VALTORGB")
coord = next(n for n in w.nodes if n.type == "TEX_COORD")
mapping = w.nodes.new("ShaderNodeMapping")
mapping.inputs["Scale"].default_value = (1.0, 1.0, 3.6)
noise = w.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value, noise.inputs["Roughness"].default_value = 2.3, 12.0, 0.66
cover = w.nodes.new("ShaderNodeMapRange")
cover.inputs["From Min"].default_value, cover.inputs["From Max"].default_value = 0.47, 0.70
cover.inputs["To Max"].default_value = 0.78
mix = w.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
mix.inputs[7].default_value = (0.96, 0.97, 0.99, 1.0)
w.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
w.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
w.links.new(noise.outputs["Fac"], cover.inputs["Value"])
w.links.new(cover.outputs["Result"], mix.inputs[0])
w.links.new(ramp.outputs["Color"], mix.inputs[6])
w.links.new(mix.outputs[2], bg.inputs["Color"])
stage.sun(elevation=31, azimuth=-34, strength=4.3, colour=(1.0, 0.87, 0.71), angle=1.5)
stage.area("hero_fill", (dx - 2.0, dy - 4.0, dz + 1.5), 90, 2.5, (0.88, 0.94, 1.0), target=(dx, dy, dz))
stage.area("parcel_key", (px - 1.2, py - 2.0, 2.6), 28, 1.2, (1.0, 0.9, 0.8), target=(px, py, 0.6))

cam = stage.camera(0, 0, 1, Vector((0, 0, 0)), lens=LAYOUT["lens"])
cam.location = LAYOUT["cam"]
cam.rotation_euler = (Vector(LAYOUT["aim"]) - Vector(LAYOUT["cam"])).to_track_quat("-Z", "Y").to_euler()
cam.data.shift_y = LAYOUT["shift"]
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = (Vector((dx, dy, dz)) - Vector(LAYOUT["cam"])).length
cam.data.dof.aperture_fstop = 2.8 if portrait else 2.6

bpy.context.scene.render.film_transparent = False
height = int(width * 16 / 9) if portrait else int(width * 9 / 16)
out.parent.mkdir(parents=True, exist_ok=True)
stage.render(out, width, height, samples, exposure=0.02)
if len(args) > 4:
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=args[4], compress=True)
