"""Static fallback renders of the aircraft and transparent sprites, on a clear background.

blender -b -P art/blender/render_stills.py -- <out_dir> [width] [samples]
"""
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
width = int(args[1]) if len(args) > 1 else 1600
samples = int(args[2]) if len(args) > 2 else 96
out.mkdir(parents=True, exist_ok=True)


def shot(name, floor_z, azimuth, elevation, distance, aim, ratio=0.75, lens=70, scale=1.0):
    bpy.data.objects["floor"].location.z = floor_z
    stage.camera(azimuth, elevation, distance, Vector(aim), lens=lens)
    w = int(width * scale)
    stage.render(out / f"{name}.png", w, int(w * ratio), samples)


kit.reset()
root, nodes = drone.build()
stage.studio(floor_z=-0.71)
shot("drone-assembled", -0.71, -32, 18, 6.0, (0, 0, -0.14))
drone.explode(nodes, 1.0)
shot("drone-exploded", -1.70, -28, 13, 9.8, (0, 0, -0.14))
drone.explode(nodes, 0.0)
bpy.data.objects["floor"].hide_render = True
shot("sprite-drone", -0.71, -32, 12, 6.0, (0, 0, -0.14), scale=0.5)

for name, build, floor_z, view in (
        ("sprite-van", lambda: vehicles.van(), 0.0, (-38, 14, 13.0, (0, 0, 1.0))),
        ("sprite-parcel", lambda: vehicles.parcel(size=(0.74, 0.56, 0.44)), 0.0, (-34, 24, 2.9, (0, 0, 0.22)))):
    kit.reset()
    build()
    stage.studio(floor_z=floor_z)
    shot(name, floor_z, *view, scale=0.5)
