"""The canonical concept aircraft. Not a real design and not an airworthy one.

White composite shell, four rotor assemblies, cobalt motor rings, tinted canopy, empty cargo cradle.
One node per semantic component, each rotor with its own hub pivot. Nose points to -Y.
"""
import json
import math

import bmesh
from mathutils import Vector

import kit

# ---- body surface: smooth tables along the fuselage (y), then a superellipse cross-section ----
Y0, Y1 = -0.80, 0.74
WIDTH = [(-0.80, 0.012), (-0.76, 0.10), (-0.66, 0.225), (-0.46, 0.335), (-0.20, 0.405), (0.08, 0.425),
         (0.36, 0.385), (0.57, 0.29), (0.69, 0.17), (0.74, 0.03)]
TOP = [(-0.80, 0.006), (-0.76, 0.048), (-0.66, 0.105), (-0.46, 0.19), (-0.20, 0.275), (0.08, 0.29),
       (0.36, 0.245), (0.57, 0.165), (0.69, 0.095), (0.74, 0.018)]
BOTTOM = [(-0.80, 0.006), (-0.76, 0.042), (-0.66, 0.082), (-0.46, 0.118), (-0.20, 0.14), (0.08, 0.142),
          (0.36, 0.13), (0.57, 0.10), (0.69, 0.062), (0.74, 0.012)]
WAIST = [(-0.80, -0.035), (-0.66, -0.012), (-0.40, 0.0), (0.74, 0.018)]  # height of the shell/tub split
EXP = 2.5


def body_point(y, t, grow=0.0):
    """Point on the fuselage at length y and angle t (0 = right, pi/2 = top), pushed out by grow."""
    w, z0 = kit.catmull(WIDTH, y), kit.catmull(WAIST, y)
    h = kit.catmull(TOP if math.sin(t) >= 0 else BOTTOM, y)
    x, z = kit.superellipse(t, w + grow, h + grow, EXP)
    return Vector((x, y, z0 + z))


def patch(name, material, parent, y_range, t_range, grow=0.0, ny=64, nt=64, thickness=0.0, sharp=50, taper=None):
    """A surface patch conforming to the fuselage. taper(f) narrows the angle range along y."""
    bm = bmesh.new()

    def rows(g):
        out = []
        for i in range(ny + 1):
            f = i / ny
            y = y_range[0] + (y_range[1] - y_range[0]) * f
            a, b = t_range
            if taper:
                mid, half = (a + b) / 2, (b - a) / 2 * taper(f)
                a, b = mid - half, mid + half
            out.append([body_point(y, a + (b - a) * j / nt, g) for j in range(nt + 1)])
        return out

    outer = kit.grid_mesh(bm, rows(grow))
    if thickness:
        inner = kit.grid_mesh(bm, rows(grow - thickness), flip=True)
        edges = lambda v: ([r[0] for r in v], [r[-1] for r in v], list(v[0]), list(v[-1]))
        for o_edge, i_edge in zip(edges(outer), edges(inner)):
            for k in range(len(o_edge) - 1):
                kit.cap(bm, [o_edge[k], o_edge[k + 1], i_edge[k + 1], i_edge[k]])
    return kit.finish(name, bm, material, parent, sharp_deg=sharp)


def rad(d):
    return math.radians(d)


# ---- components ----
def shell(root):
    patch("cover", "composite_white", root, (Y0, Y1), (0, math.pi), thickness=0.016, ny=96, nt=96, sharp=60)
    # tinted canopy sitting proud of the cover
    canopy_taper = lambda f: max(0.04, math.sin(math.pi * (0.06 + 0.90 * f)) ** 0.7)
    patch("canopy_rim", "carbon_dark", root, (-0.575, 0.075), (rad(43), rad(137)), grow=0.004, taper=canopy_taper)
    patch("canopy", "canopy_tint", root, (-0.555, 0.050), (rad(48), rad(132)), grow=0.011, taper=canopy_taper)
    # cobalt light line along each flank, meeting at the nose
    for a, b in ((rad(5), rad(10.5)), (rad(169.5), rad(175))):
        patch("flank_light", "cobalt_glow", root, (-0.755, 0.30), (a, b), grow=0.004, ny=80, nt=4)
        patch("flank_trim", "cobalt_anodised", root, (0.30, 0.62), (a, b), grow=0.003, ny=40, nt=4)
    # panel seams and rear vents
    for t in (rad(30), rad(150)):
        patch("seam", "composite_grey", root, (-0.60, 0.60), (t - rad(0.5), t + rad(0.5)), grow=0.0015, nt=2)
    for k in range(4):
        y = 0.30 + 0.055 * k
        for side in (1, -1):
            a, b = (rad(44), rad(66)) if side > 0 else (rad(114), rad(136))
            patch("vent", "carbon_dark", root, (y, y + 0.022), (a, b), grow=0.0025, ny=4, nt=12)
    patch("spine", "cobalt_anodised", root, (0.12, 0.58), (rad(87), rad(93)), grow=0.003, ny=40, nt=4)


def frame(root):
    patch("tub", "petrol_structure", root, (Y0, Y1), (math.pi, 2 * math.pi), thickness=0.014, ny=96, nt=64)
    patch("belt", "composite_grey", root, (Y0, Y1), (rad(-7), rad(1)), grow=0.002, ny=96, nt=6)
    patch("belt", "composite_grey", root, (Y0, Y1), (rad(179), rad(187)), grow=0.002, ny=96, nt=6)
    # internal deck: two rails and cross members, visible when the cover is lifted
    for x in (-0.255, 0.255):
        kit.box("rail", (0.04, 0.86, 0.035), (x, 0.02, -0.005), "carbon_dark", root, bevel=0.01)
    for y in (-0.37, 0.0, 0.38):
        kit.box("cross", (0.52, 0.045, 0.028), (0, y, -0.012), "carbon_dark", root, bevel=0.008)
    for x in (-0.255, 0.255):
        for y in (-0.37, 0.0, 0.38):
            kit.lathe("boss", [(0.0, 0.03), (0.022, 0.03), (0.026, 0.022), (0.026, 0.0)], (x, y, 0.0),
                      "metal_brushed", root, segments=20)
    # four tapered arms
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = Vector((sx * 0.30, sy * 0.25, 0.0))
            b = Vector((sx * 0.99, sy * 0.74, 0.062))
            path = []
            for i in range(33):
                f = i / 32
                p = a.lerp(b, f)
                p.z += 0.045 * math.sin(math.pi * f) * (1 - f * 0.4)
                path.append(p)
            kit.sweep("arm", path, lambda f: (0.125 - 0.068 * f ** 0.55, 0.072 - 0.034 * f ** 0.55, 2.9),
                      "composite_white", root, segments=40)
            under = [p - Vector((0, 0, (0.072 - 0.034 * (i / 32) ** 0.55) * 0.84)) for i, p in enumerate(path)]
            kit.sweep("arm_keel", under[2:31], lambda f: (0.060 - 0.032 * f, 0.018, 2.4),
                      "petrol_structure", root, segments=20)
            # collar where the arm leaves the body
            mid = [a.lerp(b, f) + Vector((0, 0, 0.045 * math.sin(math.pi * f))) for f in (0.075, 0.10, 0.125)]
            kit.sweep("collar", mid, lambda f: (0.117, 0.072, 2.9), "carbon_dark", root, segments=40)


MOTOR_XY = {"FR": (0.99, -0.74), "FL": (-0.99, -0.74), "RR": (0.99, 0.74), "RL": (-0.99, 0.74)}
MOTOR_Z = 0.062


def motors(root):
    for x, y in MOTOR_XY.values():
        z = MOTOR_Z
        kit.lathe("pod", [(0.0, -0.092), (0.055, -0.088), (0.092, -0.062), (0.108, -0.020), (0.110, 0.030),
                          (0.104, 0.038), (0.0, 0.038)], (x, y, z), "composite_white", root)
        kit.lathe("lamp_base", [(0.0, -0.104), (0.036, -0.102), (0.042, -0.088)], (x, y, z), "carbon_dark", root)
        kit.lathe("ring", [(0.100, 0.030), (0.1185, 0.036), (0.1185, 0.058), (0.100, 0.064)], (x, y, z),
                  "cobalt_glow", root)
        kit.lathe("ring_bezel", [(0.096, 0.062), (0.116, 0.062), (0.114, 0.074), (0.096, 0.074)], (x, y, z),
                  "cobalt_anodised", root)
        kit.lathe("stator", [(0.0, 0.062), (0.060, 0.062), (0.060, 0.112), (0.0, 0.112)], (x, y, z), "copper", root)
        for k in range(18):
            t = 2 * math.pi * k / 18
            kit.box("pole", (0.020, 0.010, 0.050), (x + 0.074 * math.cos(t), y + 0.074 * math.sin(t), z + 0.087),
                    "carbon_dark", root, bevel=0.002, segments=1, rotation=(0, 0, t))
        kit.lathe("bell", [(0.094, 0.110), (0.096, 0.130), (0.082, 0.146), (0.030, 0.154), (0.0, 0.154)],
                  (x, y, z), "metal_brushed", root)
        kit.lathe("shaft", [(0.016, 0.150), (0.016, 0.176), (0.0, 0.178)], (x, y, z), "carbon_dark", root, segments=20)


BLADE_R = 0.575
CHORD = [(0.05, 0.040), (0.14, 0.070), (0.32, 0.112), (0.55, 0.100), (0.80, 0.072), (0.95, 0.046), (1.0, 0.012)]


def blade(root, hub, angle, spin):
    bm = bmesh.new()
    rows = []
    for i in range(33):
        f = 0.05 + 0.95 * i / 32
        chord = kit.catmull(CHORD, f)
        pitch = rad(20 - 14 * f) * spin
        sweep_back = -spin * 0.045 * f * f
        thick = 0.010 * (1 - 0.7 * f) + 0.0016
        row = []
        for j in range(20):
            t = 2 * math.pi * j / 20
            c, h = 0.5 * chord * math.cos(t), 0.5 * thick * math.sin(t) * (1 + 0.35 * math.cos(t))
            y = c * math.cos(pitch) - h * math.sin(pitch) + sweep_back
            z = c * math.sin(pitch) + h * math.cos(pitch)
            r = f * BLADE_R
            row.append(Vector((hub.x + r * math.cos(angle) - y * math.sin(angle),
                               hub.y + r * math.sin(angle) + y * math.cos(angle), hub.z + z)))
        rows.append(row)
    verts = kit.grid_mesh(bm, rows, closed_u=True)
    kit.cap(bm, verts[0])
    kit.cap(bm, list(reversed(verts[-1])))
    o = kit.finish("blade", bm, "carbon_dark", root, sharp_deg=60)
    o.data.materials.append(kit.mat("peach"))
    for p in o.data.polygons:  # a small warm tip so the spin direction reads
        c = sum((o.data.vertices[v].co for v in p.vertices), Vector()) / len(p.vertices)
        if 0.855 * BLADE_R < math.hypot(c.x - hub.x, c.y - hub.y) < 0.915 * BLADE_R:
            p.material_index = 1


def rotors(root):
    pivots = {}
    for name, (x, y) in MOTOR_XY.items():
        hub = Vector((x, y, MOTOR_Z + 0.190))
        pivot = kit.empty(f"rotor_{name}", hub, root)
        spin = 1 if name in ("FR", "RL") else -1
        base = rad({"FR": 14, "FL": 166, "RR": -22, "RL": 202}[name])
        for k in (0, 1):
            blade(pivot, hub, base + math.pi * k, spin)
        kit.lathe("hub", [(0.0, -0.022), (0.036, -0.020), (0.040, 0.006), (0.030, 0.014), (0.0, 0.016)],
                  hub, "carbon_dark", pivot)
        kit.lathe("spinner", [(0.022, 0.014), (0.016, 0.034), (0.0, 0.040)], hub, "cobalt_anodised", pivot, segments=24)
        pivot["spin_hub"] = True
        pivots[name] = pivot
    return pivots


def battery(root):
    z = 0.085
    kit.box("pack", (0.43, 0.56, 0.145), (0, 0.11, z), "petrol_structure", root, bevel=0.038, segments=4)
    kit.box("pack_lid", (0.35, 0.47, 0.020), (0, 0.11, z + 0.078), "carbon_dark", root, bevel=0.009)
    kit.box("lid_inlay", (0.19, 0.30, 0.006), (0, 0.13, z + 0.090), "metal_brushed", root, bevel=0.002)
    for x in (-0.222, 0.222):
        kit.box("latch", (0.026, 0.090, 0.105), (x, -0.04, z), "peach", root, bevel=0.010)
        kit.box("grip", (0.012, 0.25, 0.062), (x, 0.21, z), "rubber", root, bevel=0.005)
    kit.box("endcap", (0.37, 0.022, 0.110), (0, -0.175, z), "composite_grey", root, bevel=0.010)
    for k in range(6):  # cell ridges along each flank
        for x in (-0.218, 0.218):
            kit.box("ridge", (0.008, 0.012, 0.10), (x, -0.10 + 0.045 * k, z), "carbon_dark", root, bevel=0.003, segments=1)
    for k in range(3):
        kit.box("charge_light", (0.052, 0.008, 0.024), (-0.078 + 0.078 * k, -0.190, z), "cobalt_glow", root, bevel=0.003)


def electronics(root):
    z = 0.016
    y0 = -0.205
    kit.box("pcb", (0.48, 0.30, 0.018), (0, y0, z), "board", root, bevel=0.007)
    kit.box("sink_base", (0.20, 0.17, 0.018), (-0.07, y0, z + 0.018), "metal_brushed", root, bevel=0.004)
    for k in range(10):
        kit.box("fin", (0.009, 0.162, 0.050), (-0.160 + 0.020 * k, y0, z + 0.052), "metal_brushed", root,
                bevel=0.002, segments=1)
    for x, y, w, d in ((0.11, -0.075, 0.085, 0.07), (0.17, 0.060, 0.062, 0.095), (0.075, 0.085, 0.062, 0.042)):
        kit.box("chip", (w, d, 0.026), (x, y0 + y, z + 0.021), "carbon_dark", root, bevel=0.004)
    for k in range(7):
        kit.box("pin", (0.020, 0.026, 0.030), (-0.18 + 0.060 * k, y0 + 0.134, z + 0.020), "copper", root, bevel=0.003)
    for x in (-0.215, 0.215):
        for dy in (-0.122, 0.122):
            kit.lathe("screw", [(0.016, 0.0), (0.014, 0.012), (0.0, 0.013)], (x, y0 + dy, z + 0.009), "metal_brushed",
                      root, segments=16)
    kit.lathe("status", [(0.015, 0.0), (0.012, 0.010), (0.0, 0.012)], (0.205, y0 - 0.075, z + 0.012),
              "cobalt_glow", root, segments=16)


def sensors(root):
    # a forward-looking camera bar under the nose
    kit.box("bar", (0.30, 0.095, 0.082), (0, -0.605, -0.108), "carbon_dark", root, bevel=0.030, segments=4)
    kit.box("bar_plate", (0.22, 0.070, 0.030), (0, -0.585, -0.060), "petrol_structure", root, bevel=0.010)
    for x in (-0.078, 0.078):
        c = (x, -0.658, -0.108)
        kit.lathe("barrel", [(0.036, 0.015), (0.037, -0.002), (0.030, -0.008)], c, "metal_brushed", root,
                  axis="Y", segments=32)
        kit.lathe("lens_ring", [(0.030, -0.006), (0.027, -0.012), (0.023, -0.010)], c, "cobalt_anodised", root,
                  axis="Y", segments=32)
        kit.lathe("lens", [(0.023, -0.009), (0.016, -0.016), (0.0, -0.019)], c, "lens", root, axis="Y", segments=32)
    kit.lathe("range_dot", [(0.010, 0.006), (0.008, -0.006), (0.0, -0.007)], (0, -0.655, -0.108), "cobalt_glow",
              root, axis="Y", segments=16)


def cargo(root):
    """An empty cradle: a mounting plate, two broad clamps with soft linings and a rimmed bed."""
    kit.box("mount", (0.38, 0.42, 0.045), (0, 0.04, -0.165), "petrol_structure", root, bevel=0.016)
    kit.lathe("collar", [(0.085, 0.0), (0.096, -0.022), (0.080, -0.044), (0.0, -0.044)], (0, 0.04, -0.182),
              "metal_brushed", root)
    kit.box("yoke", (0.50, 0.13, 0.032), (0, 0.04, -0.236), "carbon_dark", root, bevel=0.012)
    for s in (-1, 1):
        path = [Vector((s * x, 0.04, z)) for x, z in ((0.225, -0.232), (0.262, -0.246), (0.282, -0.280),
                (0.287, -0.340), (0.285, -0.400), (0.268, -0.446), (0.232, -0.462), (0.170, -0.464))]
        bm = bmesh.new()
        outer = [[p + Vector((0, dy, 0)) for dy in (-0.155, -0.115, 0.115, 0.155)] for p in path]
        kit.grid_mesh(bm, outer)
        o = kit.finish("clamp", bm, "composite_white", root, sharp_deg=60)
        mod = o.modifiers.new("solid", "SOLIDIFY")
        mod.thickness, mod.offset = 0.028, 0.0
        bev = o.modifiers.new("bevel", "BEVEL")
        bev.width, bev.segments = 0.009, 3
        kit.box("lining", (0.018, 0.23, 0.120), (s * 0.262, 0.04, -0.355), "rubber", root, bevel=0.007)
        kit.box("clamp_light", (0.006, 0.16, 0.012), (s * 0.303, 0.04, -0.300), "cobalt_glow", root, bevel=0.002)
        for y in (-0.09, 0.17):
            kit.lathe("pivot", [(0.0, -0.028), (0.027, -0.025), (0.027, 0.025), (0.0, 0.028)],
                      (s * 0.236, y, -0.238), "cobalt_anodised", root, axis="Y", segments=20)
    kit.box("bed", (0.36, 0.30, 0.022), (0, 0.04, -0.468), "carbon_dark", root, bevel=0.009)
    kit.box("bed_pad", (0.30, 0.24, 0.010), (0, 0.04, -0.453), "rubber", root, bevel=0.004)


def landing(root):
    for s in (-1, 1):
        kit.tube("skid", [(s * 0.54, -0.58, -0.590), (s * 0.545, -0.48, -0.652), (s * 0.545, 0.0, -0.660),
                          (s * 0.545, 0.48, -0.652), (s * 0.54, 0.58, -0.590)], 0.027, "carbon_dark", root, samples=64)
        for y in (-0.33, 0.33):
            kit.tube("strut", [(s * 0.255, y * 0.84, -0.095), (s * 0.375, y * 0.93, -0.220),
                               (s * 0.545, y * 1.04, -0.648)], 0.024, "petrol_structure", root, samples=32)
            kit.lathe("socket", [(0.0, 0.030), (0.040, 0.022), (0.036, -0.026), (0.0, -0.030)],
                      (s * 0.262, y * 0.845, -0.102), "composite_white", root, segments=24)
            kit.lathe("joint", [(0.0, -0.042), (0.037, -0.036), (0.037, 0.036), (0.0, 0.042)],
                      (s * 0.545, y * 1.04, -0.655), "metal_brushed", root, axis="Y", segments=20)
            kit.box("shoe", (0.070, 0.11, 0.032), (s * 0.545, y * 1.04, -0.686), "rubber", root, bevel=0.013)


# id: (plain name, explode offset in Blender Z-up axes, builder)
COMPONENTS = {
    "shell": ("Top cover", (0, 0, 1.02), shell),
    "battery": ("Battery pack", (0, 0, 0.68), battery),
    "electronics": ("Flight computer", (0, 0, 0.40), electronics),
    "sensors": ("Cameras and sensors", (0, -0.46, 0.06), sensors),
    "frame": ("Frame and arms", (0, 0, 0.0), frame),
    "motors": ("Motors", (0, 0, 0.16), motors),
    "rotors": ("Rotors", (0, 0, 0.46), rotors),
    "cargo": ("Cargo cradle", (0, 0, -0.46), cargo),
    "landing": ("Landing gear", (0, 0, -0.98), landing),
}


def build(name="drone", merge=True):
    root = kit.empty(name)
    nodes = {}
    for key, (plain, offset, builder) in COMPONENTS.items():
        node = kit.empty(key, (0, 0, 0), root)
        node["semantic_id"] = key
        node["plain_name"] = plain
        # glTF is Y-up: (x, y, z) in Blender becomes (x, z, -y)
        node["explode_offset"] = [offset[0], offset[2], -offset[1]]
        node["original_transform"] = json.dumps({"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]})
        builder(node)
        nodes[key] = node
    if merge:
        import bpy
        bpy.context.view_layer.update()
        for key, node in nodes.items():
            if key == "rotors":
                for pivot in node.children:
                    kit.merge_children(pivot, f"{pivot.name}_mesh")
            else:
                kit.merge_children(node, f"{key}_mesh")
    return root, nodes


def explode(nodes, amount):
    for key, (_, offset, _) in COMPONENTS.items():
        nodes[key].location = Vector(offset) * amount
