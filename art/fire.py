"""Simulate the fire and render it as frames. Run: blender -b --python art/fire.py -- OUTPUT_FOLDER"""
import math
import random
import sys

import bpy

out = sys.argv[-1]
FIRST, FRAMES = 45, 88
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, FIRST + FRAMES
scene.render.fps = 24

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.55))
domain = bpy.context.object
domain.scale = (1.3, 0.5, 1.1)
bpy.ops.object.transform_apply(location=False, scale=True)
for i in range(11):
    x = -0.40 + i * 0.08 + random.uniform(-0.02, 0.02)
    size = 0.045 * (1 - 0.45 * abs(x) / 0.4) + random.uniform(0, 0.012)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=size, location=(x, random.uniform(-0.07, 0.07), 0.07 + random.uniform(0, 0.03)))
    ball = bpy.context.object
    ball.hide_render = True
    m = ball.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "FLOW"
    f = m.flow_settings
    f.flow_type, f.flow_behavior = "FIRE", "INFLOW"
    f.surface_distance = 0.6
    # Each source pulses at its own pace, so the tongues rise and fall separately.
    phase, pace = random.uniform(0, 6), random.uniform(0.18, 0.4)
    for frame in range(1, FIRST + FRAMES + 1, 3):
        f.fuel_amount = 0.75 + 0.65 * math.sin(frame * pace + phase)
        f.keyframe_insert("fuel_amount", frame=frame)

fluid = domain.modifiers.new("Fluid", "FLUID")
fluid.fluid_type = "DOMAIN"
d = fluid.domain_settings
d.domain_type = "GAS"
d.resolution_max = 120
d.cache_directory = out + "/cache"
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, FIRST + FRAMES
d.vorticity = 0.12
d.burning_rate = 0.95
d.flame_smoke = 0.1
d.flame_vorticity = 0.6
d.flame_ignition, d.flame_max_temp = 1.4, 2.6
d.alpha, d.beta = 0.6, 1.3
d.use_dissolve_smoke, d.dissolve_speed = True, 8
d.use_adaptive_domain = False
d.use_collision_border_bottom = True

mat = bpy.data.materials.new("Flame")
mat.use_nodes = True
n, l = mat.node_tree.nodes, mat.node_tree.links
n.clear()
attr = n.new("ShaderNodeAttribute"); attr.attribute_name = "flame"
ramp = n.new("ShaderNodeValToRGB")
for spot, color in ((0.0, (0, 0, 0, 1)), (0.12, (0.35, 0.03, 0.002, 1)), (0.4, (1, 0.17, 0.015, 1)), (0.75, (1, 0.42, 0.07, 1))):
    ramp.color_ramp.elements.new(spot).color = color
ramp.color_ramp.elements[-1].color = (1, 0.68, 0.24, 1)
power = n.new("ShaderNodeMath"); power.operation = "MULTIPLY"; power.inputs[1].default_value = 16
emit, end = n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
l.new(attr.outputs["Fac"], ramp.inputs[0]); l.new(attr.outputs["Fac"], power.inputs[0])
l.new(ramp.outputs[0], emit.inputs[0]); l.new(power.outputs[0], emit.inputs[1]); l.new(emit.outputs[0], end.inputs["Volume"])
domain.data.materials.append(mat)

cam = bpy.data.cameras.new("Camera"); cam.type = "ORTHO"; cam.ortho_scale = 1.2
eye = bpy.data.objects.new("Camera", cam); scene.collection.objects.link(eye)
eye.location, eye.rotation_euler = (0, -3, 0.45), (math.pi / 2, 0, 0)
scene.camera = eye
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == kind
        scene.cycles.device = "GPU"
        break
    except TypeError:
        pass
scene.cycles.samples, scene.cycles.use_denoising = 12, False
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x, scene.render.resolution_y = 256, 192
scene.render.image_settings.file_format = "PNG"

bpy.context.view_layer.objects.active = domain
domain.select_set(True)
print("bake", bpy.ops.fluid.bake_all())
scene.frame_start = FIRST
scene.frame_end = FIRST + FRAMES - 1
scene.render.filepath = out + "/fire_"
bpy.ops.render.render(animation=True)
