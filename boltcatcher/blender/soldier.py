# The Rime Warden: a cold-weather line trooper for the ice planet Skarn, 1.85 m tall. 1 unit = 10 cm, faces +X.
# Hard parts are sculpted as distance fields and turned into meshes; the parka and trousers are real cloth simulations over a posed body.
#   python shot.py soldier full out.jpg     python soldier.py  (exports the model)
from kit import *
import kit, sys, hashlib, blaster
from mathutils import Matrix, Euler
from mathutils.bvhtree import BVHTree

V3 = lambda *a: np.array(a, np.float64)
CACHE = os.path.join(tempfile.gettempdir(), 'soldier_cloth'); os.makedirs(CACHE, exist_ok=True)

# ---------- distance-field toolbox ----------
def unit(v): v = np.asarray(v, float); return v / (np.linalg.norm(v) or 1)
def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def smax(a, b, k): return -smin(-a, -b, k)
def cone(p, a, b, ra, rb):
    ab = b - a; t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
def loc(p, c, R=None): return p - c if R is None else (p - c) @ R
def ell(p, c, r, R=None):
    q = loc(p, c, R); r = np.asarray(r, float); k0 = np.linalg.norm(q / r, axis=1); k1 = np.linalg.norm(q / r ** 2, axis=1) + 1e-9
    return k0 * (k0 - 1) / k1
def box(p, c, h, R=None, r=.05):
    q = np.abs(loc(p, c, R)) - (np.asarray(h, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
def cyl(p, a, b, r, k=.04):
    d = unit(b - a); q = p - a; t = q @ d; L = np.linalg.norm(b - a)
    return smax(np.linalg.norm(q - t[:, None] * d, axis=1) - r, np.abs(t - L / 2) - L / 2, k)
def frame(x, up=(0, 0, 1)):
    """Matrix whose columns are x, side, up."""
    x = unit(x); y = unit(np.cross(up, x)); return np.stack([x, y, np.cross(x, y)], 1)
def rotz(a): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
def roty(a): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rotx(a): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return np.array([[1., 0, 0], [0, c, -s], [0, s, c]])

_tab = np.random.default_rng(7).random(4096)
def vnoise(p, s, seed=0):
    q = p * s + seed * 17.31; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f); out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = _tab[((i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663 ^ (i[:, 2] + dz) * 83492791) & 4095]
                out = out + h * (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
    return out * 2 - 1
def fbm(p, s, o=3, seed=0): return sum(vnoise(p, s * 2 ** i, seed + i) / 2 ** i for i in range(o))

def nets(f, lo, hi, h):
    """Surface nets: turns a distance function into an even quad mesh, looking closely only near the surface."""
    lo, hi = np.array(lo, float), np.array(hi, float); n = np.ceil((hi - lo) / h / 4).astype(int) * 4 + 1
    def ev(pts): return np.concatenate([f(c) for c in np.array_split(pts, max(1, len(pts) // 200000))])
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    cs = [a[::4] for a in ax]; C = np.stack(np.meshgrid(*cs, indexing='ij'), -1); cd = ev(C.reshape(-1, 3)).reshape(C.shape[:3])
    near = np.abs(cd) < h * 4 * 1.75 * 1.35
    # a fine point is evaluated when any corner of its coarse cell is near
    cell = near[:-1, :-1, :-1].copy()
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): cell |= near[a:near.shape[0] - 1 + a, b:near.shape[1] - 1 + b, c:near.shape[2] - 1 + c]
    idx = [np.minimum(np.arange(n[i]) // 4, len(cs[i]) - 2) for i in range(3)]
    D = np.where(cd > 0, 9., -9.)[np.ix_(*[np.minimum((np.arange(n[i]) + 2) // 4, len(cs[i]) - 1) for i in range(3)])]
    fine = cell[np.ix_(*idx)]
    for i in range(3): # cover shared faces between cells
        g = np.zeros_like(fine); s = [slice(None)] * 3; t = [slice(None)] * 3; s[i] = slice(1, None); t[i] = slice(None, -1); g[tuple(s)] = fine[tuple(t)]; fine = fine | g
    I = np.argwhere(fine); D[fine] = ev(lo + I * h)
    S = D < 0; m = n - 1
    acc = np.zeros((*m, 3)); cnt = np.zeros(m)
    for i in range(3):
        j, k = [a for a in range(3) if a != i]
        s0 = [slice(None)] * 3; s1 = [slice(None)] * 3; s0[i] = slice(None, -1); s1[i] = slice(1, None)
        a, b = D[tuple(s0)], D[tuple(s1)]; x = S[tuple(s0)] != S[tuple(s1)]
        E = np.argwhere(x); t = a[x] / (a[x] - b[x]); P = E.astype(float); P[:, i] += t
        for dj in (0, 1):
            for dk in (0, 1):
                c = E.copy(); c[:, j] -= dj; c[:, k] -= dk
                ok = (c[:, j] >= 0) & (c[:, k] >= 0) & (c[:, j] < m[j]) & (c[:, k] < m[k]); c = c[ok]
                np.add.at(acc, tuple(c.T), P[ok]); np.add.at(cnt, tuple(c.T), 1)
    act = cnt > 0; vid = -np.ones(m, int); vid[act] = np.arange(act.sum()); verts = lo + h * acc[act] / cnt[act][:, None]
    F = []
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        s0 = [slice(None)] * 3; s1 = [slice(None)] * 3; s0[i] = slice(None, -1); s1[i] = slice(1, None)
        E = np.argwhere(S[tuple(s0)] != S[tuple(s1)]); E = E[(E[:, j] > 0) & (E[:, k] > 0) & (E[:, j] < m[j]) & (E[:, k] < m[k])]
        q = []
        for dj, dk in ((1, 1), (0, 1), (0, 0), (1, 0)):
            c = E.copy(); c[:, j] -= dj; c[:, k] -= dk; q.append(vid[tuple(c.T)])
        q = np.stack(q, 1); inside = S[tuple(E.T)]; q[~inside] = q[~inside][:, ::-1]; F.append(q)
    return verts, np.concatenate(F)

def grad(f, p, e=.012):
    T = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1.]]); g = sum(t * f(p + t * e)[:, None] for t in T) / (4 * e)
    L = np.linalg.norm(g, axis=1, keepdims=True); return g / np.maximum(L, 1e-6), np.maximum(L[:, 0], .3)

def mesh(name, verts, faces, mat, attrs=None, normals=None):
    me = bpy.data.meshes.new(name); verts = np.asarray(verts, np.float32); faces = np.asarray(faces, np.int32)
    if faces.ndim == 2:
        k = faces.shape[1]; me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel()); me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel())
        me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start', np.arange(0, faces.size, k)); me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    for a, v in (attrs or {}).items(): me.attributes.new(a, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(v, np.float32))
    if normals is not None: me.normals_split_custom_set_from_vertices(normals)
    o = bpy.data.objects.new(name, me); kit.scene.collection.objects.link(o); o.parent = kit.parent
    if mat: me.materials.append(mat)
    return o

def sculpt(name, f, lo, hi, h, mat, e=.05):
    """Distance function -> mesh, with 'edge' (convex, wears first) and 'cav' (crevice, holds dirt) stored on the points."""
    v, q = nets(f, lo, hi, h)
    for _ in range(3): g, L = grad(f, v); v = v - g * np.clip(f(v) / L, -h, h)[:, None] * .9
    g, L = grad(f, v); edge = np.clip(1 + f(v - g * e) / e / np.minimum(L, 1), 0, 1); cav = np.clip(1 - f(v + g * e * 1.6) / (e * 1.6) / np.minimum(L, 1), 0, 1)
    return mesh(name, v, q, mat, {'edge': edge, 'cav': cav}, g)

def curvature(v, q, it=3):
    """Convex / hollow amount of any mesh, for cloth."""
    e = np.concatenate([q[:, [i, (i + 1) % q.shape[1]]] for i in range(q.shape[1])]); e = np.concatenate([e, e[:, ::-1]]); n = np.bincount(e[:, 0], minlength=len(v))[:, None] + 1e-6
    nor = np.zeros_like(v); fn = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, -1]] - v[q[:, 1]])
    for i in range(q.shape[1]): np.add.at(nor, q[:, i], fn)
    nor /= np.linalg.norm(nor, axis=1, keepdims=True) + 1e-9; s = v.copy()
    for _ in range(it): a = np.zeros_like(v); np.add.at(a, e[:, 0], s[e[:, 1]]); s = a / n
    c = ((v - s) * nor).sum(1); return c, nor

# ---------- cloth ----------
def cloth(name, f, lo, hi, h, keep, seams, pins, mat, body, grow=.12, tight=.0, frames=26, pressure=0, thick=.05, stiff=(18, .4), extra=None, sub=1, wind=None, gravity=1, press=None):
    """Cuts a garment out of a distance field, gives it more cloth than it needs, and lets it fall and crumple on the body."""
    v, q = nets(f, lo, hi, h); g, L = grad(f, v); v = v - g * (f(v) / L)[:, None]
    ok = keep(v) > 0; q = q[ok[q].any(1)]; lab = np.arange(len(v))   # keep one piece: loose scraps would just drop to the ground
    while True:
        a = lab.copy(); m_ = lab[q].min(1)
        for i in range(4): np.minimum.at(lab, q[:, i], m_)
        if (a == lab).all(): break
    ids, n = np.unique(lab[q[:, 0]], return_counts=True); q = q[lab[q[:, 0]] == ids[n.argmax()]]; used = np.unique(q); m = -np.ones(len(v), int); m[used] = np.arange(len(used)); v, q = v[used], m[q]
    # pull the ragged cut edge onto the pattern line
    e = np.sort(np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)]), 1); ue, n = np.unique(e, axis=0, return_counts=True); rim = np.unique(ue[n == 1])
    rim = np.unique(np.concatenate([rim, np.nonzero(keep(v) < 0)[0]]))
    for _ in range(4):
        p = v[rim]; k = keep(p); gk = np.stack([(keep(p + d) - keep(p - d)) / .04 for d in np.eye(3) * .02], 1); step = gk * (k / np.maximum((gk ** 2).sum(1), .2))[:, None]
        p = p - np.clip(step, -h * .7, h * .7); g, L = grad(f, p); v[rim] = p - g * (f(p) / L)[:, None]
    sw = np.clip(seams(v), 0, 1); pw = np.clip(pins(v), 0, 1); rest = v.copy(); ew = np.clip(press(v), 0, 1) if press else np.ones(len(v))
    key = hashlib.md5(v.tobytes() + sw.tobytes() + pw.tobytes() + ew.tobytes() + repr((grow, tight, frames, pressure, stiff, wind, gravity, body)).encode()).hexdigest(); fn = os.path.join(CACHE, key + '.npy')
    if os.path.exists(fn): v = np.load(fn)
    else:
        sc = kit.scene; par = kit.parent; kit.parent = None
        bv, bq = nets(lambda p: f(p) + body, lo, hi, .16); B = mesh('SimBody', bv, bq, None); B.modifiers.new('c', 'COLLISION'); B.collision.thickness_outer = .03; B.collision.cloth_friction = 12
        o = mesh('Sim', v, q, None); kit.parent = par
        for nm, w in (('seam', sw), ('pin', pw), ('press', ew)):
            vg = o.vertex_groups.new(name=nm)
            for lv in range(1, 11):
                ids = np.nonzero(np.round(w * 10) == lv)[0]
                if len(ids): vg.add(ids.tolist(), lv / 10, 'REPLACE')
        W = None
        if wind: bpy.ops.object.effector_add(type='WIND', rotation=Vector(wind[:3]).to_track_quat('Z', 'Y').to_euler()); W = bpy.context.active_object; W.field.strength = wind[3]; W.field.noise = 2
        c = o.modifiers.new('c', 'CLOTH'); s = c.settings; s.quality = 7; s.mass = .25; s.tension_stiffness = s.compression_stiffness = stiff[0]; s.shear_stiffness = stiff[0] * .5; s.bending_stiffness = stiff[1]; s.air_damping = 2
        s.vertex_group_shrink = 'seam'; s.shrink_min = -grow; s.shrink_max = tight; s.vertex_group_mass = 'pin'; s.pin_stiffness = 5; s.effector_weights.gravity = gravity
        if pressure: s.use_pressure = True; s.uniform_pressure_force = pressure; s.vertex_group_pressure = 'press'
        c.collision_settings.distance_min = .03; c.collision_settings.use_self_collision = True; c.collision_settings.self_distance_min = .03; c.collision_settings.collision_quality = 2
        sc.frame_start = 1; sc.frame_end = frames; c.point_cache.frame_end = frames
        for i in range(1, frames + 1): sc.frame_set(i)
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); a = np.empty(len(v) * 3, np.float32); ev.data.vertices.foreach_get('co', a); v = a.reshape(-1, 3).astype(float); np.save(fn, v)
        for x in (o, B, W):
            if x: bpy.data.objects.remove(x)
        sc.frame_set(1)
    if extra: v = extra(v, rest, q)
    c, nor = curvature(v, q); o = mesh(name, v, q, mat, {'edge': np.clip(c * 14, 0, 1), 'cav': np.clip(-c * 14, 0, 1), 'seam': sw})
    s = o.modifiers.new('thick', 'SOLIDIFY'); s.thickness = thick; s.offset = -1
    if sub: s = o.modifiers.new('sub', 'SUBSURF'); s.levels = s.render_levels = sub
    return o

# ---------- materials ----------
class Sh:
    """Short-hand for wiring shader nodes."""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.n = s.m.node_tree.nodes; s.l = s.m.node_tree.links; s.b = s.n['Principled BSDF']; s.tc = s.n.new('ShaderNodeTexCoord').outputs['Object']
    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.l.new(v, sock)
        else: sock.default_value = v
    def M(s, op, a, b=0., c=None):
        n = s.n.new('ShaderNodeMath'); n.operation = op; s.put(n.inputs[0], a); s.put(n.inputs[1], b)
        if c is not None: s.put(n.inputs[2], c)
        return n.outputs[0]
    def noise(s, scale, detail=4, stretch=None, rough=.55):
        n = s.n.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough; v = s.tc
        if stretch: mp = s.n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; mp.inputs['Rotation'].default_value = (.4, .7, .3); s.l.new(v, mp.inputs[0]); v = mp.outputs[0]
        s.l.new(v, n.inputs['Vector']); return n.outputs[0]
    def attr(s, k): n = s.n.new('ShaderNodeAttribute'); n.attribute_name = k; return n.outputs['Fac']
    def ramp(s, v, a, b, lo=0., hi=1.): n = s.n.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; s.put(n.inputs[0], v); n.inputs[1].default_value = a; n.inputs[2].default_value = b; n.inputs[3].default_value = lo; n.inputs[4].default_value = hi; return n.outputs[0]
    def mix(s, f, a, b):
        n = s.n.new('ShaderNodeMix'); n.data_type = 'RGBA'; s.put(n.inputs[0], f)
        for i, c in ((6, a), (7, b)): s.put(n.inputs[i], c if isinstance(c, bpy.types.NodeSocket) else (*c, 1))
        return n.outputs[2]
    def up(s): n = s.n.new('ShaderNodeNewGeometry'); x = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(n.outputs['Normal'], x.inputs[0]); return x.outputs[2]
    def bump(s, h, strength, dist, base=None):
        n = s.n.new('ShaderNodeBump'); n.inputs['Strength'].default_value = strength; n.inputs['Distance'].default_value = dist; s.l.new(h, n.inputs['Height'])
        if base: s.l.new(base, n.inputs['Normal'])
        return n.outputs[0]
    def frost(s, col, rough, metal, amt, med):
        """Rime that settles on upward faces and catches in the hollows."""
        f = s.M('ADD', s.M('MULTIPLY', s.up(), .55), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), 1.5)); f = s.M('ADD', f, s.M('MULTIPLY', s.attr('cav'), .35)); f = s.ramp(f, .62 - amt * .45, .92 - amt * .45, 0, min(1, .55 + amt * .4))
        return s.mix(f, col, (.70, .76, .84)), s.M('ADD', s.M('MULTIPLY', s.M('SUBTRACT', 1., f), rough), s.M('MULTIPLY', f, .85)), s.M('MULTIPLY', s.M('SUBTRACT', 1., f), metal), f

def paint(name, color, rough=.5, chip=1.0, metallic=.0, base=(.30, .29, .28), primer=(.035, .028, .024), frost=.3, dirt=.8):
    """Sprayed armor: sun-faded paint, chipped through primer to bare metal on the edges, scratched, streaked with soot and rust, dusted with rime."""
    s = Sh(name); med = s.noise(2.6, 9, rough=.62); big = s.noise(.7, 4); chipn = s.noise(9, 10, rough=.68); fine = s.noise(38, 5, rough=.7)
    scr = s.M('MAXIMUM', s.noise(2.4, 3, (1, 26, 1.6)), s.noise(2.1, 3, (22, 1.3, 2))); streak = s.noise(1.6, 6, (3.4, 3.4, .28), .6); edge = s.M('MULTIPLY', s.attr('edge'), s.ramp(s.noise(1.9, 5), .42, .60, .25, 1.15))
    e = s.M('ADD', s.M('MULTIPLY', edge, 2.3 * chip), s.M('MULTIPLY', s.M('SUBTRACT', chipn, .5), 1.7 * min(1, chip))); e = s.M('ADD', e, s.M('MULTIPLY', s.M('SUBTRACT', med, .5), 1.0 * min(1, chip)))
    s2 = s.M('MULTIPLY', s.ramp(scr, .675, .70), s.ramp(med, .44, .56, 0, min(1, chip))); kn = s.M('MULTIPLY', s.ramp(s.noise(5.5, 6, rough=.6), .66, .69), min(1, chip)); e = s.M('MAXIMUM', e, s.M('MULTIPLY', kn, .60)); w1 = s.ramp(e, .47, .50); w2 = s.M('MAXIMUM', s.ramp(e, .555, .585), s.M('MULTIPLY', s2, .55))
    c = s.mix(s.ramp(big, .35, .7), color, mix(color, (.30, .31, .33), .20)); c = s.mix(s.ramp(med, .40, .60, 0, .6), c, mix(color, (0, 0, 0), .65)); c = s.mix(s.ramp(fine, .56, .72, 0, .35), c, mix(color, (.5, .5, .5), .3)); c = s.mix(s.M('MULTIPLY', s.ramp(edge, .14, .34), .22), c, mix(color, (.6, .6, .6), .35))
    c = s.mix(w1, c, primer); c = s.mix(w2, c, base)
    halo = s.M('MULTIPLY', s.ramp(e, .36, .47), s.ramp(big, .42, .6, 0, .45)); c = s.mix(s.M('MULTIPLY', halo, s.M('SUBTRACT', 1., w1)), c, (.11, .040, .014))
    d = s.M('ADD', s.M('MULTIPLY', s.attr('cav'), 1.5), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .9)); d = s.M('MULTIPLY', s.ramp(d, .10, .55), dirt); st = s.M('MULTIPLY', s.ramp(streak, .50, .62), .75 * dirt); d = s.M('MAXIMUM', d, st); c = s.mix(d, c, (.016, .013, .011))
    r = s.M('ADD', s.ramp(med, .3, .7, rough - .14, rough + .16), s.M('MULTIPLY', d, .3)); r = s.M('ADD', r, s.M('MULTIPLY', s.M('SUBTRACT', fine, .5), .3)); mt = s.M('MAXIMUM', s.M('MULTIPLY', w2, .95), metallic); mt = s.M('MULTIPLY', mt, s.M('SUBTRACT', 1., d))
    c, r, mt, f = s.frost(c, r, mt, frost, s.noise(3.4, 10, rough=.7)); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.put(s.b.inputs['Metallic'], mt)
    h = s.M('SUBTRACT', s.M('MULTIPLY', fine, .22), s.M('ADD', s.M('MULTIPLY', w1, .7), s.M('MULTIPLY', s2, .5))); h = s.M('ADD', h, s.M('MULTIPLY', f, 1.0)); h = s.M('ADD', h, s.M('MULTIPLY', s.noise(1.6, 9, rough=.7), 1.6)); s.put(s.b.inputs['Normal'], s.bump(h, .6, .018)); return s.m

def fabric(name, color, worn, grain=85, frost=.14, sheen=.12, rough=.95, coarse=1.0, dirt=(.03, .026, .022)):
    s = Sh(name); med = s.noise(2.6, 8, rough=.6); big = s.noise(.7, 3); vor = s.n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = grain; s.l.new(s.tc, vor.inputs['Vector']); g = vor.outputs['Distance']
    c = s.mix(s.ramp(big, .3, .7), color, mix(color, dirt, .5)); w = s.ramp(s.M('ADD', s.attr('edge'), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .7)), .22, .95, 0, .7); c = s.mix(w, c, worn)
    c = s.mix(s.ramp(s.M('ADD', s.attr('cav'), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .25)), .1, .8, 0, .85), c, mix(color, (0, 0, 0), .75)); c = s.mix(s.ramp(g, .1, .6, .35, 0), c, mix(color, (0, 0, 0), .8))
    c, r, mt, f = s.frost(c, rough, 0., frost, med); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.b.inputs['Sheen Weight'].default_value = sheen; s.b.inputs['Sheen Roughness'].default_value = .4; s.b.inputs['Specular IOR Level'].default_value = .04
    h = s.M('ADD', s.M('MULTIPLY', g, -.5 * coarse), s.M('MULTIPLY', s.noise(5, 6, rough=.6), .8)); s.put(s.b.inputs['Normal'], s.bump(h, .55, .025)); return s.m

def slitmat():
    s = Sh('SlitAmber'); x = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(s.tc, x.inputs[0]); z = x.outputs[2]; g = s.M('MULTIPLY', s.ramp(z, -.55, .05), s.ramp(z, .75, .2)); s.b.inputs['Base Color'].default_value = (.02, .006, .001, 1)
    s.put(s.b.inputs['Emission Color'], s.mix(g, (1, .16, .012), (1, .42, .07))); s.put(s.b.inputs['Emission Strength'], s.M('ADD', s.M('MULTIPLY', g, 5.), .5)); s.b.inputs['Coat Weight'].default_value = 1; s.b.inputs['Roughness'].default_value = .1; return s.m

def snowmat(name='PackedSnow', color=(.80, .85, .91)):
    s = Sh(name); s.b.inputs['Base Color'].default_value = (*color, 1); s.b.inputs['Roughness'].default_value = .8; s.b.inputs['Subsurface Weight'].default_value = .35; s.b.inputs['Subsurface Radius'].default_value = (.25, .4, .6); s.b.inputs['Subsurface Scale'].default_value = .35
    h = s.M('ADD', s.noise(9, 8, rough=.7), s.M('MULTIPLY', s.noise(45, 3), .4)); s.put(s.b.inputs['Normal'], s.bump(h, .8, .05)); return s.m

def furmat(name, root, tip):
    s = Sh(name); ci = s.n.new('ShaderNodeHairInfo'); f = s.ramp(ci.outputs['Intercept'], .15, 1.); rn = ci.outputs['Random']
    c = s.mix(f, root, tip); c = s.mix(s.M('MULTIPLY', rn, .6), c, mix(root, (0, 0, 0), .4)); c = s.mix(s.M('MULTIPLY', s.ramp(ci.outputs['Intercept'], .72, 1.), s.ramp(s.noise(1.5, 4), .42, .6)), c, (.75, .8, .87))
    h = s.n.new('ShaderNodeBsdfHairPrincipled'); h.inputs['Roughness'].default_value = .45; h.inputs['Radial Roughness'].default_value = .6; s.l.new(c, h.inputs['Color']); s.l.new(h.outputs[0], s.n['Material Output'].inputs[0]); return s.m

# ---------- pieces that lie on the body ----------
def poly(u, v, pts, r=0.):
    """Signed distance to a 2D outline, optionally with rounded corners."""
    p = np.stack([u, v], 1); d = np.full(len(p), 1e9); s = np.ones(len(p)); P = np.array(pts, float)
    if r: c = P.mean(0); P = c + (P - c) * (1 - r / np.linalg.norm(P - c, axis=1))[:, None]
    for i in range(len(P)):
        a, b = P[i], P[i - 1]; e = b - a; w = p - a; t = np.clip(w @ e / (e @ e), 0, 1); d = np.minimum(d, ((w - t[:, None] * e) ** 2).sum(1))
        c1 = p[:, 1] >= a[1]; c2 = p[:, 1] < b[1]; c3 = e[0] * w[:, 1] > e[1] * w[:, 0]; s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d) - r
def ss(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def groove(d, line, w=.02, dep=.045): return smax(d, -np.maximum(np.abs(line) - max(w, .032), -(d + dep)), .015)
def hole(d, r, dep): return smax(d, -smax(r, -(d + dep), .02), .025)

covers = []
class Rig:
    """A posed frame: parts are designed upright in local space, then carried to where the body part is."""
    def __init__(s, name, R, t, root): s.name, s.R, s.t, s.root = name, np.asarray(R, float), np.asarray(t, float), root
    def W(s, q): return q @ s.R.T + s.t
    def L(s, p): return (np.asarray(p, float) - s.t) @ s.R
    def on(s): e = Matrix(s.R.tolist()).to_euler(); return group(s.name, tuple(s.t), [math.degrees(a) for a in e], under=s.root)
    def shell(s, name, body, region, off, th, mat, lo, hi, h=.045, rnd=.05, rim=.03, detail=None, cover=True):
        h *= .78; rnd *= .6
        """An armor plate: a slice of the space just outside the body, trimmed to an outline."""
        def f(q):
            d = body(s.W(q)) - off - .016 * fbm(q + off * 40, .9, 2); r = region(q) - .008 * vnoise(q, 5, 9); t = th / 2 + rim * ss(r, -.17, -.10) if rim else th / 2
            x = smax(np.abs(d + (th / 2 - t) * 0) - t, r, rnd); return detail(q, d - t, x) if detail else x
        if cover: covers.append((lambda p: region(s.L(p)), off - th / 2 - rim))
        return sculpt(name, f, lo, hi, h, mat)

def tuck(f):
    """Cloth under a plate is pressed flat instead of poking through."""
    def g(v, rest, q):
        for reg, inner in covers:
            r = reg(v); w = ss(-r, -.12, .12); ex = np.maximum(f(v) - inner + .05, 0) * w; i = ex > 1e-4
            if i.any(): n, L = grad(f, v[i]); v[i] -= n * (ex[i] / L)[:, None]
        return v
    return g

def sweep(name, pts, prof, mat, sides=20, n=None, closed=False, start=None):
    """Runs a round section along a smooth path; prof(t, length) gives the radius."""
    P = np.array(pts, float); k = len(P); t = np.linspace(0, k - 1, max(80, k * 30)); i = np.clip(t.astype(int), 0, k - 2); u = (t - i)[:, None]; g = lambda j: P[np.clip(j, 0, k - 1)]
    a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2); C = .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; n = n or max(8, int(L[-1] / .04)); s = np.linspace(0, L[-1], n); C = np.stack([np.interp(s, L, C[:, j]) for j in range(3)], 1)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); N = np.cross(T[0], [0.3, .5, .8]); N /= np.linalg.norm(N); V = []
    for j in range(n):
        N = N - T[j] * (N @ T[j]); N /= np.linalg.norm(N); B = np.cross(T[j], N); r = prof(s[j] / L[-1], s[j])
        for m in range(sides): A = 2 * math.pi * m / sides; V.append(C[j] + r * (math.cos(A) * N + math.sin(A) * B))
    F = [(j * sides + m, j * sides + (m + 1) % sides, (j + 1) * sides + (m + 1) % sides, (j + 1) * sides + m) for j in range(n - 1) for m in range(sides)]
    V, F = np.array(V), np.array(F); return mesh(name, V, F, mat, {'edge': np.zeros(len(V)), 'cav': np.zeros(len(V))})
def hose(name, pts, r, mat, pitch=.105):
    def pr(t, s): x = s / pitch % 1; return r * (1 + .17 * (math.sin(math.pi * min(1, x / .62)) if x < .62 else -.25))
    L = sum(np.linalg.norm(np.subtract(a, b)) for a, b in zip(pts, pts[1:])); return sweep(name, pts, pr, mat, 20, int(L / pitch * 9))

def strap(name, pts, width, thick, mat, bvh=None, lift=.02, closed=False, stitch=None, smooth=8):
    """Flat webbing pulled over whatever is underneath."""
    P = np.array(pts, float); k = len(P); m = max(24, k * 14)
    if closed: t = np.arange(m) / m * k; i = t.astype(int); g = lambda j: P[j % k]
    else: t = np.linspace(0, k - 1, m); i = np.clip(t.astype(int), 0, k - 2); g = lambda j: P[np.clip(j, 0, k - 1)]
    u = (t - i)[:, None]; a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2); C = .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3); N = np.zeros_like(C)
    def fair(X, n):
        for _ in range(n):
            Y = X.copy()
            if closed: Y = (np.roll(X, 1, 0) + X * 2 + np.roll(X, -1, 0)) / 4
            else: Y[1:-1] = (X[:-2] + 2 * X[1:-1] + X[2:]) / 4
            X = Y
        return X
    def tang(): return (np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else np.gradient(C, axis=0)
    ctr = C.mean(0)
    for rep in range(2):
        for j in range(m):
            if bvh:
                hit = bvh.find_nearest(Vector(C[j])); C[j] = hit[0]; n = np.array(hit[1])
                N[j] = n
            else: N[j] = C[j] - ctr
        N = fair(N, 6); N /= np.linalg.norm(N, axis=1, keepdims=True); base = C.copy(); C = fair(C, smooth)
        C = C + N * np.maximum(((base - C) * N).sum(1), -.02)[:, None]
    C = fair(C, 3) + N * lift; T = tang(); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(N, T); B /= np.linalg.norm(B, axis=1, keepdims=True); N = np.cross(T, B)
    w, h = width / 2, thick; sec = [(-w, 0), (-w, h * .7), (-w * .88, h), (-w * .5, h * .92), (0, h * .92), (w * .5, h * .92), (w * .88, h), (w, h * .7), (w, 0)]; K = len(sec)
    V = np.stack([C + B * x + N * y for x, y in sec], 1).reshape(-1, 3); F = []
    for j in range(m if closed else m - 1):
        j2 = (j + 1) % m
        for s in range(K): F.append((j * K + s, j2 * K + s, j2 * K + (s + 1) % K, j * K + (s + 1) % K))
    e = np.tile([.8, .9, .5, 0, 0, 0, .5, .9, .8], m); F = np.array(F); n0 = np.cross(V[F[0, 2]] - V[F[0, 0]], V[F[0, 3]] - V[F[0, 1]])
    return mesh(name, V, F, mat, {'edge': e * .6, 'cav': np.tile([.8, 0, 0, .1, .1, .1, 0, 0, .8], m)})

def bvh_of(objs):
    V, F = [], []; n = 0
    for o in objs:
        me = o.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', a); mw = np.array(o.matrix_basis); a = a.reshape(-1, 3)
        V += a.tolist(); F += [[i + n for i in p.vertices] for p in me.polygons]; n += len(a)
    return BVHTree.FromPolygons(V, F)

def fur(name, roots, dirs, length, mat, seed=0, pts=7, r=.011, droop=.35, clump=.5):
    """Real hair strands: they leave along dirs, droop, and gather into damp clumps."""
    rng = np.random.default_rng(seed); n = len(roots); roots = np.asarray(roots); d = np.asarray(dirs) + rng.normal(0, .22, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); L = length * rng.uniform(.55, 1.15, n)
    t = np.linspace(0, 1, pts); X = roots[:, None] + d[:, None] * (L[:, None] * t)[..., None]; X[..., 2] -= droop * L[:, None] * t ** 2
    X += (np.stack([vnoise(roots, 2.2, 30 + i) for i in range(3)], 1)[:, None] * (t ** 1.5)[None, :, None]) * length * .45
    g = roots[rng.integers(0, n, n // 22)]; near = np.empty(n, int)
    for c in np.array_split(np.arange(n), max(1, n // 1500)): near[c] = ((roots[c, None] - g[None]) ** 2).sum(-1).argmin(1)
    tip = np.zeros((len(g), 3)); cnt = np.bincount(near, minlength=len(g))[:, None] + 1e-6; np.add.at(tip, near, X[:, -1]); tip /= cnt; base = np.zeros((len(g), 3)); np.add.at(base, near, roots); base /= cnt
    line = base[near][:, None] + (tip - base)[near][:, None] * t[None, :, None]; X += (line - X) * (clump * t ** 1.3)[None, :, None]; X += rng.normal(0, .012, X.shape) * t[None, :, None]
    hc = bpy.data.hair_curves.new(name); hc.add_curves([pts] * n); hc.points.foreach_set('position', X.astype(np.float32).ravel()); hc.points.foreach_set('radius', np.tile(r * (1 - .85 * t), n).astype(np.float32)); hc.materials.append(mat)
    o = bpy.data.objects.new(name, hc); kit.scene.collection.objects.link(o); o.parent = kit.parent
    # tufts for the game model, where strands do not travel
    k = rng.choice(n, min(n, max(60, n // 14)), False); C = X[k][:, [0, 3, 6]]; w = np.cross(d[k], rng.normal(0, 1, (len(k), 3))); w /= np.linalg.norm(w, axis=1, keepdims=True); w *= length * .10
    V = np.stack([C[:, 0] - w, C[:, 0] + w, C[:, 1] + w * .8, C[:, 1] - w * .8, C[:, 2]], 1).reshape(-1, 3); b = np.arange(len(k))[:, None] * 5; F = np.concatenate([b + [0, 1, 2], b + [0, 2, 3], b + [3, 2, 4]])
    tm = mesh(name + '_Tufts', V, F, MAT['furcard']); tm.hide_render = True; return o
MAT = {}

# ---------- posing ----------
def bend(a, c, la, lb, pole):
    """Two-bone joint: where the elbow or knee goes."""
    d = c - a; D = np.linalg.norm(d)
    if D > (la + lb) * .998: print('  reach is short by %.2f' % (D - la - lb)); D = (la + lb) * .998
    x = unit(d); t = (la * la + D * D - lb * lb) / (2 * D); h = math.sqrt(max(la * la - t * t, 0)); y = unit(pole - x * (pole @ x)); return a + x * t + y * h

POSES = {   # chest yaw/lean, head yaw/pitch/roll, gun origin + direction (yaw, pitch, roll), ankles and foot yaw
    'ready': dict(hip=(0, 0, 9.45), yaw=-16, lean=6, pel=-10, head=(-2, 5, 0), hoff=(0, 0, 0), gun=((3.38, .22, 11.95), 58, -32, 14), foot=(((1.55, 1.25, .95), 12), ((-1.15, -1.45, .95), -34)), elbow=((-.35, 1, -.75), (-.45, -1, -.35))),
    'aim': dict(hip=(0, 0, 9.05), yaw=-38, lean=13, pel=-26, head=(3, 8, -13), hoff=(.55, .15, -.12), gun=((4.35, -1.0, 14.95), 0, 0, 0), foot=(((2.35, 1.0, .95), 4), ((-2.05, -1.55, .95), -48)), elbow=((.1, .75, -1), (-.3, -1, -.55))),
}
LA, LF, LT, LS = 3.0, 2.75, 4.45, 4.25   # upper arm, forearm, thigh, shin

def build(pose='ready', gun=True, HEAT=0, fire=0, hair=1.0, **place):
    root = group('Soldier', **place); kit.parent = root; covers.clear(); Z0 = np.zeros(3); I3 = np.eye(3); q_ = POSES[pose]
    # ---- palette ----
    SLATE = paint('SlatePaint', (.050, .062, .074), .50); RUST = paint('RustRed', (.215, .034, .016), .52, chip=1.15); IRON = paint('OldIron', (.075, .072, .070), .42, metallic=.85, base=(.42, .40, .38), frost=.12)
    BRASS = paint('SoldierBrass', (.36, .22, .075), .38, metallic=.9, base=(.75, .55, .26), frost=.05); RUBBER = paint('Rubber', (.018, .018, .019), .62, chip=0, frost=.22); BONE = paint('BonePaint', (.52, .49, .42), .6, chip=1.3, frost=.1)
    PARKA = fabric('ParkaCloth', (.046, .055, .064), (.17, .185, .20)); PANTS = fabric('SnowPants', (.060, .057, .052), (.16, .15, .135)); CANVAS = fabric('Canvas', (.135, .105, .070), (.30, .25, .18), 80); WEB = fabric('Webbing', (.062, .055, .042), (.20, .17, .125), 46, sheen=.1)
    LEATH = paint('OldLeather', (.060, .030, .017), .55, chip=.9, base=(.20, .12, .07), primer=(.11, .06, .035), frost=.15); LEATH.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0
    for l in list(LEATH.node_tree.links):
        if l.to_socket.name == 'Metallic': LEATH.node_tree.links.remove(l)
    WRAP = fabric('WrapCloth', (.17, .15, .125), (.36, .33, .28), 85, frost=.32); TORN = fabric('TornCloth', (.16, .032, .020), (.30, .10, .065), 85, frost=.3)
    BLACK = metal('Void', (.004, .004, .004), .8, wearamt=0, metallic=0); GLASS = metal('SensorGlass', (.015, .03, .05), .05, wearamt=0, metallic=0); GB = GLASS.node_tree.nodes['Principled BSDF'].inputs; GB['Coat Weight'].default_value = 1; GB['Thin Film Thickness'].default_value = 420; GB['Thin Film IOR'].default_value = 1.9; GB['Specular IOR Level'].default_value = .8
    AMBER = slitmat(); CLEAR = metal('ClearLens', (.75, .85, .95), .02, wearamt=0, metallic=0); CB = CLEAR.node_tree.nodes['Principled BSDF'].inputs; CB['Transmission Weight'].default_value = 1; CB['Coat Weight'].default_value = 1; CB['Coat Tint'].default_value = (.6, .7, 1, 1); CB['Thin Film Thickness'].default_value = 380; CB['Thin Film IOR'].default_value = 1.8; HEATG = glow('HeaterGlow', (1, .22, .03), 3.4); LED = glow('PackLight', (1, .16, .03), 9); SNOW = snowmat(); ICE = metal('IcicleIce', (.75, .86, .95), .12, wearamt=0, metallic=0); ICE.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = .85
    FUR = furmat('RuffFur', (.050, .036, .026), (.34, .27, .20)); MAT['furcard'] = fabric('FurCard', (.10, .075, .055), (.34, .27, .20))

    # ---- skeleton ----
    hipc = V3(*q_['hip']); P0 = V3(0, 0, 9.9); RT = rotz(q_['yaw']) @ roty(q_['lean']); RP = rotz(q_['pel'])
    torso = Rig('Torso', RT, hipc - RT @ P0, root); pel = Rig('Pelvis', RP, hipc - RP @ P0, root)
    neck = V3(.12, 0, 15.6); hy, hp, hr = q_['head']; RH = rotz(hy) @ roty(hp) @ rotx(hr); hc = V3(.30, 0, 17.05); head = Rig('Helmet', RH, torso.W(neck) + RH @ (hc - neck) + V3(*q_['hoff']), root)
    go, gy, gp, gr = q_['gun']; RG = frame((math.cos(math.radians(gp)) * math.cos(math.radians(gy)), math.cos(math.radians(gp)) * math.sin(math.radians(gy)), math.sin(math.radians(gp)))) @ rotx(gr); gunr = Rig('GunFrame', RG, go, root)
    SH, EL, WR, HP, KN, AN = {}, {}, {}, {}, {}, {}
    for s, k, wl in (('L', 1, (1.62, .50, -.52)), ('R', -1, (-1.62, -.42, -.62))):
        SH[s] = torso.W(V3(0, 1.88 * k, 14.7)); WR[s] = gunr.W(V3(*wl)); EL[s] = bend(SH[s], WR[s], LA, LF, V3(*q_['elbow'][0 if k > 0 else 1]))
        (a, fy) = q_['foot'][0 if k > 0 else 1]; AN[s] = V3(*a); HP[s] = pel.W(V3(0, .92 * k, 9.75)); KN[s] = bend(HP[s], AN[s], LT, LS, rotz(fy) @ V3(1, .05 * k, 0))

    # ---- body fields ----
    def fTorso(p):
        q = torso.L(p); d = smin(ell(q, V3(.02, 0, 13.35), (1.42, 1.98, 2.15)), ell(q, V3(.08, 0, 11.4), (1.40, 1.66, 1.7)), .8)
        d = smin(d, cone(q, V3(0, .3, 15.15), V3(0, 1.75, 14.75), .72, .86), .6); d = smin(d, cone(q, V3(0, -.3, 15.15), V3(0, -1.75, 14.75), .72, .86), .6)
        for s in 'LR': d = smin(d, cone(p, SH[s], SH[s] + unit(EL[s] - SH[s]) * .9, .95, .92), .4)
        for s in 'LR': d = smin(d, cone(p, HP[s] + V3(0, 0, .2), HP[s] + (KN[s] - HP[s]) * .8, 1.32, 1.42), 1.3)
        return smin(d, ell(pel.L(p), V3(-.05, 0, 9.9), (1.42, 1.75, 1.7)), .8)
    def fArm(s): return lambda p: smin(cone(p, SH[s], EL[s], .92, .74), cone(p, EL[s], WR[s], .76, .55), .45)
    def fLeg(s): return lambda p: smin(cone(p, HP[s], KN[s], 1.12, .92), cone(p, KN[s], AN[s] + V3(0, 0, .6), .90, .78), .5)
    def along(p, a, b, c):
        ab = b - a; bc = c - b; return np.where(np.linalg.norm(p - (a + b) / 2, axis=1) * 1 + 0 < -1, 0, np.where((p - b) @ unit(unit(ab) + unit(bc)) < 0, (p - a) @ unit(ab), np.linalg.norm(ab) + (p - b) @ unit(bc)))
    # limb frames: origin at the lower joint, z up the bone, x facing out over the joint
    def limb(name, top, low, fwd): z = unit(top - low); y = unit(np.cross(z, fwd)); return Rig(name, np.stack([np.cross(y, z), y, z], 1), low, root)
    UA = {s: limb('UpperArm' + s, SH[s], EL[s], RT @ V3(.25, 1 if s == 'L' else -1, .1)) for s in 'LR'}
    FA = {s: limb('Forearm' + s, EL[s], WR[s], EL[s] - (SH[s] + WR[s]) / 2) for s in 'LR'}
    TH = {s: limb('Thigh' + s, HP[s], KN[s], rotz(q_['foot'][0 if s == 'L' else 1][1]) @ V3(1, 0, 0)) for s in 'LR'}
    SN = {s: limb('Shin' + s, KN[s], AN[s], rotz(q_['foot'][0 if s == 'L' else 1][1]) @ V3(1, 0, 0)) for s in 'LR'}
    FT = {s: Rig('Foot' + s, rotz(q_['foot'][0 if s == 'L' else 1][1]), AN[s], root) for s in 'LR'}

    armour(locals()); clothes(locals()); helmet(locals()); boots(locals()); pack(locals())
    if gun: blaster.build(HEAT, fire, loc=tuple(gunr.t), rot=tuple(math.degrees(a) for a in Matrix(RG.tolist()).to_euler()), under=root)
    hands(locals()); furs(locals())
    c = torso.W(V3(0, 0, 14)); settle(root, ('Pauldron', 'Parka', 'Sleeve', 'HelmetShell', 'CrownBand', 'SensorMount', 'Bedroll', 'CollarRoll', 'Breastplate', 'HeaterBox', 'Breather', 'PortRing', 'HoseR', 'HoseL', 'Oxygen'), c - V3(3.4, 4.4, 4.5), c + V3(3.6, 4.4, 5), mat=SNOW)
    for s in 'LR': c = KN[s]; settle(root, ('Knee', 'Trouser', 'Parka', 'ThighPlate', 'TornCloth'), c - V3(1.6, 1.6, 1.2), c + V3(1.6, 1.6, 1.4), .12, seed=4, mat=SNOW)
    kit.parent = root; root['gun'] = [*gunr.t]; root['face'] = [*head.t]; return root

class NS:
    def __init__(s, d): s.__dict__.update(d)

# ---------- armor ----------
def armour(d):
    e = NS(d); T = e.torso; yz = lambda q: (q[:, 1], q[:, 2])
    # breastplate: cut away on the right for the heater, notched at the neck
    out = [(-1.38, 13.0), (-1.05, 12.45), (.95, 12.45), (1.42, 12.95), (1.50, 14.15), (1.05, 14.95), (.72, 14.95), (.45, 14.45), (-.45, 14.45), (-.72, 14.95), (-1.05, 14.95), (-1.48, 14.1)]
    reg = lambda q: np.maximum(poly(*yz(q), out, .06), -(q[:, 0] - .2))
    def det(q, d_, x):
        x = groove(x, smax(np.abs(q[:, 1] - .62 - .12 * (q[:, 2] - 13.6)), 0 * x + 0, .01), .022, .05); x = groove(x, np.where(q[:, 1] > .62, q[:, 2] - 13.35, 9), .022, .05)
        return x - .06 * ss(-poly(*yz(q), [(.80, 13.55), (1.25, 13.55), (1.22, 14.2), (.92, 14.5), (.80, 14.4)], .04), 0, .05)
    T.on(); T.shell('Breastplate', e.fTorso, reg, .30, .13, e.SLATE, (0, -1.75, 12.2), (2.2, 1.75, 15.2), .045, detail=det)
    for y, z in ((1.28, 13.05), (-1.25, 13.05), (1.02, 14.72), (-1.02, 14.72), (.45, 12.62), (-.45, 12.62)): stud(T, e.fTorso, V3(2.2, y, z), V3(-1, 0, 0), .36, .055, e.IRON)
    # painted unit marks: three slashes and a bar
    for i in range(3):
        o = i * .15; T.shell('Marks', e.fTorso, lambda q, o=o: poly(*yz(q), [(.80 + o, 12.72), (.88 + o, 12.72), (1.02 + o, 13.18), (.94 + o, 13.18)], .01), .372, .018, e.BONE, (.5, .6, 12.6), (2.2, 1.5, 13.3), .03, .01, 0, cover=False)
    stencil(T, e.fTorso, 'VARL', (2.2, .02, 12.72), (0, 1, 0), (0, 0, 1), (-1, 0, 0), .378, .26, e.BONE)
    # belly lames
    for i, z in enumerate((12.12, 11.68)):
        T.shell('BellyLame%d' % i, e.fTorso, lambda q, z=z, w=1.15 - i * .12: np.maximum(poly(*yz(q), [(-w, z - .25), (w, z - .25), (w + .08, z + .22), (-w - .08, z + .22)], .05), -(q[:, 0] - .2)), .22 - i * .03, .10, e.IRON if i else e.SLATE, (.2, -1.5, z - .4), (2.1, 1.5, z + .4), .045)
    heater(e)
    # pauldrons: big three-lame slate one on the left, a single rust-red cap on the right
    for s, k in (('L', 1), ('R', -1)):
        U = e.UA[s]; U.on(); body = lambda p, s=s: smin(e.fArm(s)(p), e.fTorso(p) + .05, .3)
        n = 3 if s == 'L' else 2; top = 3.72
        for i in range(n):
            z1 = top - i * .74; z0 = z1 - (.98 if s == 'L' else 1.20) - (.25 if i == 0 else 0); w = (1.15 if s == 'L' else 1.22) - i * .06
            ang = lambda q: np.arctan2(q[:, 1], q[:, 0])
            r = lambda q, z0=z0, z1=z1, w=w: np.maximum(poly(ang(q) * .95, q[:, 2], [(-w, z0 + .16), (-w * .55, z0), (w * .55, z0), (w, z0 + .16), (w * 1.05, z1 - .2), (w * .7, z1), (-w * .7, z1), (-w * 1.05, z1 - .2)], .05), -(q[:, 0] - .1))
            dt = None
            if i == 0: dt = lambda q, d_, x, s=s: groove(x, np.abs(ang(q)) * .95 - (.84 if s == 'L' else .5), .02, .05)
            U.shell('Pauldron%s%d' % (s, i), body, r, (.38 if s == 'L' else .32) - i * .075, .12, [e.SLATE, e.SLATE, e.RUST][i] if s == 'L' else [e.RUST, e.IRON][i], (0, -1.7, z0 - .2), (2.1, 1.7, z1 + .3), .036, detail=dt)
            for yy in (-.8, .8): stud(U, body, V3(2 * math.cos(yy * w), 2 * math.sin(yy * w), z0 + .3), V3(-math.cos(yy * w), -math.sin(yy * w), 0), .46 - (.06 if s == 'R' else 0) - i * .075, .05, e.IRON)
        if s == 'L':   # numeral stripes
            for j in range(2): U.shell('ShoulderMark', body, lambda q, j=j: poly(ang(q) * .95, q[:, 2], [(-.66 + j * .22, 2.88), (-.56 + j * .22, 2.88), (-.42 + j * .22, 3.36), (-.52 + j * .22, 3.36)], .01), .455, .02, e.BONE, (.3, -.8, 2.8), (2, .8, 3.7), .03, .01, 0, cover=False)
        if s == 'R': stencil(U, body, '4TH', (1.75, .30, 2.86), (0, 1, 0), (0, 0, 1), (-1, 0, 0), .40, .40, e.BONE)
        if s == 'L': stencil(U, body, '07', (1.75, .42, 3.05), (-.24, 1, 0), (0, 0, 1), (-1, -.24, 0), .455, .56, e.BONE)
        F = e.FA[s]; F.on(); fb = e.fArm(s)   # elbow cop and forearm guard
        F.shell('ElbowCop' + s, fb, lambda q: np.maximum(np.sqrt((q[:, 1] * 1.15) ** 2 + (q[:, 2] - LF) ** 2) - .54, -q[:, 0]), .15, .10, e.IRON, (0, -1, LF - .9), (1.5, 1, LF + .9), .045, detail=lambda q, d_, x: groove(x - .06 * ss(-np.hypot(q[:, 1], q[:, 2] - LF), -.26, -.18), np.hypot(q[:, 1], q[:, 2] - LF) - .33, .018, .04))
        F.shell('ForearmGuard' + s, fb, lambda q: np.maximum(poly(np.arctan2(q[:, 1], q[:, 0]) * .75, q[:, 2], [(-.42, .72), (.42, .72), (.62, 1.7), (.45, 2.02), (-.45, 2.02), (-.62, 1.7)], .06), -q[:, 0]), .20, .10, e.SLATE if s == 'R' else e.RUST, (0, -1, .5), (1.4, 1, 2.2), .042, detail=lambda q, d_, x: groove(x, np.abs(q[:, 1]) - .2, .018, .04))
    # legs: knee guards, shin plates, one thigh plate
    for s, k in (('L', 1), ('R', -1)):
        S = e.SN[s]; S.on(); lb = e.fLeg(s); a = lambda q: np.arctan2(q[:, 1], q[:, 0]) * .85
        S.shell('Knee' + s, lb, lambda q: np.maximum(poly(a(q), q[:, 2], [(-.32, LS - .62), (.32, LS - .62), (.66, LS - .15), (.60, LS + .42), (.28, LS + .68), (-.28, LS + .68), (-.60, LS + .42), (-.66, LS - .15)], .08), -q[:, 0]), .22, .13, e.SLATE if s == 'L' else e.IRON, (0, -1.1, LS - .8), (1.7, 1.1, LS + .9), .045, detail=lambda q, d_, x: groove(x - .07 * ss(-poly(a(q), q[:, 2], [(-.24, LS - .32), (.24, LS - .32), (.34, LS + .2), (-.34, LS + .2)], .06), 0, .06), poly(a(q), q[:, 2], [(-.24, LS - .32), (.24, LS - .32), (.34, LS + .2), (-.34, LS + .2)], .06) - .1, .018, .04))
        def cake(q, S=S, lb=lb, k=k): n = fbm(q * V3(1, 1, .7) + 5 * k, 1.5, 5); t = .17 * n - .05 + .07 * ss(q[:, 2], 2.2, .9) - .35 * ss(q[:, 0], .55, .1); g = lb(S.W(q)) - .24; return np.maximum(smax(g - t, .75 - q[:, 2], .05), .03 - t * .3) - .012 * vnoise(q, 8, 2)
        sculpt('ShinSnow' + s, cake, (-1.6, -1.6, .6), (1.8, 1.6, 3.6), .045, e.SNOW)
        S.shell('Shin' + s, lb, lambda q: np.maximum(poly(a(q), q[:, 2], [(-.36, 1.05), (.36, 1.05), (.62, 2.7), (.52, 3.4), (.22, 3.55), (-.22, 3.55), (-.52, 3.4), (-.62, 2.7)], .08), -q[:, 0]), .20, .11, e.SLATE, (0, -1.1, .8), (1.6, 1.1, 3.7), .045, detail=lambda q, d_, x: groove(x - .05 * ss(-(np.abs(a(q)) - .1), 0, .05), q[:, 2] - 1.55, .02, .05))

def stud(R, body, p, d, off, r, mat):
    """Rivet dropped onto a surface that floats `off` above the body."""
    p = np.array(p, float)
    for _ in range(40):
        s = body(R.W(p[None]))[0] - off
        if abs(s) < .003: break
        p = p + unit(d) * s * .8
    n, _l = grad(lambda q: body(R.W(q)), p[None], .05); n = n[0]; tube('Rivet', tuple(p - n * .02), tuple(p + n * .035), r, mat, 12, r1=r * .75, bevel=.012)

def stencil(R, body, txt, p, right, up, d, off, size, mat):
    """Painted lettering wrapped onto a curved plate."""
    R.on(); cu = bpy.data.curves.new('Stencil', 'FONT'); cu.body = txt; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; t = bpy.data.objects.new('t', cu); kit.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t); import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(3): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > size * .22], cuts=1); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    v = np.array([x.co[:] for x in bm.verts]); F = np.array([[x.index for x in f.verts] for f in bm.faces]); bm.free(); d = unit(d); P = V3(*p) + v[:, :1] * unit(right) + v[:, 1:2] * unit(up)
    for _ in range(40): P = P + d * ((body(R.W(P)) - off) * .8)[:, None]
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); F = F if (n.mean(0) @ d) < 0 else F[:, ::-1]; return mesh('Stencil', P, F, mat)

def heater(e):
    """Chest heater: a cast box with a glowing coil window, a valve and the hose sockets."""
    T = e.torso; T.on(); c = V3(1.86, .36, 13.66); B = lambda q: box(q, c, (.24, .62, .52), None, .09)
    def f(q):
        r = np.hypot(q[:, 1] - c[1] - .10, q[:, 2] - c[2] + .02); d = smin(B(q), box(q, c + V3(-.18, 0, 0), (.20, .72, .62), None, .07), .05)
        d = np.minimum(d, smax(np.abs(r - .36) - .055, np.abs(q[:, 0] - c[0] - .24) - .07, .03)); d = smax(d, -smax(r - .30, -(q[:, 0] - c[0] - .02), .03), .03)
        for i in range(3): d = smax(d, -box(q, c + V3(.24, -.47, -.25 + i * .16), (.08, .07, .035), None, .02), .02)
        return d
    sculpt('HeaterBox', f, (1.2, -1.4, 12.9), (2.35, .35, 14.35), .03, e.IRON)
    cy, cz = c[1] + .10, c[2] - .02; tube('HeaterBack', (c[0] + .0, cy, cz), (c[0] + .05, cy, cz), .31, e.BLACK, 32, bevel=0)
    P = [(c[0] + .10, cy + r_ * math.cos(a), cz + r_ * math.sin(a)) for i in range(60) for a, r_ in [(i * .36, .03 + .0042 * i)]]; wire('HeaterCoil', P, .022, e.HEATG)
    for i in range(4): z = cz - .21 + i * .14; w = math.sqrt(.33 ** 2 - (z - cz) ** 2); tube('HeaterGuard', (c[0] + .24, cy - w, z), (c[0] + .24, cy + w, z), .020, e.IRON, 12)
    tube('Valve', (c[0] - .05, c[1] + .30, c[2] + .46), (c[0] - .05, c[1] + .30, c[2] + .70), .09, e.BRASS, 24); tube('ValveKnob', (c[0] - .05, c[1] + .30, c[2] + .66), (c[0] - .05, c[1] + .30, c[2] + .74), .15, e.RUST, 8, bevel=.02)
    tube('SocketR', (c[0] - .05, c[1] - .32, c[2] + .46), (c[0] - .02, c[1] - .32, c[2] + .74), .15, e.BRASS, 24, bevel=.02); tube('SocketL', (c[0] - .1, c[1] + .55, c[2] - .2), (c[0] - .08, c[1] + .86, c[2] - .2), .14, e.BRASS, 24, bevel=.02)
    for y in (-.54, .52):
        for z in (-.42, .42): tube('Rivet', (c[0] + .2, c[1] + y, c[2] + z), (c[0] + .27, c[1] + y, c[2] + z), .045, e.BRASS, 6, bevel=.008)
    e.sock = {'R': T.W(V3(c[0] - .02, c[1] - .32, c[2] + .74)), 'L': T.W(V3(c[0] - .08, c[1] + .86, c[2] - .2))}; d_ = e.torso; d_.sock = e.sock

# ---------- clothing ----------
def clothes(d):
    e = NS(d); T = e.torso; kit.parent = e.root; quilt = lambda x, p, w=.10: np.exp(-(((x / p) % 1 - .5) * p / w) ** 2)
    zt = lambda p: T.L(p)[:, 2]
    def keep(p):
        q = T.L(p); k = np.minimum(p[:, 2] - 6.75 - .10 * vnoise(p, 1.3, 3), 15.62 - q[:, 2])
        for s in 'LR': u = unit(e.EL[s] - e.SH[s]); k = np.minimum(k, .72 - (p - e.SH[s]) @ u + 9 * (np.abs(q[:, 1]) < 1.5) + 9 * (q[:, 2] < 12.9))
        slit = np.abs(e.pel.L(p)[:, 1] + .12) - .04 - .17 * np.maximum(9.6 - p[:, 2], 0); return np.minimum(k, np.maximum(slit, np.maximum(p[:, 2] - 9.6, -e.pel.L(p)[:, 0])))
    def seams(p):
        q = T.L(p); b = quilt(np.where(p[:, 2] < 10.1, p[:, 2] * 1.0, q[:, 2]) + .06 * vnoise(p, .8, 5), .78); return np.maximum(b * (np.abs(q[:, 2] - 10.55) > .1), np.exp(-((q[:, 2] - 10.55) / .35) ** 2))
    def pins(p): q = T.L(p); return ((np.abs(q[:, 2] - 10.55) < .14) | (q[:, 2] > 15.45) | (keep(p) < .12) & (p[:, 2] > 12)) * 1.
    lo = np.minimum.reduce([e.SH['L'], e.SH['R'], e.KN['L'], e.KN['R'], e.HP['L'], e.HP['R']]) - 2.2; hi = np.maximum.reduce([e.SH['L'], e.SH['R'], e.KN['L'], e.KN['R']]) + 2.2; lo[2] = 6.2; hi[2] = 16.6
    coat = cloth('Parka', e.fTorso, lo, hi, .085, keep, seams, pins, e.PARKA, .12, grow=.20, tight=.06, pressure=1.2, gravity=1.0, press=lambda p: ss(T.L(p)[:, 2], 10.4, 11.2), frames=34, extra=tuck(e.fTorso))
    objs = [coat]
    for s in 'LR':
        f = e.fArm(s); A = lambda p, s=s: e.along(p, e.SH[s], e.EL[s], e.WR[s]); p3 = np.stack([e.SH[s], e.EL[s], e.WR[s]])
        sl = cloth('Sleeve' + s, lambda p, f=f: f(p) + .02, p3.min(0) - 1.3, p3.max(0) + 1.3, .08, lambda p: np.minimum(A(p) - .15, LA + LF - .1 - A(p)), lambda p: quilt(A(p) + .05 * vnoise(p, .9, 4), .72) * .9, lambda p: ((A(p) < .35) | (A(p) > LA + LF - .3)) * 1., e.PARKA, .12, grow=.24, tight=.05, pressure=1.0, gravity=.4, extra=tuck(lambda p, f=f: f(p) + .02)); objs.append(sl)
        f = e.fLeg(s); p3 = np.stack([e.HP[s], e.KN[s], e.AN[s]]); Bp = lambda p, s=s: e.along(p, e.HP[s], e.KN[s], e.AN[s])
        objs.append(cloth('Trouser' + s, f, p3.min(0) - 1.4, p3.max(0) + 1.4, .09, lambda p: np.minimum(Bp(p) - 1.0, LT + LS - .85 - Bp(p)), lambda p: sum(np.exp(-((Bp(p) - z) / .16) ** 2) for z in (LT + .25, LT + 1.4, *((LT - 1.5, LT - 2.65) if s == 'L' else ()))), lambda p: ((Bp(p) < 1.3) | (Bp(p) > LT + LS - 1.1)) * 1., e.PANTS, .20, grow=.36, tight=.10, frames=40, gravity=1.3, stiff=(16, .12), extra=tuck(f)))
    kit.parent = e.root; bv = bvh_of(objs); bc = bvh_of([coat]); e.root['_'] = 0; T.bv = bv; T.legs = [o for o in objs if o.name.startswith('Trouser')]
    # torn field cloth hung from the belt
    f2 = lambda p: e.fTorso(p) - .24; an = lambda p: np.arctan2(e.pel.L(p)[:, 1], e.pel.L(p)[:, 0])
    def kt(p):
        a = an(p); rag = 6.0 + .55 * np.abs(vnoise(np.stack([a * 2.2, a * 0, a * 0], 1), 1.6, 9)) + .5 * (vnoise(np.stack([a * 9, a * 0, a * 0], 1), 1., 8) > .25) + .25 * vnoise(p, 3.5, 2)
        k = np.minimum(np.minimum(a + 1.75, -.72 - a) * 1.5 + .12 * vnoise(p, 2.5, 6), np.minimum(p[:, 2] - rag, 10.45 - p[:, 2])); return np.minimum(k, np.maximum(vnoise(p, 1.9, 12) * -1 + .62, (p[:, 2] - 8.3)) * .5)
    objs2 = [cloth('TornCloth', f2, (-3, -4.2, 5.6), (3.2, 1.5, 11), .085, kt, lambda p: 0 * p[:, 0], lambda p: (p[:, 2] > 10.2) * 1., e.TORN, .30, grow=.12, frames=34, gravity=1.4, thick=.03, stiff=(14, .15), wind=(-.5, -1, .1, 120))]
    gear(e, bv, bc)

def gear(e, bv, bc):
    T = e.torso; W = lambda *a: tuple(T.W(V3(*a))); kit.parent = e.root
    ring = [W(1.9 * math.cos(a), 2.1 * math.sin(a), 10.55) for a in np.linspace(0, 2 * math.pi, 14, False)]
    strap('Belt', ring, .42, .07, e.LEATH, bc, .03, True)
    for s, k in (('L', 1), ('R', -1)):   # harness over the shoulders and down the ribs
        strap('Harness', [W(1.75, .80 * k, 14.55), W(1.2, .85 * k, 15.3), W(.3, .92 * k, 15.75), W(-.6, .9 * k, 15.6), W(-1.4, .85 * k, 14.7), W(-1.7, .8 * k, 13.8)], .34, .05, e.WEB, bc, .05)
        strap('RibStrap', [W(1.5, 1.25 * k, 13.1), W(.7, 1.9 * k, 12.75), W(-.3, 2.0 * k, 12.6), W(-1.2, 1.4 * k, 12.6)], .26, .045, e.WEB, bc, .04)
        T.on(); tube('Buckle', (.62, 1.87 * k, 12.78), (.62, 1.98 * k, 12.78), .01, e.IRON, 6); kit.parent = e.root
        S = e.SN[s]; F = e.FA[s]; f = e.fLeg(s); lb = bv
        for z, w in ((LS - .25, .24), (2.85, .22), (1.45, .22)): strap('LegStrap', [tuple(S.W(V3(1.15 * math.cos(a), 1.15 * math.sin(a), z + .05 * math.cos(a)))) for a in np.linspace(.0, 2 * math.pi, 10, False)], w, .045, e.WEB, lb, .035, True)
        for z, w in ((LF - .02, .2), (1.05, .18), (1.75, .18)): strap('ArmStrap', [tuple(F.W(V3(.9 * math.cos(a), .9 * math.sin(a), z))) for a in np.linspace(0, 2 * math.pi, 10, False)], w, .04, e.WEB, lb, .03, True)
    H = e.TH['L']; bl = bvh_of(e.torso.legs)
    for z in (1.0, 1.55): strap('ThighStrap', [tuple(H.W(V3(1.4 * math.cos(a), 1.4 * math.sin(a), z))) for a in np.linspace(0, 2 * math.pi, 12, False)], .20, .05, e.LEATH, bl, .04, True)
    # belt buckle and pouches, each sagging its own way
    T.on(); b = V3(1.9, .1, 10.55)
    for _ in range(30): b[0] -= (e.fTorso(T.W(b[None]))[0] - .02) * .7
    sculpt('BeltBuckle', lambda q: smax(box(q, b, (.09, .40, .30), None, .06), -box(q, b + V3(.09, 0, 0), (.05, .28, .18), None, .04), .02), b - .55, b + .55, .03, e.BRASS)
    for i, (a, w, h, dz, m) in enumerate([(38, .40, .50, 0, 'CANVAS'), (66, .34, .44, .03, 'LEATH'), (98, .42, .56, -.02, 'CANVAS'), (-40, .32, .42, 0, 'LEATH'), (-150, .46, .5, 0, 'CANVAS'), (150, .5, .46, 0, 'CANVAS')]):
        R = rotz(a); c = V3(*(R @ V3(2.4, 0, 0))) + V3(0, 0, 10.28 + dz)
        for _ in range(40): c -= (R @ V3(1, 0, 0)) * (e.fTorso(T.W(c[None]))[0] - .30) * .7
        P = Rig('Pouch', T.R @ R @ rotx((-1) ** i * 3), T.W(c), e.root); P.on()
        pouch(e, w, h, n=i * 3 + 1, m=getattr(e, m))
    R = rotz(62); c = R @ V3(1.18, 0, 0) + V3(0, 0, 1.28); P = Rig('ThighPouch', H.R @ R, H.W(c), e.root); P.on(); pouch(e, .36, .52, 23, e.LEATH)

def pouch(e, w, h, n, m):
    if 1:
        def body(q): b_ = box(q * V3(1, 1 - .0, 1), Z3, (.24, w, h), None, .11); return b_ - .06 * np.exp(-((q[:, 2] + h * .35) / .28) ** 2) - .035 * fbm(q + n, 2.2, 3) - .02 * np.abs(vnoise(q + n, 5, 1))
        def flap(q): return smax(np.abs(body(q) - .05) - .03, poly(q[:, 1], q[:, 2], [(-w - .2, h + .3), (-w - .2, .02), (-w * .5, -.12), (w * .5, -.12), (w + .2, .02), (w + .2, h + .3)], .04), .03)
        sculpt('PouchBody', body, (-.45, -w - .2, -h - .2), (.5, w + .2, h + .2), .045, m); sculpt('PouchFlap', flap, (-.45, -w - .25, -.3), (.55, w + .25, h + .25), .035, m)
        tube('PouchStud', (.28, 0, .0), (.42, 0, .0), .055, e.BRASS, 16, bevel=.015)
Z3 = np.zeros(3)

# ---------- helmet ----------
def H0(q):
    d = smin(ell(q, V3(-.12, 0, .14), (1.36, 1.16, 1.22)), ell(q, V3(.26, 0, -.50), (1.08, .92, .98)), .55); d = smax(d, np.abs(q[:, 1]) - 1.05, .35)
    d = smax(d, q @ unit(V3(1, 0, .20)) - 1.22, .30); d = smax(d, q @ unit(V3(.55, 0, -.9)) - 1.18, .3); return smax(d, -q[:, 2] - 1.30, .12)

def helmet(d):
    e = NS(d); H = Rig('Helmet', e.head.R, e.head.t, e.root); H.on(); I = Rig('', np.eye(3), Z3, None); SY = .25
    sh = lambda n, r, off, th, m, lo, hi, **k: sculpt(n, (lambda q: smax(np.abs(H0(q) - off) - th / 2 - .02 * ss(r(q), -.12, -.07), r(q), k.get('rnd', .04)) if 'det' not in k else k['det'](q, smax(np.abs(H0(q) - off) - th / 2 - .02 * ss(r(q), -.12, -.07), r(q), .04))), lo, hi, k.get('h', .03), m)
    slit = lambda q: np.maximum(box(np.stack([q[:, 0] * 0, q[:, 1] - SY, q[:, 2] - .10], 1), Z3, (1, .085, .60), None, .07), -q[:, 0])
    L_ = (-1.75, -1.4, -1.5); H_ = (1.6, 1.4, 1.6)
    def skull(q):
        x = H0(q); x = hole(x, slit(q) - .02, .30); x = groove(x, np.where(q[:, 0] < .35, q[:, 2] + .28, 9.), .02, .05); x = groove(x, np.where(q[:, 2] > -.28, q[:, 0] + .25 + .1 * q[:, 2], 9.), .016, .04)
        for i in range(4): x = hole(x, box(np.stack([q[:, 0] * 0, np.abs(q[:, 1]) - .45, q[:, 2] - .10 + i * .16], 1), Z3, (1, .20, .035), None, .03) + 9 * (q[:, 0] > -.6), .09)
        return x
    sculpt('HelmetShell', skull, L_, H_, .028, e.SLATE)
    sculpt('SlitGlass', lambda q: smax(np.abs(H0(q) + .17) - .03, slit(q) - .05, .02), (.5, -.1, -.8), (1.6, .6, 1.0), .025, e.AMBER)
    for i in range(5): z = -.30 + i * .20; sculpt('SlitBar', lambda q, z=z: smax(np.abs(H0(q) + .09) - .05, box(np.stack([q[:, 0] * 0, q[:, 1] - SY, q[:, 2] - z], 1), Z3, (1, .13, .012), None, .008), .01), (.5, 0, z - .1), (1.6, .5, z + .1), .02, e.BLACK)
    sh('SlitFrame', lambda q: np.maximum(np.abs(slit(q) - .085) - .055, -q[:, 0]), .03, .08, e.IRON, (.4, -.2, -.9), (1.6, .7, 1.1), h=.025, rnd=.03)
    # rust crown band running off-centre from brow to nape
    sh('CrownBand', lambda q: np.maximum(np.abs(q[:, 1] - SY) - .30, np.where(q[:, 0] > 0, .86 - q[:, 2], -.55 - q[:, 2])), .05, .08, e.RUST, L_, H_)
    # left cheek plate and right cheek plate do not match
    xz = lambda q: (q[:, 0], q[:, 2])
    sh('CheekL', lambda q: np.maximum(poly(*xz(q), [(-.10, -.95), (.55, -1.12), (1.5, -1.0), (1.5, .30), (.75, .42), (.55, .15), (-.02, .05)], .06), np.maximum(.42 - q[:, 1], -1)), .07, .11, e.SLATE, (-.4, 0, -1.4), (1.7, 1.4, .7))
    sh('CheekR', lambda q: np.maximum(poly(*xz(q), [(.10, -1.0), (.7, -1.12), (1.5, -1.0), (1.5, -.30), (.7, -.26), (.2, -.45)], .06), q[:, 1] + .40), .06, .10, e.IRON, (-.2, -1.4, -1.4), (1.7, 0, .1))
    # temple plate that carries the off-side sensor
    sh('SensorMount', lambda q: np.maximum(poly(q[:, 1], q[:, 2], [(-1.4, -.18), (-.12, -.18), (-.06, .02), (-.06, .42), (-.25, .62), (-1.4, .62)], .06), .15 - q[:, 0]), .06, .10, e.SLATE, (0, -1.4, -.4), (1.6, .1, .8))
    u = unit(V3(1, -.16, -.02)); p = V3(.98, -.50, .20); A = lambda t: tuple(p + u * t)
    tube('SensorBarrel', A(0), A(.42), .33, e.IRON, 48, bevel=.03); tube('SensorBarrel2', A(.40), A(.56), .29, e.IRON, 48, inner=.235, bevel=.02); tube('SensorRing', A(.54), A(.62), .305, e.BRASS, 48, inner=.235, bevel=.015)
    for i in range(4): tube('SensorStep', A(.40 + i * .035), A(.43 + i * .035), .25, (e.IRON, e.BRASS)[i % 2], 48, inner=.075 + i * .042, bevel=.006)
    tube('SensorPupil', A(.36), A(.405), .12, e.GLASS, 32, bevel=.02); lc = p + u * .22; sculpt('SensorLens', lambda q: smax(np.linalg.norm(q - lc, axis=1) - .40, smax(np.linalg.norm(np.cross(q - p, u), axis=1) - .24, .535 - (q - p) @ u, .01), .01), p + u * .5 - .35, p + u * .5 + .35, .018, e.CLEAR)
    for i in range(8): a = i * math.pi / 4; n1 = unit(np.cross(u, V3(0, 0, 1))); n2 = np.cross(n1, u); o = n1 * math.cos(a) * .27 + n2 * math.sin(a) * .27; tube('SensorBolt', tuple(p + u * .61 + o), tuple(p + u * .635 + o), .022, e.IRON, 6, bevel=0)
    tube('AuxLens', (.95, -.86, .42), (1.18, -.94, .42), .10, e.IRON, 24, bevel=.02); tube('AuxGlass', (1.17, -.936, .42), (1.19, -.943, .42), .07, e.GLASS, 24, bevel=0)
    wire('SensorCable', [(1.0, -.80, .05), (.75, -1.15, .02), (.35, -1.25, .15), (.1, -1.22, .05), (-.05, -1.2, -.1)], .035, e.RUBBER)
    # breather: blunt cast muzzle with slots and two hose ports set at different heights
    c = V3(1.12, -.02, -.72)
    def br(q):
        x = smin(box(q, c, (.34, .42, .30), roty(12), .12), cyl(q, V3(.8, -.30, -.78), V3(1.12, -.68, -.98), .20), .10); x = smin(x, cyl(q, V3(.8, .30, -.72), V3(1.05, .66, -.82), .20), .10); r = loc(q, c, roty(12))
        for i in range(4): x = smax(x, -box(r, V3(.34, 0, .15 - i * .10), (.10, .26, .022), None, .02), .02)
        return x
    sculpt('Breather', br, (.4, -1.0, -1.3), (1.75, 1.0, -.2), .028, e.IRON)
    for a, b in (((1.12, -.68, -.98), (1.17, -.74, -1.015)), ((1.05, .66, -.82), (1.10, .73, -.84))): a, b = V3(*a), V3(*b); tube('PortRing', tuple(a - (b - a) * .8), tuple(b), .235, e.BRASS, 32, bevel=.02)
    so = e.torso.sock; T = e.torso; dn = T.R @ V3(0, 0, -1); fw = T.R @ V3(1, 0, 0); sd = T.R @ V3(0, 1, 0)
    kit.parent = e.root; a = H.W(V3(1.17, -.74, -1.015)); b = so['R']; hose('HoseR', [H.W(V3(1.08, -.62, -.93)), a, a + H.R @ V3(.2, -.42, -.30), b + fw * .28 - sd * .36 - dn * .75, b - dn * .28, b + dn * .1], .15, e.RUBBER)
    a = H.W(V3(1.10, .73, -.84)); b = so['L']; hose('HoseL', [H.W(V3(1.0, .6, -.80)), a, a + H.R @ V3(.12, .5, -.35), b + fw * .30 + sd * .95 - dn * .75, b + sd * .75 + dn * .02 + fw * .12, b + sd * .25, b - sd * .1], .135, e.RUBBER)
    H.on()
    # ears: a deep vented pod on the left, a flat disc with a whip aerial on the right
    tube('EarBase', (-.12, .92, -.02), (-.12, 1.16, -.02), .50, e.IRON, 48, bevel=.03); sculpt('EarPod', lambda q: smax(smax(np.hypot(q[:, 0] + .12, q[:, 2] + .02) - .41, np.abs(q[:, 1] - 1.2) - .19, .08), -np.maximum(np.abs((q[:, 2] + .02) % .13 - .065) - .022, np.maximum(1.27 - q[:, 1], np.hypot(q[:, 0] + .12, q[:, 2] + .02) - .30)), .02), (-.7, .9, -.6), (.5, 1.55, .6), .028, e.RUST)
    tube('EarDisc', (-.12, -.92, -.05), (-.12, -1.18, -.05), .44, e.IRON, 48, bevel=.04); tube('EarCap', (-.12, -1.16, -.05), (-.12, -1.25, -.05), .27, e.BRASS, 32, bevel=.03)
    tube('AerialFoot', (-.3, -1.10, .05), (-.42, -1.13, .42), .07, e.IRON, 16); wire('Aerial', [(-.42, -1.13, .4), (-.55, -1.16, 1.0), (-.72, -1.18, 1.7), (-1.0, -1.2, 2.5)], .016, e.IRON)
    for x, y, z in ((.55, .95, -.80), (.2, .97, -.75), (.6, .97, .1), (.9, -.98, -.02), (.35, -1.02, .5)):
        p_ = V3(x, y * 1.6, z); dr = V3(0, -np.sign(y), 0); R0 = Rig('', np.eye(3), Z3, None); stud(R0, H0, p_, dr, .12, .042, e.BRASS)
    R0 = Rig('Helmet', e.head.R, e.head.t, e.root); hb = lambda p_: H0(R0.L(p_))
    for y in (SY - .23, SY + .23):
        for a in (.95, 1.35, 1.75, 2.15, 2.55): stud(R0, hb, V3(1.7 * math.cos(a), y, 1.7 * math.sin(a)), V3(-math.cos(a), 0, -math.sin(a)), .09, .03, e.IRON)
    for p_ in ((.12, -1.6, .50), (.12, -1.6, -.08), (.62, -1.5, .50), (.62, -1.5, -.08)): stud(R0, hb, p_, (0, 1, 0), .105, .035, e.BRASS)
    stencil(R0, hb, '07', (.72, 1.6, -.18), (-1, 0, 0), (0, 0, 1), (0, -1, 0), .145, .34, e.BONE); stencil(R0, hb, 'V-19', (.52, -1.6, -.72), (1, 0, 0), (0, 0, 1), (0, 1, 0), .135, .26, e.BONE); stencil(R0, hb, 'PRESS 2.1', (.46, -1.6, -.15), (1, 0, 0), (0, 0, 1), (0, 1, 0), .124, .105, e.BONE)
    for o in kit.scene.objects:
        if o.name.startswith('HelmetShell'): hv = bvh_of([o])
    R0.on(); strap('HeadStrap', [(.05, -1.3, .60), (-.4, -1.25, .66), (-1.0, -.85, .62), (-1.45, 0, .50), (-1.0, .85, .40), (-.4, 1.2, .38), (-.15, 1.25, .30)], .17, .035, e.LEATH, hv, .015, smooth=4)
    tube('StrapBuckle', (-.42, -1.02, .66), (-.42, -1.12, .665), .12, e.BRASS, 4, bevel=.012)
    for i, (y, L_c) in enumerate(((-.30, .20), (-.17, .11), (-.02, .26), (.10, .14), (.24, .18))): tube('Icicle', (1.33 - abs(y) * .15, y, -1.00), (1.34 - abs(y) * .15, y + .01, -1.03 - L_c), .030, e.ICE, 10, r1=.003, bevel=0)
    # neck bellows and locking ring
    sweepn = lambda n, z, r, m: tube(n, (-.05, 0, z), (-.05, 0, z - .15), r, m, 48, bevel=.05)
    for i in range(4): sweepn('NeckBellows', -1.18 - i * .15, .94 + .03 * i, e.RUBBER)
    sculpt('NeckRing', lambda q: smax(np.abs(np.hypot(q[:, 0] + .05, q[:, 1]) - .98) - .09, np.abs(q[:, 2] + 1.24) - .08, .04), (-1.4, -1.3, -1.5), (1.3, 1.3, -1.0), .035, e.IRON)

# ---------- boots ----------
def boots(d):
    e = NS(d)
    for s, k in (('L', 1), ('R', -1)):
        F = e.FT[s]; F.on(); up = F.L(e.KN[s][None])[0]; up = unit(up); sh = lambda q: cone(q, V3(0, 0, .1), up * 2.0, .72, .86)
        def out(q, g=0):   # sole outline
            w = .56 + .10 * ss(q[:, 0], .2, 1.2) - .05 * ss(q[:, 0], -.2, -.8); x = np.maximum(np.abs(q[:, 0] - .58) - (1.42 - w), 0); return np.hypot(x, (q[:, 1] - .07 * k * ss(q[:, 0], .2, 1.6)) ) - w - g
        def upper(q):
            x = smin(ell(q, V3(1.10, .06 * k, -.50), (1.10, .67, .46)), cone(q, V3(-.25, 0, -.35), V3(.1, 0, .2), .64, .70), .5); x = smin(x, cone(q, V3(.1, 0, .15), V3(1.15, 0, -.38), .64, .44), .4); x = smin(x, sh(q), .4); x = smax(x, -q[:, 2] - .72, .05); x = smax(x, q @ up - 1.95, .06)
            cr = np.sin((q[:, 0] * .8 - q[:, 2] * 1.1) * 11 + 2 * vnoise(q, 1.5, 3)) * np.exp(-((q[:, 0] - .75) / .5) ** 2 - ((q[:, 2] - .1) / .5) ** 2); return x - .03 * cr - .05 * fbm(q + k * 5, 1.5, 3) * ss(q[:, 2], -.6, 0)
        sculpt('BootUpper' + s, upper, (-1.2, -1.3, -1), (2.5, 1.3, 2.4), .05, e.LEATH)
        def sole(q):
            x = smax(out(q, .05), np.abs(q[:, 2] + .80) - .13, .05); lug = np.maximum(np.abs((q[:, 0] + .02) % .42 - .21) - .05, q[:, 2] + .84); x = smax(x, -np.maximum(lug, -(out(q, .05) + .18)), .02); return groove(x, q[:, 2] + .74, .015, .03)
        sculpt('BootSole' + s, sole, (-1.2, -1.1, -1.05), (2.4, 1.1, -.5), .04, e.RUBBER)
        sculpt('ToeCap' + s, lambda q: smax(np.abs(upper(q) - .04) - .03, np.maximum(np.where(q[:, 0] > 1.2, q[:, 2] + .22 - .0 * q[:, 0], q[:, 2] + .50), -.72 - q[:, 2]), .03), (-1.2, -1, -.95), (2.5, 1, 0), .04, e.RUBBER)
        bv = bvh_of([kit.scene.objects['BootUpper' + s]]); 
        for o in kit.scene.objects:
            if o.name.startswith('BootUpper' + s): bo = o
        bv = bvh_of([bo]); bb = lambda pts, w, m: strap('BootStrap', pts, w, .05, m, bv, .02, False, smooth=4)
        for x, z in ((.95, .25), (.45, .55)): bb([(x + .1, -.75, -.6), (x, -.7, -.1), (x - .05, 0, z), (x, .7, -.1), (x + .1, .75, -.6)], .20, e.WEB); tube('BootBuckle', (x, .50 * k, .02), (x + .03, .62 * k, .06), .11, e.BRASS, 4, bevel=.01)
        for i in range(5):   # shin wraps, crossed like puttees
            a0 = i * 1.1; z = .55 + i * .27; strap('ShinWrap', [tuple(up * (z + .10 * math.cos(a + a0)) + V3(1.0 * math.cos(a), 1.0 * math.sin(a), 0)) for a in np.linspace(0, 2 * math.pi, 10, False)], .33, .045, e.WRAP, bv, .02 + .012 * (i % 2), True, smooth=3)
        # crampon teeth
        for x in (1.75, 1.2, -.55):
            for y in (-.5, .5): tube('Crampon', (x, y, -.78), (x + (.12 if x > 1.5 else 0), y * 1.05, -1.08), .075, e.IRON, 4, r1=.012, bevel=0)
        # packed snow on the toe, in the straps and along the welt
        sn = lambda q: np.maximum(upper(q) - .085 - .13 * fbm(q + 7 * k, 1.7, 4), -.9 - q[:, 2]) + .20 * ss(-(np.maximum(.35 - (q[:, 2] + .55) * -1.0 * 0 - .9 * (q[:, 2] < -.25), 0)), 0, 1)
        def pk(q):
            n = fbm(q + 11 * k, 1.5, 4); g = np.maximum(upper(q), -1); t = .18 * n - .012 + .10 * ss(-q[:, 2], .25, .8) - .30 * ss(q[:, 2], .0, .9) - .10 * ss(q[:, 0], .6, -.4); return np.maximum(smax(g - t, -1.0 - q[:, 2], .05), .02 - t * .3) - .015 * vnoise(q, 7, 2)
        sculpt('BootSnow' + s, pk, (-1.4, -1.4, -1.1), (2.7, 1.4, 1.2), .05, e.SNOW)

# ---------- life-support pack ----------
def pack(d):
    e = NS(d); T = e.torso; T.on(); c = V3(-2.15, 0, 13.35)
    def f(q):
        x = box(q, c, (.52, 1.12, 1.45), None, .16); x = smin(x, box(q, c + V3(-.45, -.25, .25), (.22, .60, .80), None, .10), .06); x = groove(x, q[:, 2] - 12.75, .022, .06); x = groove(x, np.where(q[:, 2] > 12.75, q[:, 1] - .62, 9), .02, .05)
        for i in range(5): x = smax(x, -box(q, c + V3(-.52, .85, .95 - i * .2), (.10, .14, .045), None, .03), .02)
        for i in range(6): x = smax(x, -box(q, c + V3(-.66, -.25, .78 - i * .13), (.08, .38, .03), None, .02), .02)
        return x
    sculpt('Pack', f, (-3.2, -1.4, 11.7), (-1.3, 1.4, 15.1), .04, e.SLATE)
    def rail(q): return smin(smin(box(q, c + V3(-.02, 1.18, 0), (.60, .07, 1.62), None, .05), box(q, c + V3(-.02, -1.18, 0), (.60, .07, 1.62), None, .05), .02), box(q, c + V3(0, 0, -1.55), (.62, 1.25, .07), None, .05), .02)
    sculpt('PackFrame', rail, (-3, -1.5, 11.5), (-1.3, 1.5, 15.2), .045, e.IRON)
    # tall oxygen bottle on the right, short fuel bottle on the left
    for nm, y, z0, z1, r, m in (('Oxygen', -1.52, 11.9, 15.35, .36, e.RUST), ('Fuel', 1.52, 11.9, 13.9, .33, e.IRON)):
        sculpt(nm, lambda q: smax(np.hypot(q[:, 0] + 2.2, q[:, 1] - y) - r, np.abs(q[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2, .28), (-2.8, y - .6, z0 - .1), (-1.6, y + .6, z1 + .1), .04, m)
        for z in (z0 + .55, z1 - .65): tube('BottleBand', (-2.2, y, z - .10), (-2.2, y, z + .10), r + .035, e.IRON, 40, bevel=.02); tube('BandLug', (-2.62 + .02, y, z), (-2.5, y, z), .06, e.BRASS, 12)
        tube('BottleNeck', (-2.2, y, z1 - .05), (-2.2, y, z1 + .22), .12, e.BRASS, 24); tube('BottleWheel', (-2.2, y, z1 + .18), (-2.2, y, z1 + .26), .19, e.IRON, 8, bevel=.02)
    wire('PackPipe', [(-2.2, -1.4, 15.45), (-2.2, -1.0, 15.75), (-2.1, -.6, 15.5), (-2.1, -.55, 14.8)], .06, e.BRASS); wire('PackPipe2', [(-2.3, 1.5, 14.1), (-2.5, 1.3, 14.5), (-2.75, .8, 14.3), (-2.7, .3, 14.0), (-2.72, .1, 13.9)], .05, e.RUBBER)
    # bedroll strapped under the frame
    def roll(q):
        a = np.arctan2(q[:, 2] - 11.25, q[:, 0] + 2.15); r = np.hypot(q[:, 2] - 11.25, q[:, 0] + 2.15); y = q[:, 1]; R = .50 - .07 * (np.exp(-((np.abs(y) - .75) / .13) ** 2)) + .03 * fbm(q, 1.4, 3) + .015 * np.sin(a * 9 + 4 * vnoise(q, 1.2, 4)); x = smax(r - R, np.abs(y) - 1.5 - .05 * vnoise(q, 2, 5), .10)
        sp = np.abs(((r / .11 - a / (2 * math.pi)) % 1) - .5) * .11; return smax(x, -np.maximum(.030 - sp, 0) * 0 - (-(np.maximum(sp - .018, 1.38 - np.abs(y)))) * -1, .02) if False else np.maximum(x, -np.maximum(sp - .014, 1.36 - np.abs(y)))
    sculpt('Bedroll', roll, (-2.9, -1.75, 10.5), (-1.4, 1.75, 12), .04, e.CANVAS)
    for y in (-.75, .75): strapped = [(-2.15 + .56 * math.cos(a), y, 11.25 + .56 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, False)]; strap('RollStrap', strapped, .20, .04, e.LEATH, None, .0, True, smooth=0)
    tube('PackAerialFoot', (-2.3, .85, 14.75), (-2.3, .85, 15.05), .10, e.IRON, 16, bevel=.02); wire('PackAerial', [(-2.3, .85, 15.0), (-2.35, .87, 16.3), (-2.45, .9, 17.7), (-2.75, .95, 19.3)], .02, e.IRON)
    tube('PackLamp', (-2.62, .30, 14.45), (-2.72, .30, 14.45), .075, e.IRON, 20); tube('PackLED', (-2.71, .30, 14.45), (-2.735, .30, 14.45), .045, e.LED, 16, bevel=0)
    # snow settled on top
    sculpt('PackSnow', lambda q: smax(smax(f(q) - .22 - .10 * fbm(q, 1.6, 4), 14.72 - q[:, 2] + .16 * vnoise(q, 1.1, 6), .05), -(f(q) + .05), .02), (-3.2, -1.4, 14.3), (-1.2, 1.4, 15.4), .05, e.SNOW)

# ---------- gloved hands on the gun ----------
def hands(d):
    e = NS(d); G = e.gunr
    def chain(q, P, r0, r1):
        x = None; n = len(P) - 1
        for i in range(n): c = cone(q, V3(*P[i]), V3(*P[i + 1]), r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n); x = c if x is None else smin(x, c, .05)
        for P_ in P[1:-1]: g = np.linalg.norm(q - V3(*P_), axis=1); x = x - .012 * np.exp(-(g / .13) ** 2) + .010 * np.exp(-((g - .125) / .022) ** 2)
        return x
    def glove(q, fingers, palm, wrist, el, seed):
        x = palm(q); 
        fs_ = None
        for F, r0, r1 in fingers: c_ = chain(q, F, r0, r1); fs_ = c_ if fs_ is None else smin(fs_, c_, .022)
        x = smin(x, fs_, .13)
        u = unit(el - wrist); x = smin(x, cone(q, wrist, wrist + u * .5, .34, .42), .30); return x - .012 * fbm(q + seed, 3.0, 3) - .012 * ss(np.abs(vnoise(q * V3(.6, 1, 1) + seed, 5, 2)), .12, .0)
    gz = [-.15, -.405, -.645]; gx = lambda z: -.60 - (.0 - z) * .30
    fr = [([(-.98, -.30, .06), (-.60, -.30, .10), (-.22, -.27, .12), (.06, -.23, .13)], .128, .104)]
    for i, z in enumerate(gz): x = gx(z); fr.append(([(x - .20, -.34, z - .02), (x + .13, -.27, z), (x + .15, .10, z - .02), (x - .10, .25, z - .05), (x - .22, .25, z - .06)], .128 - .006 * i, .106 - .004 * i))
    fr.append(([(-1.28, -.18, -.12), (-1.16, .10, .10), (-.90, .27, .10), (-.60, .27, .02)], .19, .125))
    fl = []
    for i, x in enumerate((2.82, 2.555, 2.29, 2.04)): fl.append(([(x - .05, .10, -.10), (x, -.20, -.06), (x + .01, -.33, .16), (x, -.27, .36), (x, -.22, .42)], .130 - .006 * max(0, i - 1), .106 - .004 * max(0, i - 1)))
    fl.append(([(1.95, .36, -.16), (2.15, .40, .06), (2.42, .33, .22), (2.68, .27, .30)], .19, .125))
    palms = {'R': lambda q: smin(box(q, V3(-1.04, -.33, -.27), (.27, .15, .40), frame((1, .25, .28)), .13), box(q, V3(-1.27, -.24, -.30), (.20, .20, .34), frame((1, .1, .25)), .14), .15),
             'L': lambda q: smin(box(q, V3(2.34, .16, -.12), (.52, .32, .14), frame((1, -.12, .10)), .12), box(q, V3(2.0, .34, -.24), (.32, .24, .20), frame((1, -.4, .3)), .14), .2)}
    for s, k in (('R', -1), ('L', 1)):
        G.on(); w = G.L(e.WR[s][None])[0]; el = G.L(e.EL[s][None])[0]; u = unit(el - w); fs = fr if s == 'R' else fl; f = lambda q: glove(q, fs, palms[s], w, el, 3 if s == 'R' else 8); c = V3(-.9, 0, -.3) if s == 'R' else V3(2.3, .1, -.1)
        lo, hi = np.minimum(c - V3(.75, .8, .75), w - .5), np.maximum(c + V3(1.15, .8, .85), w + .5); sculpt('Glove' + s, f, lo, hi, .026, e.LEATH)
        # stitched pads over the finger bones and a plate across the back of the hand
        out = V3(.25, -1, 0) if s == 'R' else V3(0, -.55, -1)
        for F, r0, r1 in fs[:-1]:
            for j in (0, 1):
                a_, b_ = V3(*F[j]), V3(*F[j + 1]); o_ = unit(out) if j == 0 or s == 'R' and F is fs[0][0] else unit(V3(1, -.25, 0) if s == 'R' else V3(0, -1, -.15)); m0, m1 = a_ + (b_ - a_) * .24, a_ + (b_ - a_) * .74; r_ = r0 + .014
                pad = lambda q, m0=m0, m1=m1, r_=r_, o_=o_: smax(cone(q, m0, m1, r_ + .012, r_ + .006), .055 - (q - m0) @ o_, .03); mm = (m0 + m1) / 2; sculpt('FingerPad' + s, pad, mm - .36, mm + .36, .022, e.RUBBER)
        bp, nr = (V3(-1.06, -.33, -.28), unit(V3(.22, -1, 0))) if s == 'R' else (V3(2.32, .20, -.12), unit(V3(0, .35, -1)))
        kp = lambda q: smax(np.abs(palms[s](q) - .045) - .032, np.maximum(np.linalg.norm(np.cross(q - bp, nr) * (V3(1, 1, 1)), axis=1) - .25, .02 - (q - bp) @ nr), .025); sculpt('HandPlate' + s, kp, bp - .55, bp + .55, .024, e.IRON)
        # wrist and palm wrapped in cloth strips
        C = Rig('Cuff', np.asarray(G.R) @ frame(u), e.WR[s], e.root); C.on()
        def cuff(q):
            a = np.arctan2(q[:, 2], q[:, 1]); t = q[:, 0] + .05 * vnoise(q, 1.6, 7); y = (t / .21 + a / (2 * math.pi)) % 1; r = .40 + .15 * ss(q[:, 0], 0, 1.0) + .045 * y - .02 * ss(y, .93, 1) + .02 * fbm(q, 3.2, 3) + .006 * np.sin(a * 26 + 6 * vnoise(q, 2, 3)); return smax(np.hypot(q[:, 1], q[:, 2]) - r, np.abs(q[:, 0] - .42) - .62 - .03 * vnoise(q, 4, 3), .05)
        sculpt('WristWrap' + s, cuff, (-.4, -.8, -.8), (1.25, .8, .8), .032, e.WRAP)
        sweep('WrapEnd', [(.35, .1, -.50), (.36, .16, -.66), (.30, .12, -.92), (.38, .2, -1.2)], lambda t, l: .035 * (1 - .4 * t), e.WRAP, 8)

# ---------- fur ----------
def furs(d):
    e = NS(d); T = e.torso; T.on(); hair = e.hair; rng = np.random.default_rng(3)
    if not hair: return
    n = int(15000 * hair); a = rng.uniform(math.radians(21), math.radians(339), n); b = rng.uniform(-.9, 2.6, n)   # b: around the roll, 0 outward, pi/2 up
    dip = lambda a: 15.42 - .42 * np.cos(a); C = np.stack([1.28 * np.cos(a) - .02, 1.42 * np.sin(a), dip(a)], 1); o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); z = V3(0, 0, 1)
    nr = o * np.cos(b)[:, None] + z * np.sin(b)[:, None]; fur('CollarFur', C + nr * .34, nr + o * .45 + z * .05, .62, e.FUR, 1, droop=.55)
    aa = np.linspace(math.radians(24), math.radians(336), 40); C = np.stack([1.28 * np.cos(aa) - .02, 1.42 * np.sin(aa), dip(aa)], 1); sweep('CollarRoll', C, lambda t, s: .37 * min(1, 8 * t + .35, 8 * (1 - t) + .35), MAT['furcard'])
    for s in 'LR':   # boot tops
        F = e.FT[s]; F.on(); up = unit(F.L(e.KN[s][None])[0]); R = frame(up, (1, 0, .01)); m = int(4500 * hair); a = rng.uniform(0, 2 * math.pi, m); h = rng.uniform(0, 1, m); o = (R @ np.stack([0 * a, np.cos(a), np.sin(a)])).T
        fur('BootFur' + s, up * (1.92 + .22 * h)[:, None] + o * (.86 + .08 * np.sin(h * 3.1))[:, None], o + up * (h - .55)[:, None] * 1.4, .34, e.FUR, 5, droop=.5)

def settle(root, names, lo, hi, amt=.125, h=.030, seed=0, mat=None, cover=.0):
    """Snow that has come to rest: rays fall from above and pile up wherever a surface is flat enough to hold it."""
    bpy.context.view_layer.update(); inv = np.array(root.matrix_world.inverted()); V, F, k = [], [], 0
    for o in kit.scene.objects:
        if o.type != 'MESH' or not o.name.startswith(names): continue
        a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', a); M = inv @ np.array(o.matrix_world); a = a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; q = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', q)
        V.append(a); F.append(q.reshape(-1, 4) + k); k += len(a)
    t = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist()); x, y = np.arange(lo[0], hi[0], h), np.arange(lo[1], hi[1], h); Z = np.full((len(x), len(y)), -99.); N = np.zeros_like(Z); dn = Vector((0, 0, -1))
    for i, a in enumerate(x):
        for j, b in enumerate(y):
            c = t.ray_cast(Vector((a, b, hi[2])), dn, hi[2] - lo[2])
            if c[0]: Z[i, j] = c[0].z; N[i, j] = c[1].z
    for _ in range(3): N[1:-1, 1:-1] = (N[1:-1, 1:-1] * 2 + N[:-2, 1:-1] + N[2:, 1:-1] + N[1:-1, :-2] + N[1:-1, 2:]) / 6
    S = Z.copy()   # level out small ledges so drifts bridge them
    for _ in range(10):
        A = 0; C = 0
        for ax_, sh_ in ((0, 1), (0, -1), (1, 1), (1, -1)): O = np.roll(S, sh_, ax_); w_ = np.abs(O - S) < h * 3; A = A + O * w_; C = C + w_
        S = np.where(C > 0, (S + A) / (1 + C), S)
    X, Y = np.meshgrid(x, y, indexing='ij'); P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1); n = (fbm(P + seed, 1.1, 4, 3) * .75 + .55 * fbm(P + seed, 4.5, 3, 9)).reshape(Z.shape); T_ = amt * ss(N, .60, .97) * (ss(n, -.22 - cover, .75 - cover) * 1.2) + .14 * amt * fbm(P + seed, 9, 2, 5).reshape(Z.shape) * ss(n, -.1, .3) - .014
    P[:, 2] += (T_ + np.clip(S - Z, 0, .12) * ss(T_, 0, .06)).ravel(); g = T_ > 0; q = np.arange(len(P)).reshape(Z.shape); Q = np.stack([q[:-1, :-1], q[1:, :-1], q[1:, 1:], q[:-1, 1:]], -1); zz = np.stack([Z[:-1, :-1], Z[1:, :-1], Z[1:, 1:], Z[:-1, 1:]], -1)
    ok = (g[:-1, :-1] | g[1:, :-1] | g[1:, 1:] | g[:-1, 1:]) & (np.ptp(zz, axis=-1) < h * 2.4) & (zz.min(-1) > -50); Q = Q[ok]
    if not len(Q): return
    u, iv = np.unique(Q, return_inverse=True); kit.parent = root; return mesh('SettledSnow', P[u], iv.reshape(-1, 4), mat)

# ---------- pictures ----------
HORIZON = (.078, .104, .138)
def haze(m, start=26, dist=48):
    """Cold air between the camera and far things."""
    n, l = m.node_tree.nodes, m.node_tree.links; out = n['Material Output'].inputs[0]; src = out.links[0].from_socket; cd = n.new('ShaderNodeCameraData'); s = Sh.__new__(Sh); s.n, s.l = n, l
    f = s.M('SUBTRACT', 1., s.M('EXPONENT', s.M('MULTIPLY', s.M('MAXIMUM', s.M('SUBTRACT', cd.outputs['View Distance'], float(start)), 0.), -1 / dist))); em = n.new('ShaderNodeEmission'); em.inputs[0].default_value = (*HORIZON, 1); mx = n.new('ShaderNodeMixShader')
    l.new(f, mx.inputs[0]); l.new(src, mx.inputs[1]); l.new(em.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], out); return m

def studio(root, view):
    w = Sh('SnowField'); 
    s = 90; n = 520; x = np.linspace(-1, 1, n); x = np.sign(x) * np.abs(x) ** 3 * s; X, Y = np.meshgrid(x, x, indexing='ij'); p = np.stack([X.ravel(), Y.ravel(), 0 * X.ravel()], 1)
    r = np.hypot(p[:, 0], p[:, 1]); z = .30 * fbm(p, .22, 3, 4) * ss(r, 1, 7) + .05 * fbm(p, 1.3, 4, 8) + ss(r, 14, 90) * 7 * (fbm(p, .035, 3, 2) + .25)
    q = POSES['ready' if view != 'aim' else 'aim']['foot']; tracks = [(V3(*a), y) for a, y in q]; tracks += [(V3(-4.3 - 4.1 * i, (1.3 if i % 2 else -1.1) + .25 * i, 0), -4 + 6 * (i % 3)) for i in range(5)]
    for a, y in tracks:
        l = (p - a * V3(1, 1, 0)) @ rotz(y); d = np.hypot(np.maximum(np.abs(l[:, 0] - .6) - .85, 0), l[:, 1]) - .62; z += -.30 * ss(-d, -.10, .12) + .15 * np.exp(-((d - .24) / .18) ** 2) * (1 + 1.4 * vnoise(p, 2.5, 5) + .8 * vnoise(p, 6, 3))
    z += .035 * fbm(p, 2.6, 4, 11) * ss(r, 90, 5) + .05 * np.abs(vnoise(p * V3(1, .35, 1), .9, 6)); p[:, 2] = z + .26; i = np.arange((n - 1) * n).reshape(n - 1, n)[:, :-1].ravel(); kit.parent = None; o = mesh('Snow', p, np.stack([i, i + n, i + n + 1, i + 1], 1), haze(snowmat('GroundSnow', (.50, .56, .64))))
    rng = np.random.default_rng(5); fl = kit.glow('Flake', (.75, .85, 1), .28); V, F = [], []
    for j in range(420):   # falling snow, thickest behind him
        c = V3(rng.uniform(-22, 12), rng.uniform(-14, 14), rng.uniform(0, 22)); rr = rng.uniform(.016, .036); b = len(V)
        if np.linalg.norm(c - np.array(VIEWS[view][0])) < 13: continue
        V += [c + rr * V3(*v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]; F += [(b + i_, b + j_, b + k_) for i_ in (0, 1) for j_ in (2, 3) for k_ in (4, 5)]
    if view in ('full', 'back', 'aim'): mesh('Flakes', V, F, fl)
    # broken ice towers and a few far camp lamps
    ice = haze(paint('IceRock', (.13, .16, .20), .55, chip=0, frost=.8)); lamp = kit.glow('FarLamp', (1, .42, .12), 30); c0 = np.array(VIEWS[view][0]); fw = np.array(VIEWS[view][1]) - c0; fw[2] = 0; fw = unit(fw); sd = np.cross(V3(0, 0, 1), fw)
    for j, (al, dist, hh, w) in enumerate(((-.36, 62, 17, 6.5), (-.24, 85, 26, 9), (-.05, 110, 15, 12), (.20, 74, 13, 8), (.34, 60, 24, 7), (.46, 90, 30, 10), (-.5, 80, 22, 10))):
        b = (c0 + fw * dist + sd * dist * al) * V3(1, 1, 0); tl = V3(rng.uniform(-.2, .2), rng.uniform(-.2, .2), 1)
        def ice_f(q, b=b, hh=hh, w=w, tl=tl):
            p = q - b; t = p[:, 2] / hh; r = np.maximum(np.abs((p - p[:, 2:3] * tl) @ unit(V3(1, .5, 0))) * 1.0, np.abs((p - p[:, 2:3] * tl) @ unit(V3(-.4, 1, 0)))) - w * .5 * (np.maximum(1.05 - t, 0) ** .8 + .7 * np.exp(-np.maximum(p[:, 2] - 1, 0) / 1.8)) * (1 + .5 * vnoise(q, .12, 3)) + 1.6 * np.abs(vnoise(q * V3(1, 1, .35), .28, 5)) * 1.2; return np.maximum(r * .6, p[:, 2] - hh)
        kit.parent = None; sculpt('IceTower', ice_f, b - V3(w, w, 9), b + V3(w, w, hh + 1) + np.abs(tl) * V3(hh, hh, 0), .55, ice, .5)
    for al, dist, z_ in ((-.30, 46, 1.6), (-.275, 48, 1.4), (.27, 52, 2.6), (.13, 60, 2.2)): b = c0 + fw * dist + sd * dist * al; b[2] = z_ + 1.5; sculpt('FarLamp', lambda q, b=b: np.linalg.norm(q - b, axis=1) - .10, b - .2, b + .2, .04, lamp)
    W = bpy.data.worlds.new('Sky'); kit.scene.world = W; W.use_nodes = True; k = Sh.__new__(Sh); k.n, k.l = W.node_tree.nodes, W.node_tree.links; k.tc = k.n.new('ShaderNodeTexCoord').outputs['Generated']
    x = k.n.new('ShaderNodeSeparateXYZ'); k.l.new(k.tc, x.inputs[0]); z = x.outputs[2]; c = k.mix(k.ramp(z, 0, .30), HORIZON, (.040, .058, .086)); c = k.mix(k.ramp(z, .22, .8), c, (.014, .020, .034))
    cl = k.noise(2.6, 7, (1, 1, 4.5), .6); c = k.mix(k.M('MULTIPLY', k.ramp(cl, .46, .72), k.ramp(z, .02, .16, 0, .75)), c, (.105, .125, .155))
    gd = unit(fw + sd * (.20 if view != 'back' else -.25) + V3(0, 0, .07)); dt = k.n.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; k.l.new(k.tc, dt.inputs[0]); dt.inputs[1].default_value = gd; c = k.mix(k.M('MULTIPLY', k.M('POWER', k.M('MAXIMUM', dt.outputs['Value'], 0.), 34.), .6), c, (.24, .205, .18)); k.put(k.n['Background'].inputs[0], c)

VIEWS = {   # camera, target, lens, f-stop, picture shape
    'full': ((23, -17, 11.5), (.45, .15, 9.2), 49, 5.6, 1.2), 'bust': ((10.4, -5.4, 16.3), (.75, -.10, 15.25), 56, 4, .86), 'back': ((-24.5, -7.5, 13.5), (-.6, 0, 9.4), 44, 6, 1.2), 'hands': ((9.5, -4.5, 12.6), (2.7, .5, 11.9), 60, 8, .7), 'aim': ((17, 11.5, 14.6), (2.0, -.1, 13.6), 50, 4, .72),
}
def scene(view, heat=0, fire=0):
    pose = 'aim' if view == 'aim' else 'ready'; src = open(__file__).read().split('# ---------- pictures')[0] + open(blaster.__file__).read() + open(kit.__file__).read()
    fn = os.path.join(CACHE, hashlib.md5((src + pose + repr((heat, fire))).encode()).hexdigest() + '.blend')   # the built trooper is kept, so other cameras are quick
    if os.path.exists(fn): bpy.ops.wm.open_mainfile(filepath=fn); kit.scene = bpy.context.scene; root = kit.scene.objects['Soldier']
    else: root = build(pose, HEAT=heat, fire=fire); bpy.ops.wm.save_as_mainfile(filepath=fn)
    studio(root, view); loc_, tgt, lens, f, asp = VIEWS[view]; m = -1 if view == 'aim' else 1
    if view == 'back':
        area((-12, 14, 16), (0, 0, 11), 9, 5200, (.62, .78, 1)); area((10, -13, 7), (0, 0, 11), 3, 5200, (1, .50, .20)); area((-16, -10, 10), (0, 0, 10), 12, 1100, (.62, .75, 1))
    else:
        area((12, 12 * m, 17), (0, 0, 12), 7, 4600, (.66, .80, 1)); area((-11, -11 * m, 9), (0, 0, 12), 3, 9500, (1, .48, .18)); area((-10, 12 * m, 14), (0, 0, 13), 5, 6500, (.55, .74, 1)); area((18, -14 * m, 13), (0, 0, 11), 8, 2100, (.66, .78, 1))
    camera(loc_, tgt, lens, f)
    return dict(aspect=asp, exposure=.3 if view == 'bust' else .28)

def game_ready(budget=147000):
    """Trims the sculpt to a game budget and turns the procedural paint into vertex colors, which survive the export."""
    objs = [o for o in kit.scene.objects if o.type in ('MESH', 'CURVE', 'FONT')]; dg = lambda: bpy.context.evaluated_depsgraph_get()
    for o in objs:
        for m in o.modifiers:
            if m.type == 'SUBSURF': m.show_viewport = m.show_render = False
            if m.type == 'BEVEL': m.segments = 1; m.show_viewport = o.name.startswith(('Receiver', 'Frame', 'Muzzle', 'Grip'))
        if o.type == 'CURVE': o.data.bevel_resolution = 0; o.data.resolution_u = 3
    dg().update(); size = {}
    for o in objs: me = o.evaluated_get(dg()).to_mesh(); me.calc_loop_triangles(); size[o] = len(me.loop_triangles)
    big = {o: n for o, n in size.items() if n > 400 and o.type == 'MESH'}; fixed = sum(size.values()) - sum(big.values()); area_ = {o: sum(p.area for p in o.data.polygons) ** .5 * (1.6 if o.name.startswith(('Helmet', 'Glove', 'Parka', 'Sleeve', 'Breather', 'Pauldron')) else .5 if 'Snow' in o.name else 1) for o in big}; k = max(budget - fixed, budget * .3) / sum(area_.values())
    for o, n in big.items():
        r = min(1, k * area_[o] / n); d = o.modifiers.new('lod', 'DECIMATE'); d.ratio = max(r, .004)
    print('small parts', fixed, 'sculpted parts', sum(big.values())); flat = {}
    for m in list(bpy.data.materials):
        if not m.use_nodes or 'Principled BSDF' not in m.node_tree.nodes or m.name in ('SlitAmber',): continue
        b = m.node_tree.nodes['Principled BSDF']; mx = [n for n in m.node_tree.nodes if n.type == 'MIX' and n.data_type == 'RGBA' and not n.inputs[6].is_linked]
        if not b.inputs['Base Color'].is_linked: continue
        c, w = (np.array(mx[0].inputs[6].default_value[:3]), np.array(mx[0].inputs[7].default_value[:3])) if mx else (np.array(b.inputs['Base Color'].default_value[:3]),) * 2
        if m.name == 'ClearLens': c = w = np.array((.02, .05, .075))
        f = bpy.data.materials.new('M_' + m.name); f.use_nodes = True; p = f.node_tree.nodes['Principled BSDF']; ca = f.node_tree.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'; f.node_tree.links.new(ca.outputs[0], p.inputs['Base Color'])
        p.inputs['Roughness'].default_value = .85 if any(x in m.name for x in ('Cloth', 'Pants', 'Canvas', 'Web', 'Fur')) else .5; p.inputs['Metallic'].default_value = .85 if any(x in m.name for x in ('Iron', 'Brass', 'Steel')) else 0; flat[m] = (f, c, w)
    for o in objs:
        if o.type != 'MESH': continue
        me = o.data; ms = [m for m in me.materials]; n = len(me.vertices); c, w = (flat[ms[0]][1:] if ms and ms[0] in flat else (np.ones(3) * .8,) * 2); at = lambda k_: (lambda a: (me.attributes[k_].data.foreach_get('value', a), a)[1])(np.empty(n, np.float32))[:, None] if k_ in me.attributes else np.zeros((n, 1))
        co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); g = .85 + .3 * fbm(co.reshape(-1, 3), 1.5, 4)[:, None]; e, v = np.clip(at('edge') * 1.6, 0, 1), np.clip(at('cav') * 1.3, 0, 1); col = (c * g * (1 - .75 * v) * (1 - e * .6) + (w + .06) * e * .6)
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.concatenate([np.clip(col, 0, 1), np.ones((n, 1))], 1).astype(np.float32).ravel()); me.color_attributes.active_color = ca
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m in flat: o.data.materials[i] = flat[m][0]

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '../models'; os.makedirs(out, exist_ok=True); kit.reset(); build(hair=1.0); game_ready()
    kit.export(out + '/soldier.glb', {'SM_Soldier_Glow': lambda n: n.startswith(('SlitGlass', 'HeaterCoil', 'PackLED')), 'SM_Soldier': lambda n: True})
