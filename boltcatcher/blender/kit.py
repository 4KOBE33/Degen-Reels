# Shared toolbox: materials, shape helpers and the renderer. 1 unit = 10 cm, +X forward, +Z up.
import bpy, math, random, os, tempfile
import numpy as np
from mathutils import Vector

scene = None; parent = None; cutters = []

def reset():
    global scene, parent
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene; parent = None; cutters.clear()

def group(name, loc=(0, 0, 0), rot=(0, 0, 0), scale=1, under=None):
    """Everything built after this hangs off the new group."""
    global parent
    o = bpy.data.objects.new(name, None); scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; o.scale = (scale,) * 3
    if under: o.parent = under
    parent = o; return o

def mix(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))

# ---------- materials ----------
def metal(name, color, rough, wear=(0.55, 0.56, 0.6), wearamt=1.0, metallic=1.0, scale=5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord')
    noise = n.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = scale; noise.inputs['Detail'].default_value = 10
    fine = n.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 90
    l.new(tc.outputs['Object'], noise.inputs['Vector']); l.new(tc.outputs['Object'], fine.inputs['Vector'])
    rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = max(rough - .13, .05); rr.inputs['To Max'].default_value = rough + .17
    rr.inputs['From Min'].default_value = .3; rr.inputs['From Max'].default_value = .7
    l.new(noise.outputs[0], rr.inputs[0]); l.new(rr.outputs[0], b.inputs['Roughness'])
    # Edge wear: where a rounded normal disagrees with the real one, the paint has rubbed off.
    bev = n.new('ShaderNodeBevel'); bev.samples = 4; bev.inputs['Radius'].default_value = .035
    geo = n.new('ShaderNodeNewGeometry')
    dot = n.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    l.new(bev.outputs[0], dot.inputs[0]); l.new(geo.outputs['Normal'], dot.inputs[1])
    edge = n.new('ShaderNodeMapRange'); edge.inputs['From Min'].default_value = .995; edge.inputs['From Max'].default_value = .93
    l.new(dot.outputs['Value'], edge.inputs[0])
    brk = n.new('ShaderNodeMapRange'); brk.inputs['From Min'].default_value = .46; brk.inputs['From Max'].default_value = .6
    l.new(noise.outputs[0], brk.inputs[0])
    mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; l.new(edge.outputs[0], mul.inputs[0]); l.new(brk.outputs[0], mul.inputs[1])
    amt = n.new('ShaderNodeMath'); amt.operation = 'MULTIPLY'; amt.inputs[1].default_value = wearamt; l.new(mul.outputs[0], amt.inputs[0])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    mx.inputs[6].default_value = (*color, 1); mx.inputs[7].default_value = (*wear, 1)
    l.new(amt.outputs[0], mx.inputs[0]); l.new(mx.outputs[2], b.inputs['Base Color'])
    if metallic < 1:
        mm = n.new('ShaderNodeMapRange'); mm.inputs['To Min'].default_value = metallic
        l.new(amt.outputs[0], mm.inputs[0]); l.new(mm.outputs[0], b.inputs['Metallic'])
    else: b.inputs['Metallic'].default_value = 1
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .05; bump.inputs['Distance'].default_value = .01
    l.new(fine.outputs[0], bump.inputs['Height']); l.new(bump.outputs[0], b.inputs['Normal'])
    return m

def glow(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = strength
    return m

# ---------- shape helpers ----------
def add(name, verts, faces, mat, bevel=.03, seg=3):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); o.parent = parent
    
    if mat: me.materials.append(mat)
    bpy.context.view_layer.objects.active = o
    if bevel:
        b = o.modifiers.new('bevel', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(25)
        b.harden_normals = True
    for p in me.polygons: p.use_smooth = True
    return o

def plate(name, pts, y0, y1, mat, bevel=.03, taper=0):
    """Side-view outline (x, z) pushed out from y0 to y1. taper shrinks the outer face for a chamfered look."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0: pts = pts[::-1]
    if y1 < y0: y0, y1, flip = y1, y0, True
    else: flip = False
    n = len(pts); cx = sum(p[0] for p in pts) / n; cz = sum(p[1] for p in pts) / n
    def ring(y, t):
        out = []
        for x, z in pts:
            d = math.hypot(x - cx, z - cz) or 1
            out.append((x - (x - cx) / d * t, y, z - (z - cz) / d * t))
        return out
    a = ring(y0, taper if flip else 0); b = ring(y1, 0 if flip else taper)
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return add(name, a + b, faces, mat, bevel)

def both(name, pts, y0, y1, mat, bevel=.03, taper=0):
    return [plate(name + s, pts, k * y0, k * y1, mat, bevel, taper) for s, k in (('_L', 1), ('_R', -1))]

def tube(name, p0, p1, r, mat, sides=32, r1=None, bevel=.012, inner=0):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; q = d.to_track_quat('Z', 'Y'); r1 = r if r1 is None else r1
    V = []
    def ring(p, rad): return [tuple(p + q @ Vector((rad * math.cos(2 * math.pi * i / sides), rad * math.sin(2 * math.pi * i / sides), 0))) for i in range(sides)]
    n = sides
    V = ring(p0, r) + ring(p1, r1)
    F = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    if inner:
        V += ring(p0, inner) + ring(p1, inner)
        F += [(i + 2 * n, i + 3 * n, (i + 1) % n + 3 * n, (i + 1) % n + 2 * n) for i in range(n)]
        F += [(i, i + 2 * n, (i + 1) % n + 2 * n, (i + 1) % n) for i in range(n)]
        F += [(i + n, (i + 1) % n + n, (i + 1) % n + 3 * n, i + 3 * n) for i in range(n)]
    else: F += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    return add(name, V, F, mat, bevel, 2)

def wire(name, pts, r, mat, smooth=True):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4
    s = cu.splines.new('NURBS' if smooth else 'POLY'); s.points.add(len(pts) - 1)
    for p, c in zip(s.points, pts): p.co = (*c, 1)
    if smooth: s.use_endpoint_u = True; s.order_u = 4
    o = bpy.data.objects.new(name, cu); scene.collection.objects.link(o); o.parent = parent; cu.materials.append(mat); return o

def cut(target, pts, y0, y1):
    c = plate('cutter', pts, y0, y1, None, 0); c.hide_render = True; c.hide_viewport = False; c.display_type = 'WIRE'
    b = target.modifiers.new('cut', 'BOOLEAN'); b.object = c; b.solver = 'EXACT'
    target.modifiers.move(len(target.modifiers) - 1, 0); cutters.append(c)

def bolt(x, y, z, r, STEEL, BLACK):
    k = 1 if y > 0 else -1
    tube('Bolt', (x, y - .03 * k, z), (x, y + .025 * k, z), r, STEEL, 24, bevel=.008)
    tube('BoltHex', (x, y + .022 * k, z), (x, y + .028 * k, z), r * .5, BLACK, 6, bevel=0)


def arc(p0, p1, amp, r, mat, n=16):
    p0, p1 = Vector(p0), Vector(p1); pts = []
    for i in range(n):
        t = i / (n - 1); e = math.sin(math.pi * t) * amp
        pts.append(tuple(p0.lerp(p1, t) + Vector((random.uniform(-.3, .3) * e, random.uniform(-1, 1) * e, random.uniform(-1, 1) * e))))
    return wire('Arc', pts, r, mat, False)

def text(body, loc, size, mat, side=1):
    """Stencil lettering on the left (+Y) or right (-Y) side."""
    cu = bpy.data.curves.new('Stencil', 'FONT'); cu.body = body; cu.size = size; cu.extrude = .002; cu.materials.append(mat)
    o = bpy.data.objects.new('Stencil', cu); scene.collection.objects.link(o); o.parent = parent; o.location = loc
    o.rotation_euler = (math.pi / 2, 0, math.pi if side > 0 else 0); return o

def area(loc, target, size, energy, color, sy=None):
    L = bpy.data.lights.new('Area', 'AREA'); L.energy = energy; L.color = color; L.size = size
    if sy: L.shape = 'RECTANGLE'; L.size_y = sy
    o = bpy.data.objects.new('Area', L); o.location = loc; scene.collection.objects.link(o)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o

def point(loc, energy, color, soft=.3):
    L = bpy.data.lights.new('Point', 'POINT'); L.energy = energy; L.color = color; L.shadow_soft_size = soft
    o = bpy.data.objects.new('Point', L); o.location = loc; scene.collection.objects.link(o); return o

def world(color):
    w = bpy.data.worlds.new('W'); scene.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (*color, 1)

def camera(loc, tgt, lens, fstop=None, focus=None, roll=0):
    cam = bpy.data.cameras.new('Cam'); cam.lens = lens; cam.clip_end = 5000; cam.clip_start = .02
    o = bpy.data.objects.new('Cam', cam); scene.collection.objects.link(o); scene.camera = o
    o.location = loc; q = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y'); o.rotation_euler = q.to_euler()
    if roll: o.rotation_euler.rotate_axis('Z', math.radians(roll))
    if fstop:
        cam.dof.use_dof = True; cam.dof.focus_distance = focus or (Vector(tgt) - Vector(loc)).length - .3; cam.dof.aperture_fstop = fstop
    return o

def render(path, w=960, samples=32, bloom=1.0, fog=None, exposure=0, aspect=9 / 16):
    """fog = (color, start, distance): haze that thickens with depth."""
    for c in cutters: c.hide_render = True
    r = scene.render; r.engine = 'CYCLES'; r.resolution_x = w; r.resolution_y = int(w * aspect) // 2 * 2
    cy = scene.cycles; cy.samples = samples; cy.use_denoising = True; cy.max_bounces = 8; cy.sample_clamp_indirect = 6
    scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Medium High Contrast'; scene.view_settings.exposure = exposure
    tmp = tempfile.mkdtemp(); exr = os.path.join(tmp, 'r.exr')
    r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'; r.filepath = exr
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(exr); W, H = im.size
    px = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(H, W, 4); rgb = px[..., :3]
    if fog:
        # Depth from a quick one-sample pass with everything painted by distance.
        col, start, dist = fog
        m = bpy.data.materials.new('Depth'); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links
        cd = n.new('ShaderNodeCameraData'); em = n.new('ShaderNodeEmission'); l.new(cd.outputs['View Distance'], em.inputs['Strength']); l.new(em.outputs[0], n['Material Output'].inputs[0])
        vl = scene.view_layers[0]; vl.material_override = m; cy.samples = 4; cy.use_denoising = False; cy.max_bounces = 0
        cy.sample_clamp_direct = 0; dof = scene.camera.data.dof.use_dof; scene.camera.data.dof.use_dof = False
        lights = [o for o in scene.objects if o.type == 'LIGHT' or o.get('ghost')]   # mark see-through things like flames with o['ghost'] = 1
        for o in lights: o.hide_render = True
        exr2 = os.path.join(tmp, 'd.exr'); r.filepath = exr2; bpy.ops.render.render(write_still=True)
        for o in lights: o.hide_render = False
        vl.material_override = None; scene.camera.data.dof.use_dof = dof
        di = bpy.data.images.load(exr2); dp = np.empty(W * H * 4, np.float32); di.pixels.foreach_get(dp); dp = dp.reshape(H, W, 4)[..., 0]
        f = 1 - np.exp(-np.maximum(dp - start, 0) / dist)
        lum = rgb.max(-1); f = f * np.clip(1.15 - lum * .12, .25, 1)   # bright lights punch through the haze
        rgb[:] = rgb * (1 - f[..., None]) + np.array(col, np.float32) * f[..., None]
    pad = W // 8
    bright = np.pad(np.minimum(np.maximum(rgb - 1.0, 0), 12), ((pad, pad), (pad, pad), (0, 0)))
    fy = np.fft.fftfreq(bright.shape[0])[:, None]; fx = np.fft.rfftfreq(bright.shape[1])[None]
    F = np.fft.rfft2(bright, axes=(0, 1)); glowmap = 0
    for sig, k in ((.0025, .22), (.009, .13), (.03, .08), (.07, .035)):
        glowmap = glowmap + k * F * np.exp(-2 * (math.pi * sig * W) ** 2 * (fx ** 2 + fy ** 2))[..., None]
    rgb += bloom * np.maximum(np.fft.irfft2(glowmap, s=bright.shape[:2], axes=(0, 1))[pad:-pad, pad:-pad], 0); px[..., 3] = 1
    out = bpy.data.images.new('out', W, H, float_buffer=True); out.pixels.foreach_set(px.ravel())
    jpg = path.endswith('jpg'); r.image_settings.file_format = 'JPEG' if jpg else 'PNG'
    r.image_settings.color_mode = 'RGB'; r.image_settings.quality = 93
    if not jpg: r.image_settings.color_depth = '8'
    out.save_render(os.path.abspath(path), scene=scene)

def export(path, groups, blend=None):
    """Bakes modifiers, joins each group's parts into one mesh in meters. groups = {mesh name: predicate(object name)}."""
    if blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend), compress=True)
    dg = bpy.context.evaluated_depsgraph_get(); made = []
    for o in list(scene.objects):
        if o in cutters or o.type not in ('MESH', 'CURVE', 'FONT'): continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world)
        if o.type == 'FONT' and not me.materials: me.materials.append(o.data.materials[0])
        n = bpy.data.objects.new(o.name + '_x', me); scene.collection.objects.link(n); made.append((o.name, n))
    bpy.ops.object.select_all(action='DESELECT'); tris = 0; done = []
    for name, want in groups.items():
        g = [n for nm, n in made if want(nm) and n not in done]; done += g
        with bpy.context.temp_override(active_object=g[0], selected_editable_objects=g, selected_objects=g): bpy.ops.object.join()
        g = [g[0]]; g[0].name = name; g[0].scale = (.1, .1, .1); g[0].select_set(True); g[0].data.calc_loop_triangles(); tris += len(g[0].data.loop_triangles)
    p = os.path.abspath(path)
    if p.endswith('.fbx'): bpy.ops.export_scene.fbx(filepath=p, use_selection=True, apply_scale_options='FBX_SCALE_ALL')
    else: bpy.ops.export_scene.gltf(filepath=p, use_selection=True, export_apply=True)
    print('exported', os.path.basename(p), tris, 'triangles', os.path.getsize(p) // 1024, 'KB')
