"""Unbadged van, courier van, story parcel and lit plinth. Vehicles drive towards -X in their own space."""
import math

import bmesh
from mathutils import Vector

import kit


def extrude_profile(name, profile, width_at, material, parent, bevel=0.07, segments=5):
    """Extrude a side profile [(x, z)] across Y; width_at(z) gives the half width (tumblehome)."""
    bm = bmesh.new()
    left = [bm.verts.new((x, -width_at(z), z)) for x, z in profile]
    right = [bm.verts.new((x, width_at(z), z)) for x, z in profile]
    n = len(profile)
    bm.faces.new(left)
    bm.faces.new(list(reversed(right)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([left[i], right[i], right[j], left[j]])
    return kit.finish(name, bm, material, parent, sharp_deg=32, bevel=bevel, bevel_segments=segments)


def panel(name, points, y, material, parent, thickness=0.012, bevel=0.004):
    """A flat polygon on a side of the body at +/-y, as a thin slab."""
    side = 1 if y > 0 else -1
    bm = bmesh.new()
    outer = [bm.verts.new((x, y + side * thickness, z)) for x, z in points]
    inner = [bm.verts.new((x, y - side * thickness, z)) for x, z in points]
    bm.faces.new(outer)
    bm.faces.new(list(reversed(inner)))
    for i in range(len(points)):
        j = (i + 1) % len(points)
        bm.faces.new([outer[i], inner[i], inner[j], outer[j]])
    return kit.finish(name, bm, material, parent, bevel=bevel, bevel_segments=2)


def wheel(parent, x, y, radius=0.34, width=0.24):
    """One wheel on its own pivot so it can roll."""
    side = 1 if y > 0 else -1
    pivot = kit.empty(f"wheel_{'f' if x < 0 else 'r'}{'l' if side < 0 else 'r'}", (x, y, radius), parent)
    c = (x, y, radius)
    w = width / 2
    kit.lathe("tyre", [(radius * 0.62, -w * 0.9), (radius * 0.9, -w), (radius, -w * 0.55), (radius, w * 0.55),
                       (radius * 0.9, w), (radius * 0.62, w * 0.9)], c, "rubber", pivot, axis="Y", segments=48)
    face = side * w * 0.86
    kit.lathe("rim", [(radius * 0.64, face), (radius * 0.60, face + side * 0.025), (radius * 0.48, face - side * 0.01),
                      (0.0, face - side * 0.01)], c, "metal_brushed", pivot, axis="Y", segments=48)
    for k in range(5):
        a = 2 * math.pi * k / 5
        kit.box("spoke", (radius * 0.52, 0.018, 0.052),
                (x + math.cos(a) * radius * 0.30, y + face + side * 0.008, radius + math.sin(a) * radius * 0.30),
                "carbon_dark", pivot, bevel=0.008, rotation=(0, -a, 0))
    kit.lathe("cap", [(0.060, face), (0.045, face + side * 0.035), (0.0, face + side * 0.040)], c,
              "cobalt_anodised", pivot, axis="Y", segments=24)
    return pivot


def arch(cx, r, n=10):
    """Wheel-arch notch along the sill, drawn from front to rear."""
    return [(cx - r * math.cos(math.pi * k / n), 0.28 + r * math.sin(math.pi * k / n)) for k in range(n + 1)]


def van(name="van", length=2.55, height=1.0, accent="cobalt_anodised", parent=None, body_material="composite_white"):
    """length: half length of the body; height scales the roofline. Modern rounded van, no badges or lettering."""
    root = kit.empty(name, (0, 0, 0), parent)
    body = kit.empty(f"{name}_body", (0, 0, 0), root)
    L, k = length / 2.55, height
    H = lambda z: 0.28 + (z - 0.28) * k
    fx, rx = -1.55 * L, 1.55 * L                      # wheel centres
    # rounded roof running into a long raked windscreen, short bonnet and a blunt rounded nose (refined pass)
    profile = [(-2.55 * L, H(0.50)), (-2.50 * L, 0.30), *arch(fx, 0.43), *arch(rx, 0.43), (2.46 * L, 0.30),
               (2.55 * L, H(0.50)), (2.56 * L, H(2.16)), (2.52 * L, H(2.31)), (2.40 * L, H(2.39)),
               (-0.30 * L, H(2.41)), (-0.78 * L, H(2.37)), (-1.10 * L, H(2.27)), (-1.32 * L, H(2.08)),
               (-1.93 * L, H(1.40)), (-2.22 * L, H(1.27)), (-2.45 * L, H(1.15)), (-2.57 * L, H(0.96)),
               (-2.58 * L, H(0.70))]
    half = lambda z: 0.99 - max(0.0, z - H(1.30)) * 0.15
    extrude_profile("shell", profile, half, body_material, body, bevel=0.13, segments=7)
    for s in (-1, 1):
        y = s * 0.985
        panel("cab_window", [(-1.86 * L, H(1.48)), (-1.26 * L, H(2.10)), (-0.60 * L, H(2.20)), (-0.60 * L, H(1.48))],
              s * (half(H(1.8)) - 0.002), "glass_dark", body)
        panel("sill", [(fx + 0.45, 0.31), (rx - 0.45, 0.31), (rx - 0.45, 0.56), (fx + 0.45, 0.56)], y,
              "carbon_dark", body, thickness=0.018)
        panel("stripe", [(-2.40 * L, H(1.075)), (2.50 * L, H(1.075)), (2.50 * L, H(1.10)), (-2.40 * L, H(1.10))], y,
              accent, body, thickness=0.006, bevel=0.002)
        for x in (-0.52 * L, 0.95 * L):
            panel("seam", [(x, 0.58), (x + 0.014, 0.58), (x + 0.014, H(2.12)), (x, H(2.12))], s * 0.975,
                  "composite_grey", body, thickness=0.012, bevel=0.001)
        panel("handle", [(-0.80 * L, H(1.30)), (-0.62 * L, H(1.30)), (-0.62 * L, H(1.36)), (-0.80 * L, H(1.36))], y,
              "carbon_dark", body, thickness=0.020)
        kit.box("mirror_arm", (0.07, 0.17, 0.05), (-1.78 * L, s * 1.05, H(1.44)), "carbon_dark", body, bevel=0.015)
        kit.box("mirror", (0.12, 0.09, 0.26), (-1.78 * L, s * 1.15, H(1.55)), "composite_white", body, bevel=0.035)
        kit.box("tail_light", (0.04, 0.09, 0.50), (2.555 * L, s * 0.84, H(1.35)), "peach", body, bevel=0.015)
        kit.box("drl", (0.05, 0.05, 0.24), (-2.555 * L, s * 0.86, H(0.80)), "led_white", body, bevel=0.018)
        for x in (fx, rx):
            wheel(root, x, s * 0.86)
            kit.tube("arch_trim", [(x - 0.46 * math.cos(math.pi * t / 8), s * 0.985, 0.28 + 0.46 * math.sin(math.pi * t / 8))
                                   for t in range(9)], 0.030, "carbon_dark", body, samples=32, segments=10)
    # windscreen on the sloped face
    bm = bmesh.new()
    rows = []
    for x, z in ((-1.90 * L, H(1.45)), (-1.60 * L, H(1.78)), (-1.30 * L, H(2.10))):
        w = half(z) - 0.10
        rows.append([Vector((x - 0.032, -w, z + 0.032)), Vector((x - 0.045, 0, z + 0.045)), Vector((x - 0.032, w, z + 0.032))])
    kit.grid_mesh(bm, rows)
    screen = kit.finish("windscreen", bm, "glass_dark", body, sharp_deg=60)
    mod = screen.modifiers.new("solid", "SOLIDIFY")
    mod.thickness, mod.offset = 0.02, 0.0
    kit.box("light_bar", (0.05, 1.62, 0.032), (-2.475 * L, 0, H(1.13)), "led_white", body, bevel=0.012)
    kit.box("intake", (0.05, 1.30, 0.16), (-2.56 * L, 0, 0.56), "carbon_dark", body, bevel=0.04)
    kit.box("bumper", (0.16, 1.80, 0.20), (-2.47 * L, 0, 0.43), "petrol_structure", body, bevel=0.07)
    kit.box("rear_bumper", (0.12, 1.84, 0.18), (2.52 * L, 0, 0.42), "petrol_structure", body, bevel=0.06)

    return root


def parcel(name="parcel", size=(0.40, 0.30, 0.24), location=(0, 0, 0), parent=None):
    """Origin at the middle of the base."""
    root = kit.empty(name, location, parent)
    x, y, z = location
    sx, sy, sz = size
    kit.box("carton", (sx, sy, sz), (x, y, z + sz / 2), "kraft", root, bevel=min(size) * 0.055)
    kit.box("tape", (sx * 1.006, sy * 0.17, sz * 0.012), (x, y, z + sz), "kraft_tape", root, bevel=0.001)
    for s in (-1, 1):
        kit.box("tape_end", (sx * 0.006, sy * 0.17, sz * 0.34), (x + s * sx / 2, y, z + sz * 0.83), "kraft_tape",
                root, bevel=0.001)
    return root


def plinth(name="plinth", radius=0.62, location=(0, 0, 0), parent=None):
    root = kit.empty(name, location, parent)
    c = location
    kit.lathe("base", [(0.0, 0.0), (radius * 1.12, 0.0), (radius * 1.12, 0.07), (radius * 1.06, 0.09), (0.0, 0.09)],
              c, "petrol_structure", root, segments=72)
    kit.lathe("drum", [(radius * 0.94, 0.09), (radius * 0.94, 0.30), (0.0, 0.30)], c, "stucco", root, segments=72)
    kit.lathe("light_ring", [(radius * 0.945, 0.255), (radius * 0.975, 0.262), (radius * 0.975, 0.288),
                             (radius * 0.945, 0.295)], c, "cobalt_glow", root, segments=72)
    kit.lathe("top", [(radius, 0.30), (radius, 0.345), (radius * 0.96, 0.36), (0.0, 0.36)], c, "composite_white",
              root, segments=72)
    return root
