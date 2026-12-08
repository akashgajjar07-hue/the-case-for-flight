"""Cameras, generated lighting (no downloaded HDRI) and Cycles/Metal render settings."""
import math

import bpy
from mathutils import Vector

import kit


def gradient_world(zenith="#7FB8EA", horizon="#EEF6FA", ground="#D8CFC0", strength=1.0, warm="#FFE3CC"):
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    remap = nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value, remap.inputs["From Max"].default_value = -0.25, 0.75
    ramp = nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, kit.srgb(ground)
    cr.elements[1].position, cr.elements[1].color = 1.0, kit.srgb(zenith)
    for pos, col in ((0.235, ground), (0.255, warm), (0.34, horizon), (0.60, "#BDE9FA")):
        e = cr.elements.new(pos)
        e.color = kit.srgb(col)
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    output = nodes.new("ShaderNodeOutputWorld")
    links.new(coord.outputs["Generated"], sep.inputs[0])
    links.new(sep.outputs["Z"], remap.inputs["Value"])
    links.new(remap.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], output.inputs["Surface"])
    return world


def area(name, location, energy, size, colour=(1, 1, 1), target=(0, 0, 0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.size, data.color = energy, size, colour
    o = kit.link(bpy.data.objects.new(name, data))
    o.location = location
    o.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return o


def sun(elevation, azimuth, strength, colour=(1.0, 0.93, 0.84), angle=1.2):
    data = bpy.data.lights.new("sun", "SUN")
    data.energy, data.color, data.angle = strength, colour, math.radians(angle)
    o = kit.link(bpy.data.objects.new("sun", data))
    o.rotation_euler = (math.radians(90 - elevation), 0, math.radians(azimuth))
    return o


def studio(floor_z=-0.66):
    gradient_world(zenith="#DCEEF8", horizon="#F8F9F6", ground="#EDEDE8", warm="#FBEDE3", strength=0.75)
    area("key", (-3.0, -3.2, 3.6), 190, 2.6, (1.0, 0.95, 0.90))
    area("fill", (3.6, -1.6, 1.2), 55, 3.0, (0.86, 0.93, 1.0))
    area("rim", (1.2, 3.2, 2.4), 150, 1.6, (0.80, 0.90, 1.0))
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, floor_z))
    floor = bpy.context.object
    floor.name = "floor"
    floor.is_shadow_catcher = True
    bpy.context.scene.render.film_transparent = True


def camera(azimuth, elevation, distance, target, lens=70, name="cam"):
    cam = bpy.data.objects.get(name)
    if not cam:
        cam = kit.link(bpy.data.objects.new(name, bpy.data.cameras.new(name)))
    cam.data.lens = lens
    a, e = math.radians(azimuth), math.radians(elevation)
    cam.location = target + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * distance
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def cycles(samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def render(path, width, height, samples, exposure=0.0):
    cycles(samples)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
    scene.view_settings.exposure = exposure
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
