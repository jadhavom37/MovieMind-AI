"""Model the winter room and render one image per light source.

Run: blender -b --python art/room.py -- OUTPUT_FOLDER [scale percent] [samples]
The browser adds the images together, so each light can change on its own.
Positions use the website's axes: x right, y up, z towards the viewer.
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

args = sys.argv[sys.argv.index("--") + 1:]
out, percent, samples = args[0], int(args[1]) if len(args) > 1 else 100, int(args[2]) if len(args) > 2 else 160
random.seed(12)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def at(x, y, z):
    return Vector((x, -z, y))


# ---------- Materials ----------

def material(name, color, rough=0.6, color2=None, scale=(8, 8, 8), detail=6, bump=0.0, bump_scale=None, vary=0.0, coat=0.0, sss=0.0, metal=0.0, sheen=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Sheen Weight"].default_value = sheen
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (0.03, 0.015, 0.008)
    coords, mapping = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = scale
    l.new(coords.outputs["Object"], mapping.inputs[0])
    info = n.new("ShaderNodeObjectInfo")
    tex = n.new("ShaderNodeTexNoise"); tex.noise_dimensions = "4D"
    tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = 1, detail
    spread = n.new("ShaderNodeMath"); spread.operation = "MULTIPLY"; spread.inputs[1].default_value = 40
    l.new(info.outputs["Random"], spread.inputs[0]); l.new(spread.outputs[0], tex.inputs["W"]); l.new(mapping.outputs[0], tex.inputs["Vector"])
    if color2:
        ramp = n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.32, 0.68
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*color, 1), (*color2, 1)
        l.new(tex.outputs[0], ramp.inputs[0])
        result = ramp.outputs[0]
        if vary:
            hue = n.new("ShaderNodeHueSaturation"); value = n.new("ShaderNodeMapRange")
            value.inputs["To Min"].default_value, value.inputs["To Max"].default_value = 1 - vary, 1 + vary
            l.new(info.outputs["Random"], value.inputs[0]); l.new(value.outputs[0], hue.inputs["Value"]); l.new(result, hue.inputs["Color"])
            result = hue.outputs[0]
        l.new(result, p.inputs["Base Color"])
    if bump:
        fine = tex
        if bump_scale:
            fine = n.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = bump_scale, 8
            l.new(coords.outputs["Object"], fine.inputs["Vector"])
        b = n.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = 0.01
        l.new(fine.outputs[0], b.inputs["Height"]); l.new(b.outputs[0], p.inputs["Normal"])
    return mat


def glow(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*[c * 0.3 for c in color], 1)
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = 0
    return mat, p.inputs["Emission Strength"]


wall_paint = material("Wall", (0.045, 0.055, 0.12), 0.85, (0.06, 0.07, 0.15), (3, 3, 3), bump=0.25, bump_scale=90)
panel = material("Panel", (0.075, 0.045, 0.035), 0.45, (0.11, 0.065, 0.045), (30, 30, 2), bump=0.15)
plank = material("Plank", (0.10, 0.042, 0.016), 0.34, (0.23, 0.105, 0.042), (22, 1.6, 22), 10, bump=0.2, vary=0.35)
brick = material("Brick", (0.17, 0.048, 0.028), 0.88, (0.36, 0.125, 0.07), (14, 14, 14), 8, bump=0.8, bump_scale=70, vary=0.5)
soot = material("Soot", (0.03, 0.02, 0.016), 0.95, (0.11, 0.05, 0.035), (9, 9, 9), 8, bump=0.8, bump_scale=60, vary=0.5)
mortar = material("Mortar", (0.16, 0.14, 0.125), 0.95, (0.24, 0.215, 0.19), (30, 30, 30), bump=0.8, bump_scale=120)
slate = material("Slate", (0.05, 0.05, 0.058), 0.5, (0.10, 0.10, 0.11), (5, 5, 5), 10, bump=0.5, bump_scale=25, vary=0.25)
beam = material("Beam", (0.075, 0.032, 0.013), 0.6, (0.22, 0.105, 0.045), (1.6, 26, 26), 12, bump=0.9)
black = material("Plastic", (0.008, 0.008, 0.01), 0.3)
iron = material("Iron", (0.02, 0.02, 0.02), 0.6, metal=0.8, bump=0.4, bump_scale=60)
wax = material("Wax", (0.86, 0.78, 0.62), 0.45, sss=0.6)
needles = material("Needles", (0.012, 0.05, 0.018), 0.5, (0.035, 0.12, 0.04), (5, 5, 5))
twig = material("Twig", (0.07, 0.035, 0.018), 0.9)
snow = material("Snow", (0.75, 0.8, 0.9), 0.7, bump=0.5, bump_scale=20)
curtain = material("Curtain", (0.16, 0.022, 0.03), 0.9, bump=0.4, bump_scale=220, sheen=0.4)
gold = material("Gold", (0.75, 0.45, 0.15), 0.25, metal=1)
red_glass = material("Red ball", (0.5, 0.012, 0.018), 0.12, coat=1)


def add(name, mesh, mat=None, smooth=False):
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    if mat:
        mesh.materials.append(mat)
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return obj


def box(center, half, mat, bevel=0.004, name="Box"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2, matrix=Matrix.Diagonal((half[0], half[2], half[1], 1)))
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = add(name, mesh, mat)
    obj.location = at(*center)
    if bevel:
        m = obj.modifiers.new("Bevel", "BEVEL"); m.width, m.segments = bevel, 3
    return obj


def round_shape(name, center, radius, depth, mat, sides=48, bevel=0.004):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = add(name, mesh, mat, True)
    obj.location = at(*center)
    if bevel:
        m = obj.modifiers.new("Bevel", "BEVEL"); m.width, m.segments = bevel, 3
    return obj


def ball(center, radius, mat, squash=1.0):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=radius)
    mesh = bpy.data.meshes.new("Ball"); bm.to_mesh(mesh); bm.free()
    obj = add("Ball", mesh, mat, True); obj.location = at(*center); obj.scale.z = squash
    return obj


# ---------- Room ----------

W = (-2.85, -1.75, 1.22, 2.62)  # window opening: left, right, bottom, top
for x0, x1, y0, y1 in ((-4.4, W[0], 0, 3.1), (W[1], 4.4, 0, 3.1), (W[0], W[1], 0, W[2]), (W[0], W[1], W[3], 3.1)):
    box(((x0 + x1) / 2, (y0 + y1) / 2, -0.1), ((x1 - x0) / 2, (y1 - y0) / 2, 0.1), wall_paint, 0)
for side in (-1, 1):
    box((side * 4.5, 1.55, 3), (0.1, 1.55, 3.2), wall_paint, 0)
    box((side * 4.39, 0.47, 3), (0.02, 0.47, 3.2), panel, 0)
box((0, 3.2, 3), (4.6, 0.1, 3.2), material("Ceiling", (0.10, 0.09, 0.10), 0.9), 0)
box((0, 1.5, 6.2), (4.6, 1.7, 0.1), wall_paint, 0)
for x in (-3.3, 3.3):
    box((x, 3.0, 3), (0.10, 0.11, 3.2), beam, 0.012)
# Panelling
for side in (-1, 1):
    x = 1.32
    while x < 4.4:
        cx = side * (x + 0.29)
        box((cx, 0.47, 0.012), (0.29, 0.47, 0.012), panel, 0)
        for dx in (-0.25, 0.25):
            box((cx + dx, 0.50, 0.03), (0.04, 0.44, 0.012), panel, 0.006)
        for y in (0.14, 0.86):
            box((cx, y, 0.03), (0.29, 0.05, 0.0125), panel, 0.006)
        x += 0.58
    box((side * 2.86, 0.96, 0.035), (1.54, 0.025, 0.04), panel, 0.008)
    box((side * 2.86, 0.06, 0.03), (1.54, 0.06, 0.03), panel, 0.008)
# Floorboards
box((0, -0.06, 3), (4.5, 0.02, 3.3), black, 0)
x = -4.45
while x < 4.45:
    z = -random.uniform(0, 1.5)
    while z < 6:
        length = random.uniform(1.1, 2.2)
        box((x + 0.08, -0.02 + random.uniform(-0.0012, 0.0012), z + length / 2), (0.0785, 0.02, length / 2 - 0.001), plank, 0.002, "Plank")
        z += length
    x += 0.16

# ---------- Chimney ----------

FRONT, OPEN_X, OPEN_LOW, OPEN_TOP, HALF = 0.30, 0.60, 0.10, 0.88, 1.30
BL, BH, GAP = 0.205, 0.062, 0.011


def bricks(x0, x1, y0, y1, place, mat, jitter=0.004, skip=None):
    """Lay bricks over a rectangle. place(x, y) gives the matrix for a brick whose face looks along +z."""
    row, y = 0, y0
    while y < y1 - 0.01:
        x = x0 - (BL + GAP) * (0.5 if row % 2 else 0)
        while x < x1 - 0.005:
            pieces = [(max(x, x0), min(x + BL, x1))]
            top = min(y + BH, y1)
            if skip and top > skip[2] and y < skip[3]:
                pieces = [(a, min(b, skip[0])) for a, b in pieces] + [(max(a, skip[1]), b) for a, b in pieces]
            for a, b in pieces:
                if b - a > 0.015:
                    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((b - a, 0.09, top - y, 1)))
                    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.006, segments=2, affect="EDGES")
                    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.04], cuts=3, use_grid_fill=True)
                    seed = Vector((random.uniform(0, 99),) * 3)
                    for v in bm.verts:
                        v.co += noise.noise_vector(v.co * 22 + seed) * 0.0035
                    mesh = bpy.data.meshes.new("Brick"); bm.to_mesh(mesh); bm.free()
                    obj = add("Brick", mesh, mat, True)
                    tilt = Matrix.Rotation(random.gauss(0, 0.006), 4, "Y") @ Matrix.Rotation(random.gauss(0, 0.008), 4, "Z")
                    obj.matrix_world = place((a + b) / 2, (y + top) / 2) @ Matrix.Translation((0, random.gauss(0.045, jitter), 0)) @ tilt
            x += BL + GAP
        y += BH + GAP
        row += 1


front = lambda x, y: Matrix.Translation(at(x, y, FRONT))
bricks(-HALF, HALF, 0.10, 3.1, front, brick, skip=(-OPEN_X, OPEN_X, 0, OPEN_TOP + 0.13))
for side in (-1, 1):
    turn = Matrix.Rotation(side * math.pi / 2, 4, "Z")
    bricks(0, FRONT, 0.10, 3.1, lambda u, y, s=side, t=turn: Matrix.Translation(at(s * HALF, y, u)) @ t, brick)
    box((side * (HALF + OPEN_X) / 2, 1.55, 0.14), ((HALF - OPEN_X) / 2 - 0.006, 1.55, 0.153), mortar, 0)
    # Inside of the firebox
    bricks(-0.55, FRONT - 0.05, OPEN_LOW, 1.05, lambda u, y, s=side, t=turn: Matrix.Translation(at(s * OPEN_X, y, u)) @ Matrix.Rotation(-s * math.pi / 2, 4, "Z"), soot)
    box((side * (OPEN_X + 0.06), 0.55, -0.15), (0.054, 0.6, 0.44), mortar, 0)
box((0, 2.05, 0.14), (OPEN_X, 1.05, 0.153), mortar, 0)
bricks(-OPEN_X, OPEN_X, OPEN_LOW, 1.05, lambda x, y: Matrix.Translation(at(x, y, -0.50)), soot)
box((0, 0.55, -0.56), (OPEN_X, 0.6, 0.05), mortar, 0)
box((0, 0.07, -0.12), (OPEN_X, 0.03, 0.45), soot, 0)
# Upright bricks over the opening
x = -OPEN_X - 0.02
while x < OPEN_X + 0.02:
    b = box((x + 0.031, OPEN_TOP + 0.065, FRONT - 0.035), (0.0275, 0.062, 0.05), brick, 0.005, "Lintel")
    b.rotation_euler.y = (x + 0.031) * 0.12
    x += 0.0655
# Hearth stones
x = -1.42
while x < 1.40:
    w = random.choice((0.36, 0.44, 0.52)); w = min(w, 1.42 - x)
    if 1.42 - (x + w) < 0.2:
        w = 1.42 - x
    box((x + w / 2, 0.05, 0.50), (w / 2 - 0.004, 0.05, 0.28), slate, 0.012, "Hearth")
    x += w
# Mantel
mantel = box((0, 1.30, 0.40), (1.46, 0.075, 0.17), beam, 0)
bm = bmesh.new(); bm.from_mesh(mantel.data)
bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 2], cuts=90)
bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.1], cuts=6, use_grid_fill=True)
for v in bm.verts:
    v.co += noise.noise_vector(Vector((v.co.x * 2.5, v.co.y * 9, v.co.z * 9))) * 0.012
bm.to_mesh(mantel.data); bm.free()
mantel.modifiers.new("Bevel", "BEVEL").width = 0.008
for x in (-1.12, 1.12):
    box((x, 1.13, 0.40), (0.07, 0.10, 0.11), beam, 0.015)

# ---------- Fire: grate, logs, ash ----------

ember_mat = material("Log", (0.018, 0.010, 0.007), 0.95, (0.10, 0.05, 0.028), (7, 40, 40), 10, bump=1.0)
n, l = ember_mat.node_tree.nodes, ember_mat.node_tree.links
p = n["Principled BSDF"]
coords, cracks, ramp, power = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeTexVoronoi"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeMath")
cracks.feature = "DISTANCE_TO_EDGE"; cracks.inputs["Scale"].default_value = 22
heat, mix = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMath")
heat.inputs["Scale"].default_value = 7; mix.operation = "MULTIPLY"
hot = n.new("ShaderNodeValToRGB"); hot.color_ramp.elements[0].position, hot.color_ramp.elements[1].position = 0.42, 0.66
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color, ramp.color_ramp.elements[1].position = (1, 1, 1, 1), (0, 0, 0, 1), 0.10
l.new(coords.outputs["Position"], cracks.inputs["Vector"]); l.new(coords.outputs["Position"], heat.inputs["Vector"])
l.new(cracks.outputs[0], ramp.inputs[0]); l.new(heat.outputs[0], hot.inputs[0]); l.new(ramp.outputs[0], mix.inputs[0]); l.new(hot.outputs[0], mix.inputs[1])
power.operation = "MULTIPLY"; l.new(mix.outputs[0], power.inputs[0]); l.new(power.outputs[0], p.inputs["Emission Strength"])
p.inputs["Emission Color"].default_value = (1, 0.13, 0.012, 1)
embers = power.inputs[1]; embers.default_value = 0


def log(start, end, radius):
    a, b = at(*start), at(*end)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=radius, radius2=radius * 0.92, depth=(b - a).length)
    long_edges = [e for e in bm.edges if e.calc_length() > 0.2]
    bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=50)
    seed = Vector((random.uniform(0, 50),) * 3)
    for v in bm.verts:
        flat = Vector((v.co.x, v.co.y, 0))
        ridge = noise.noise(Vector((v.co.x * 45, v.co.y * 45, v.co.z * 6)) + seed)
        v.co += flat * (ridge * 0.30 + noise.noise(v.co * 9 + seed) * 0.28)
        v.co.x += math.sin(v.co.z * 5 + seed.x) * 0.012
    mesh = bpy.data.meshes.new("Log"); bm.to_mesh(mesh); bm.free()
    obj = add("Log", mesh, ember_mat, True)
    obj.location = (a + b) / 2
    obj.rotation_mode = "QUATERNION"; obj.rotation_quaternion = (b - a).to_track_quat("Z", "Y")


log((-0.44, 0.245, -0.08), (0.42, 0.235, -0.04), 0.062)
log((-0.38, 0.245, -0.26), (0.44, 0.25, -0.24), 0.068)
log((-0.34, 0.31, 0.00), (0.24, 0.42, -0.26), 0.05)
log((0.38, 0.32, 0.01), (-0.16, 0.41, -0.27), 0.045)
log((-0.24, 0.44, -0.20), (0.27, 0.47, -0.12), 0.04)
for z in (0.05, -0.32):
    box((0, 0.17, z), (0.46, 0.010, 0.010), iron, 0.003)
for i in range(9):
    box((-0.44 + i * 0.11, 0.165, -0.13), (0.009, 0.009, 0.20), iron, 0.003)
    r = round_shape("Bar", (-0.44 + i * 0.11, 0.205, 0.06), 0.008, 0.09, iron, 12, 0)
for x in (-0.42, 0.42):
    for z in (0.05, -0.32):
        box((x, 0.13, z), (0.011, 0.04, 0.011), iron, 0.003)
ash = bpy.data.meshes.new("Ash"); bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=90, y_segments=60, size=1)
for v in bm.verts:
    v.co = Vector((v.co.x * 0.56, 0.12 + v.co.y * 0.36, 0.103 + 0.025 * (1 - v.co.x ** 2) + noise.fractal(v.co * 7, 1, 2, 5) * 0.012))
bm.to_mesh(ash); bm.free()
ash.materials.append(ember_mat)
add("Ash", ash, None, True)

# ---------- TV ----------

TV = (0, 2.12, 0.345)
box((TV[0], TV[1], TV[2] + 0.015), (1.13, 0.645, 0.022), black, 0.006)
screen_mat, screen = glow("Screen", (1, 1, 1))
screen_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.005, 0.005, 0.006, 1)
screen_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.15
box((TV[0], TV[1], TV[2] + 0.0385), (1.108, 0.623, 0.0008), screen_mat, 0)

# ---------- Greenery ----------

bulbs = [glow("Warm bulb", (1, 0.50, 0.14)), glow("Red bulb", (1, 0.06, 0.03)), glow("Gold bulb", (1, 0.36, 0.05)), glow("Blue bulb", (0.12, 0.30, 1))]


def needle_mesh(name, branches, length, per_metre, bend=0.35):
    """Needles are thin three-sided spikes along each branch."""
    verts, faces = [], []
    for a, b in branches:
        axis = (b - a); size = axis.length; axis.normalize()
        side = axis.orthogonal().normalized(); other = axis.cross(side)
        for _ in range(int(size * per_metre)):
            t, turn = random.random(), random.uniform(0, math.tau)
            root = a.lerp(b, t)
            away = side * math.cos(turn) + other * math.sin(turn)
            aim = (away + axis * random.uniform(0.5, 1.1) + Vector((0, 0, -bend * random.random()))).normalized()
            tip = root + aim * length * random.uniform(0.7, 1.1) * (1.05 - 0.45 * t)
            w = aim.orthogonal().normalized() * 0.0011
            q = aim.cross(w)
            i = len(verts)
            verts += [root + w, root - w * 0.5 + q, root - w * 0.5 - q, tip]
            faces += [(i, i + 1, i + 3), (i + 1, i + 2, i + 3), (i + 2, i, i + 3)]
    mesh = bpy.data.meshes.new(name); mesh.from_pydata(verts, [], faces)
    add(name, mesh, needles)


def sticks(name, branches, radius):
    curve = bpy.data.curves.new(name, "CURVE"); curve.dimensions = "3D"; curve.bevel_depth = radius; curve.materials.append(twig)
    for a, b in branches:
        s = curve.splines.new("POLY"); s.points.add(1)
        s.points[0].co, s.points[1].co = (*a, 1), (*b, 1); s.points[1].radius = 0.3
    scene.collection.objects.link(bpy.data.objects.new(name, curve))


# Tree
TREE, TALL = at(2.12, 0, 0.95), 2.35
branches, tips = [], []
h = 0.30
while h < TALL - 0.05:
    reach = 0.80 * (1 - (h - 0.2) / (TALL - 0.15)) ** 0.85 + 0.03
    count = max(5, int(17 * reach + 5))
    for i in range(count):
        turn = math.tau * (i + random.random() * 0.8) / count
        out_way = Vector((math.cos(turn), math.sin(turn), 0))
        r = reach * random.uniform(0.82, 1.08)
        base = TREE + Vector((0, 0, h + random.uniform(-0.04, 0.04)))
        tip = base + out_way * r + Vector((0, 0, -0.20 * r + 0.10 * (h / TALL)))
        branches.append((base, tip)); tips.append((tip, out_way, h))
        across = Vector((-out_way.y, out_way.x, 0))
        for k in range(int(r / 0.075)):
            t = 0.25 + 0.72 * (k + random.random()) / max(1, int(r / 0.075))
            root = base.lerp(tip, t)
            for s in (-1, 1):
                branches.append((root, root + (out_way * 0.75 + across * s + Vector((0, 0, random.uniform(-0.25, 0.1)))) * (0.20 * r * (1.25 - t) + 0.03)))
    h += 0.095
branches.append((TREE + Vector((0, 0, TALL - 0.35)), TREE + Vector((0, 0, TALL))))
needle_mesh("Tree needles", branches, 0.034, 420)
sticks("Tree twigs", branches, 0.004)
round_shape("Trunk", (2.12, TALL / 2, 0.95), 0.022, TALL - 0.1, twig, 12, 0)
round_shape("Pot", (2.12, 0.12, 0.95), 0.17, 0.24, material("Basket", (0.20, 0.10, 0.04), 0.9, (0.34, 0.19, 0.09), (6, 6, 60), bump=1))
for tip, way, h in tips:
    if random.random() < 0.55:
        mat = random.choice((gold, red_glass, gold, red_glass, material("Pearl", (0.6, 0.6, 0.65), 0.2, coat=1) if random.random() < 0.1 else gold))
        r = random.uniform(0.020, 0.034)
        c = tip - way * 0.02; ball((c.x, c.z - r - 0.012, -c.y), r, mat)
turn = 0.0
while turn < math.tau * 8.5:  # a spiral string of lights
    k = turn / (math.tau * 8.5)
    h = 0.30 + k * (TALL - 0.42)
    r = 0.80 * (1 - (h - 0.2) / (TALL - 0.15)) ** 0.85 * 0.90
    c = TREE + Vector((math.cos(turn) * r, math.sin(turn) * r, h - 0.12 * r + random.uniform(-0.02, 0.02)))
    ball((c.x, c.z, -c.y), 0.0085, random.choices(bulbs, (6, 1, 2, 1))[0][0], 1.4)
    turn += 0.085 / max(r, 0.10)
star = bmesh.new()
ring = [star.verts.new((math.sin(i * math.pi / 5) * (0.095 if i % 2 == 0 else 0.042), 0, math.cos(i * math.pi / 5) * (0.095 if i % 2 == 0 else 0.042))) for i in range(10)]
for y in (-0.028, 0.028):
    c = star.verts.new((0, y, 0))
    for i in range(10):
        star.faces.new((ring[i], ring[(i + 1) % 10], c))
mesh = bpy.data.meshes.new("Star"); star.to_mesh(mesh); star.free()
star_mat, star_power = glow("Star", (1, 0.55, 0.16))
add("Star", mesh, star_mat).location = TREE + Vector((0, 0, TALL + 0.06))

# Garland on the mantel
garland, spots = [], [at(-1.50 + i * 0.05, 1.405 + 0.012 * math.sin(i * 1.3) - (0.10 if i in (0, 60) else 0), 0.50 + 0.015 * math.sin(i * 0.9)) for i in range(61)]
for a, b in zip(spots, spots[1:]):
    garland.append((a, b))
    for _ in range(5):
        way = Vector((random.uniform(-1, 1), random.uniform(-0.9, 0.3), random.uniform(-0.75, 0.35))).normalized()
        garland.append((a, a + way * random.uniform(0.06, 0.12)))
needle_mesh("Garland", garland, 0.036, 460)
sticks("Garland twigs", garland, 0.0025)
for i in range(38):
    c = random.choice(spots); ball((c.x + random.uniform(-0.02, 0.02), c.z + random.uniform(-0.055, 0.03), -c.y + random.uniform(0.03, 0.08)), 0.0075, bulbs[0][0], 1.4)
for i in range(16):
    c = spots[3 + int(i * 3.5)]; ball((c.x, c.z + random.uniform(-0.05, 0.0), -c.y + 0.06), random.uniform(0.017, 0.026), random.choice((gold, red_glass)))

# ---------- Candles ----------

flame_mat, flame_power = glow("Candle flame", (1, 0.52, 0.14))
candle_spots = [(-1.30, 0.17), (-1.19, 0.11), (1.20, 0.13), (1.31, 0.19)]
for x, tall in candle_spots:
    round_shape("Candle", (x, 1.375 + tall / 2, 0.36), 0.032, tall, wax)
    round_shape("Wick", (x, 1.375 + tall + 0.006, 0.36), 0.0015, 0.014, black, 8, 0)
    f = ball((x, 1.375 + tall + 0.030, 0.36), 0.0085, flame_mat, 2.4)

# ---------- Stockings ----------

outline = [(-0.058, 0.30), (0.058, 0.30), (0.060, 0.20), (0.062, 0.12), (0.085, 0.075), (0.130, 0.050), (0.148, 0.015), (0.130, -0.020), (0.080, -0.030), (0.010, -0.026), (-0.040, -0.010), (-0.062, 0.035), (-0.060, 0.12), (-0.058, 0.20)]
for i, color in enumerate(((0.30, 0.012, 0.02), (0.02, 0.10, 0.05), (0.30, 0.012, 0.02))):
    x = -0.42 + i * 0.42
    knit = material("Knit", color, 0.95, [c * 1.7 for c in color], (160, 160, 50), bump=0.9, sheen=0.5)
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((px, 0, py)) for px, py in outline])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, -0.05, 0), verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Stocking"); bm.to_mesh(mesh); bm.free()
    s = add("Stocking", mesh, knit, True)
    s.location, s.rotation_euler = at(x, 0.905, 0.578), (0, random.uniform(-0.05, 0.05), 0)
    s.modifiers.new("Smooth", "SUBSURF").render_levels = 4
    cuff = box((x, 1.20, 0.605), (0.068, 0.036, 0.036), material("Cuff", (0.62, 0.57, 0.50), 1, bump=1, bump_scale=140, sheen=1), 0.026)

# ---------- Presents ----------

for x, z, w, tall, color, ribbon, turn in (
    (1.62, 1.12, 0.17, 0.15, (0.02, 0.07, 0.16), gold, 0.25), (1.66, 1.10, 0.11, 0.075, (0.42, 0.36, 0.27), red_glass, -0.2),
    (2.72, 1.30, 0.19, 0.11, (0.24, 0.012, 0.022), gold, -0.3), (2.08, 1.55, 0.13, 0.09, (0.015, 0.085, 0.045), gold, 0.5)):
    base = 0.30 if w == 0.11 else 0.0
    paper = material("Paper", color, 0.35, coat=0.3)
    parts = [box((x, base + tall, z), (w, tall, w * 0.8), paper, 0.005), box((x, base + tall, z), (0.016, tall + 0.002, w * 0.8 + 0.002), ribbon, 0), box((x, base + tall, z), (w + 0.002, tall + 0.002, 0.016), ribbon, 0)]
    for k in range(6):
        loop = bpy.data.meshes.new("Bow"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.034); bm.to_mesh(loop); bm.free()
        o = add("Bow", loop, ribbon, True); o.scale = (1, 0.42, 0.6)
        o.location = at(x + math.cos(k * 1.05) * 0.032, base + tall * 2 + 0.02, z + math.sin(k * 1.05) * 0.032); o.rotation_euler.z = -k * 1.05
    for part in parts:
        part.rotation_euler.z = turn

# ---------- Window and curtains ----------

wood = material("Frame", (0.30, 0.27, 0.24), 0.5)
cx, cy, hw, hh = (W[0] + W[1]) / 2, (W[2] + W[3]) / 2, (W[1] - W[0]) / 2, (W[3] - W[2]) / 2
for side in (-1, 1):
    box((cx + side * hw, cy, -0.02), (0.045, hh + 0.045, 0.05), wood, 0.006)
    box((cx, cy + side * hh, -0.02), (hw + 0.045, 0.045, 0.05), wood, 0.006)
    box((cx + side * hw / 3, cy, -0.05), (0.011, hh, 0.014), wood, 0.003)
box((cx, cy, -0.05), (0.022, hh, 0.02), wood, 0.004)
for k in (-1, 1):
    box((cx, cy + k * hh / 3, -0.05), (hw, 0.011, 0.014), wood, 0.003)
box((cx, W[2] - 0.06, 0.05), (hw + 0.12, 0.018, 0.10), wood, 0.008)
for k in range(4):  # snow gathered in the corners of the panes
    s = ball((cx + (k - 1.5) * hw / 1.5 * 0.75, W[2] + 0.045, -0.085), 0.15, snow, 0.28)
rod = round_shape("Rod", (cx, W[3] + 0.16, 0.12), 0.013, 2 * hw + 0.8, gold, 16, 0); rod.rotation_euler.y = math.pi / 2
for side in (-1, 1):
    verts, faces, across, down = [], [], 130, 30
    for j in range(down + 1):
        t = j / down
        pinch = 1 - 0.35 * math.exp(-((t - 0.62) / 0.16) ** 2)
        for i in range(across + 1):
            u = i / across
            x = cx + side * (hw + 0.30 - u * 0.38 * pinch)
            verts.append(at(x, W[3] + 0.15 - t * (W[3] + 0.10), 0.12 + 0.038 * math.sin(u * 44 + 0.6 * math.sin(t * 4)) * (0.6 + 0.4 * t)))
    for j in range(down):
        for i in range(across):
            a = j * (across + 1) + i; faces.append((a, a + 1, a + across + 2, a + across + 1))
    mesh = bpy.data.meshes.new("Curtain"); mesh.from_pydata(verts, [], faces)
    add("Curtain", mesh, curtain, True)
# Night outside
outside = bpy.data.materials.new("Night"); outside.use_nodes = True
n, l = outside.node_tree.nodes, outside.node_tree.links
n.clear()
pos, split, ramp, emit, end = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
span = n.new("ShaderNodeMapRange"); span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = 0, 7
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.20, 0.27, 0.48, 1), (0.012, 0.02, 0.07, 1)
l.new(pos.outputs["Position"], split.inputs[0]); l.new(split.outputs["Z"], span.inputs[0]); l.new(span.outputs[0], ramp.inputs[0]); l.new(ramp.outputs[0], emit.inputs[0]); l.new(emit.outputs[0], end.inputs[0])
night = emit.inputs["Strength"]
box((-6, 3, -12), (14, 7, 0.1), outside, 0)
ground = bpy.data.meshes.new("Hills"); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=80, y_segments=60, size=1)
for v in bm.verts:
    v.co = Vector((-5 + v.co.x * 9, 5.8 + v.co.y * 5.2, 0)); v.co.z = 0.25 + 0.10 * (v.co.y - 1) + noise.noise(v.co * 0.4) * 0.5
bm.to_mesh(ground); bm.free(); add("Hills", ground, snow, True)
for i in range(26):
    x, z, tall = random.uniform(-11, -2), -random.uniform(5, 10), random.uniform(1.5, 3.0)
    for k in range(5):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=14, radius1=tall * 0.23 * (1 - k * 0.17), radius2=0, depth=tall * 0.42)
        mesh = bpy.data.meshes.new("Pine"); bm.to_mesh(mesh); bm.free()
        add("Pine", mesh, snow if k % 2 else needles, True).location = at(x, 0.45 + tall * (0.2 + k * 0.17), z)

# ---------- Rug ----------

bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=1)
bmesh.ops.scale(bm, vec=(1.25, 0.62, 1), verts=bm.verts)
mesh = bpy.data.meshes.new("Rug"); bm.to_mesh(mesh); bm.free()
fur = material("Fur", (0.62, 0.54, 0.44), 0.8, sheen=0.5)
rug = add("Rug", mesh, fur); rug.location = at(0, 0.004, 1.52)
bpy.context.view_layer.objects.active = rug
rug.modifiers.new("Fur", "PARTICLE_SYSTEM")
s = rug.particle_systems[0].settings
s.type, s.count, s.hair_length, s.hair_step = "HAIR", 9000, 0.036, 4
s.child_type, s.rendered_child_count, s.child_length = "INTERPOLATED", 60, 1
s.brownian_factor, s.clump_factor, s.roughness_2, s.roughness_2_size = 0.03, 0.22, 0.02, 0.4
s.root_radius, s.tip_radius, s.radius_scale = 0.5, 0.1, 0.0022

# ---------- Lights ----------

def light(kind, spot, color, size=0.05):
    data = bpy.data.lights.new("Light", kind); data.color = color; data.energy = 0
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    obj = bpy.data.objects.new("Light", data); obj.location = at(*spot); scene.collection.objects.link(obj)
    obj.visible_camera = False
    return data, obj


moon, o = light("SUN", (0, 0, 0), (0.55, 0.68, 1), 0.02); moon.angle = 0.02
o.rotation_euler = Vector((0.62, -1, -0.62)).to_track_quat("-Z", "Y").to_euler()
room_light, o = light("AREA", (0.5, 2.9, 4.4), (0.45, 0.52, 1), 3.0)
o.rotation_euler = (math.radians(35), 0, 0)
fire_color = (1, 0.36, 0.085)
fires = {"fire_a": [], "fire_b": []}
# Panels of light stand in for the flames: two shine out into the room, one back into the firebox.
for key, side in (("fire_a", -1), ("fire_b", 1)):
    for spot, size, power, pitch, yaw in (((0.22, 0.36, 0.06), 0.22, 90, 100, 0), ((0.09, 0.56, -0.02), 0.26, 110, 85, 0), ((0.20, 0.45, 0.12), 0.35, 9, 90, 180)):
        lamp, o = light("AREA", (spot[0] * side, spot[1], spot[2]), fire_color, size)
        o.rotation_euler = (math.radians(pitch), 0, math.radians(yaw))
        fires[key].append((lamp, power))
candle_lights = [light("POINT", (x, 1.375 + tall + 0.05, 0.36), (1, 0.45, 0.13), 0.012)[0] for x, tall in candle_spots]

world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[1].default_value = 0


def only(name):
    moon.energy = 4 if name == "base" else 0
    room_light.energy = 24 if name == "base" else 0
    night.default_value = 1.0 if name == "base" else 0
    for key, lamps in fires.items():
        for lamp, power in lamps:
            lamp.energy = power if key == name else 0
    embers.default_value = 7 if name.startswith("fire") else 0
    screen.default_value = 1.6 if name == "tv" else 0
    for _, socket in bulbs:
        socket.default_value = 55 if name == "lights" else 0
    star_power.default_value = 9 if name == "lights" else 0
    flame_power.default_value = 45 if name == "lights" else 0
    for lamp in candle_lights:
        lamp.energy = 1.6 if name == "lights" else 0


# ---------- Camera: covers x -1.05..0.65 and y -0.7..0.46875 at distance 1 (see FRAME in web/room.js) ----------

cam = bpy.data.cameras.new("Camera"); WIDE, TALL_VIEW = 1.7, 1.16875
cam.sensor_width, cam.lens = 36, 36 / WIDE
cam.shift_x, cam.shift_y = -0.2 / WIDE, (0.46875 - 0.7) / 2 / WIDE
cam.clip_start = 0.01
eye = bpy.data.objects.new("Camera", cam); eye.location, eye.rotation_euler = at(0, 1.47, 4.7), (math.pi / 2, 0, 0)
scene.collection.objects.link(eye); scene.camera = eye
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind; prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == kind
        scene.cycles.device = "GPU"
        break
    except TypeError:
        pass
c = scene.cycles
c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.02
c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 4, 3
c.sample_clamp_indirect = 4
c.caustics_reflective = c.caustics_refractive = False
scene.render.use_persistent_data = True
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 2304, 1584, percent
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Raw"
for name in ("base", "fire_a", "fire_b", "tv", "lights"):
    only(name)
    scene.render.filepath = f"{out}/{name}.exr"
    bpy.ops.render.render(write_still=True)
    print("DONE", name, flush=True)

# Distance from the camera, for the parallax
depth_mat = bpy.data.materials.new("Depth"); depth_mat.use_nodes = True
n, l = depth_mat.node_tree.nodes, depth_mat.node_tree.links
n.clear()
data, inverse, emit, end = n.new("ShaderNodeCameraData"), n.new("ShaderNodeMath"), n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
inverse.operation = "DIVIDE"; inverse.inputs[0].default_value = 1
l.new(data.outputs["View Z Depth"], inverse.inputs[1]); l.new(inverse.outputs[0], emit.inputs[0]); l.new(emit.outputs[0], end.inputs[0])
bpy.context.view_layer.material_override = depth_mat
c.samples, c.use_denoising, c.max_bounces = 8, False, 0
scene.render.resolution_percentage = percent // 2
scene.render.filepath = f"{out}/depth.exr"
bpy.ops.render.render(write_still=True)
print("DONE depth", flush=True)
