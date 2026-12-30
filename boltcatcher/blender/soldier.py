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

def sculpt(name, f, lo, hi, h, mat, e=.05, extra=None):
    """Distance function -> mesh, with 'edge' (convex, wears first) and 'cav' (crevice, holds dirt) stored on the points."""
    v, q = nets(f, lo, hi, h)
    for _ in range(3): g, L = grad(f, v); v = v - g * np.clip(f(v) / L, -h, h)[:, None] * .9
    g, L = grad(f, v); edge = np.clip(1 + f(v - g * e) / e / np.minimum(L, 1), 0, 1); cav = np.clip(1 - f(v + g * e * 1.6) / (e * 1.6) / np.minimum(L, 1), 0, 1)
    return mesh(name, v, q, mat, {'edge': edge, 'cav': cav, **(extra(v) if extra else {})}, g)

def curvature(v, q, it=3):
    """Convex / hollow amount of any mesh, for cloth."""
    e = np.concatenate([q[:, [i, (i + 1) % q.shape[1]]] for i in range(q.shape[1])]); e = np.concatenate([e, e[:, ::-1]]); n = np.bincount(e[:, 0], minlength=len(v))[:, None] + 1e-6
    nor = np.zeros_like(v); fn = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, -1]] - v[q[:, 1]])
    for i in range(q.shape[1]): np.add.at(nor, q[:, i], fn)
    nor /= np.linalg.norm(nor, axis=1, keepdims=True) + 1e-9; s = v.copy()
    for _ in range(it): a = np.zeros_like(v); np.add.at(a, e[:, 0], s[e[:, 1]]); s = a / n
    c = ((v - s) * nor).sum(1); return c, nor

# ---------- cloth ----------
def cloth(name, f, lo, hi, h, keep, seams, pins, mat, body, grow=.12, tight=.0, frames=26, pressure=0, thick=.05, stiff=(18, .4), extra=None, sub=1, wind=None, gravity=1, press=None, uv=None, curve=14):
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
    if frames == 0: pass   # already sculpted into its folds
    elif os.path.exists(fn): v = np.load(fn)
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
    c, nor = curvature(v, q); o = mesh(name, v, q, mat, {'edge': np.clip(c * curve, 0, 1), 'cav': np.clip(-c * curve, 0, 1), 'seam': sw, **(uv(rest) if uv else {})})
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
    def wz(s): n = s.n.new('ShaderNodeNewGeometry'); x = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(n.outputs['Position'], x.inputs[0]); return x.outputs[2]
    def soak(s, col, rough):
        """The bottom of the legs is wet through where snow has melted and frozen again."""
        w = s.ramp(s.M('ADD', s.wz(), s.M('MULTIPLY', s.M('SUBTRACT', s.noise(1.6, 5), .5), 2.2)), 3.1, 2.0); return s.mix(s.M('MULTIPLY', w, .62), col, (.012, .012, .013)), s.M('SUBTRACT', rough, s.M('MULTIPLY', w, .38))
    def powder(s, col, rough, amt):
        """Fine blown snow: separate grains, thickest on top."""
        f = s.M('MULTIPLY', s.ramp(s.noise(48, 3, rough=.75), .60 - amt * .16, .68 - amt * .14), s.M('MULTIPLY', s.ramp(s.up(), -.25, .75), s.ramp(s.noise(1.3, 5), .36, .60))); return s.mix(f, col, (.68, .74, .82)), rough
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
    if name in ('OldLeather', 'Rubber'): c, r = s.soak(c, r)
    c, r, mt, f = s.frost(c, r, mt, frost, s.noise(3.4, 10, rough=.7)); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.put(s.b.inputs['Metallic'], mt)
    h = s.M('SUBTRACT', s.M('MULTIPLY', fine, .22), s.M('ADD', s.M('MULTIPLY', w1, .7), s.M('MULTIPLY', s2, .5))); h = s.M('ADD', h, s.M('MULTIPLY', f, 1.0)); h = s.M('ADD', h, s.M('MULTIPLY', s.noise(1.6, 9, rough=.7), 1.6)); s.put(s.b.inputs['Normal'], s.bump(h, .6, .018)); return s.m

def fabric(name, color, worn, grain=85, frost=.14, sheen=.12, rough=.95, coarse=1.0, dirt=(.03, .026, .022)):
    s = Sh(name); med = s.noise(2.6, 8, rough=.6); big = s.noise(.7, 3); vor = s.n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = grain; s.l.new(s.tc, vor.inputs['Vector']); g = vor.outputs['Distance']
    c = s.mix(s.ramp(big, .3, .7), color, mix(color, dirt, .5)); w = s.ramp(s.M('ADD', s.attr('edge'), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .7)), .22, .95, 0, .7); c = s.mix(w, c, worn)
    c = s.mix(s.ramp(s.M('ADD', s.attr('cav'), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .25)), .1, .8, 0, .85), c, mix(color, (0, 0, 0), .75)); c = s.mix(s.ramp(g, .1, .6, .35, 0), c, mix(color, (0, 0, 0), .8))
    c, r = s.soak(c, rough); c, r = s.powder(c, r, .35); c, r, mt, f = s.frost(c, r, 0., frost, med); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.b.inputs['Sheen Weight'].default_value = sheen; s.b.inputs['Sheen Roughness'].default_value = .4; s.b.inputs['Specular IOR Level'].default_value = .04
    h = s.M('ADD', s.M('MULTIPLY', g, -.5 * coarse), s.M('MULTIPLY', s.noise(5, 6, rough=.6), .8)); s.put(s.b.inputs['Normal'], s.bump(h, .55, .025)); return s.m

def canvas(name, color, worn, thread=.030, frost=.12, rough=.86, powder=.5):
    """Waxed canvas: a real over-under weave that follows the cloth, slubs, rubbed folds and pale stitching beside every seam."""
    s = Sh(name); u, v, sd, al = (s.attr(k) for k in ('cu', 'cv', 'sd', 'al')); med = s.noise(1.7, 8, rough=.6); big = s.noise(.45, 3); K = 2 * math.pi / thread
    a = s.M('SINE', s.M('MULTIPLY', u, K)); b = s.M('SINE', s.M('MULTIPLY', v, K)); wv = s.M('MULTIPLY', a, b); cmb = s.n.new('ShaderNodeCombineXYZ'); s.l.new(s.M('MULTIPLY', u, 52.), cmb.inputs[0]); s.l.new(s.M('MULTIPLY', v, 1.2), cmb.inputs[1]); cm2 = s.n.new('ShaderNodeCombineXYZ'); s.l.new(s.M('MULTIPLY', u, 1.2), cm2.inputs[0]); s.l.new(s.M('MULTIPLY', v, 52.), cm2.inputs[1])
    sl = []
    for c_ in (cmb, cm2): n = s.n.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1; n.inputs['Detail'].default_value = 3; s.l.new(c_.outputs[0], n.inputs['Vector']); sl.append(n.outputs[0])
    slub = s.M('ADD', sl[0], sl[1]); c = s.mix(s.ramp(big, .35, .65), color, mix(color, (.05, .045, .038), .30)); c = s.mix(s.ramp(slub, .80, 1.30, 0, .30), mix(color, (0, 0, 0), .10) if 0 else c, worn); och = s.ramp(s.attr('pr'), .004, .018); dye = s.mix(s.ramp(med, .35, .7), (.150, .078, .020), (.095, .050, .016)); c = s.mix(och, c, dye); worn = s.mix(och, worn, (.33, .215, .085)); c = s.mix(s.ramp(wv, -1., 1., .16, 0.), c, mix(color, (0, 0, 0), .8))
    rub = s.ramp(s.M('ADD', s.attr('edge'), s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .9)), .30, .95, 0, .75); c = s.mix(rub, c, worn); c = s.mix(s.ramp(s.attr('cav'), .08, .8, 0, .72), c, mix(color, (0, 0, 0), .8))
    stain = s.ramp(s.M('ADD', med, s.M('MULTIPLY', s.noise(6, 6), .4)), .76, .86, 0, .45); c = s.mix(stain, c, (.030, .024, .018))
    inq = s.ramp(s.attr('pr'), .13, .15)
    for sg_ in (1, -1):   # diamond quilting: one sunk line, one row of stitches lying in it
        w1, w2 = (s.M('DIVIDE', s.M('ADD', u, s.M('MULTIPLY', v, .86 * k_)), .62) for k_ in (sg_, -sg_)); dq = s.M('MULTIPLY', s.M('ABSOLUTE', s.M('SUBTRACT', s.M('FRACT', s.M('ADD', w1, 100.5)), .5)), .47); dl = s.M('MULTIPLY', s.ramp(dq, .030, .008), inq); c = s.mix(s.M('MULTIPLY', dl, .8), c, (.020, .012, .006)); c = s.mix(s.M('MULTIPLY', s.M('MULTIPLY', s.ramp(dq, .016, .010), inq), s.ramp(s.M('SINE', s.M('MULTIPLY', w2, 2 * math.pi * 4.5)), -.2, .0)), c, (.30, .22, .12))
    asd = s.M('ABSOLUTE', s.M('SUBTRACT', s.M('ABSOLUTE', sd), .070)); st = s.M('MULTIPLY', s.ramp(asd, .017, .010), s.ramp(s.M('SINE', s.M('MULTIPLY', al, 2 * math.pi / .115)), -.35, -.1)); ln = s.ramp(s.M('ABSOLUTE', sd), .020, .006); c = s.mix(s.M('MULTIPLY', ln, .75), c, mix(color, (0, 0, 0), .85)); c = s.mix(s.M('MULTIPLY', st, .85), c, (.30, .275, .22))
    c, r = s.soak(c, s.M('ADD', rough, s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .25))); c, r = s.powder(c, r, powder); c, r, mt, f = s.frost(c, r, 0., frost, s.noise(3.0, 9, rough=.68)); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.b.inputs['Specular IOR Level'].default_value = .22; s.b.inputs['Sheen Weight'].default_value = .06
    h = s.M('ADD', s.M('MULTIPLY', wv, .30), s.M('MULTIPLY', slub, .55)); h = s.M('ADD', h, s.M('MULTIPLY', st, 1.0)); h = s.M('SUBTRACT', h, s.M('MULTIPLY', ln, 1.2)); h = s.M('ADD', h, s.M('MULTIPLY', s.noise(3.5, 6, rough=.6), 1.0)); s.put(s.b.inputs['Normal'], s.bump(h, .75, .020)); return s.m

def hide(name, color, worn, rough=.66):
    """Old work-glove leather: grain, fine cracks, dull and shiny patches, pale scuffs on everything that rubs, waxed thread."""
    s = Sh(name); med = s.noise(3.0, 7); vor = s.n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 30; s.l.new(s.tc, vor.inputs['Vector']); g = vor.outputs['Distance']; ck = s.n.new('ShaderNodeTexVoronoi'); ck.feature = 'DISTANCE_TO_EDGE'; ck.inputs['Scale'].default_value = 19; s.l.new(s.tc, ck.inputs['Vector']); crk = s.M('MULTIPLY', s.ramp(ck.outputs['Distance'], .06, .0), s.ramp(s.noise(3.6, 4), .50, .68))
    c = s.mix(s.ramp(med, .35, .65), color, mix(color, (0, 0, 0), .45)); sc = s.M('MULTIPLY', s.ramp(s.noise(9, 7, (1, 1, 2.5), .7), .55, .70), s.ramp(s.noise(2.4, 3), .42, .60)); w = s.M('MAXIMUM', s.ramp(s.M('ADD', s.attr('edge'), s.M('MULTIPLY', s.M('SUBTRACT', s.noise(8, 7), .5), 1.3)), .30, .85, 0, .75), s.M('MULTIPLY', sc, .55)); c = s.mix(w, c, worn)
    c = s.mix(s.ramp(s.attr('cav'), .05, .5, 0, .92), c, mix(color, (0, 0, 0), .9)); c = s.mix(s.M('MULTIPLY', crk, .22), c, mix(color, (0, 0, 0), .8)); c = s.mix(s.attr('st'), c, (.36, .32, .24)); r = s.M('ADD', rough, s.M('MULTIPLY', s.M('SUBTRACT', med, .5), .45)); r = s.M('ADD', r, s.M('MULTIPLY', w, .10)); c, r, mt, f = s.frost(c, r, 0., .12, s.noise(3.4, 8)); s.put(s.b.inputs['Base Color'], c); s.put(s.b.inputs['Roughness'], r); s.b.inputs['Specular IOR Level'].default_value = .30
    h = s.M('ADD', s.M('MULTIPLY', g, -.7), s.M('MULTIPLY', s.noise(9, 6), 1.6)); h = s.M('SUBTRACT', h, s.M('MULTIPLY', crk, .22)); h = s.M('ADD', h, s.M('MULTIPLY', s.attr('st'), 1.5)); s.put(s.b.inputs['Normal'], s.bump(h, .65, .018)); return s.m

def driftmat(soft=False):
    """Settled snow whose rim breaks up into grains of frost instead of ending in an edge."""
    m = snowmat('DriftSnow' if not soft else 'PowderSnow'); s = Sh.__new__(Sh); s.m = m; s.n, s.l = m.node_tree.nodes, m.node_tree.links; s.b = s.n['Principled BSDF']; s.tc = s.n.new('ShaderNodeTexCoord').outputs['Object']
    t = s.attr('thick'); g = s.M('ADD', s.M('MULTIPLY', s.noise(42, 4, rough=.7), .75), s.M('MULTIPLY', s.noise(9, 4), .35)); s.put(s.b.inputs['Alpha'], s.ramp(s.M('SUBTRACT', s.M('MULTIPLY', t, 16.), g), -.36, -.22)) if not soft else s.put(s.b.inputs['Alpha'], s.ramp(s.M('ADD', s.M('SUBTRACT', s.M('MULTIPLY', t, 11.), s.M('MULTIPLY', s.noise(60, 4, rough=.75), 1.5)), .05), -.62, .55)); return m

def slitmat():
    s = Sh('SlitAmber'); x = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(s.tc, x.inputs[0]); z = x.outputs[2]; g = s.M('MULTIPLY', s.ramp(z, -.55, .05), s.ramp(z, .75, .2)); s.b.inputs['Base Color'].default_value = (.02, .006, .001, 1)
    s.put(s.b.inputs['Emission Color'], s.mix(g, (1, .125, .003), (1, .245, .011))); s.put(s.b.inputs['Emission Strength'], s.M('ADD', s.M('MULTIPLY', g, 8.), .8)); s.b.inputs['Coat Weight'].default_value = 1; s.b.inputs['Roughness'].default_value = .1; return s.m

def snowmat(name='PackedSnow', color=(.80, .85, .91)):
    s = Sh(name); s.b.inputs['Base Color'].default_value = (*color, 1); s.b.inputs['Roughness'].default_value = .8; s.b.inputs['Subsurface Weight'].default_value = .35; s.b.inputs['Subsurface Radius'].default_value = (.25, .4, .6); s.b.inputs['Subsurface Scale'].default_value = .35
    h = s.M('ADD', s.noise(9, 8, rough=.7), s.M('MULTIPLY', s.noise(45, 3), .4)); s.put(s.b.inputs['Normal'], s.bump(h, .8, .05)); return s.m

def furmat(name, root, tip):
    s = Sh(name); ci = s.n.new('ShaderNodeHairInfo'); f = s.ramp(ci.outputs['Intercept'], .15, 1.); rn = ci.outputs['Random']
    c = s.mix(f, root, tip); c = s.mix(s.M('MULTIPLY', rn, .6), c, mix(root, (0, 0, 0), .4)); c = s.mix(s.M('MULTIPLY', s.ramp(ci.outputs['Intercept'], .62, .95), s.ramp(s.noise(1.7, 5), .34, .56, .12, 1.)), c, (.80, .85, .92))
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
def groove(d, line, w=.02, dep=.045): return d + min(dep, .032) * np.exp(-(line / .023) ** 2)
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
    g = roots[rng.integers(0, n, n // 26)]; near = np.empty(n, int)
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

POSES = {   # chest yaw/lean, hip yaw/tilt, head yaw/pitch/roll, gun butt (chest space) + direction (yaw, pitch, roll), ankles and foot yaw
    'ready': dict(hip=(-.20, -.50, 9.47), yaw=-27, lean=13, roll=7, pel=-16, tilt=-18.5, fist=16, head=(-29, 3, 0), hoff=(0, 0, 0), butt=(1.60, -1.36, 14.12), gun=(21, -35, -8), foot=(((2.25, 1.80, .95), 30), ((-.70, -1.42, .95), -42)), elbow=((-.35, 1.2, -.7), (-.75, -1, -.35))),
    'aim': dict(hip=(0, 0, 9.38), yaw=-42, lean=10, roll=-4, pel=-30, tilt=0, head=(-17, 20, 17), butt=(.88, -1.68, 15.28), shrug=.38, fist=8, gun=(0, 0, 0), eye=(-.98, -.05, .847), foot=(((2.35, 1.0, .95), 4), ((-2.05, -1.55, .95), -48)), elbow=((.1, .75, -1), (-.35, -1, -.62))),
}
LENS = np.array((1.50, -.72, .20))   # where the right-hand sensor looks from, in helmet space
LA, LF, LT, LS = 3.0, 2.75, 4.45, 4.25   # upper arm, forearm, thigh, shin

def build(pose='ready', gun=True, HEAT=0, fire=0, hair=1.0, **place):
    root = group('Soldier', **place); kit.parent = root; covers.clear(); Z0 = np.zeros(3); I3 = np.eye(3); q_ = POSES[pose]
    # ---- palette ----
    SLATE = paint('SlatePaint', (.050, .062, .074), .50); RUST = paint('RustRed', (.215, .034, .016), .52, chip=1.15); IRON = paint('OldIron', (.075, .072, .070), .42, metallic=.85, base=(.42, .40, .38), frost=.12)
    BRASS = paint('SoldierBrass', (.36, .22, .075), .38, metallic=.9, base=(.75, .55, .26), frost=.05); RUBBER = paint('Rubber', (.018, .018, .019), .62, chip=0, frost=.22); BONE = paint('BonePaint', (.52, .49, .42), .6, chip=1.3, frost=.1)
    PARKA = canvas('ParkaCloth', (.088, .092, .091), (.215, .215, .205)); LINING = fabric('Lining', (.030, .031, .032), (.06, .06, .06), frost=.0); GLOVE = hide('GloveLeather', (.036, .027, .022), (.235, .185, .140)); PAD = hide('PadLeather', (.027, .021, .018), (.150, .118, .092), .72); PALM = hide('PalmSuede', (.030, .033, .036), (.17, .17, .165), .74); DRIFT = driftmat(); POWDER = driftmat(True); PANTS = fabric('SnowPants', (.060, .057, .052), (.16, .15, .135)); CANVAS = fabric('Canvas', (.135, .105, .070), (.30, .25, .18), 80); WEB = fabric('Webbing', (.062, .055, .042), (.20, .17, .125), 46, sheen=.1)
    LEATH = paint('OldLeather', (.060, .030, .017), .55, chip=.9, base=(.20, .12, .07), primer=(.11, .06, .035), frost=.15); LEATH.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0
    for l in list(LEATH.node_tree.links):
        if l.to_socket.name == 'Metallic': LEATH.node_tree.links.remove(l)
    WRAP = fabric('WrapCloth', (.17, .15, .125), (.36, .33, .28), 85, frost=.32); TORN = fabric('TornCloth', (.16, .032, .020), (.30, .10, .065), 85, frost=.3)
    BLACK = metal('Void', (.004, .004, .004), .8, wearamt=0, metallic=0); GLASS = metal('SensorGlass', (.015, .03, .05), .05, wearamt=0, metallic=0); GB = GLASS.node_tree.nodes['Principled BSDF'].inputs; GB['Coat Weight'].default_value = 1; GB['Thin Film Thickness'].default_value = 420; GB['Thin Film IOR'].default_value = 1.9; GB['Specular IOR Level'].default_value = .8
    AMBER = slitmat(); CLEAR = metal('ClearLens', (.75, .85, .95), .02, wearamt=0, metallic=0); CB = CLEAR.node_tree.nodes['Principled BSDF'].inputs; CB['Transmission Weight'].default_value = 1; CB['Coat Weight'].default_value = 1; CB['Coat Tint'].default_value = (.6, .7, 1, 1); CB['Thin Film Thickness'].default_value = 380; CB['Thin Film IOR'].default_value = 1.8; HEATG = glow('HeaterGlow', (1, .22, .03), 3.4); LED = glow('PackLight', (1, .16, .03), 9); SNOW = snowmat(); ICE = metal('IcicleIce', (.75, .86, .95), .12, wearamt=0, metallic=0); ICE.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = .85
    FUR = furmat('RuffFur', (.050, .036, .026), (.34, .27, .20)); MAT['furcard'] = fabric('FurCard', (.10, .075, .055), (.34, .27, .20))

    def dull(m, salt):   # dry worn boot surface: matt, salt tide marks round the ankle, scuffed toe
        k_ = Sh.__new__(Sh); k_.m = m; k_.n, k_.l = m.node_tree.nodes, m.node_tree.links; k_.b = k_.n['Principled BSDF']; k_.tc = k_.n.new('ShaderNodeTexCoord').outputs['Object']; src_ = k_.b.inputs['Base Color'].links[0].from_socket
        for l in list(m.node_tree.links):
            if l.to_socket.name == 'Metallic' and l.to_node == k_.b: m.node_tree.links.remove(l)
        k_.b.inputs['Metallic'].default_value = 0; h_ = k_.M('ADD', k_.wz(), k_.M('MULTIPLY', k_.M('SUBTRACT', k_.noise(2.2, 6, rough=.65), .5), .9)); tide = k_.M('MAXIMUM', k_.M('MULTIPLY', k_.ramp(k_.M('ABSOLUTE', k_.M('SUBTRACT', h_, 1.18)), .075, .0), .75), k_.M('MULTIPLY', k_.ramp(h_, 1.18, .70), .34)); tide = k_.M('MULTIPLY', tide, k_.ramp(k_.noise(11, 6, rough=.7), .36, .62, .15, 1.))
        x_ = k_.n.new('ShaderNodeSeparateXYZ'); k_.l.new(k_.tc, x_.inputs[0]); sc = k_.M('MULTIPLY', k_.ramp(x_.outputs[0], 1.15, 1.85), k_.ramp(k_.M('MAXIMUM', k_.noise(5, 7, (1, 3.5, 1.2), .72), k_.noise(13, 5, (3, 1, 1), .7)), .54, .66))
        c = k_.mix(k_.M('MULTIPLY', sc, .70), src_, (.21, .165, .125)); c = k_.mix(k_.M('MULTIPLY', tide, salt), c, (.46, .45, .42)); k_.put(k_.b.inputs['Base Color'], c); k_.put(k_.b.inputs['Roughness'], k_.ramp(k_.noise(4, 6), .3, .7, .62, .80)); k_.b.inputs['Specular IOR Level'].default_value = .3; return m
    BOOT = dull(paint('BootLeather', (.058, .031, .019), .7, chip=.7, base=(.20, .12, .07), primer=(.11, .06, .035), frost=.12), .85); BOOTR = dull(paint('BootRubber', (.022, .021, .021), .72, chip=0, frost=.14), .7)
    STEELS = IRON; FLAG = fabric('FlagCloth', (.16, .032, .020), (.30, .10, .065), 85, frost=.22); k_ = Sh.__new__(Sh); k_.m = FLAG; k_.n, k_.l = FLAG.node_tree.nodes, FLAG.node_tree.links; k_.b = k_.n['Principled BSDF']; k_.tc = k_.n.new('ShaderNodeTexCoord').outputs['Object']
    src_ = k_.b.inputs['Base Color'].links[0].from_socket; k_.put(k_.b.inputs['Base Color'], k_.mix(k_.M('MULTIPLY', k_.ramp(k_.attr('sym'), .35, .65), k_.ramp(k_.noise(5.5, 7, rough=.7), .36, .58, .12, .72)), src_, (.44, .39, .30)))   # faded paint, rubbed away in patches
    # ---- skeleton ----
    hipc = V3(*q_['hip']); P0 = V3(0, 0, 9.9); RT = rotz(q_['yaw']) @ roty(q_['lean']) @ rotx(q_.get('roll', 0)); RP = rotz(q_['pel']) @ rotx(q_['tilt'])
    torso = Rig('Torso', RT, hipc - RT @ P0, root); pel = Rig('Pelvis', RP, hipc - RP @ P0, root)
    neck = V3(.12, 0, 15.6); hy, hp, hr = q_['head']; RH = rotz(hy) @ roty(hp) @ rotx(hr); hc = V3(.30, 0, 17.05)
    gy, gp, gr = q_['gun']; RG = frame((math.cos(math.radians(gp)) * math.cos(math.radians(gy)), math.cos(math.radians(gp)) * math.sin(math.radians(gy)), math.sin(math.radians(gp)))) @ rotx(gr); go = torso.W(V3(*q_['butt'])) - RG @ V3(-2.93, 0, 0); gunr = Rig('GunFrame', RG, go, root)
    ht = torso.W(neck) + RH @ (hc - neck)
    if 'eye' in q_: t_ = gunr.W(V3(*q_['eye'])) - RH @ LENS; print('  neck stretch', np.round(t_ - ht, 2)); ht = t_
    head = Rig('Helmet', RH, ht, root)
    SH, EL, WR, HP, KN, AN = {}, {}, {}, {}, {}, {}
    for s, k, wl in (('L', 1, (1.58, .50, -.50)), ('R', -1, (-1.62, -.50, -.56))):
        SH[s] = torso.W(V3(0, 1.88 * k, 14.7) + (V3(-.10, 0, q_.get('shrug', 0)) if k < 0 and 'shrug' in q_ else 0)); WR[s] = gunr.W(V3(*wl)); EL[s] = bend(SH[s], WR[s], LA, LF, V3(*q_['elbow'][0 if k > 0 else 1]))
        (a, fy) = q_['foot'][0 if k > 0 else 1]; AN[s] = V3(*a); HP[s] = pel.W(V3(0, .92 * k, 9.75)); KN[s] = bend(HP[s], AN[s], LT, LS, rotz(fy) @ V3(1, .05 * k, 0))

    print('  knee bend L/R', [round(180 - math.degrees(math.acos(np.clip(unit(HP[s] - KN[s]) @ unit(AN[s] - KN[s]), -1, 1)))) for s in 'LR'], 'hip drop', round(HP['R'][2] - HP['L'][2], 2))
    # ---- body fields ----
    def fTorso(p):
        q = torso.L(p); d = smin(ell(q, V3(.02, 0, 13.35), (1.42, 1.98, 2.15)), ell(q, V3(.08, 0, 11.4), (1.40, 1.66, 1.7)), .8)
        d = smin(d, cone(q, V3(0, .3, 15.15), V3(0, 1.75, 14.75), .72, .86), .6); d = smin(d, cone(q, V3(0, -.3, 15.15), V3(0, -1.75, 14.75), .72, .86), .6)
        for s in 'LR': d = smin(d, cone(p, SH[s], SH[s] + unit(EL[s] - SH[s]) * .9, .82, .68), .4)
        for s in 'LR': d = smin(d, cone(p, HP[s] + V3(0, 0, .2), HP[s] + (KN[s] - HP[s]) * .8, 1.40, 1.55), 1.3)
        return smin(d, ell(pel.L(p), V3(-.05, 0, 9.9), (1.42, 1.75, 1.7)), .8)
    def fArm(s): return lambda p: smin(cone(p, SH[s], EL[s], .84, .64), cone(p, EL[s], WR[s], .66, .47), .40)
    def fLeg(s): return lambda p: smin(cone(p, HP[s], KN[s], 1.23, 1.00), cone(p, KN[s], AN[s] + V3(0, 0, .6), .95, .80), .5)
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
    for o in list(kit.scene.objects):
        if o.name.startswith('SightBore'): o.hide_render = o.hide_viewport = True; o.display_type = 'WIRE'   # drilling tool left over from the sight: never shown
    hands(locals()); furs(locals())
    c = torso.W(V3(0, 0, 14)); settle(root, ('Parka', 'HelmetShell', 'CrownBand', 'SensorMount', 'Bedroll', 'Breastplate', 'HeaterBox', 'Breather', 'PortRing', 'Oxygen', 'Pack', 'Pouch'), c - V3(3.6, 4.4, 5.5), c + V3(3.8, 4.4, 5), mat=DRIFT, block=('Sleeve', 'Glove', 'Cuff', 'Forearm', 'Elbow', 'Pauldron'))
    settle(root, ('Pauldron',), c - V3(3.6, 4.4, 5.5), c + V3(3.8, 4.4, 5), .10, seed=2, mat=POWDER, cover=.10, soft=1, block=('Helmet', 'Hose', 'Pack'))
    for s in 'LR': c = AN[s] + V3(.5, 0, 0); settle(root, ('BootUpper', 'ToeCap', 'BootStrap'), c - V3(2, 2, 1), c + V3(2.2, 2, 1.3), .055, h=.024, seed=9, mat=DRIFT, cover=.12, block=('Shin', 'Trouser'))
    for s in 'LR': c = KN[s]; settle(root, ('Knee', 'Trouser', 'Parka', 'TornCloth', 'Pouch'), c - V3(1.7, 1.7, 1.2), c + V3(1.7, 1.7, 1.3), .09, seed=4, mat=DRIFT)
    root['slit'] = [*head.W(V3(1.62, .25, .10))]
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
    heater(e)
    # pauldrons: big three-lame slate one on the left, a single rust-red cap on the right
    for s, k in (('L', 1), ('R', -1)):
        U = e.UA[s]; U.on(); body = lambda p, s=s: smin(e.fArm(s)(p), e.fTorso(p) + .05, .3)
        ang = lambda q: np.arctan2(q[:, 1], q[:, 0]); lw = 1.55 if s == 'L' else 1.30   # quilted pad that fills the space under the plates
        U.shell('PauldronPad' + s, body, lambda q: np.maximum(poly(ang(q) * .95, q[:, 2], [(-1.22, lw), (1.22, lw), (1.3, 3.5), (.7, 3.66), (-.7, 3.66), (-1.3, 3.5)], .08), -(q[:, 0] - .05)), .13, .20, e.LINING, (0, -1.7, 1.0), (2, 1.7, 4), .055, .10, 0, cover=False, detail=lambda q, d_, x: groove(x, (q[:, 2] % .3) - .15, .02, .05))
        n = 3 if s == 'L' else 2; top = 3.72
        for i in range(n):
            z1 = top - i * .74; z0 = z1 - (.98 if s == 'L' else 1.20) - (.25 if i == 0 else 0); w = (1.15 if s == 'L' else 1.22) - i * .06
            ang = lambda q: np.arctan2(q[:, 1], q[:, 0])
            r = lambda q, z0=z0, z1=z1, w=w: np.maximum(poly(ang(q) * .95, q[:, 2], [(-w, z0 + .16), (-w * .55, z0), (w * .55, z0), (w, z0 + .16), (w * 1.05, z1 - .2), (w * .7, z1), (-w * .7, z1), (-w * 1.05, z1 - .2)], .05), -(q[:, 0] - .1))
            dt = None
            if i == 0: dt = lambda q, d_, x, s=s: groove(x, np.abs(ang(q)) * .95 - (.84 if s == 'L' else .5), .02, .05)
            U.shell('Pauldron%s%d' % (s, i), body, r, (.38 if s == 'L' else .32) - i * .075, .12, [e.SLATE, e.SLATE, e.RUST][i] if s == 'L' else [e.RUST, e.IRON][i], (0, -1.7, z0 - .2), (2.1, 1.7, z1 + .3), .030, detail=dt)
            for yy in (-.8, .8): stud(U, body, V3(2 * math.cos(yy * w), 2 * math.sin(yy * w), z0 + .3), V3(-math.cos(yy * w), -math.sin(yy * w), 0), .46 - (.06 if s == 'R' else 0) - i * .075, .05, e.IRON)
        if s == 'L':   # numeral stripes
            for j in range(2): U.shell('ShoulderMark', body, lambda q, j=j: poly(ang(q) * .95, q[:, 2], [(-.66 + j * .22, 2.88), (-.56 + j * .22, 2.88), (-.42 + j * .22, 3.36), (-.52 + j * .22, 3.36)], .01), .455, .02, e.BONE, (.3, -.8, 2.8), (2, .8, 3.7), .03, .01, 0, cover=False)
        if s == 'R': stencil(U, body, '4TH', (1.75, .30, 2.86), (0, 1, 0), (0, 0, 1), (-1, 0, 0), .40, .40, e.BONE)
        if s == 'L': stencil(U, body, '07', (1.75, .42, 3.05), (-.24, 1, 0), (0, 0, 1), (-1, -.24, 0), .455, .56, e.BONE)
        F = e.FA[s]; F.on(); fb = e.fArm(s)   # elbow cop and forearm guard
        F.shell('ElbowCop' + s, fb, lambda q: np.maximum(np.sqrt((q[:, 1] * 1.15) ** 2 + (q[:, 2] - LF) ** 2) - .54, -q[:, 0]), .15, .10, e.IRON, (0, -1, LF - .9), (1.5, 1, LF + .9), .045, detail=lambda q, d_, x: groove(x - .06 * ss(-np.hypot(q[:, 1], q[:, 2] - LF), -.26, -.18), np.hypot(q[:, 1], q[:, 2] - LF) - .33, .018, .04))
        F.shell('ForearmGuard' + s, fb, lambda q: np.maximum(poly(np.arctan2(q[:, 1], q[:, 0]) * .75, q[:, 2], [(-.42, .72), (.42, .72), (.62, 1.7), (.45, 2.02), (-.45, 2.02), (-.62, 1.7)], .06), -q[:, 0]), .20, .10, e.SLATE if s == 'R' else e.RUST, (0, -1, .5), (1.4, 1, 2.2), .030, detail=lambda q, d_, x: groove(x, np.abs(q[:, 1]) - .2, .018, .04))
    # legs: knee guards, shin plates, one thigh plate
    for s, k in (('L', 1), ('R', -1)):
        S = e.SN[s]; S.on(); lb = e.fLeg(s); a = lambda q: np.arctan2(q[:, 1], q[:, 0]) * .85
        S.shell('Knee' + s, lb, lambda q: np.maximum(poly(a(q), q[:, 2], [(-.32, LS - .62), (.32, LS - .62), (.66, LS - .15), (.60, LS + .42), (.28, LS + .68), (-.28, LS + .68), (-.60, LS + .42), (-.66, LS - .15)], .08), -q[:, 0]), .22, .13, e.SLATE if s == 'L' else e.IRON, (0, -1.1, LS - .8), (1.7, 1.1, LS + .9), .045, detail=lambda q, d_, x: groove(x - .07 * ss(-poly(a(q), q[:, 2], [(-.24, LS - .32), (.24, LS - .32), (.34, LS + .2), (-.34, LS + .2)], .06), 0, .06), poly(a(q), q[:, 2], [(-.24, LS - .32), (.24, LS - .32), (.34, LS + .2), (-.34, LS + .2)], .06) - .1, .018, .04))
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
def ridge(x): return np.sqrt(np.sin(np.pi * x) ** 2 + .012)   # round back, pinched valley: how heavy cloth folds
def near(*pairs):
    """Closest seam: distance to it and how far along it we are (for the stitches)."""
    D = np.stack([np.abs(a) for a, _ in pairs]); i = D.argmin(0); return D.min(0), np.stack([b + 0 * a for a, b in pairs])[i, np.arange(D.shape[1])]

def clothes(d):
    e = NS(d); T = e.torso; Pl = e.pel; kit.parent = e.root; ZB = 10.55
    def at(p):   # angle round the body, height, sideways distance
        q = T.L(p); g = Pl.L(p); w_ = ss(q[:, 2], 10.7, 12.6); z_ = g[:, 2] * (1 - w_) + q[:, 2] * w_; lowr = z_ < ZB; x = np.where(lowr, g[:, 0], q[:, 0]); y = np.where(lowr, g[:, 1], q[:, 1]); return np.arctan2(y, x), z_, x, y
    ac = lambda z: np.interp(z, [6, 8.4, 9.6, 10.5, 12.4, 15], [-.60, -.57, -.44, -.17, .78, 1.05])   # the wrap closes on a diagonal, left shoulder to right hip
    hemz = lambda p, a: 6.0 + .14 * vnoise(np.stack([np.cos(a), np.sin(a), 0 * a], 1), 1.4, 3) + 1.62 * ss(a, -.61, -.55) * ss(a, 3.0, 1.2)   # the outer flap is cut short on the left
    def panel(p, a, z): return np.maximum(np.maximum((ac(z) + .40 - a) * 1.9, (a - 2.15) * 1.9), np.maximum(.46 - p[:, 2] + hemz(p, a), z - 12.1))   # quilted hip guard
    dia = lambda a, z: [np.abs((w_ + .5) % 1 - .5) * .47 for w_ in ((a * 1.9 + z * .86) / .62, (a * 1.9 - z * .86) / .62)]
    def seam(p):
        a, z, x, y = at(p); pn_ = panel(p, a, z); up = z > ZB; back = (np.abs(a - .0) > .85) & (pn_ > .1) & (np.abs(a) > .85) & up & (z < 14.05) & (z > 11.15); qx = a * 1.9 / .62; far = 9 + 0 * a
        return near((np.where(x > -.4, (a - ac(z)) * 1.75 - .09, far), z), (pn_ + .10, a * 1.9 + z), (np.where(pn_ > .1, (np.abs(a) - 1.78) * 1.9, far), z), (np.where(back, (np.abs((qx + .5) % 1 - .5)) * .62, far), z), (np.where(up & (np.abs(a) > .7), z - 14.10, far), a * 1.9), (p[:, 2] - hemz(p, a) - .27, a * 1.9), (np.where(~up & (np.abs(a) > 2.6), (np.pi - np.abs(a)) * 1.9, far), z))
    def press(p, x):   # cloth gives way under the butt pad and swells up round it
        if 'eye' not in e.q_: return x
        b = box(e.gunr.L(p), V3(-2.80, 0, -.005), (.15, .10, .31), None, .05); return smax(x, .012 - b, .10) - .075 * np.exp(-((b - .15) / .085) ** 2) * (np.abs(x) < .5)
    def coat(p):
        d0 = e.fTorso(p); near_ = np.abs(d0) < 1.7; out = d0.copy(); p = p[near_]
        if not len(p): return out
        d_ = d0[near_]; a, z, x, y = at(p); c = np.stack([np.cos(a), np.sin(a), z * .05], 1); t = np.clip((ZB - .1 - z) / 4.4, 0, 1); pn = panel(p, a, z); flat = (1 - .80 * np.exp(-((a - ac(z)) / .20) ** 2)) * (1 - .45 * ss(-pn, 0, .3))
        ph = 9 * np.arctan2(y / 1.2, x) / (2 * np.pi) + .42 * vnoise(c, 1.5, 2) + .22 * vnoise(p, .30, 6); am = .74 + .50 * vnoise(c, 2.1, 5)
        d_ = d_ - .10 * t - (t ** .75) * 1.35 * np.clip(am, .55, 1.1) * flat * (ridge(ph) - .62)
        gat = np.exp(-(np.abs(z - ZB) / .42) ** 1.5); d_ = d_ - gat * .055 * flat * (ridge(a * 30 / (2 * np.pi) + .5 * vnoise(c, 3, 8)) - .6) + .05 * np.exp(-((z - ZB) / .24) ** 2)   # gathers at the belt
        up = z > ZB; bl = np.exp(-((z - 11.25) / .50) ** 2) * up; d_ = d_ - bl * (.13 + .10 * flat * (ridge(5 * a / (2 * np.pi) + .55 * (z - 11) + .3 * vnoise(c, 2, 9)) - .6))
        back = ss(np.abs(a), .80, .95) * ss(pn, .02, .1) * ss(z, 11.35, 11.7) * ss(z, 14.10, 14.02); d_ = d_ - back * .085 * (ridge(a * 1.9 / .62) - .55)
        d_ = d_ - .125 * ss(a - ac(z), 0, .035) * ss(a, 2.9, 1.9); d_ = d_ - ss(-pn, 0, .05) * (.060 + .085 * ss(-pn, .06, .20) * (np.minimum(*[np.sqrt(np.clip(w_ / .235, 0, 1)) for w_ in dia(a, z)]) - .35)); hk = p[:, 2] - hemz(p, a); d_ = d_ - .055 * ss(hk, .29, .25)
        sd, _ = seam(p); d_ = d_ + .030 * np.exp(-(sd / .034) ** 2) - .012 * fbm(p, 1.9, 3, 4); out[near_] = press(p, d_); return out
    def keep(p):
        q = T.L(p); a, z, x, y = at(p); k = np.minimum(p[:, 2] - hemz(p, a), 15.62 - q[:, 2])
        for s in 'LR': u = unit(e.EL[s] - e.SH[s]); w_ = p - e.SH[s]; t_ = w_ @ u; k = np.minimum(k, .42 - t_ + 9 * ss(np.linalg.norm(w_ - np.outer(t_, u), axis=1), .84, 1.15))
        return k
    def cuv(p): a, z, x, y = at(p); sd, al = seam(p); return {'cu': a * 1.9, 'cv': z, 'sd': sd, 'al': al, 'pr': np.clip(-panel(p, a, z), -1, 1)}
    J = [e.SH['L'], e.SH['R'], e.KN['L'], e.KN['R'], e.HP['L'], e.HP['R']]; lo = np.minimum.reduce(J) - 2.6; hi = np.maximum.reduce(J) + 2.6; lo[2] = 5.4; hi[2] = 16.6; none = lambda p: 0 * p[:, 0]; T.coat = coat
    co = cloth('Parka', coat, lo, hi, .058, keep, none, none, e.PARKA, .12, frames=0, thick=.09, sub=0, extra=tuck(e.fTorso), uv=cuv, curve=22); objs = [co]
    kit.parent = e.root; sculpt('Lining', lambda p: np.maximum(hemz(p, at(p)[0]) + .75 - p[:, 2], np.minimum(np.minimum(e.fTorso(p), np.minimum(e.fArm('L')(p), e.fArm('R')(p))) + .20 + .75 * ss(p[:, 2], 10.6, 9.4), 9)), lo, hi, .13, e.LINING)
    T.sleeve = {}
    for s in 'LR':
        f = e.fArm(s); A = lambda p, s=s: e.along(p, e.SH[s], e.EL[s], e.WR[s]); p3 = np.stack([e.SH[s], e.EL[s], e.WR[s]]); o = unit(e.EL[s] - (e.SH[s] + e.WR[s]) / 2); nn = unit(np.cross(e.SH[s] - e.EL[s], e.WR[s] - e.EL[s])); sg = 1 if s == 'L' else -1
        def pol(p, s=s, o=o, nn=nn, A=A):   # angle round the arm: 0 = point of the elbow, pi = inside of the bend
            t = A(p); first = t < LA; a_, b_ = (e.SH[s], e.EL[s]), (e.EL[s], e.WR[s]); ax = np.where(first[:, None], unit(a_[1] - a_[0]), unit(b_[1] - b_[0])); r = p - np.where(first[:, None], a_[0], b_[0]); r = r - (r * ax).sum(1)[:, None] * ax
            ou = o - (ax @ o)[:, None] * ax; ou /= np.linalg.norm(ou, axis=1)[:, None]; return t, np.arctan2(r @ nn, (r * ou).sum(1))
        def sseam(p, pol=pol): t, a = pol(p); return near(((a - 1.25) * .7, t), (t - .72, a * .8), (np.where(np.abs(a) < 1.0, np.abs(np.hypot(a / .95, (t - LA) / .85) - 1) * .75, 9.), a * .8), (t - (LA + LF - .42), a * .6))
        def slv(p, f=f, pol=pol, sseam=sseam, sg=sg):
            d0 = f(p) + .02; m_ = np.abs(d0) < 1.; out = d0.copy(); p = p[m_]
            if not len(p): return out
            d_ = d0[m_]; t, a = pol(p); inn = ss(-np.cos(a), -.30, .75); w1 = .30 * vnoise(p, .9, 21)
            comp = np.exp(-((t - LA) / .62) ** 2) * inn; d_ = d_ - comp * (.25 * (ridge((t - LA) / .37 + .35 * np.cos(a * 1.0) + w1) - .60) + .05)   # stacked folds inside the elbow
            win = ss(t, .35, 1.0) * ss(t, LA + .15, LA - .7); mk = .4 + .6 * ss(vnoise(p, .55, 31 + sg), -.25, .30); d_ = d_ - win * (1 - inn * .5) * mk * .125 * (ridge(a * 3 / (2 * np.pi) + .34 * sg * t + .5 * w1) - .62)   # long pulls, shoulder to elbow
            fo = ss(t, LA + .35, LA + .9) * ss(t, LA + LF - .5, LA + LF - 1.1); d_ = d_ - fo * .075 * (ridge(a / np.pi + .85 * (t - LA) * sg + w1) - .6)   # one lazy spiral down the forearm
            cu = np.exp(-((t - (LA + LF - .75)) / .30) ** 2); d_ = d_ - cu * .10 * (ridge((t) / .30 + .25 * np.cos(a + 1) + w1) - .55)
            sd, _ = sseam(p); d_ = d_ + .026 * np.exp(-(sd / .034) ** 2) - .012 * ss(np.abs(a), 1.0, .95) * (np.hypot(a / .95, (t - LA) / .85) < 1) - .010 * fbm(p, 2.0, 3, 8); out[m_] = press(p, d_); return out
        def suv(p, pol=pol, sseam=sseam): t, a = pol(p); sd, al = sseam(p); return {'cu': a * .72, 'cv': t, 'sd': sd, 'al': al}
        objs.append(cloth('Sleeve' + s, slv, p3.min(0) - 1.3, p3.max(0) + 1.3, .050, lambda p, A=A: np.minimum(A(p) + .22, LA + LF - .12 - A(p)), none, none, e.PARKA, .12, frames=0, thick=.07, sub=0, extra=tuck(lambda p, f=f: f(p) + .02), uv=suv, curve=22)); T.sleeve[s] = (objs[-1], slv)
        f = e.fLeg(s); p3 = np.stack([e.HP[s], e.KN[s], e.AN[s]]); Bp = lambda p, s=s: e.along(p, e.HP[s], e.KN[s], e.AN[s])
        objs.append(cloth('Trouser' + s, f, p3.min(0) - 1.6, p3.max(0) + 1.6, .09, lambda p: np.minimum(Bp(p) - 1.0, LT + LS - .85 - Bp(p)), lambda p: sum(np.exp(-((Bp(p) - z) / .16) ** 2) for z in (LT + .25, LT + 1.4)), lambda p: ((Bp(p) < 1.3) | (Bp(p) > LT + LS - 1.1)) * 1., e.PANTS, .20, grow=.34, tight=.10, frames=40, gravity=1.3, stiff=(16, .14), extra=tuck(f)))
    kit.parent = e.root; bv = bvh_of(objs); bc = bvh_of([co]); T.bv = bv; T.legs = [o for o in objs if o.name.startswith('Trouser')]
    # leather tabs with a brass peg, walking down the diagonal edge
    for z, R_ in ((11.55, T), (9.55, Pl), (8.65, Pl), (7.80, Pl)):
        an_ = float(ac(z)) + .05; dr = V3(math.cos(an_), math.sin(an_), 0); r_ = 4.0
        for _ in range(60): r_ -= max(min((coat(R_.W((dr * r_ + V3(0, 0, z))[None]))[0] - .03) * .6, .5), -.2)
        c = dr * r_ + V3(0, 0, z); n, _l = grad(lambda q: coat(R_.W(q)), c[None], .25); C = Rig('Toggle', R_.R @ frame(n[0]) @ rotx(-24 if z > 9 else -4), R_.W(c), e.root); C.on()
        sculpt('ToggleTab', lambda q: smax(box(q, Z3, (.035, .34, .095), None, .03), -(np.hypot(q[:, 1] - .22, q[:, 2]) - .03), .02) - .012 * np.exp(-((np.abs(q[:, 1]) - .27) / .03) ** 2), V3(-.15, -.45, -.2), V3(.2, .45, .2), .022, e.LEATH); tube('TogglePeg', (.06, -.21, -.14), (.06, -.21, .14), .042, e.BRASS, 14, bevel=.012)
    kit.parent = e.root
    # torn field cloth hung from the belt
    an = lambda p: np.arctan2(Pl.L(p)[:, 1], Pl.L(p)[:, 0]); pz = lambda p: Pl.L(p)[:, 2]
    def f2(p):   # flat strips that lie on the coat and lift a little toward the ends
        a = an(p); w_ = np.stack([a * 2.6, p[:, 2] * .22, 0 * a], 1); lift = ss(p[:, 2], 9.6, 6.2) * (.13 + .16 * vnoise(w_, 1., 51)); return smin(T.coat(p), e.fTorso(p) - .22, .35) - .09 - lift - .035 * np.sin(p[:, 2] * 2.1 + 5 * a) * ss(p[:, 2], 9.8, 8.6) - .075 * (ridge(a * 2.7 + .10 * p[:, 2] + .35 * vnoise(p, .5, 52)) - .6) * ss(pz(p), 10.5, 9.4)
    def kt(p):
        a = an(p); c = np.stack([a * 5.5, 0 * a, 0 * a], 1); rag = 6.0 + 2.3 * np.abs(vnoise(c, .8, 9)) + .22 * vnoise(np.stack([a * 40, 0 * a, 0 * a], 1), 1., 8)
        cut = np.minimum.reduce([np.abs(a - c0 - .035 * np.sin(p[:, 2] * 1.7 + c0 * 9)) * 1.9 - (.020 + w0 * ss(p[:, 2], z0, 6.3)) + 3 * ss(p[:, 2], z0 - .05, z0 + .12) for c0, z0, w0 in ((-1.56, 9.5, .13), (-1.33, 8.5, .07), (-1.17, 9.8, .16), (-.97, 9.1, .10))])
        return np.minimum.reduce([(a + 1.76 - .10 * ss(p[:, 2], 9.5, 6.5)) * 1.9, (-.80 - .10 * ss(p[:, 2], 9.5, 6.5) - a) * 1.9, p[:, 2] - rag, 10.36 - pz(p), cut])
    objs2 = [cloth('TornCloth', f2, (-3, -4.2, 5.6), (3.2, 1.5, 11.6), .060, kt, none, none, e.TORN, .30, frames=0, thick=.028, sub=0, curve=20)]
    me = objs2[0].data; v_ = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v_); v_ = v_.reshape(-1, 3).astype(float); rim_ = v_[(kt(v_) < .03) & (v_[:, 2] < 8.6)]; rng = np.random.default_rng(6)
    for c_ in rim_[rng.integers(0, len(rim_), 110)]:   # frayed yarn: short, hanging nearly straight
        ln = rng.uniform(.07, .24); o_ = rng.normal(0, .10, 3) * ln * V3(1, 1, 0); wire('TornThread', [tuple(c_ + V3(0, 0, .03)), tuple(c_ + o_ - V3(0, 0, ln * .5)), tuple(c_ + o_ * 2.0 - V3(0, 0, ln))], rng.uniform(.005, .009), e.TORN)
    gear(e, bv, bc)

def gear(e, bv, bc):
    T = e.torso; W = lambda *a: tuple(T.W(V3(*a))); kit.parent = e.root
    ring = [tuple(e.pel.W(V3(1.9 * math.cos(a), 2.1 * math.sin(a), 10.55))) for a in np.linspace(0, 2 * math.pi, 14, False)]
    strap('Belt', ring, .42, .07, e.LEATH, bc, .03, True)
    for s, k in (('L', 1), ('R', -1)):   # harness over the shoulders and down the ribs
        strap('Harness', [W(1.75, .80 * k, 14.55), W(1.2, .85 * k, 15.3), W(.3, .92 * k, 15.75), W(-.6, .9 * k, 15.6), W(-1.4, .85 * k, 14.7), W(-1.7, .8 * k, 13.8)], .34, .05, e.WEB, bc, .05)
        strap('RibStrap', [W(1.5, 1.25 * k, 13.1), W(.7, 1.9 * k, 12.75), W(-.3, 2.0 * k, 12.6), W(-1.2, 1.4 * k, 12.6)], .26, .045, e.WEB, bc, .04)
        T.on(); tube('Buckle', (.62, 1.87 * k, 12.78), (.62, 1.98 * k, 12.78), .01, e.IRON, 6); kit.parent = e.root
        S = e.SN[s]; F = e.FA[s]; lb = bvh_of(T.legs)
        for z, w in ((LS - .25, .24), (2.85, .22), (1.45, .22)): strap('LegStrap', [tuple(S.W(V3(1.15 * math.cos(a), 1.15 * math.sin(a), z + .05 * math.cos(a)))) for a in np.linspace(.0, 2 * math.pi, 10, False)], w, .045, e.WEB, lb, .035, True)
        so, sf = T.sleeve[s]; sb = bvh_of([so]); lb = bvh_of(T.legs)
        for z, w in ((LF - .02, .2), (.98, .17), (1.80, .17)):
            strap('ArmStrap', [tuple(F.W(V3(.7 * math.cos(a), .7 * math.sin(a), z))) for a in np.linspace(0, 2 * math.pi, 12, False)], w, .035, e.WEB, sb, -.012, True, smooth=5)
            if z < 2: buckle(e, F, sf, 1.15 * k, z, w)
    # belt buckle and pouches, each sagging its own way
    HB = e.pel; T.on(); hip = lambda q: HB.L(T.W(q)); tor = lambda p_: T.L(HB.W(np.asarray(p_, float)[None]))[0]; b = V3(2.6, -.16, 10.55)   # hip frame
    for _ in range(40): b[0] -= (e.fTorso(HB.W(b[None]))[0] - .02) * .6
    # over-centre clamp: two toothed jaws bite the belt, a slanted lever locks them
    def jaws(q):
        q = q - b; y = q[:, 1] - .42 * q[:, 2]; w_ = np.stack([q[:, 0], y, q[:, 2]], 1); x = box(w_, V3(.03, 0, 0), (.05, .40, .13), None, .03)
        for k_, hh in ((-1, .33), (1, .25)): x = smin(x, box(w_, V3(.07, .31 * k_, .04 * k_), (.105, .085, hh), None, .035), .03)
        for i in range(5): x = smax(x, -box(w_, V3(.165, .31, -.16 + i * .10), (.03, .12, .014), None, .005), .01)
        return smax(x, -box(w_, V3(.10, 0, 0), (.05, .15, .06), None, .02), .02)
    bc_ = tor(b); sculpt('BeltClamp', lambda q: jaws(hip(q)), bc_ - .75, bc_ + .75, .026, e.IRON)
    lv = lambda q: smax(smin(cone(q - b, V3(.21, -.42, -.13), V3(.23, .30, .10), .070, .055), ell(q - b, V3(.24, .44, .145), (.055, .13, .095)), .08), -(np.hypot(q[:, 1] - b[1] - .45, q[:, 2] - b[2] - .148) - .040), .02)
    sculpt('ClampLever', lambda q: lv(hip(q)), bc_ - .8, bc_ + .85, .022, e.BRASS); tube('ClampPin', tor(b + V3(.10, -.42, -.13)), tor(b + V3(.31, -.42, -.13)), .045, e.IRON, 12, bevel=.012)
    for i, (a, w, h, dz, m) in enumerate([(38, .40, .50, 0, 'CANVAS'), (66, .34, .44, .03, 'LEATH'), (98, .42, .56, -.02, 'CANVAS'), (-54, .32, .42, 0, 'LEATH'), (-150, .46, .5, 0, 'CANVAS'), (150, .5, .46, 0, 'CANVAS')]):
        R = rotz(a); c = V3(*(R @ V3(2.6, 0, 0))) + V3(0, 0, 10.28 + dz)
        for _ in range(40): c -= (R @ V3(1, 0, 0)) * (e.fTorso(HB.W(c[None]))[0] - .36) * .6
        P = Rig('Pouch', HB.R @ R @ rotx((-1) ** i * 3), HB.W(c), e.root); P.on()
        pouch(e, w, h, n=i * 3 + 1, m=getattr(e, m))

def buckle(e, R_, f, a, z, w):
    d = V3(math.cos(a), math.sin(a), 0); c = d * 1.6 + V3(0, 0, z)
    for _ in range(60): c = c - d * np.clip((f(R_.W(c[None]))[0] - .035) * .6, -.2, .4)
    B = Rig('Buckle', R_.R @ frame(d), R_.W(c), e.root); B.on(); sculpt('StrapBuckle', lambda q: np.minimum(smax(box(q, Z3, (.030, .13, w * .5 + .055), None, .02), -box(q, Z3, (.1, .085, w * .5 + .005), None, .02), .015), box(q, V3(.012, 0, 0), (.016, .016, w * .5 + .03), None, .01)), V3(-.1, -.2, -.25), V3(.1, .2, .25), .016, e.BRASS); kit.parent = e.root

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
    Q = Rig('Sensor', H.R @ rotz(-7), H.W(V3(1.04, -.66, .20)), e.root); Q.on()   # squared, hooded sensor head; no porthole
    def house(q):
        g_ = .035 * q[:, 0]; x = smax(box(q * V3(1, 1, 1), V3(.10, 0, 0), (.34, .235, .205), None, .05) + g_, (q[:, 0] - .36 - .55 * q[:, 2]) * .87, .03)   # face raked back under the hood
        x = np.minimum(x, smax(np.abs(box(q, V3(.16, 0, .0), (.40, .262, .232), None, .06)) - .020, np.maximum(.02 - q[:, 2] - .22 * q[:, 0] + .05, q[:, 0] - .54), .015)); x = smax(x, -box(q, V3(.40, 0, -.005), (.24, .160, .120), None, .03), .015)
        for i in range(3): x = smax(x, -box(q, V3(-.02 + i * .075, -.24, -.06), (.016, .03, .085), None, .01), .01)
        return x
    sculpt('SensorHouse', house, (-.35, -.35, -.35), (.65, .35, .35), .016, e.IRON)
    for i in range(2): sculpt('SensorStep', lambda q, i=i: smax(np.abs(q[:, 0] - .19 - i * .035) - .012, -box(q * V3(0, 1, 1), Z3, (1, .110 + i * .024, .074 + i * .022), None, .02), .01) if 0 else np.maximum(np.maximum(np.abs(q[:, 0] - .19 - i * .035) - .012, box(q * V3(0, 1, 1), Z3, (1, .160, .120), None, .02)), -box(q * V3(0, 1, 1), Z3, (1, .105 + i * .024, .066 + i * .024), None, .02)), (.1, -.2, -.2), (.3, .2, .2), .016, e.IRON)
    sculpt('SensorGlass', lambda q: smax(box(q, V3(.13, 0, 0), (.06, .150, .110), None, .02), np.linalg.norm(q - V3(-.55, 0, 0), axis=1) - .735, .01), (0, -.2, -.2), (.3, .2, .2), .016, e.GLASS)
    for y in (-.205, .205): tube('SensorScrew', (.30, y, -.165), (.345, y, -.165), .022, e.STEELS, 10, bevel=.005)
    H.on()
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
def sole2d(q, k):
    """Outline of the boot sole seen from above; the footprints use it too."""
    w = .56 + .10 * ss(q[:, 0], .2, 1.2) - .05 * ss(q[:, 0], -.2, -.8); x = np.maximum(np.abs(q[:, 0] - .58) - (1.42 - w), 0); return np.hypot(x, (q[:, 1] - .07 * k * ss(q[:, 0], .2, 1.6))) - w

def boots(d):
    e = NS(d)
    for s, k in (('L', 1), ('R', -1)):
        F = e.FT[s]; F.on(); up = F.L(e.KN[s][None])[0]; up = unit(up); sh = lambda q: cone(q, V3(0, 0, .1), up * 2.0, .72, .86)
        out = lambda q, g=0: sole2d(q, k) - g
        def upper(q):
            x = smin(ell(q, V3(1.10, .06 * k, -.50), (1.10, .67, .46)), cone(q, V3(-.25, 0, -.35), V3(.1, 0, .2), .64, .70), .5); x = smin(x, cone(q, V3(.1, 0, .15), V3(1.15, 0, -.38), .64, .44), .4); x = smin(x, sh(q), .4); x = smax(x, -q[:, 2] - .72, .05); x = smax(x, q @ up - 1.95, .06)
            cr = np.sin((q[:, 0] * .8 - q[:, 2] * 1.1) * 11 + 2 * vnoise(q, 1.5, 3)) * np.exp(-((q[:, 0] - .75) / .5) ** 2 - ((q[:, 2] - .1) / .5) ** 2); return x - .03 * cr - .05 * fbm(q + k * 5, 1.5, 3) * ss(q[:, 2], -.6, 0)
        sculpt('BootUpper' + s, upper, (-1.2, -1.3, -1), (2.5, 1.3, 2.4), .05, e.BOOT)
        def sole(q):
            x = smax(out(q, .05), np.abs(q[:, 2] + .80) - .13, .05); lug = np.maximum(np.abs((q[:, 0] + .02) % .42 - .21) - .05, q[:, 2] + .84); x = smax(x, -np.maximum(lug, -(out(q, .05) + .18)), .02); return groove(x, q[:, 2] + .74, .015, .03)
        sculpt('BootSole' + s, sole, (-1.2, -1.1, -1.05), (2.4, 1.1, -.5), .04, e.BOOTR)
        sculpt('ToeCap' + s, lambda q: smax(np.abs(upper(q) - .04) - .03, np.maximum(np.where(q[:, 0] > 1.2, q[:, 2] + .22 - .0 * q[:, 0], q[:, 2] + .50), -.72 - q[:, 2]), .03), (-1.2, -1, -.95), (2.5, 1, 0), .04, e.BOOTR)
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
    tube('PackAerialFoot', (-2.3, .85, 14.75), (-2.3, .85, 15.05), .10, e.IRON, 16, bevel=.02); wire('PackAerial', [(-2.3, .85, 15.0), (-2.35, .87, 16.3), (-2.42, .89, 17.7), (-2.6, .92, 19.6)], .034, e.IRON); pennant(e)
    tube('PackLamp', (-2.62, .30, 14.45), (-2.72, .30, 14.45), .075, e.IRON, 20); tube('PackLED', (-2.71, .30, 14.45), (-2.735, .30, 14.45), .045, e.LED, 16, bevel=0)
    # snow settled on top
    sculpt('PackSnow', lambda q: smax(smax(f(q) - .22 - .10 * fbm(q, 1.6, 4), 14.72 - q[:, 2] + .16 * vnoise(q, 1.1, 6), .05), -(f(q) + .05), .02), (-3.2, -1.4, 14.3), (-1.2, 1.4, 15.4), .05, e.SNOW)

def pennant(e):
    """Squad flag on the pack aerial. The sign is our own: a ledge with four uneven icicles and one falling drop."""
    n, m = 190, 104; rng = np.random.default_rng(2); T_ = np.arange(m) / (m - 1); jag = np.interp(np.arange(m), np.linspace(0, m - 1, 15), rng.uniform(-.30, .10, 15)) + .035 * rng.normal(0, 1, m); L = 3.2 + jag; V, ed, cv, sy = [], [], [], []
    def at(u, t):   # slack cloth: long slow waves that grow toward the free end and never repeat
        w = np.clip(u / .9, 0, 1) ** 1.3; dz = 1.75 * t; y = w * (.23 * np.sin(1.9 * u - .9 * t + .4) + .10 * np.sin(4.1 * u + 2.3 * t + 1.1) + .045 * np.sin(7.7 * u - 3.9 * t)) ; z = 19.35 - dz - .045 * u * u * (.6 + .4 * t) + .05 * w * np.sin(2.7 * u + 1.0); return np.stack([-2.42 - (z - 17.7) * .09 - u * .45 - y * .75, .89 + (z - 17.7) * .015 + u * .84 + y * .45, z], -1)
    seg = lambda u, t, a, b: np.linalg.norm(np.stack([u, t * 1.75], 1) - (np.array(a) + np.clip(((np.stack([u, t * 1.75], 1) - a) @ (np.array(b) - a)) / np.sum((np.array(b) - a) ** 2), 0, 1)[:, None] * (np.array(b) - a)), axis=1)
    U = np.concatenate([np.linspace(0, l_, n) for l_ in L]); Tt = np.repeat(T_, n); V = at(U, Tt)
    yy = Tt * 1.75; bar = np.maximum(np.abs(yy - .42 - .035 * np.sin(U * 5)) - .050, np.abs(U - 1.30) - .66); ic = lambda x0, wd, ln: np.maximum(np.abs(U - x0 - .05 * (yy - .42)) - wd * np.clip(1 - (yy - .42) / ln, 0, 1) ** .8, np.maximum(yy - .42 - ln, .42 - yy))
    sg = np.minimum.reduce([bar, ic(.80, .10, .42), ic(1.13, .13, .92), ic(1.46, .085, .30), ic(1.76, .115, .62), (np.abs(U - 1.44) * 1.3 + np.abs(yy - 1.16)) * .7 - .085])   # a row of uneven icicles and the drop that got away
    H_ = lambda i, j: ((j - 66) / 6.5) ** 2 + ((i - 158) / 9.0) ** 2 + .35 * math.sin(i * 1.3 + j) < 1; F = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(m - 1) for i in range(n - 1) if not H_(i, j)]
    edge = np.clip(1 - np.minimum(np.minimum(Tt, 1 - Tt) * 1.75, np.repeat(L, n) - U) / .07, 0, 1); cav = .9 * np.exp(-((U - .30) / .022) ** 2); kit.parent = kit.parent
    o = mesh('Pennant', V, F, e.FLAG, {'edge': edge * .8, 'cav': cav, 'sym': np.clip(.5 - sg / .03, 0, 1)}); o.modifiers.new('t', 'SOLIDIFY').thickness = .018
    sweep('PennantHem', at(np.zeros(12) - .005, np.linspace(-.004, 1.004, 12)), lambda t, s: .082 + .010 * math.sin(s * 9) + .006 * math.sin(s * 23), e.FLAG, 16)   # rolled over the pole
    for k in range(150):   # loose threads at the torn end
        t = rng.random(); l_ = np.interp(t, T_, L); ln = rng.uniform(.05, .20) * (2.0 if rng.random() < .10 else 1); a = at(np.array([l_ - .04]), np.array([t]))[0]; b = at(np.array([l_ + ln * .5]), np.array([t + rng.normal(0, .015)]))[0]; c = at(np.array([l_ + ln]), np.array([t + rng.normal(.03, .035)]))[0] + V3(0, 0, -ln * rng.uniform(.1, .5)); wire('FlagThread', [tuple(a), tuple(b), tuple(c)], rng.uniform(.0045, .008), e.FLAG)
    for t in (.06, .5, .94): p_ = at(np.zeros(1), np.array([t]))[0]; tube('PennantTie', tuple(p_ - V3(0, 0, .035)), tuple(p_ + V3(0, 0, .035)), .108, e.WEB, 14, bevel=.01)

# ---------- gloved hands on the gun ----------
def hands(d):
    e = NS(d); G = e.gunr
    def chain(q, P, r0, r1, o):
        """One gloved finger: slim bones, a fuller knuckle, a crease in the bend and a seam down each side."""
        x = None; n = len(P) - 1; P = [V3(*a) for a in P]
        for i in range(n):
            ra, rb = r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n; c = cone(q, P[i], P[i + 1], ra, rb); t = unit(P[i + 1] - P[i]); sd = unit(np.cross(t, o)); oo = np.cross(sd, t); hgt = (q - P[i]) @ oo
            c = c - .009 * np.exp(-((hgt + .01) / .013) ** 2) + .006 * np.exp(-((np.abs(hgt + .01) - .030) / .010) ** 2); x = c if x is None else smin(x, c, .035)
        for i in range(1, n): g = np.linalg.norm(q - P[i], axis=1); b = unit(unit(P[i] - P[i - 1]) - unit(P[i + 1] - P[i])); x = x - .013 * np.exp(-((np.linalg.norm(q - P[i] - b * r0 * .8, axis=1)) / .075) ** 2) + sum(dp_ * np.exp(-(((q - P[i]) @ unit(P[i + 1] - P[i - 1]) - of_) / .011) ** 2) for of_, dp_ in ((0, .013), (-.042, .009), (.042, .009))) * ss(g, r0 * 2.0, r0 * 1.2) * ss((q - P[i]) @ b, .09, .02)
        return x
    xf = lambda z: -.53 + .33 * (z - .06)
    fr = [([(-.95, -.235, -.10), (-.58, -.205, -.020), (-.27, -.170, -.004), (.0, -.150, -.004)], .098, .070)]
    for i, z in enumerate((-.290, -.448, -.596)): x = xf(z); fr.append(([(x - .36, -.215, z + .06), (x - .02, -.225, z + .02), (x + .080, .035, z - .005), (x - .13, .185, z - .02)], .092 - .003 * i, .071 - .003 * i))   # wrapped round the front, clear of the metal heel
    fr.append(([(-1.17, -.10, -.18), (-1.02, .165, .0), (-.80, .225, .045), (-.60, .222, .05)], .130, .082))
    fl = [([(x, .08, -.015), (x + .01, -.195, .035), (x + .015, -.262, .185), (x + .01, -.238, .300)], .106 - .004 * max(0, i - 1), .076 - .003 * max(0, i - 1)) for i, x in enumerate((2.800, 2.585, 2.370, 2.165))]
    fl.append(([(2.02, .33, -.06), (2.14, .335, .10), (2.36, .275, .205), (2.56, .240, .270)], .130, .082))
    tilt = np.stack([V3(.95, 0, -.31), V3(0, 1, 0), V3(.31, 0, .95)], 1)
    palms = {'R': lambda q: smin(box(q, V3(-1.03, -.190, -.350), (.17, .105, .295), tilt, .095), ell(q, V3(-1.10, -.04, -.30), (.14, .20, .29), tilt), .12),
             'L': lambda q: smin(box(q, V3(2.44, .15, .035), (.46, .25, .115), None, .10), ell(q, V3(2.06, .27, -.03), (.30, .22, .17)), .14)}
    ph = e.q_.get('fist', 0); TM = tilt @ rotz(-ph) @ tilt.T; tc = V3(-.83, 0, -.36); turn = lambda a: tc + TM @ (V3(*a) - tc)   # the fist rolled back round the grip, so wood shows in front of it
    fr[1:4] = [([tuple(turn(a)) for a in F], r0, r1) for F, r0, r1 in fr[1:4]]; back_ = lambda q: (q - tc) @ TM + tc; pr_ = palms['R']; palms['R'] = lambda q: pr_(back_(q))
    def solid(q, s):   # the parts of the gun the hand must not sink into
        if s == 'R': return np.minimum(np.minimum(cone(q * V3(.66, 1, 1), V3(-.72 * .66, 0, .02), V3(-.95 * .66, 0, -.74), .110, .122), box(q, V3(-.05, 0, .135), (1.05, .128, .105), None, .02)), box(q, V3(0, 0, .46), (1.2, .186, .23), None, .03))
        return np.minimum(cyl(q, V3(1.5, 0, .262), V3(3.4, 0, .262), .078), cyl(q, V3(1.62, 0, .5), V3(3.2, 0, .5), .225))
    for s, k in (('R', -1), ('L', 1)):
        G.on(); w = G.L(e.WR[s][None])[0]; el = G.L(e.EL[s][None])[0]; u = unit(el - w); fs = fr if s == 'R' else fl; outd = [V3(.3, -1, 0)] + [TM @ V3(.3, -1, 0)] * 3 + [V3(-.3, .6, .8)] if s == 'R' else [V3(0, -.8, -.6)] * 4 + [V3(0, 1, .2)]; root_ = turn((-1.18, -.17, -.36)) if s == 'R' else V3(2.06, .26, -.04)
        def raw(q, s=s, fs=fs, w=w, u=u, outd=outd, root_=root_):
            x = None
            for (F, r0, r1), o_ in zip(fs, outd): c_ = chain(q, F, r0, r1, o_); x = c_ if x is None else smin(x, c_, .012)
            pm = palms[s](q); ln = (back_(q) - V3(-1.03, -.190, -.370)) @ tilt[:, 2] if s == 'R' else q[:, 0] - 2.38; pm = pm + .014 * np.minimum(np.exp(-((np.abs(ln) - .105) / .016) ** 2), 1) - .012 * np.exp(-(ln / .06) ** 2); x = smin(pm, x, .06); x = smin(x, cone(q, root_, w, .20, .27), .16); x = smin(x, cone(q, w, w + u * .5, .27, .34), .12); return x
        def glove(q, raw=raw, s=s): return smax(raw(q) - .005 * fbm(q, 4, 2, 5), .006 - solid(q, s), .02)
        P_ = np.array([p for F, *_ in fs for p in F]); lo, hi = np.minimum(P_.min(0) - .25, w - .45), np.maximum(P_.max(0) + .25, w + .45); sculpt('Glove' + s, glove, lo, hi, .0165, e.GLOVE, e=.03)
        # suede palm patch, ribbed knuckle guard, short pads on the first finger bones
        n_ = V3(0, 1, 0) if s == 'R' else V3(0, 0, 1); kc = np.mean([V3(*F[0]) * .55 + V3(*F[1]) * .45 for F, *_ in fs[(1 if s == 'R' else 0):4]], 0); ax = TM @ tilt if s == 'R' else np.eye(3); on_ = TM @ unit(V3(.25, -1, 0)) if s == 'R' else unit(V3(0, -.45, -1))
        def reg_(q, kc=kc, ax=ax, s=s):
            l = (q - kc) @ ax; a_, b_ = (l[:, 0], l[:, 2]) if s == 'R' else (l[:, 1], l[:, 0]); m_ = .27 if s == 'R' else .39; return np.maximum(np.linalg.norm(q - kc, axis=1) - (.30 if s == 'R' else .46), poly(a_, b_, [(-.15, -m_), (.09, -m_), (.12, 0), (.09, m_), (-.15, m_), (-.18, 0)], .05)), a_, b_
        def kn(q, raw=raw, kc=kc, ax=ax, on_=on_, s=s):   # a solid pad moulded onto the knuckles, so there is no gap to see into
            r, a_, b_ = reg_(q); g_ = raw(q); sp = ax[:, 2] if s == 'R' else V3(1, 0, 0); m_ = .20 if s == 'R' else .31; c_ = kc - on_ * .055; base = smin(g_, cone(q, c_ - sp * m_, c_ + sp * m_, .125, .125), .12); th = .034 * ss(-r, .0, .07) + .008
            x = smax(smax(base - th, r, .02), -.02 - (q - kc) @ on_, .02); return x + .013 * np.exp(-((r + .062) / .012) ** 2) + .010 * (np.exp(-((a_ - .02) / .012) ** 2) + np.exp(-((a_ + .06) / .012) ** 2)) * (r < -.09)
        def kst(v): r, a_, b_ = reg_(v); return {'st': np.exp(-((r + .035) / .0085) ** 2) * ((np.where(np.abs(b_) > np.abs(a_) * 2.2, a_, b_) % .050) < .030)}
        sculpt('KnuckleGuard' + s, kn, kc - .6, kc + .6, .0125, e.PALM, e=.03, extra=kst)
        # quilted wrist section between the hand and the cuff
        p0, p1 = root_ + (w - root_) * .42, w + u * .10; ax_ = unit(p1 - p0); ln_ = np.linalg.norm(p1 - p0)
        def wp(q): t_ = (q - p0) @ ax_ / ln_; x = cone(q, p0, p1, .238, .305) - .030 * (ridge(t_ * 3.0) - .4); return smax(x, np.abs(t_ - .5) * ln_ - .5 * ln_, .05)
        sculpt('WristPad' + s, wp, np.minimum(p0, p1) - .45, np.maximum(p0, p1) + .45, .018, e.PALM, e=.03)
        for (F, r0, r1), o_ in list(zip(fs, outd))[:4]:
            a_, b_ = V3(*F[1]), V3(*F[2]); t = unit(b_ - a_); oo = unit((TM @ V3(1, -.2, 0) if s == 'R' and F is not fs[0][0] else V3(0, -1, 0))); oo = unit(oo - t * (oo @ t)); m0, m1 = a_ + (b_ - a_) * .30, a_ + (b_ - a_) * .78; mm = (m0 + m1) / 2
            sculpt('FingerPad' + s, lambda q: smax(cone(q, m0, m1, r0 + .009, r0 + .003), .040 - (q - m0) @ oo, .02) + .007 * np.exp(-(((q - m0) @ oo - .062) / .009) ** 2), mm - .3, mm + .3, .0125, e.PAD, e=.03, extra=lambda v: {'st': np.exp(-(((v - m0) @ oo - .062) / .0075) ** 2) * (((v - m0) @ t % .046) < .026) * .8})
        # gauntlet cuff worn over the sleeve: rolled edge, seam, strap and buckle
        C = Rig('Cuff', np.asarray(G.R) @ frame(u), e.WR[s], e.root); C.on(); a = lambda q: np.arctan2(q[:, 2], q[:, 1])
        def cuff(q):
            r = .330 + .20 * ss(q[:, 0], .05, .95) + .012 * np.sin(3 * a(q) + 2) * ss(q[:, 0], .2, .8) - .025 * np.exp(-((q[:, 0] - .20) / .09) ** 2) + .014 * ridge(q[:, 0] / .17 + .2 * np.sin(a(q))) * ss(q[:, 0], .55, .25); hy = np.hypot(q[:, 1], q[:, 2]); x = smax(np.abs(hy - r) - .030, np.abs(q[:, 0] - .46) - .50, .02); x = smin(x, np.hypot(q[:, 0] - .95, hy - r) - .048, .02)
            return x + .010 * np.exp(-((q[:, 0] - .83) / .014) ** 2) + .012 * np.exp(-((a(q) - .6) * .45 / .016) ** 2)
        sculpt('GloveCuff' + s, cuff, (-.15, -.75, -.75), (1.1, .75, .75), .022, e.GLOVE, e=.035)
        sculpt('CuffStrap' + s, lambda q: smax(np.abs(np.hypot(q[:, 1], q[:, 2]) - .365) - .020, np.abs(q[:, 0] - .20) - .075, .015), (.05, -.5, -.5), (.35, .5, .5), .020, e.WEB); ba = -1.2 if s == 'R' else -2.2; d_ = V3(0, math.cos(ba), math.sin(ba)); K = Rig('CuffBuckle', C.R @ np.stack([d_, V3(1, 0, 0), np.cross(d_, V3(1, 0, 0))], 1), C.W(d_ * .395 + V3(.20, 0, 0)), e.root); K.on()
        sculpt('CuffBuckle' + s, lambda q: smax(box(q, Z3, (.022, .105, .09), None, .02), -box(q, Z3, (.1, .065, .05), None, .015), .01), V3(-.1, -.2, -.2), V3(.1, .2, .2), .014, e.BRASS)

# ---------- fur ----------
def furs(d):
    e = NS(d); T = e.torso; T.on(); hair = e.hair; rng = np.random.default_rng(3)
    if not hair: return
    n = int(32000 * hair); a = rng.uniform(0, 2 * math.pi, n); b = rng.uniform(-1.0, 2.7, n)   # b: around the roll, 0 outward, pi/2 up
    dip = lambda a: 15.36 - .46 * np.cos(a); ring_ = lambda a: np.stack([1.34 * np.cos(a) + .02, 1.46 * np.sin(a), dip(a)], 1); o = np.stack([np.cos(a), np.sin(a), 0 * a], 1); z = V3(0, 0, 1); lump = .10 * vnoise(ring_(a), 1.8, 4)[:, None]
    st = [T.L(e.gunr.W(V3(x_, 0, z_))[None])[0] for x_, z_ in ((-3.05, 0), (-1.2, .1))]; dst = lambda q: cone(q, st[0], st[1], .30, .20)   # stock line: the fur lies flat under it
    nr = o * np.cos(b)[:, None] + z * np.sin(b)[:, None]; ok_ = dst(ring_(a) + nr * .55) > .08 + .10 * rng.random(n); a, b, o, nr, lump = a[ok_], b[ok_], o[ok_], nr[ok_], lump[ok_]; fur('CollarFur', ring_(a) + nr * (.33 + lump), nr * .8 + o * .35 - z * .25, .42, e.FUR, 1, r=.0085, droop=.45, clump=.62)
    aa = np.linspace(0, 2 * math.pi, 60); sweep('CollarRoll', ring_(aa), lambda t, s: .35 * (1 - .62 * float(ss(dst(ring_(np.array([t * 2 * math.pi]))), .45, .0)[0])), MAT['furcard'])
    for s in 'LR':   # boot tops
        F = e.FT[s]; F.on(); up = unit(F.L(e.KN[s][None])[0]); R = frame(up, (1, 0, .01)); m = int(4500 * hair); a = rng.uniform(0, 2 * math.pi, m); h = rng.uniform(0, 1, m); o = (R @ np.stack([0 * a, np.cos(a), np.sin(a)])).T
        fur('BootFur' + s, up * (1.92 + .22 * h)[:, None] + o * (.86 + .08 * np.sin(h * 3.1))[:, None], o + up * (h - .55)[:, None] * 1.4, .34, e.FUR, 5, droop=.5)

def settle(root, names, lo, hi, amt=.13, h=.028, seed=0, mat=None, cover=.0, block=(), soft=0):
    """Snow that has come to rest: rays fall from above and pile up wherever a surface is flat enough to hold it."""
    bpy.context.view_layer.update(); inv = np.array(root.matrix_world.inverted()); V, F, k, own = [], [], 0, []
    for o in kit.scene.objects:
        if o.type != 'MESH' or not o.name.startswith(names + tuple(block)): continue
        a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', a); M = inv @ np.array(o.matrix_world); a = a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; q = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', q)
        V.append(a); F.append(q.reshape(-1, 4) + k); k += len(a); own += [o.name.startswith(names)] * len(F[-1])
    t = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist()); x, y = np.arange(lo[0], hi[0], h), np.arange(lo[1], hi[1], h); Z = np.full((len(x), len(y)), -99.); N = np.zeros_like(Z); dn = Vector((0, 0, -1))
    for i, a in enumerate(x):
        for j, b in enumerate(y):
            c = t.ray_cast(Vector((a, b, hi[2])), dn, hi[2] - lo[2])
            if c[0]: Z[i, j] = c[0].z; N[i, j] = c[1].z if own[c[2]] else -1
    for _ in range(3): N[1:-1, 1:-1] = (N[1:-1, 1:-1] * 2 + N[:-2, 1:-1] + N[2:, 1:-1] + N[1:-1, :-2] + N[1:-1, 2:]) / 6
    S = Z.copy()   # level out small ledges so drifts bridge them
    for _ in range(10):
        A = 0; C = 0
        for ax_, sh_ in ((0, 1), (0, -1), (1, 1), (1, -1)): O = np.roll(S, sh_, ax_); w_ = np.abs(O - S) < h * 3; A = A + O * w_; C = C + w_
        S = np.where(C > 0, (S + A) / (1 + C), S)
    X, Y = np.meshgrid(x, y, indexing='ij'); P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1); n = (fbm(P + seed, .95, 4, 3) * .8 + .35 * fbm(P + seed, 3.2, 3, 9)).reshape(Z.shape)
    lap = np.zeros_like(Z); lap[2:-2, 2:-2] = np.clip((Z[:-4, 2:-2] + Z[4:, 2:-2] + Z[2:-2, :-4] + Z[2:-2, 4:]) / 4 - Z[2:-2, 2:-2], -.04, .04)   # creases catch more
    M = ss(N, .70, .94) * ss(n + 9 * np.clip(lap, 0, .04), -.12 - cover, .62 - cover); ledge = np.zeros_like(Z)
    for ax_, sh_ in ((0, 1), (0, -1), (1, 1), (1, -1)): ledge = np.maximum(ledge, np.abs(np.roll(Z, sh_, ax_) - Z) > h * 2.5)
    M = M * (1 - ledge)
    for _ in range(7 if not soft else 18):   # long thin edges, no steps
        for ax_, sh_ in ((0, 1), (0, -1), (1, 1), (1, -1)): M = np.minimum(M, np.roll(M, sh_, ax_) + (.15 if not soft else .055))
    T_ = amt * M ** 1.25 * (1 + .25 * fbm(P + seed, 7, 2, 5).reshape(Z.shape))
    P[:, 2] += (T_ + .004 + np.clip(S - Z, 0, .10) * ss(T_, .01, .07)).ravel(); g = T_ > .0008; q = np.arange(len(P)).reshape(Z.shape); Q = np.stack([q[:-1, :-1], q[1:, :-1], q[1:, 1:], q[:-1, 1:]], -1); zz = np.stack([Z[:-1, :-1], Z[1:, :-1], Z[1:, 1:], Z[:-1, 1:]], -1)
    ok = (g[:-1, :-1] & g[1:, :-1] & g[1:, 1:] & g[:-1, 1:]) & (np.ptp(zz, axis=-1) < h * 2.4) & (zz.min(-1) > -50); Q = Q[ok]
    if not len(Q): return
    u, iv = np.unique(Q, return_inverse=True); kit.parent = root; return mesh('SettledSnow', P[u], iv.reshape(-1, 4), mat, {'thick': T_.ravel()[u]})

# ---------- pictures ----------
HORIZON = (.078, .104, .138)
def haze(m, start=26, dist=48):
    """Cold air between the camera and far things."""
    n, l = m.node_tree.nodes, m.node_tree.links; out = n['Material Output'].inputs[0]; src = out.links[0].from_socket; cd = n.new('ShaderNodeCameraData'); s = Sh.__new__(Sh); s.n, s.l = n, l
    f = s.M('SUBTRACT', 1., s.M('EXPONENT', s.M('MULTIPLY', s.M('MAXIMUM', s.M('SUBTRACT', cd.outputs['View Distance'], float(start)), 0.), -1 / dist))); em = n.new('ShaderNodeEmission'); em.inputs[0].default_value = (*HORIZON, 1); mx = n.new('ShaderNodeMixShader')
    l.new(f, mx.inputs[0]); l.new(src, mx.inputs[1]); l.new(em.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], out); return m

SNOWLINE = .60   # trodden snow; the rims around his boots stand higher
def studio(root, view):
    far = view == 'far'; s = 900 if far else 90; n = 700; x = np.linspace(-1, 1, n); x = np.sign(x) * np.abs(x) ** 3 * s; X, Y = np.meshgrid(x, x, indexing='ij'); p = np.stack([X.ravel(), Y.ravel(), 0 * X.ravel()], 1); c0 = np.array(VIEWS[view][0], float); fw = np.array(VIEWS[view][1]) - c0; fw[2] = 0; fw = unit(fw); sd = np.cross(V3(0, 0, 1), fw)
    r = np.hypot(p[:, 0], p[:, 1]); z = .30 * fbm(p, .22, 3, 4) * ss(r, 2, 8) + .05 * fbm(p, 1.3, 4, 8) + (ss(r, 14, 90) * 7 * (fbm(p, .035, 3, 2) + .25) if not far else ss(r, 60, 700) * 16 * (fbm(p, .006, 3, 2) + .1) * ss(np.abs(p @ sd), 14, 160) + .5 * fbm(p, .05, 3, 3))
    q = POSES['aim' if view.startswith('aim') else 'ready']['foot']; tracks = [(V3(*a), y, k_, 1) for (a, y), k_ in zip(q, (1, -1))]; tracks += [(V3(-3.6 - 3.9 * i, (1.05 if i % 2 else -1.15) + .22 * i, 0), -6 + 5 * (i % 3), 1 if i % 2 else -1, 0) for i in range(6)]
    pit, rim = 0 * r, 0 * r
    for a, y, k_, his in tracks:   # each print is the outline of the boot sole, pressed straight down
        l = (p - a * V3(1, 1, 0)) @ rotz(y); w_ = np.hypot(l[:, 0], l[:, 1]) < 4.5; l = l[w_]; d = sole2d(l, k_) - .06 + .03 * vnoise(l, 1.6, 4); drag = sole2d(l * V3(1, 1, 1) + V3(.55, 0, 0), k_) - .02; d = np.minimum(d, drag + .10) if not his else d - .10 + .07 * vnoise(l, 1.1, 7) + .035 * vnoise(l, 4.5, 8)
        lug = .05 * ss(np.abs((l[:, 0] + .02) % .42 - .21), .02, .06) if not his else 0; dep = ss(-d, -.07, .05) * (.62 if his else .46 + lug); pit[w_] = np.maximum(pit[w_], dep); fr_ = .75 + .45 * ss(l[:, 0], .2, 1.8)
        rh = .24 if his else .13; bk = np.exp(-(np.minimum(np.abs(vnoise(l + a, 1.5, 21)), np.abs(vnoise(l + a, 2.3, 27)) + .03) / .045) ** 2) * ss(d, -.02, .10) * ss(d, .85, .35)   # the crust breaks into plates around the hole
        slab = .5 + .5 * np.clip(3 * vnoise(l + a, 1.5, 21), -1, 1); rs_ = fr_ * rh * np.exp(-((np.maximum(d, 0) - .22) / .26) ** 2) * (.55 + .75 * slab + .4 * vnoise(l + a, 3.5, 5)); rim[w_] = np.maximum(rim[w_], rs_ - (.16 if his else .07) * bk)
    z = z + rim * (1 - np.clip(pit * 2, 0, 1)) - pit + .030 * fbm(p, 2.6, 4, 11) * ss(r, 90, 5) * (1 - .7 * np.clip(pit, 0, 1)) + .05 * np.abs(vnoise(p * V3(1, .35, 1), .9, 6)); p[:, 2] = z + SNOWLINE; i = np.arange((n - 1) * n).reshape(n - 1, n)[:, :-1].ravel(); kit.parent = None
    hz = (lambda m, a=26, b=48: haze(m, 330, 700)) if far else haze; mesh('Snow', p, np.stack([i, i + n, i + n + 1, i + 1], 1), hz(snowmat('GroundSnow', (.40, .455, .53))))
    rng = np.random.default_rng(5)
    def balls(cs, rs, st, nu=12, nv=8, noise=0):   # many small round things in one mesh
        a, b = np.meshgrid(np.arange(nu) * 2 * np.pi / nu, np.linspace(.02, np.pi - .02, nv), indexing='ij'); U = np.stack([np.sin(b) * np.cos(a), np.sin(b) * np.sin(a), np.cos(b)], -1).reshape(-1, 3); q = [(i_ * nv + j, i_ * nv + j + 1, ((i_ + 1) % nu) * nv + j + 1, ((i_ + 1) % nu) * nv + j) for i_ in range(nu) for j in range(nv - 1)]; V, F = [], []
        for c, r_, st_ in zip(cs, rs, st): v = U * r_; v = v * (1 + noise * fbm(U * 1.0 + c * 7, 1.6, 3))[:, None] if noise else v; v = v + np.outer(v @ unit(st_), unit(st_)) * (np.linalg.norm(st_) - 1); F += [[k_ + len(V) * len(U) for k_ in f_] for f_ in q]; V.append(v + c)
        return np.concatenate(V), np.array(F)
    # broken lumps of crust, mostly thrown ahead of the toes: soft-cornered chunks, big and small, half sunk
    for a, y, k_, his in tracks[:3]:
        Cn = []
        for j in range(17 if his else 6):
            f_ = rng.random() < .82; l = V3(1.95 + abs(rng.normal(0, .62)), rng.normal(0, .48), 0) if f_ else V3(rng.uniform(-.8, 1.6), rng.choice([-1, 1]) * rng.uniform(.95, 1.3), 0); r_ = float(np.clip(rng.lognormal(-2.35, .48), .045, .23)); c = rotz(y) @ l + a * V3(1, 1, 0); g_ = np.argmin(((p[:, :2] - c[:2]) ** 2).sum(1)); c[2] = p[g_, 2] + r_ * .15
            Cn.append((c, r_ * rng.uniform(.6, 1.25, 3) * V3(1.15, 1, .7), rotz(rng.uniform(0, 360)) @ rotx(rng.uniform(-28, 28)) @ roty(rng.uniform(-28, 28)), r_))
        P_ = np.array([c for c, *_ in Cn])
        def lump(q, Cn=Cn):
            x = np.full(len(q), 9.)
            for c, h_, M_, r_ in Cn: x = smin(x, box(q, c, h_ * .72, M_, r_ * .42), .05)
            return x + .040 * fbm(q, 4.2, 3, 31) + .012 * vnoise(q, 14, 32)
        kit.parent = None; sculpt('Clumps', lump, P_.min(0) - .35, P_.max(0) + .35, .032, snowmat('ClumpSnow', (.40, .455, .53)), e=.05)
    # falling snow: uneven soft flakes, smeared along the wind
    fl = bpy.data.materials.new('Flake'); fl.use_nodes = True; k = Sh.__new__(Sh); k.n, k.l = fl.node_tree.nodes, fl.node_tree.links; em = k.n.new('ShaderNodeEmission'); em.inputs[0].default_value = (.62, .74, .90, 1); em.inputs[1].default_value = .55; tr = k.n.new('ShaderNodeBsdfTransparent'); lw = k.n.new('ShaderNodeLayerWeight'); mx = k.n.new('ShaderNodeMixShader'); k.l.new(k.ramp(lw.outputs['Facing'], .05, .85, .62, 0.), mx.inputs[0]); k.l.new(tr.outputs[0], mx.inputs[1]); k.l.new(em.outputs[0], mx.inputs[2]); k.l.new(mx.outputs[0], k.n['Material Output'].inputs[0])
    cs, rs, st = [], [], []; wd = unit(sd * .55 - V3(0, 0, 1) - fw * .1); D = np.linalg.norm(c0)
    for j in range(900):
        t = rng.uniform(13, D + 34) if not far else rng.uniform(12, 160); c = c0 + fw * t + sd * rng.uniform(-.5, .5) * t + V3(0, 0, rng.uniform(-.55, .6) * t)
        if c[2] < SNOWLINE + .2 or abs(t - D) < 4.5 and abs((c - V3(0, 0, 0)) @ sd) < 3 and rng.random() < .8: continue
        cs.append(c); rs.append(rng.lognormal(-4.25, .40)); st.append(unit(wd + rng.normal(0, .18, 3)) * rng.uniform(1.2, 2.6))
    if view != 'hands': V, F = balls(cs, rs, st, 10, 7); o = mesh('Flakes', V, F, fl); o.visible_shadow = False
    # broken ice towers and a few far camp lamps
    ice = hz(paint('IceRock', (.13, .16, .20), .55, chip=0, frost=.8)); lamp = kit.glow('FarLamp', (1, .42, .12), 30); c0 = -fw * (28 if not far else 90) * V3(1, 1, 0)
    for j, (al, dist, hh, w) in enumerate(((-.36, 62, 17, 6.5), (-.24, 85, 26, 9), (-.05, 110, 15, 12), (.20, 74, 13, 8), (.34, 60, 24, 7), (.46, 90, 30, 10), (-.5, 80, 22, 10))):
        if far: dist, hh, w, al = dist * 4.2, hh * 1.9, w * 2.2, al * 1.05
        b = (c0 + fw * dist + sd * dist * al) * V3(1, 1, 0); tl = V3(rng.uniform(-.2, .2), rng.uniform(-.2, .2), 1)
        def ice_f(q, b=b, hh=hh, w=w, tl=tl):
            p = q - b; t = p[:, 2] / hh; r = np.maximum(np.abs((p - p[:, 2:3] * tl) @ unit(V3(1, .5, 0))) * 1.0, np.abs((p - p[:, 2:3] * tl) @ unit(V3(-.4, 1, 0)))) - w * .5 * (np.maximum(1.05 - t, 0) ** .8 + .7 * np.exp(-np.maximum(p[:, 2] - 1, 0) / 1.8)) * (1 + .5 * vnoise(q, .12, 3)) + 1.6 * np.abs(vnoise(q * V3(1, 1, .35), .28, 5)) * 1.2; return np.maximum(r * .6, p[:, 2] - hh)
        kit.parent = None; sculpt('IceTower', ice_f, b - V3(w, w, 9), b + V3(w, w, hh + 1) + np.abs(tl) * V3(hh, hh, 0), .55 if not far else 1.2, ice, .5)
    for al, dist, z_ in ((-.30, 46, 1.6), (-.275, 48, 1.4), (.27, 52, 2.6), (.13, 60, 2.2)): b = c0 + fw * dist + sd * dist * al; b[2] = z_ + (2.2 if not far else 5); sculpt('FarLamp', lambda q, b=b: np.linalg.norm(q - b, axis=1) - .10, b - .2, b + .2, .04, lamp)
    W = bpy.data.worlds.new('Sky'); kit.scene.world = W; W.use_nodes = True; k = Sh.__new__(Sh); k.n, k.l = W.node_tree.nodes, W.node_tree.links; k.tc = k.n.new('ShaderNodeTexCoord').outputs['Generated']
    x = k.n.new('ShaderNodeSeparateXYZ'); k.l.new(k.tc, x.inputs[0]); z = x.outputs[2]; c = k.mix(k.ramp(z, 0, .30), HORIZON, (.040, .058, .086)); c = k.mix(k.ramp(z, .22, .8), c, (.014, .020, .034))
    cl = k.noise(2.6, 7, (1, 1, 4.5), .6); c = k.mix(k.M('MULTIPLY', k.ramp(cl, .46, .72), k.ramp(z, .02, .16, 0, .75)), c, (.105, .125, .155))
    gd = unit(fw + sd * (.20 if view != 'back' else -.25) + V3(0, 0, .07)); dt = k.n.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; k.l.new(k.tc, dt.inputs[0]); dt.inputs[1].default_value = gd; c = k.mix(k.M('MULTIPLY', k.M('POWER', k.M('MAXIMUM', dt.outputs['Value'], 0.), 34.), .6), c, (.24, .205, .18)); k.put(k.n['Background'].inputs[0], c)

VIEWS = {   # camera, target, lens, f-stop, picture shape
    'full': ((23, -17, 11.5), (.35, -.05, 9.75), 50, 5.6, 1.2), 'front': ((29.5, -1.5, 11.5), (.3, -.1, 9.75), 50, 5.6, 1.2), 'bust': ((10.4, -5.4, 16.5), (.75, -.15, 15.4), 56, 4, .86), 'back': ((-24.5, -7.5, 13.5), (-.6, -.1, 10.0), 46, 6, 1.2),
    'hands': ((9.6, -7.4, 12.6), (2.75, -.75, 11.45), 48, 9, .9), 'aim': ((17.5, 12, 15.6), (2.5, -.2, 14.8), 45, 4, .74), 'aim_right': ((9, -16, 16.9), (2.6, -.6, 15.5), 52, 6, .7), 'far': ((325, -233, 18), (0, 0, 15), 85, None, .5625),
}
def scene(view, heat=0, fire=0):
    pose = 'aim' if view.startswith('aim') else 'ready'; src = open(__file__).read().split('# ---------- pictures')[0] + open(blaster.__file__).read() + open(kit.__file__).read()
    fn = os.path.join(CACHE, hashlib.md5((src + pose + repr((heat, fire))).encode()).hexdigest() + '.blend')   # the built trooper is kept, so other cameras are quick
    if os.path.exists(fn): bpy.ops.wm.open_mainfile(filepath=fn); kit.scene = bpy.context.scene; root = kit.scene.objects['Soldier']
    else: root = build(pose, HEAT=heat, fire=fire); bpy.ops.wm.save_as_mainfile(filepath=fn)
    slit = V3(*root['slit']); point(tuple(slit), 16, (1, .34, .05), .12)   # the slit lights its own frame and the fur
    if view == 'far':
        for m_ in bpy.data.materials:
            if m_.use_nodes and m_.node_tree.nodes.get('Material Output') and m_.node_tree.nodes['Material Output'].inputs[0].links: haze(m_, 330, 900)
    studio(root, view); loc_, tgt, lens, f, asp = VIEWS[view]; m = -1 if view == 'aim' else 1
    if view == 'far':
        for d_, en, col in (((-9, -2, -7), 1.5, (.62, .78, 1)), ((-6, 9, -5), .9, (.60, .74, 1)), ((11, 8, -3.5), 2.6, (1, .50, .20))): o = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); o.data.energy = en; o.data.color = col; o.data.angle = .12; kit.scene.collection.objects.link(o); o.rotation_euler = Vector(d_).to_track_quat('-Z', 'Y').to_euler()
    elif view == 'back':
        area((-12, 14, 16), (0, 0, 11), 9, 5200, (.62, .78, 1)); area((10, -13, 7), (0, 0, 11), 3, 5200, (1, .50, .20)); area((-16, -10, 10), (0, 0, 10), 12, 1100, (.62, .75, 1))
    else:
        area((12, 12 * m, 17), (0, 0, 12), 7, 4600, (.66, .80, 1)); area((-11, -11 * m, 9), (0, 0, 12), 3, 9500, (1, .48, .18)); area((-10, 12 * m, 14), (0, 0, 13), 5, 6500, (.55, .74, 1)); area((18, -14 * m, 13), (0, 0, 11), 8, 2100, (.66, .78, 1))
    camera(loc_, tgt, lens, f)
    return dict(aspect=asp, exposure=.3 if view == 'bust' else .28)

def game_ready(budget=147000):
    """Trims the sculpt to a game budget and turns the procedural paint into vertex colors, which survive the export."""
    for o in list(kit.scene.objects):   # caked boot snow is see-through at its edge in the renders; the game mesh keeps leather boots and leaves that to the game's snow shader
        if o.name.startswith(('BootSnow', 'ShinSnow')): bpy.data.objects.remove(o, do_unlink=True)
    am = bpy.data.materials['SlitAmber'].node_tree; ab = am.nodes['Principled BSDF']   # plain amber glow: node-driven emission does not survive glTF
    for k_ in ('Emission Color', 'Emission Strength'): [am.links.remove(l) for l in list(ab.inputs[k_].links)]
    ab.inputs['Emission Color'].default_value = (1, .20, .012, 1); ab.inputs['Emission Strength'].default_value = 2.5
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
    print('small parts', fixed, 'sculpted parts', sum(big.values())); al = bpy.data.materials.get('DriftSnow'); a_ = al.node_tree.nodes['Principled BSDF'].inputs['Alpha']; [al.node_tree.links.remove(l) for l in list(a_.links)]; a_.default_value = 1; flat = {}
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
        for k_, tint in (('pr', (.150, .078, .020)), ('sym', (.44, .39, .30))):   # dyed hip guard and flag mark
            if k_ in me.attributes: m_ = np.clip(at(k_) / .02, 0, 1) if k_ == 'pr' else np.clip((at(k_) - .35) / .3, 0, 1) * .85; col = col * (1 - m_) + np.array(tint) * g * (1 - .6 * v) * m_
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.concatenate([np.clip(col, 0, 1), np.ones((n, 1))], 1).astype(np.float32).ravel()); me.color_attributes.active_color = ca
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m in flat: o.data.materials[i] = flat[m][0]
    bpy.context.view_layer.update(); bad = 0
    for o in big:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg()), preserve_all_data_layers=True, depsgraph=dg()); bad += me.validate(); o.modifiers.clear(); o.data = me
    print('meshes repaired', bad)

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '../models'; os.makedirs(out, exist_ok=True); kit.reset(); build(hair=1.0); game_ready()
    kit.export(out + '/soldier.glb', {'SM_Soldier_Glow': lambda n: n.startswith(('SlitGlass', 'HeaterCoil', 'PackLED')), 'SM_Soldier': lambda n: True})
