"""A fictional logistics campus kit: hall, offices, sheds, palms, planting, road. No landmarks, signs or lettering."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit


def slab(name, x0, x1, y0, y1, z, material, parent, thickness=0.04, bevel=0.01):
    return kit.box(name, (x1 - x0, y1 - y0, thickness), ((x0 + x1) / 2, (y0 + y1) / 2, z - thickness / 2), material,
                   parent, bevel=bevel, segments=2)


def ribbon(name, path, width, z, material, parent):
    """A flat strip following [(x, y)] points (roads and their markings)."""
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(path):
        a, b = Vector((*path[max(i - 1, 0)], 0)), Vector((*path[min(i + 1, len(path) - 1)], 0))
        side = (b - a).normalized().cross(Vector((0, 0, 1))) * width / 2
        c = Vector((p[0], p[1], z))
        rows.append([c - side, c + side])
    kit.grid_mesh(bm, rows)
    o = kit.finish(name, bm, material, parent)
    if o.data.polygons and o.data.polygons[0].normal.z < 0:
        o.data.flip_normals()
    return o


def curve(points, samples=60):
    pts = [Vector((*p, 0)) for p in points]
    out = []
    for k in range(samples + 1):
        f = k / samples * (len(pts) - 1)
        i = min(int(f), len(pts) - 2)
        t = f - i
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        v = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
        out.append((v.x, v.y))
    return out


def road(points, width, parent, z=0.01):
    path = curve(points, 90)
    ribbon("road", path, width, z, "asphalt", parent)
    for off in (-width / 2 - 0.12, width / 2 + 0.12):
        kerb = []
        for i, p in enumerate(path):
            a, b = Vector((*path[max(i - 1, 0)], 0)), Vector((*path[min(i + 1, len(path) - 1)], 0))
            s = (b - a).normalized().cross(Vector((0, 0, 1))) * off
            kerb.append((p[0] + s.x, p[1] + s.y))
        ribbon("kerb", kerb, 0.22, z + 0.012, "line_white", parent)
    for i in range(0, len(path) - 4, 7):
        ribbon("dash", path[i:i + 4], 0.10, z + 0.006, "line_white", parent)


def _frond_mesh(seed):
    rnd = random.Random(seed)
    bm = bmesh.new()
    for k in range(13):
        yaw = 2 * math.pi * k / 13 + rnd.uniform(-0.2, 0.2)
        lift = rnd.uniform(0.1, 0.95)
        length = rnd.uniform(1.15, 1.55)
        spine = []
        for i in range(15):
            f = i / 14
            r = length * f * math.cos(lift * (1 - f))
            z = length * (math.sin(lift) * f - 0.78 * f * f)
            spine.append(Vector((r * math.cos(yaw), r * math.sin(yaw), z)))
        side = Vector((-math.sin(yaw), math.cos(yaw), 0))
        for i in range(1, 14):  # separate leaflets give a feathered outline
            f = i / 14
            w = 0.34 * math.sin(math.pi * min(f * 0.92 + 0.06, 1.0))
            tip = (spine[i + 1] - spine[i - 1]).normalized() * 0.20
            for s in (-1, 1):
                a, b = spine[i], spine[i] + (spine[i + 1] - spine[i]) * 0.7
                c = (a + b) / 2 + side * s * w + tip + Vector((0, 0, -0.09))
                bm.faces.new([bm.verts.new(a), bm.verts.new(b), bm.verts.new(c)])
    me = bpy.data.meshes.new(f"fronds{seed}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(kit.mat("leaf"))
    return me


def instance(mesh, name, location, parent, scale=1.0, yaw=0.0):
    o = kit.link(bpy.data.objects.new(name, mesh))
    o.location, o.scale, o.rotation_euler = location, (scale,) * 3, (0, 0, yaw)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Translation(-kit.world_location(parent))
    return o


class Palms:
    """Three crown shapes, instanced."""

    def __init__(self):
        self.crowns = [_frond_mesh(s) for s in (1, 2, 3)]
        self.rnd = random.Random(7)

    def add(self, x, y, height, parent, z=0.0):
        lean = (self.rnd.uniform(-0.12, 0.12), self.rnd.uniform(-0.12, 0.12))
        top = (x + lean[0] * height * 0.5, y + lean[1] * height * 0.5, z + height)
        path = [Vector((x, y, z)).lerp(Vector(top), i / 18) + Vector((0, 0, 0)) for i in range(19)]
        kit.sweep("trunk", path, lambda f: ((0.13 - 0.05 * f) * (1 + 0.10 * (int(f * 18) % 2)),) * 2 + (2.0,),
                  "trunk", parent, segments=10, up=(0, 0.3, 1))
        instance(self.rnd.choice(self.crowns), "crown", top, parent, scale=0.55 + height * 0.14,
                 yaw=self.rnd.uniform(0, 6.28))


def tuft_mesh(seed, material="leaf_dry"):
    rnd = random.Random(seed)
    bm = bmesh.new()
    for _ in range(90):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0, 0.22)
        base = Vector((r * math.cos(a), r * math.sin(a), 0))
        tip = base * 2.2 + Vector((0, 0, rnd.uniform(0.22, 0.55)))
        side = Vector((-math.sin(a), math.cos(a), 0)) * 0.018
        bm.faces.new([bm.verts.new(base - side), bm.verts.new(base + side), bm.verts.new(tip)])
    me = bpy.data.meshes.new(f"tuft{seed}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(kit.mat(material))
    return me


def hall(parent, centre, width=18.0, depth=8.0, height=3.6, bays=14, rise=1.5):
    """Curved-roof logistics hall with a glazed front facing -Y and warm interiors."""
    cx, cy = centre
    x0, x1 = cx - width / 2, cx + width / 2
    front = cy - depth / 2
    roof_z = lambda f: height + rise * math.sin(math.pi * (0.08 + 0.80 * f)) ** 1.3
    # roof: a thick ribbon curving along the length
    bm = bmesh.new()
    rows = []
    for i in range(61):
        f = i / 60
        x = x0 - 0.9 + (width + 1.8) * f
        rows.append([Vector((x, front - 1.15, roof_z(f))), Vector((x, front + depth + 0.3, roof_z(f)))])
    kit.grid_mesh(bm, rows)
    roof = kit.finish("roof", bm, "composite_white", parent, sharp_deg=50)
    solid = roof.modifiers.new("solid", "SOLIDIFY")
    solid.thickness, solid.offset = 0.46, 0.0
    bev = roof.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.09, 3
    kit.tube("roof_light", [(x0 - 0.9 + (width + 1.8) * i / 12, front - 1.16, roof_z(i / 12) - 0.17) for i in range(13)],
             0.055, "peach", parent, samples=60, segments=8)
    # back and end walls, floor
    kit.box("back", (width, 0.3, height + 0.4), (cx, front + depth, (height + 0.4) / 2), "stucco_warm", parent, bevel=0.03)
    for x in (x0, x1):
        kit.box("end", (0.3, depth, height), (x, cy, height / 2), "stucco", parent, bevel=0.05)
    slab("hall_floor", x0, x1, front, front + depth, 0.12, "paving", parent, thickness=0.12)
    # glazing: slim mullions and transoms, open to a stocked interior
    for i in range(bays + 1):
        f = i / bays
        x = x0 + width * f
        h = roof_z((x - x0 + 0.9) / (width + 1.8)) - 0.14
        kit.box("mullion", (0.07, 0.12, h), (x, front, h / 2), "petrol_structure", parent, bevel=0.012, segments=1)
    for z in (0.16, 1.55, 3.0):
        kit.box("transom", (width, 0.09, 0.06), (cx, front, z), "petrol_structure", parent, bevel=0.008, segments=1)
    rnd = random.Random(11)
    for row in range(3):
        for i in range(int(width / 0.85)):
            x = x0 + 0.6 + i * 0.85
            if rnd.random() < 0.16 or x > x1 - 0.6:
                continue
            s = rnd.uniform(0.45, 0.68)
            kit.box("stock", (s, 0.55, s * 0.8), (x, front + 3.4 + rnd.uniform(-0.1, 0.1), 0.12 + row * 1.05 + s * 0.4),
                    "kraft", parent, bevel=0.025, segments=1)
        kit.box("shelf", (width - 0.6, 0.65, 0.06), (cx, front + 3.4, 0.12 + (row + 1) * 1.05 - 0.04), "composite_grey",
                parent, bevel=0.01, segments=1)
    for i in range(6):
        x = x0 + width * (i + 0.5) / 6
        data = bpy.data.lights.new("hall_light", "AREA")
        data.energy, data.color, data.size = 60, (1.0, 0.78, 0.55), 1.4
        light = kit.link(bpy.data.objects.new("hall_light", data))
        light.location = (x, front + 1.6, height - 0.25)


def office(parent, centre, size, floors=3, material="stucco"):
    cx, cy = centre
    w, d, h = size
    kit.box("block", (w, d, h), (cx, cy, h / 2), material, parent, bevel=0.14, segments=3)
    for k in range(floors):
        z = h * (k + 0.55) / floors
        kit.box("band", (w + 0.03, d + 0.03, h / floors * 0.40), (cx, cy, z), "glass_blue", parent, bevel=0.05, segments=2)
        kit.box("sunshade", (w + 0.30, d + 0.30, 0.07), (cx, cy, z + h / floors * 0.28), "composite_white", parent,
                bevel=0.02, segments=1)
    kit.box("parapet", (w * 0.55, d * 0.55, 0.25), (cx, cy, h + 0.12), "composite_grey", parent, bevel=0.05)


def shed(parent, centre, size, teeth=4):
    """Industrial shed with a saw-tooth roof."""
    cx, cy = centre
    w, d, h = size
    kit.box("shed", (w, d, h), (cx, cy, h / 2), "stucco", parent, bevel=0.06)
    step = w / teeth
    for i in range(teeth):
        x = cx - w / 2 + i * step
        bm = bmesh.new()
        pts = [(x, h), (x + step, h), (x + step * 0.18, h + 0.55)]
        a = [bm.verts.new((px, cy - d / 2, pz)) for px, pz in pts]
        b = [bm.verts.new((px, cy + d / 2, pz)) for px, pz in pts]
        bm.faces.new(a)
        bm.faces.new(list(reversed(b)))
        for k in range(3):
            j = (k + 1) % 3
            bm.faces.new([a[k], b[k], b[j], a[j]])
        kit.finish("tooth", bm, "composite_grey", parent, bevel=0.02)
    for i in range(max(2, int(w / 1.5))):
        x = cx - w / 2 + 0.8 + i * 1.5
        if x < cx + w / 2 - 0.5:
            kit.box("dock_door", (0.9, 0.08, min(1.3, h * 0.7)), (x, cy - d / 2, min(1.3, h * 0.7) / 2),
                    "petrol_structure", parent, bevel=0.03)


def tank(parent, centre, radius=0.8, height=2.0):
    kit.lathe("tank", [(radius, 0.0), (radius, height), (radius * 0.85, height + 0.18), (0.0, height + 0.26)],
              (centre[0], centre[1], 0), "composite_white", parent, segments=40)
    kit.lathe("tank_band", [(radius * 1.02, height * 0.7), (radius * 1.02, height * 0.76)],
              (centre[0], centre[1], 0), "cobalt_anodised", parent, segments=40)
