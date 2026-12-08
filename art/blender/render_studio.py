"""Studio product renders: drone, vans and parcel on a transparent background with a soft shadow-catcher.
Three-point softbox rig, AgX, long lens. Drone and vans share the rig and lens; pages size them by real length (van about twice the drone span).

blender -b -P art/blender/render_studio.py -- <out_dir> [samples] [only]
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import drone  # noqa: E402
import kit  # noqa: E402
import stage  # noqa: E402
import vehicles  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
out = Path(args[0])
samples = int(args[1]) if len(args) > 1 else 128
only = args[2].split(",") if len(args) > 2 else None
out.mkdir(parents=True, exist_ok=True)
LENS = 80


def rig(scale, floor_z):
    """Large key upper left, cool fill, rim; shadow catcher floor; soft porcelain world for reflections."""
    stage.gradient_world(zenith="#E4F1F8", horizon="#F8F9F6", ground="#ECECE6", warm="#FBEFE6", strength=0.7)
    s = scale
    stage.area("key", (-3.4 * s, -3.0 * s, 4.2 * s + floor_z), 420 * s * s, 4.2 * s, (1.0, 0.96, 0.92), target=(0, 0, floor_z + 0.4 * s))
    stage.area("fill", (4.2 * s, -2.4 * s, 1.4 * s + floor_z), 110 * s * s, 4.0 * s, (0.84, 0.92, 1.0), target=(0, 0, floor_z + 0.4 * s))
    stage.area("rim", (1.6 * s, 4.0 * s, 3.2 * s + floor_z), 260 * s * s, 2.2 * s, (0.86, 0.92, 1.0), target=(0, 0, floor_z + 0.4 * s))
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, floor_z))
    floor = bpy.context.object
    floor.name = "floor"
    floor.is_shadow_catcher = True
    bpy.context.scene.render.film_transparent = True


def shot(name, azimuth, elevation, distance, aim, width, height):
    if only and name not in only:
        return
    stage.camera(azimuth, elevation, distance, Vector(aim), lens=LENS)
    stage.render(out / f"{name}.png", width, height, samples)


# ---- drone ----
kit.reset()
root, nodes = drone.build()
rig(1.0, -0.71)
D = 15.0  # shared distance for the matched-scale three-quarter shots
shot("drone-34-left", -38, 16, D * 0.55, (0, 0, -0.08), 1600, 1200)
shot("drone-side", 90, 4, D * 0.36, (0, 0, -0.12), 1200, 800)
shot("drone-top", 0.01, 89.5, D * 0.56, (0, 0, -0.1), 1200, 1200)
shot("drone-sprite", -38, 16, D * 0.55, (0, 0, -0.08), 480, 360)
box = vehicles.parcel(name="cargo_parcel", size=(0.40, 0.32, 0.19), location=(0, 0.04, -0.447))
shot("drone-34-left-parcel", -38, 16, D * 0.55, (0, 0, -0.08), 1600, 1200)

# ---- vans (front of each van points to -X) ----
for name, kwargs in (("van", {}), ("courier", {"length": 1.95, "height": 0.92, "accent": "peach", "body_material": "petrol_body"})):
    kit.reset()
    vehicles.van(name=name, **kwargs)
    rig(2.2, 0.0)
    shot(f"{name}-34-right", -128, 14, D * 0.95, (0, 0, 1.0), 1600, 1200)
    shot(f"{name}-side", 180, 3, D * 1.05, (0, 0, 1.0), 1600, 900)
    shot(f"{name}-sprite", -128, 14, D * 0.8, (0, 0, 1.0), 480, 360)

kit.reset()
vehicles.parcel(name="parcel", size=(0.74, 0.56, 0.44))
rig(0.6, 0.0)
shot("parcel-34", -34, 24, 4.4, (0, 0, 0.22), 1200, 900)
print("RENDERED")
