"""Low-cost studio previews of the aircraft, assembled and exploded.

blender -b -P art/blender/preview_drone.py -- <out_dir> [width] [samples]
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

args = sys.argv[sys.argv.index("--") + 1:]
out = Path(args[0])
width = int(args[1]) if len(args) > 1 else 960
samples = int(args[2]) if len(args) > 2 else 48
out.mkdir(parents=True, exist_ok=True)

kit.reset()
root, nodes = drone.build()
stage.studio(floor_z=-0.71)
for name, amount, azimuth, elevation, dist, aim in (
        ("assembled", 0.0, -32, 18, 6.0, (0, 0, -0.14)),
        ("front", 0.0, 0, 8, 6.0, (0, 0, -0.14)),
        ("exploded", 1.0, -28, 13, 9.8, (0, 0, 0.02))):
    drone.explode(nodes, amount)
    for o in bpy.data.objects:
        if o.name == "floor":
            o.location.z = -0.71 - 0.99 * amount
    stage.camera(azimuth, elevation, dist, Vector(aim), lens=70)
    stage.render(out / f"{name}.png", width, int(width * 0.75), samples)
