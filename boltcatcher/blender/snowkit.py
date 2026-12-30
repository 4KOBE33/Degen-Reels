# Helpers for the frozen world: noise in numpy, short-hand for shader nodes, sky, haze and the snow / rock / ice materials.
import bpy, math
import numpy as np
from mathutils import Vector
import kit
from snowsim import noise, smooth

SUN_AZ, SUN_EL = 100, 7.5                      # degrees, azimuth measured from +X towards +Y
def direction(az, el): a, e = math.radians(az), math.radians(el); return Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
SUN = direction(SUN_AZ, SUN_EL)

# ---------- numpy noise ----------
def fbm(x, y, octaves=5, seed=0, gain=.5, lac=2.03):
    s = 0; a = 1; t = 0
    for i in range(octaves): s = s + a * (noise(x, y, seed + i) - .5) * 2; t += a; a *= gain; x, y = x * lac, y * lac
    return s / t
def ridged(x, y, octaves=8, seed=0, gain=.55, lac=2.07, sharp=2.0):
    s = 0; a = 1; w = 1; t = 0
    for i in range(octaves):
        n = (1 - np.abs(noise(x, y, seed + i) - .5) * 2.6).clip(0, 1) ** sharp * w; w = np.clip(n * 1.9, 0, 1)
        s = s + a * n; t += a; a *= gain; x, y = x * lac, y * lac
    return s / t

# ---------- meshes ----------
def mesh(name, V, F, mat, smooth_=True, attrs=None):
    """V (n,3), F (m,3|4) arrays straight into a Blender mesh."""
    V, F = np.asarray(V, np.float32), np.asarray(F, np.int32); me = bpy.data.meshes.new(name); k = F.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.full(len(F), smooth_)); 
    for n, a in (attrs or {}).items(): me.attributes.new(n, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(a, np.float32).ravel())
    o = bpy.data.objects.new(name, me); kit.scene.collection.objects.link(o); o.parent = kit.parent
    if mat: me.materials.append(mat)
    return o

def grid(name, X, Y, Z, mat, attrs=None, flip=False):
    n, m = X.shape; i = np.arange(n * m, dtype=np.int32).reshape(n, m); a, b, c, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
    F = np.stack([a, d, c, b] if flip else [a, b, c, d], -1).reshape(-1, 4)
    return mesh(name, np.stack([X, Y, Z], -1).reshape(-1, 3), F, mat, True, attrs)

_ico = {}
def ico(sub):
    if sub not in _ico:
        import bmesh; b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
        _ico[sub] = np.array([v.co[:] for v in b.verts]), np.array([[v.index for v in f.verts] for f in b.faces]); b.free()
    return _ico[sub]

def scatter(name, P, S, mat, sub=1, seed=0, jag=.35, stretch=None, attrs=None, flat=1, cleave=0, squash=1):
    """Many lumpy little stones in one mesh. P (n,3) centres, S (n,) sizes, stretch = one vector to smear them along."""
    rng = np.random.default_rng(seed); v, f = ico(sub); n = len(P); P = np.asarray(P, float); S = np.asarray(S, float)
    q = rng.normal(size=(n, 4)); q /= np.linalg.norm(q, axis=1)[:, None]; w, x, y, z = q.T
    R = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(n, 3, 3)
    lump = 1 + jag * rng.uniform(-1, 1, (n, len(v)))
    if cleave:      # broken along flat faces, the way packed snow and ice really part
        c = rng.normal(size=(n, cleave, 3)); c /= np.linalg.norm(c, axis=2)[..., None]; t = np.einsum('vi,nci->nvc', v, c)
        lump *= np.min(np.where(t > .08, rng.uniform(.45, .95, (n, 1, cleave)) / np.maximum(t, .08), 9), 2).clip(0, 1.5)
    ax = rng.uniform(.6, 1.15, (n, 1, 3)) * np.array([1, 1, squash]); L = v[None] * lump[..., None] * ax
    V = np.einsum('nij,nkj->nki', R, L); V[..., 2] *= flat; V *= S[:, None, None]
    if stretch is not None: d = np.asarray(stretch, float); d = d if d.ndim == 2 else d[None].repeat(n, 0); V = V + np.sign(np.einsum('nki,ni->nk', V, d))[..., None] * d[:, None] * .5
    A = {k: np.repeat(a, len(v)) for k, a in (attrs or {}).items()}
    return mesh(name, (V + P[:, None]).reshape(-1, 3), (f[None] + np.arange(n)[:, None, None] * len(v)).reshape(-1, 3), mat, sub > 1 and not cleave, A)

# ---------- shader short-hand: G(tree) makes nodes, N wraps a socket so maths reads like maths ----------
class N:
    def __init__(s, g, k): s.g, s.k = g, k
    def _m(s, op, *a): return s.g.math(op, s, *a)
    def __add__(s, o): return s._m('ADD', o)
    __radd__ = __add__
    def __mul__(s, o): return s._m('MULTIPLY', o)
    __rmul__ = __mul__
    def __sub__(s, o): return s._m('SUBTRACT', o)
    def __rsub__(s, o): return s.g.math('SUBTRACT', o, s)
    def __truediv__(s, o): return s._m('DIVIDE', o)
    def __rtruediv__(s, o): return s.g.math('DIVIDE', o, s)
    def __pow__(s, o): return s._m('POWER', o)
    def clip(s): return s.g.math('ADD', s, 0, clamp=True)
    def max(s, o): return s._m('MAXIMUM', o)
    def min(s, o): return s._m('MINIMUM', o)
    def abs(s): return s._m('ABSOLUTE')
    def exp(s): return s._m('EXPONENT')
    def step(s, a, b, lo=0, hi=1): return s.g.node('MapRange', {'Value': s, 'From Min': a, 'From Max': b, 'To Min': lo, 'To Max': hi}, interpolation_type='SMOOTHSTEP')

class G:
    def __init__(s, tree): s.t = tree
    def put(s, sock, v):
        if isinstance(v, N): s.t.links.new(v.k, sock)
        else:
            try: sock.default_value = v
            except (TypeError, ValueError): sock.default_value = (*v, 1) if len(v) == 3 else v
    def raw(s, kind, ins=None, **props):
        n = s.t.nodes.new('ShaderNode' + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (ins or {}).items():
            if v is not None: s.put(n.inputs[k], v)
        return n
    def node(s, kind, ins=None, out=0, **props): return N(s, s.raw(kind, ins, **props).outputs[out])
    def math(s, op, *a, clamp=False): return s.node('Math', dict(enumerate(a)), operation=op, use_clamp=clamp)
    def mix(s, f, a, b): return s.node('Mix', {0: f, 6: a, 7: b}, 2, data_type='RGBA')
    def shade(s, f, a, b): return s.node('MixShader', {0: f, 1: a, 2: b})
    def xyz(s, v): n = s.raw('SeparateXYZ', {0: v}); return [N(s, o) for o in n.outputs]
    def vec(s, x, y, z): return s.node('CombineXYZ', {0: x, 1: y, 2: z})
    def dot(s, v, w): return s.node('VectorMath', {0: v, 1: w}, 1, operation='DOT_PRODUCT')
    def vm(s, op, *a): return s.node('VectorMath', dict(enumerate(a)), operation=op)
    def scale(s, v, k): return s.node('VectorMath', {0: v, 'Scale': k}, operation='SCALE')
    def noise(s, v, scale, detail=5, rough=.55, dist=0): return s.node('TexNoise', {'Vector': v, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': dist})
    def attr(s, name): return N(s, s.raw('Attribute', attribute_name=name).outputs['Factor' if 'Factor' in s.t.nodes[-1].outputs else 'Fac'])
    def pos(s): return s.node('NewGeometry', out=0)
    def normal(s): return s.node('NewGeometry', out=1)
    def incoming(s): return N(s, s.raw('NewGeometry').outputs['Incoming'])
    def bump(s, h, strength=1, dist=.1, normal=None): return s.node('Bump', {'Strength': strength, 'Distance': dist, 'Height': h, 'Normal': normal})

def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); g = G(m.node_tree); return m, g
def finish(m, g, shader, haze=True):
    o = g.raw('OutputMaterial'); g.put(o.inputs[0], hazed(g, shader) if haze else shader); return m

# ---------- sky and air ----------
HAZE = dict(start=60, dist=9000, low=1500, height=90, amount=1.0)     # changed per view before materials are made
def sky(g, d, clouds=False):
    """Colour of the air in direction d: warm low sun on one side, violet dusk band opposite, deep blue above."""
    x, y, z = g.xyz(d); h = z.max(0.0); flat = Vector((SUN.x, SUN.y, 0)).normalized()
    side = (g.dot(d, tuple(flat)) * .5 + .5).clip()
    hor = g.mix(side ** 1.5, (.17, .23, .42), (.50, .42, .48)); hor = g.mix(side ** 9, hor, (1.45, .76, .38))
    low = g.mix(side ** 4, (.20, .24, .44), (.66, .46, .46)); mid = g.mix(side ** 2, (.085, .185, .46), (.13, .27, .56))
    c = g.mix(h.step(.0, .10), hor, low); c = g.mix(h.step(.05, .34), c, mid); c = g.mix(h.step(.22, .95), c, (.030, .075, .23))
    if clouds:
        k = (z + .10).max(.03); v = g.vec(x / k * .55 + y / k * .25, y / k * 1.5 - x / k * .6, 0)
        n = g.noise(v, .85, 9, .58, .5); f = n.step(.50, .74) * h.step(.015, .16) * h.step(.95, .4) * .72
        lit = g.mix(side ** 3, (.33, .27, .42), (1.35, .62, .40)); lit = g.mix(n.step(.62, .82), lit, g.mix(side ** 2, (.16, .17, .29), (.50, .32, .34))); c = g.mix(f, c, lit)
    return c

def hazed(g, shader):
    """Aerial perspective inside the material: thin air everywhere, thick blowing ice dust near the ground."""
    H = HAZE; geo = g.pos(); z = g.xyz(geo)[2]; d = g.node('CameraData', out=2); far = (d - H['start']).max(0.0)
    toward = g.scale(g.incoming(), -1); tx, ty, tz = g.xyz(toward); air = sky(g, g.vec(tx, ty, tz.max(.015)))
    gust = g.noise(g.vm('MULTIPLY', geo, (.0016, .005, .012)), 1, 4)
    dust = ((z * -1 / H['height']).min(1.0)).exp().min(1.6) * gust.step(.25, .75, .35, 1.6)
    f = (1 - ((far / H['dist'] + far * dust / H['low']) * -H['amount']).exp()) * g.node('LightPath', out=0)
    return g.shade(f, shader, g.node('Emission', {0: g.scale(air, .94), 1: 1.0}))

def world(planet=None):
    w = bpy.data.worlds.new('Dusk'); kit.scene.world = w; w.use_nodes = True; w.node_tree.nodes.clear(); g = G(w.node_tree)
    d = g.node('TexCoord', out=0); c = sky(g, d, True); z = g.xyz(d)[2]
    st = g.raw('TexVoronoi', {'Vector': d, 'Scale': 190}); s = N(g, st.outputs['Distance']).step(.10, .02) * g.xyz(N(g, st.outputs['Color']))[0].step(.80, 1.0) * z.step(.22, .6)
    c = g.vm('ADD', c, g.vec(s * .7, s * .8, s * 1.0))
    if planet:      # Skarn's parent world: a banded giant with a thin tilted ring, mostly drowned in dusk
        ctr = direction(*planet); right = ctr.cross(Vector((0, 0, 1))).normalized(); up = right.cross(ctr); R = .095
        a = math.radians(24); r2, u2 = right * math.cos(a) + up * math.sin(a), up * math.cos(a) - right * math.sin(a)
        u, v = g.dot(d, tuple(r2)) / R, g.dot(d, tuple(u2)) / R; front = g.dot(d, tuple(ctr)).step(.5, .6)
        rr = (u * u + v * v); inside = rr.step(1.0, .985); nz = g.math('SQRT', (1 - rr).max(0.0))
        L = Vector((-.80, .30, .42)).normalized(); lit = (u * L.x + v * L.y + nz * L.z).step(-.05, .95)
        band = g.noise(g.vec(u * .5, v * 5.5 + nz * .4, 0), 1.3, 6, .6, .6).step(.3, .7, .55, 1.1)
        ringr = g.math('SQRT', u * u + (v / .17) * (v / .17)); gap = g.noise(g.vec(ringr * 9, 0, 0), 1, 3).step(.3, .6, .25, 1)
        ring = ringr.step(1.38, 1.44) * ringr.step(2.25, 2.12) * gap * (1 - inside * v.step(-.02, .02)) * .42; shade = 1 - inside * ringr.step(1.3, 1.4) * ringr.step(2.3, 2.1) * v.step(.02, -.02) * .4
        k = (inside * lit * band * shade * .46 + ring * .30) * front
        c = g.vm('ADD', c, g.vec(k * .78, k * .86, k * 1.0))
    grey = g.dot(c, (.30, .45, .25)); soft = g.mix(.34, c, g.vec(grey * 1.06, grey, grey * .96)); c = g.mix(g.node('LightPath', out=0), soft, c)
    g.put(g.raw('OutputWorld').inputs[0], g.node('Background', {0: c, 1: 1.0})); w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 512

def sun(energy=3.6, color=(1, .78, .58), size=.9, el=SUN_EL):
    L = bpy.data.lights.new('Sun', 'SUN'); L.energy = energy; L.color = color; L.angle = math.radians(size)
    o = bpy.data.objects.new('Sun', L); o.rotation_euler = (-direction(SUN_AZ, el)).to_track_quat('-Z', 'Y').to_euler(); kit.scene.collection.objects.link(o); return o

# ---------- materials ----------
def snow_bsdf(g, normal, color=(.84, .89, .95), sss=0.0, scale=.5, sparkle=.10, rough=.62, base=None):
    """White, faintly blue, light creeps through it, and single crystals flash when they line up with the sun."""
    b = g.node('BsdfPrincipled', {'Base Color': base or color, 'Roughness': rough, 'Normal': normal, 'Specular IOR Level': .25, 'Diffuse Roughness': .8,
        'Subsurface Weight': sss, 'Subsurface Radius': (.5, .8, 1.0), 'Subsurface Scale': scale, 'Subsurface Anisotropy': .3})
    if not sparkle: return b
    # Crystal size follows distance so a flash is always about one pixel wide.
    size = g.math('POWER', 2.0, g.math('CEIL', g.math('LOGARITHM', g.node('CameraData', out=2) + .5, 2.0))) * .00125
    v = g.raw('TexVoronoi', {'Vector': g.pos(), 'Scale': 1 / size}); jitter = g.vm('SUBTRACT', N(g, v.outputs['Color']), (.5, .5, .5))
    n = g.vm('NORMALIZE', g.vm('ADD', g.normal(), g.scale(jitter, 1.9)))
    flat = Vector((SUN.x, SUN.y, 0)).normalized(); glade = g.dot(g.scale(g.incoming(), -1), tuple(flat)).step(-.15, .85, .12, 1.0)
    return g.shade(N(g, v.outputs['Distance']).step(.36, .22) * sparkle * glade, b, g.node('BsdfGlossy', {'Color': (1, .97, .93), 'Roughness': .17, 'Normal': n}))

def snow_plain(name='SnowCap', sss=0.0, scale=.1):
    m, g = material(name); p = g.pos(); return finish(m, g, snow_bsdf(g, g.bump(g.noise(p, 1.6, 7, .62), .5, .22), sss=sss, scale=scale, sparkle=.05))

def snow_mat(name='Snow', near=True, sss=.0, scale=.5, sparkle=.10, glow=1.0):
    """Reads the simulation from mesh attributes (pack, ice, heat, rough, wet) and the terrain's own (crust, grain, dirt)."""
    m, g = material(name); p = g.pos(); pack, ice, heat, rough, wet, crust, gr, dirt = (g.attr(a) for a in ('pack', 'ice', 'heat', 'rough', 'wet', 'crust', 'grain', 'dirt'))
    fine = g.noise(p, 9 if near else .35, 6, .68); grain = g.noise(p, 46, 3, .7); broad = g.noise(p, .11, 5)
    sugar = g.noise(p, 30, 3, .6)      # blown grains, 2-4 mm
    h = fine * (.09 + rough * .9) + ((grain * (.04 + rough * .2) + sugar * gr * .10) if near else 0)
    nrm = g.bump(h, .7, .028 if near else 1.2)
    col = g.mix(broad.step(.3, .7), (.86, .885, .92), (.93, .935, .94)); col = g.mix(pack.step(.15, .75) * .55, col, (.62, .73, .86)); col = g.mix(crust * .30, col, (.80, .86, .92))
    col = g.mix((dirt * (.45 + fine * .5 + broad * .3)).clip(), col, (.31, .31, .32))
    snow = snow_bsdf(g, nrm, sss=sss, scale=scale, sparkle=sparkle, base=col, rough=.62)
    if near: snow = g.shade(crust * .16, snow, g.node('BsdfGlossy', {'Color': (.9, .94, 1), 'Roughness': .34, 'Normal': nrm}))
    # Glaze: melted in a blink and frozen again. Grey-blue, bubbly, with runs down the wall.
    runs = g.noise(p, .9, 4, .5, .4); milk = g.noise(p, 1.3, 6, .6); icen = g.bump(runs * .6 + g.noise(p, 4, 2, .4) * .10, .16, .06)
    gc = g.mix(milk.step(.35, .70), (.045, .125, .20), (.20, .36, .47)); gc = g.mix((1 - ice.step(.45, .9)) * .8, gc, (.60, .65, .68))
    glass = g.node('BsdfPrincipled', {'Base Color': gc, 'Roughness': milk.step(.3, .7, .16, .28), 'IOR': 1.31, 'Normal': icen, 'Coat Weight': .20, 'Coat Roughness': .12, 'Subsurface Weight': sss * .6, 'Subsurface Radius': (.4, .8, 1.0), 'Subsurface Scale': scale * 1.6})
    s = g.shade((ice.step(.25, .8) + (fine - .5) * ice * (1 - ice) * 3).clip(), snow, glass)
    s = g.node('AddShader', {0: s, 1: g.node('Emission', {0: g.mix(milk.step(.35, .7), (.35, .55, .70), (.62, .80, .92)), 1: ice * (1 - heat * 2).clip() * .06})})      # sky light that has soaked through the ice
    # Meltwater: soaked snow goes dark and shiny before it freezes.
    s = g.shade((wet * 9 * (fine + .2) * (1 - ice * .75)).clip() * .7, s, g.node('BsdfPrincipled', {'Base Color': (.17, .21, .245), 'Roughness': .06, 'IOR': 1.33, 'Normal': g.bump(fine, .25, .05), 'Coat Weight': 1.0, 'Coat Roughness': .02}))
    # Only the very bottom still glows: dull red edge, orange, and a small white-hot heart.
    t = heat * milk.step(.2, .8, .90, 1.05); e = g.mix(t.step(.18, .55), (.75, .022, .001), (1, .15, .010)); e = g.mix(t.step(.55, .88), e, (1, .42, .09)); e = g.mix(t.step(.90, 1.10), e, (1, .86, .62))
    s = g.node('AddShader', {0: s, 1: g.node('Emission', {0: e, 1: t.max(0.0) ** 3.2 * 9 * glow * (1 - g.node('LightPath', out=3) * .93)})})
    return finish(m, g, s)

def rock_mat(name='Rock', scale=1.0, snow_from=.62, soft=.16, far=False):
    """Black basalt, broken and layered, with snow lying wherever it is flat enough to hold."""
    m, g = material(name); p = g.scale(g.pos(), scale); big = g.noise(p, .22, 8, .62); fine = g.noise(p, 2.2, 8, .70)
    crack = g.node('TexVoronoi', {'Vector': g.vm('ADD', p, g.scale(g.noise(p, .6, 4), 1.6)), 'Scale': .55}, feature='DISTANCE_TO_EDGE').step(.0, .10)
    layer = g.noise(g.vm('MULTIPLY', p, (.12, .12, 2.6)), 1, 5, .6, .4)
    n = g.bump(big * .9 + fine * .35 + crack * .25 + layer * .4, 1.0, .55 / scale); z = g.xyz(n)[2]; z0 = g.xyz(g.normal())[2]
    col = g.mix(big.step(.3, .72), (.012, .013, .017), (.050, .048, .052)); col = g.mix(layer.step(.55, .75) * .5, col, (.085, .066, .055))
    stone = g.node('BsdfPrincipled', {'Base Color': col, 'Roughness': fine.step(.2, .8, .45, .85), 'Normal': n, 'Specular IOR Level': .4})
    f = ((z * .45 + z0 * .55 + (big - .5) * .55 + (fine - .5) * .28)).step(snow_from - soft, snow_from + soft)
    ns = g.bump(big * .6 + fine * .12, .6, .5 / scale)
    return finish(m, g, g.shade(f, stone, snow_bsdf(g, ns, sparkle=0 if far else .06)))

def glacier_mat():
    """Old compressed ice: teal and glassy in the cuts, milky at the edges, banded with black ash, snow on every ledge."""
    m, g = material('Glacier'); p = g.pos(); w = g.vm('ADD', p, g.scale(g.node('TexNoise', {'Vector': p, 'Scale': .02, 'Detail': 4}, 1), 26))
    band = g.noise(g.vm('MULTIPLY', w, (.006, .006, .16)), 1, 6, .62); ash = band.step(.60, .69); milk = g.noise(p, .055, 7, .62); fine = g.noise(p, .55, 7, .66)
    vert = g.noise(g.vm('MULTIPLY', p, (.16, .16, .018)), 1, 6, .62, .3)
    crack = g.node('TexVoronoi', {'Vector': g.vm('MULTIPLY', w, (.07, .07, .03)), 'Scale': 1}, feature='DISTANCE_TO_EDGE').step(.0, .022); crack = 1 - (1 - crack) * milk.step(.44, .60) * .6
    cav = g.attr('cav'); n = g.bump(milk * .5 + fine * .28 + vert * .7 + crack * .12, .9, 2.4); z = g.xyz(n)[2]; z0 = g.xyz(g.normal())[2]
    c = g.mix(cav.step(.25, .85), (.055, .235, .33), (.42, .62, .72)); c = g.mix(milk.step(.46, .72) * .75, c, (.66, .77, .84)); c = g.mix(crack, (.72, .82, .88), c); c = g.mix(ash * .72, c, (.035, .037, .042))
    ice = g.node('BsdfPrincipled', {'Base Color': c, 'Roughness': milk.step(.35, .65, .16, .55), 'Normal': n, 'IOR': 1.31, 'Subsurface Weight': 0.0, 'Coat Weight': .25, 'Coat Roughness': .2})
    f = (z * .5 + z0 * .6 + (milk - .5) * .7 + (fine - .5) * .4).step(.40, .62)
    return finish(m, g, g.shade(f, ice, snow_bsdf(g, g.bump(milk + fine * .3, .6, 1.2), sparkle=.05)))

def painted(name, color, rust=.5, rough=.5, metallic=.2, snow=.55, scale=1.0, wear=(.23, .22, .21), frost=.35):
    """Weathered metal for things that live outside: chipped paint, rust runs, soot low down, rime, and snow on top."""
    m, g = material(name); p = g.scale(g.node('TexCoord', out=3), scale); q = g.scale(g.pos(), scale)
    big = g.noise(p, .16, 7, .62); mid = g.noise(p, .9, 7, .66); fine = g.noise(p, 6, 5, .7); runs = g.noise(g.vm('MULTIPLY', p, (1.3, 1.3, .10)), 1, 5, .6)
    chips = (mid * .6 + big * .5).step(.60, .625); c = g.mix(big.step(.3, .7) * .5, color, tuple(k * .55 for k in color)); c = g.mix(runs.step(.50, .75) * rust * .8, c, (.10, .040, .016))
    halo = (mid * .6 + big * .5).step(.555, .60) * rust; c = g.mix(halo, c, (.13, .047, .015)); c = g.mix(chips, c, wear)
    rime = (fine * .5 + big * .8).step(.62, .95) * frost; c = g.mix(rime, c, (.62, .70, .78))
    n = g.bump(chips * -.25 + fine * .12 + mid * .15, .5, .12 / scale)
    b = g.node('BsdfPrincipled', {'Base Color': c, 'Metallic': chips * .8 + metallic * .5, 'Roughness': (fine * .3 + rough - .1 + rime * .3).clip(), 'Normal': n})
    if snow:
        z = g.xyz(g.normal())[2]; f = (z + (mid - .5) * .8 + (fine - .5) * .3).step(1.05 - snow, 1.22 - snow)
        b = g.shade(f, b, snow_bsdf(g, g.bump(mid + fine * .4, .7, .25 / scale), sparkle=.05))
    return finish(m, g, b)

def fabric(name, color, snow=.5):
    """Heavy quilted canvas: weave, faded folds, a wet dirty hem, frost on the shoulders."""
    m, g = material(name); p = g.node('TexCoord', out=3); big = g.noise(p, .35, 5); fine = g.noise(p, 2.4, 6, .65); x, y, z = g.xyz(p); weave = g.noise(p, 26, 2, .5)
    c = g.mix(big.step(.3, .7), tuple(k * .62 for k in color), color); c = g.mix(fine.step(.52, .75) * .4, c, tuple(min(1, k * 1.5 + .03) for k in color)); c = g.mix(z.step(6.2, 3.0) * fine.step(.3, .6) * .8, c, (.055, .05, .048))
    nz = g.xyz(g.normal())[2]; f = (nz + (fine - .5) * .9).step(.92 - snow * .3, 1.12 - snow * .3) * z.step(9, 12); c = g.mix(f, c, (.80, .84, .89))
    return finish(m, g, g.node('BsdfPrincipled', {'Base Color': c, 'Roughness': .9, 'Sheen Weight': .25, 'Normal': g.bump(weave * .4 + fine * .6, .5, .06)}))

def emitter(name, color, strength):
    m, g = material(name); return finish(m, g, g.node('Emission', {0: color, 1: strength}))

def flake_mat(name='Flakes'):
    """One falling flake or clump: a soft, slightly ragged spot. opacity comes from the attribute o."""
    m, g = material(name); s, t, r = g.attr('s') * 2 - 1, g.attr('t') * 2 - 1, g.attr('id'); d = g.math('SQRT', s * s + t * t) + (g.noise(g.vec(s * 1.4 + r * 77, t * 1.4, r * 31), 1, 3) - .5) * .7
    a = d.step(.92, .10) * g.attr('o'); lit = g.mix(r, (.62, .68, .84), (.95, .88, .86)); return finish(m, g, g.shade(a, g.node('BsdfTransparent'), g.node('Emission', {0: lit, 1: .85})), False)

def streak_mat(name, color, density, scale=(5, 1.2), seed=0):
    """Powder thrown outward: combed along t, thick at the root, frayed at the tip."""
    m, g = material(name); s, t, r = g.attr('s'), g.attr('t'), g.attr('id'); n = g.noise(g.vec(s * scale[0] + r * 41, t * scale[1] + r * 7, r * 31 + seed), 1, 7, .66, .4); w = (s - .5).abs() * 2
    a = (n + (1 - t) * .40 - .46 - w * w * .42).step(0, .42) * t.step(.02, .40) * t.step(1, .5) * (1 - w * w).max(0.0) ** 1.6 * density
    return finish(m, g, g.shade(a, g.node('BsdfTransparent'), g.node('Emission', {0: color, 1: 1.0})), False)

def powder_mat(name='Powder', color=(.50, .54, .58), glow=(0, 0, 0), k=0):
    m, g = material(name); s = g.node('AddShader', {0: g.node('BsdfDiffuse', {0: color}), 1: g.node('BsdfTranslucent', {0: color})})
    if k: s = g.node('AddShader', {0: s, 1: g.node('Emission', {0: glow, 1: g.attr('hot') * k})})
    return finish(m, g, s)

def wisp_mat(name, color, density=.5, scale=(1, 1), seed=0, detail=6, warm=None):
    """Soft sheet of airborne snow. UV-ish coordinates come from the attributes s, t (0..1 each)."""
    m, g = material(name); s, t = g.attr('s'), g.attr('t'); r = g.attr('id')
    v = g.vec(s * scale[0] + r * 13.7, t * scale[1] + r * 5.1, r * 31 + seed); n = g.noise(v, 1, detail, .62, .7)
    edge = s.step(0, .28) * s.step(1, .60) * t.step(0, .22) * t.step(1, .45); a = (n + edge * .42 - .72).step(0, .55) * edge * density
    c = color if not warm else g.mix((1 - t).step(.45, 1.0), color, warm)
    e = g.node('Emission', {0: c, 1: 1.0}); return finish(m, g, g.shade(a, g.node('BsdfTransparent'), e), False)
def wisps(name, quads, mat, attrs=None):
    """quads: list of 4 corners (bottom-left, bottom-right, top-right, top-left)."""
    V = np.array(quads, float).reshape(-1, 3); n = len(quads); F = np.arange(4 * n).reshape(n, 4); rnd = np.random.default_rng(len(name)).random(n)
    o = mesh(name, V, F, mat, False, {'s': np.tile([0, 1, 1, 0], n), 't': np.tile([0, 0, 1, 1], n), 'id': np.repeat(rnd, 4), **{k: np.repeat(a, 4) for k, a in (attrs or {}).items()}}); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False; return o
