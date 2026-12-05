"""Impossible Cuts ASMR - Episode 1: Mini planet sliced in half.

Run:  blender -b -P planet_cut.py -- [--still FRAME] [--out DIR] [--res 720] [--samples 24]
"""
import bpy, math, sys, argparse
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--still", type=int, default=None)
ap.add_argument("--out", default="/tmp/render/")
ap.add_argument("--res", type=int, default=720)       # width; height = 16/9 * width
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=300)
args = ap.parse_args(argv)

FPS = 30
R = 1.0  # planet radius

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, 300


def node_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


# ---------------------------------------------------------------- materials
def planet_surface():
    m, nt, out = node_mat("PlanetSurface")
    N = nt.nodes.new
    L = nt.links.new
    tc = N("ShaderNodeTexCoord")
    noise = N("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.6
    noise.inputs["Detail"].default_value = 12
    noise.inputs["Roughness"].default_value = 0.6
    L(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")  # ocean -> beach -> land -> mountain
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.50, (0.01, 0.06, 0.22, 1)
    cr.elements[1].position, cr.elements[1].color = 0.53, (0.03, 0.20, 0.38, 1)
    e = cr.elements.new(0.545); e.color = (0.55, 0.48, 0.30, 1)
    e = cr.elements.new(0.57); e.color = (0.10, 0.28, 0.06, 1)
    e = cr.elements.new(0.68); e.color = (0.28, 0.22, 0.12, 1)
    e = cr.elements.new(0.75); e.color = (0.85, 0.85, 0.85, 1)
    L(noise.outputs["Fac"], ramp.inputs["Fac"])
    # clouds
    cn = N("ShaderNodeTexNoise")
    cn.inputs["Scale"].default_value = 3.2
    cn.inputs["Detail"].default_value = 6
    L(tc.outputs["Object"], cn.inputs["Vector"])
    cramp = N("ShaderNodeValToRGB")
    cramp.color_ramp.elements[0].position = 0.55
    cramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    cramp.color_ramp.elements[1].position = 0.72
    cramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    L(cn.outputs["Fac"], cramp.inputs["Fac"])
    mix = N("ShaderNodeMixRGB")
    L(cramp.outputs["Color"], mix.inputs["Fac"])
    L(ramp.outputs["Color"], mix.inputs["Color1"])
    mix.inputs["Color2"].default_value = (0.95, 0.95, 0.97, 1)
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(mix.outputs["Color"], bsdf.inputs["Base Color"])
    # ocean is glossy, land is rough
    rr = N("ShaderNodeMapRange")
    L(noise.outputs["Fac"], rr.inputs["Value"])
    rr.inputs["From Min"].default_value = 0.52
    rr.inputs["From Max"].default_value = 0.56
    rr.inputs["To Min"].default_value = 0.32
    rr.inputs["To Max"].default_value = 0.75
    L(rr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = N("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    L(noise.outputs["Fac"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def planet_interior():
    """Concentric layers on the cut face, driven by distance from centre."""
    m, nt, out = node_mat("PlanetInterior")
    N = nt.nodes.new
    L = nt.links.new
    tc = N("ShaderNodeTexCoord")
    # wobble the rings a little so they look geological
    wob = N("ShaderNodeTexNoise")
    wob.inputs["Scale"].default_value = 4.0
    wob.inputs["Detail"].default_value = 8
    L(tc.outputs["Object"], wob.inputs["Vector"])
    wsub = N("ShaderNodeMath"); wsub.operation = "SUBTRACT"
    L(wob.outputs["Fac"], wsub.inputs[0]); wsub.inputs[1].default_value = 0.5
    wmul = N("ShaderNodeMath"); wmul.operation = "MULTIPLY"
    L(wsub.outputs[0], wmul.inputs[0]); wmul.inputs[1].default_value = 0.08
    length = N("ShaderNodeVectorMath"); length.operation = "LENGTH"
    L(tc.outputs["Object"], length.inputs[0])
    rad = N("ShaderNodeMath"); rad.operation = "ADD"
    L(length.outputs["Value"], rad.inputs[0]); L(wmul.outputs[0], rad.inputs[1])

    col = N("ShaderNodeValToRGB")
    c = col.color_ramp
    c.interpolation = "EASE"
    stops = [
        (0.00, (1.00, 0.95, 0.75)),  # inner core, white-hot
        (0.16, (1.00, 0.72, 0.18)),
        (0.30, (1.00, 0.30, 0.02)),  # outer core
        (0.35, (0.50, 0.05, 0.01)),
        (0.58, (0.28, 0.03, 0.01)),  # mantle, deep red
        (0.63, (0.07, 0.045, 0.035)),
        (0.88, (0.09, 0.065, 0.05)),  # lower crust, dark rock
        (0.925, (0.30, 0.22, 0.14)),  # upper crust
        (1.00, (0.03, 0.14, 0.30)),  # ocean skin
    ]
    c.elements[0].position, c.elements[0].color = stops[0][0], (*stops[0][1], 1)
    c.elements[1].position, c.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, rgb in stops[1:-1]:
        e = c.elements.new(p); e.color = (*rgb, 1)
    L(rad.outputs[0], col.inputs["Fac"])

    # emission only in the core + molten mantle
    em = N("ShaderNodeValToRGB")
    e = em.color_ramp
    e.elements[0].position, e.elements[0].color = 0.0, (1, 1, 1, 1)
    e.elements[1].position, e.elements[1].color = 0.62, (0, 0, 0, 1)
    mid = e.elements.new(0.33); mid.color = (0.55, 0.55, 0.55, 1)
    L(rad.outputs[0], em.inputs["Fac"])
    strength = N("ShaderNodeMath"); strength.operation = "MULTIPLY"
    L(em.outputs["Color"], strength.inputs[0])
    strength.inputs[1].default_value = 3.0
    strength.name = "GlowStrength"

    bsdf = N("ShaderNodeBsdfPrincipled")
    L(col.outputs["Color"], bsdf.inputs["Base Color"])
    L(col.outputs["Color"], bsdf.inputs["Emission Color"])
    L(strength.outputs[0], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Roughness"].default_value = 0.55
    grain = N("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 60
    L(tc.outputs["Object"], grain.inputs["Vector"])
    bump = N("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
    L(grain.outputs["Fac"], bump.inputs["Height"])
    L(bump.outputs["Normal"], bsdf.inputs["Normal"])
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # pulsing core glow
    s = strength.inputs[1]
    for f, v in [(1, 3.0), (200, 3.0), (230, 4.5), (260, 3.2), (285, 4.2), (300, 3.5)]:
        s.default_value = v
        s.keyframe_insert("default_value", frame=f)
    return m


def principled(name, color, rough, metal=0.0, coat=0.0):
    m, nt, out = node_mat(name)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def slate():
    m, nt, out = node_mat("Slate")
    N = nt.nodes.new; L = nt.links.new
    tc = N("ShaderNodeTexCoord")
    n = N("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 6; n.inputs["Detail"].default_value = 14
    L(tc.outputs["Object"], n.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.018, 0.020, 0.024, 1)
    ramp.color_ramp.elements[1].color = (0.045, 0.047, 0.052, 1)
    L(n.outputs["Fac"], ramp.inputs["Fac"])
    b = N("ShaderNodeBsdfPrincipled")
    L(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    bump = N("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.3
    L(n.outputs["Fac"], bump.inputs["Height"])
    L(bump.outputs["Normal"], b.inputs["Normal"])
    L(b.outputs["BSDF"], out.inputs["Surface"])
    return m


M_SURF = planet_surface()
M_IN = planet_interior()
M_CERAMIC = principled("Ceramic", (0.92, 0.91, 0.88), 0.18, coat=0.6)
M_BRASS = principled("Brass", (0.78, 0.56, 0.24), 0.28, metal=1.0)
M_SLATE = slate()

# ---------------------------------------------------------------- planet halves
# The blade cuts along the plane y=0. The back half (y>0) stays upright and
# shows its cross-section to the camera; the front half falls towards camera.
def make_half(name, side):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=R,
                                         location=(0, 0, 0))
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(M_SURF)
    # cutter removes the other side; its material is transferred to the cut face
    bpy.ops.mesh.primitive_cube_add(size=4, location=(0, -side * 2, 0))
    cut = bpy.context.object
    cut.data.materials.append(M_IN)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.material_mode = "TRANSFER"
    mod.object = cut
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(cut)
    for p in ob.data.polygons:
        if p.material_index == 1:
            p.use_smooth = False
    ob.location = (0, 0, R)   # origin stays at the sphere centre
    return ob


back = make_half("PlanetBack", +1)
front = make_half("PlanetFront", -1)

# (frame, y offset, rotation about X in degrees)
# a hairline gap opens while the blade goes through, so the glow peeks out;
# then the front half topples towards camera (rolling on its dome) and settles.
FRONT = [(1, 0.0, 0), (80, 0.0, 0), (150, -0.02, 0), (166, -0.06, 4),
         (196, -1.10, 84), (204, -1.16, 94), (212, -1.16, 88), (220, -1.16, 90)]
BACK = [(1, 0.0, 0), (80, 0.0, 0), (150, 0.02, 0), (166, 0.04, -3),
        (190, 0.06, -12), (200, 0.06, -9), (210, 0.06, -10)]
for ob, keys in ((front, FRONT), (back, BACK)):
    for f, dy, rot in keys:
        ob.location = (0, dy, R)
        ob.rotation_euler = (math.radians(rot), 0, 0)
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)

# ---------------------------------------------------------------- blade
bpy.ops.mesh.primitive_cube_add(size=1)
blade = bpy.context.object
blade.name = "Blade"
blade.scale = (2.6, 0.012, 0.55)        # long in X, thin in Y, tall in Z
bpy.ops.object.transform_apply(scale=True)
bev = blade.modifiers.new("bev", "BEVEL"); bev.width = 0.006; bev.segments = 3
blade.data.materials.append(M_CERAMIC)
bpy.ops.object.shade_smooth()

bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=1.0, vertices=48)
handle = bpy.context.object
handle.name = "Handle"
handle.rotation_euler = (0, math.radians(90), 0)
handle.location = (1.8, 0, 0.12)
handle.data.materials.append(M_BRASS)
bpy.ops.object.shade_smooth()
handle.parent = blade

# bottom edge at local z=-0.275; enters from above, slices, lifts out
blade.rotation_euler = (0, math.radians(4), 0)
BL = [(1, 4.0), (25, 4.0), (60, 2.0 * R + 0.32), (150, 0.285), (160, 0.285),
      (182, 4.0)]
for f, z in BL:
    blade.location = (-0.35, 0, z)
    blade.keyframe_insert("location", frame=f)

# ---------------------------------------------------------------- ground
bpy.ops.mesh.primitive_plane_add(size=40)
ground = bpy.context.object
ground.data.materials.append(M_SLATE)

# ---------------------------------------------------------------- lights
def area(name, loc, energy, color, size, target=(0, 0, 0.8)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.color, d.size = energy, color, size
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = loc
    c = o.constraints.new("TRACK_TO"); c.track_axis = "TRACK_NEGATIVE_Z"
    e = bpy.data.objects.new(name + "_t", None); scene.collection.objects.link(e)
    e.location = target; c.target = e
    return o


area("Key", (-4.0, -2.5, 3.2), 420, (1.0, 0.80, 0.60), 2.0)
area("Rim", (2.5, 4.0, 2.6), 520, (0.70, 0.82, 1.0), 1.5)
area("Fill", (4.0, -4.0, 1.2), 50, (1.0, 0.95, 0.9), 4.0)

world = bpy.data.worlds.new("W"); scene.world = world
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.002, 0.002, 0.003, 1)

# ---------------------------------------------------------------- camera
cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 62
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 5.6
cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam)
scene.camera = cam
tgt = bpy.data.objects.new("CamTarget", None); scene.collection.objects.link(tgt)
tgt.location = (-0.15, -0.55, 0.85)
tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"
cam_d.dof.focus_object = tgt
# 3/4 view from the front-right so the blade is seen at an angle;
# slow, linear push-in for the whole clip
prefs = bpy.context.preferences.edit
prefs.keyframe_new_interpolation_type = "LINEAR"
for f, loc in [(1, (3.2, -9.4, 4.6)), (300, (2.7, -8.0, 3.9))]:
    cam.location = loc
    cam.keyframe_insert("location", frame=f)
prefs.keyframe_new_interpolation_type = "BEZIER"

# ---------------------------------------------------------------- render
r = scene.render
r.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
r.resolution_x = args.res
r.resolution_y = int(args.res * 16 / 9)
r.resolution_percentage = 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
r.image_settings.file_format = "PNG"
r.filepath = args.out

if args.still is not None:
    scene.frame_set(args.still)
    r.filepath = f"{args.out}still_{args.still:04d}.png"
    bpy.ops.render.render(write_still=True)
else:
    scene.frame_start, scene.frame_end = args.start, args.end
    bpy.ops.render.render(animation=True)
