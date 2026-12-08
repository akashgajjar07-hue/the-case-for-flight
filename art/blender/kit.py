"""Shared modelling helpers and the Atmosphere material set. Imported by the build and render scripts.

Everything here is fictional concept art: no real aircraft, vehicle, building, brand or place.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def srgb(hex_colour):
    """'#RRGGBB' to linear RGBA."""
    h = hex_colour.lstrip("#")
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


# name: (colour, roughness, metallic, coat, emission strength)
MATERIALS = {
    "composite_white": ("#E9ECEA", 0.30, 0.0, 1.0, 0),
    "composite_grey": ("#B9C1C4", 0.40, 0.1, 0.5, 0),
    "petrol_structure": ("#1D3A45", 0.48, 0.25, 0.2, 0),
    "carbon_dark": ("#11181C", 0.42, 0.2, 0.3, 0),
    "cobalt_anodised": ("#1756D1", 0.28, 0.85, 0.4, 0),
    "cobalt_glow": ("#2C7BFF", 0.35, 0.0, 0.0, 4.0),
    "canopy_tint": ("#0E2740", 0.05, 0.55, 1.0, 0),
    "metal_brushed": ("#B8BEC4", 0.32, 1.0, 0.0, 0),
    "copper": ("#B87445", 0.35, 1.0, 0.0, 0),
    "rubber": ("#15191B", 0.85, 0.0, 0.0, 0),
    "peach": ("#FFC4A3", 0.42, 0.0, 0.3, 0),
    "kraft": ("#BF8F5B", 0.82, 0.0, 0.0, 0),
    "kraft_tape": ("#A97B45", 0.35, 0.0, 0.4, 0),
    "board": ("#145C63", 0.45, 0.2, 0.3, 0),
    "lens": ("#05080C", 0.02, 0.8, 1.0, 0),
    "glass_blue": ("#6FA9C9", 0.06, 0.6, 1.0, 0),
    "stucco": ("#F1EDE4", 0.75, 0.0, 0.0, 0),
    "stucco_warm": ("#E7D9C6", 0.75, 0.0, 0.0, 0),
    "paving": ("#CFC8BC", 0.85, 0.0, 0.0, 0),
    "asphalt": ("#4B545A", 0.8, 0.0, 0.0, 0),
    "sand": ("#D9C7A7", 0.95, 0.0, 0.0, 0),
    "line_white": ("#F4F4EF", 0.7, 0.0, 0.0, 0),
    "leaf": ("#4F7D4A", 0.7, 0.0, 0.0, 0),
    "leaf_dry": ("#8A9A58", 0.8, 0.0, 0.0, 0),
    "trunk": ("#8B6A4C", 0.9, 0.0, 0.0, 0),
    "sky_blue": ("#BDE9FA", 0.5, 0.0, 0.2, 0),
    "led_white": ("#EEF4FF", 0.3, 0.0, 0.0, 3.0),
    "petrol_body": ("#24505E", 0.32, 0.15, 1.0, 0),
    "glass_dark": ("#0B1A26", 0.16, 0.6, 0.6, 0),
}


def mat(name):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    colour, rough, metal, coat, emit = MATERIALS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(colour)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.07
    if emit:
        b.inputs["Emission Color"].default_value = srgb(colour)
        b.inputs["Emission Strength"].default_value = emit
    return m


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def empty(name, location=(0, 0, 0), parent=None):
    o = link(bpy.data.objects.new(name, None))
    o.location = location
    if parent:
        o.parent = parent
        o.location = Vector(location) - world_location(parent)
    return o


def world_location(obj):
    p, total = obj, Vector((0, 0, 0))
    while p:
        total += p.location
        p = p.parent
    return total


def finish(name, bm, material, parent=None, sharp_deg=38, bevel=0.0, bevel_segments=3, subdiv=0):
    """Turn a bmesh (in world coordinates) into a smooth-shaded object with controlled hard edges."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(material))
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    o = link(bpy.data.objects.new(name, me))
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Translation(-world_location(parent))
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, bevel_segments, "ANGLE"
        mod.angle_limit = math.radians(sharp_deg)
        mod.harden_normals = True
    if subdiv:
        mod = o.modifiers.new("subdiv", "SUBSURF")
        mod.levels = mod.render_levels = subdiv
    return o


def grid_mesh(bm, rows, closed_u=False, flip=False):
    """Faces between successive rows of points. rows[i][j] are Vectors."""
    verts = [[bm.verts.new(p) for p in row] for row in rows]
    for i in range(len(verts) - 1):
        a, b = verts[i], verts[i + 1]
        n = len(a)
        for j in range(n if closed_u else n - 1):
            k = (j + 1) % n
            quad = [a[j], a[k], b[k], b[j]]
            if flip:
                quad.reverse()
            try:
                bm.faces.new(quad)
            except ValueError:
                pass
    return verts


def cap(bm, ring):
    try:
        bm.faces.new(ring)
    except ValueError:
        pass


def catmull(table, x):
    """Smooth interpolation through (x, value) pairs."""
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]
    i = next(k for k in range(len(table) - 1) if table[k][0] <= x <= table[k + 1][0])
    p0, p1, p2, p3 = (table[max(i - 1, 0)], table[i], table[i + 1], table[min(i + 2, len(table) - 1)])
    t = (x - p1[0]) / (p2[0] - p1[0])
    m1 = (p2[1] - p0[1]) / (p2[0] - p0[0]) * (p2[0] - p1[0])
    m2 = (p3[1] - p1[1]) / (p3[0] - p1[0]) * (p2[0] - p1[0])
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * p1[1] + (t3 - 2 * t2 + t) * m1
            + (-2 * t3 + 3 * t2) * p2[1] + (t3 - t2) * m2)


def superellipse(t, a, b, n):
    c, s = math.cos(t), math.sin(t)
    return (a * math.copysign(abs(c) ** (2 / n), c), b * math.copysign(abs(s) ** (2 / n), s))


def box(name, size, location, material, parent=None, bevel=0.02, segments=3, rotation=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    rot = Matrix.Rotation(rotation[2], 4, "Z") @ Matrix.Rotation(rotation[1], 4, "Y") @ Matrix.Rotation(rotation[0], 4, "X")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(location) @ rot @ Matrix.Diagonal((*size, 1)), verts=bm.verts)
    return finish(name, bm, material, parent, bevel=bevel, bevel_segments=segments)


def lathe(name, profile, centre, material, parent=None, segments=48, axis="Z", sharp_deg=32, bevel=0.0):
    """Revolve [(radius, height)] around an axis through centre."""
    bm = bmesh.new()
    rows = []
    for r, h in profile:
        row = []
        for j in range(segments):
            t = 2 * math.pi * j / segments
            x, y = r * math.cos(t), r * math.sin(t)
            p = Vector((x, y, h)) if axis == "Z" else Vector((x, h, y)) if axis == "Y" else Vector((h, x, y))
            row.append(p + Vector(centre))
        rows.append(row)
    grid_mesh(bm, rows, closed_u=True)
    return finish(name, bm, material, parent, sharp_deg=sharp_deg, bevel=bevel)


def sweep(name, path, section, material, parent=None, segments=24, caps=True, up=(0, 0, 1), sharp_deg=45):
    """Sweep a cross-section along points. section(f) returns (half_width, half_height, exponent)."""
    bm = bmesh.new()
    up = Vector(up)
    rows = []
    n = len(path)
    for i, point in enumerate(path):
        tangent = (Vector(path[min(i + 1, n - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        side = tangent.cross(up)
        if side.length < 1e-4:
            side = tangent.cross(Vector((0, 1, 0)))
        side.normalize()
        top = side.cross(tangent).normalized()
        w, h, e = section(i / (n - 1))
        row = []
        for j in range(segments):
            u, v = superellipse(2 * math.pi * j / segments, w, h, e)
            row.append(Vector(point) + side * u + top * v)
        rows.append(row)
    verts = grid_mesh(bm, rows, closed_u=True)
    if caps:
        cap(bm, verts[0])
        cap(bm, list(reversed(verts[-1])))
    return finish(name, bm, material, parent, sharp_deg=sharp_deg)


def tube(name, points, radius, material, parent=None, samples=48, segments=16):
    """A round tube along a Catmull-Rom curve through the control points."""
    pts = [Vector(p) for p in points]
    path = []
    for k in range(samples + 1):
        f = k / samples * (len(pts) - 1)
        i = min(int(f), len(pts) - 2)
        t = f - i
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        path.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                           + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return sweep(name, path, lambda f: (radius, radius, 2.0), material, parent, segments=segments,
                 up=(0.0, 0.21, 0.98))


def apply_modifiers(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    for o in objects:
        if o.type == "MESH" and o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
            o.modifiers.clear()
            o.data = me


def box_uv(obj):
    """Simple box-projected TEXCOORD_0 so every exported mesh has UVs."""
    me = obj.data
    layer = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        axis = max(range(3), key=lambda k: abs(n[k]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u, v = [co[k] for k in range(3) if k != axis]
            layer.data[li].uv = (u * 0.5, v * 0.5)


def merge_children(parent, name):
    """Join a node's direct mesh children into one object (one draw call per material)."""
    meshes = [c for c in parent.children if c.type == "MESH"]
    if not meshes:
        return None
    apply_modifiers(meshes)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = joined.data.name = name
    box_uv(joined)
    return joined
