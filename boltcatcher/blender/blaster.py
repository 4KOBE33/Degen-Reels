# The KR-4 "Rimefang" blaster: slim, worn, machined from old mining parts. Barrel points down +X, 1 unit = 10 cm.
# The tweak: the cooling fins glow from the root outward as it heats, and a needle gauge on the back shows how close it is to overheating.
#   python shot.py blaster hero out.jpg     python blaster.py  (exports the model)
from kit import *
import kit, sys
from mathutils import noise as mnoise

Z = .5            # barrel axis height
FIN0, FIN1 = 1.72, 3.16

# ---------- node shorthand ----------
class N:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.n, s.l = s.m.node_tree.nodes, s.m.node_tree.links
        s.b = s.n['Principled BSDF']; s.out = s.n['Material Output']; s.co = s.n.new('ShaderNodeTexCoord').outputs['Object']
        s.geo = s.n.new('ShaderNodeNewGeometry')
    def put(s, sock, v):
        if hasattr(v, 'is_output'): s.l.new(v, sock)
        elif isinstance(v, tuple) and len(v) == 3 and sock.type == 'RGBA': sock.default_value = (*v, 1)
        else: sock.default_value = v
    def math(s, op, a, b=0, clamp=False):
        q = s.n.new('ShaderNodeMath'); q.operation = op; q.use_clamp = clamp; s.put(q.inputs[0], a); s.put(q.inputs[1], b); return q.outputs[0]
    def ramp(s, v, a, b, lo=0., hi=1.):
        q = s.n.new('ShaderNodeMapRange'); q.interpolation_type = 'SMOOTHSTEP'
        for i, x in enumerate((v, a, b, lo, hi)): s.put(q.inputs[i], x)
        return q.outputs[0]
    def noise(s, scale, detail=6, stretch=None, rough=.55):
        q = s.n.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value = scale; q.inputs['Detail'].default_value = detail; q.inputs['Roughness'].default_value = rough
        v = s.co
        if stretch:
            mp = s.n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; s.l.new(v, mp.inputs[0]); v = mp.outputs[0]
        s.l.new(v, q.inputs['Vector']); return q.outputs[0]
    def mix(s, t, a, b):
        q = s.n.new('ShaderNodeMix'); q.data_type = 'RGBA'; s.put(q.inputs[0], t); s.put(q.inputs[6], a); s.put(q.inputs[7], b); return q.outputs[2]
    def xyz(s, v):
        q = s.n.new('ShaderNodeSeparateXYZ'); s.l.new(v, q.inputs[0]); return q.outputs
    def edges(s, radius=.03):
        bev = s.n.new('ShaderNodeBevel'); bev.samples = 4; bev.inputs['Radius'].default_value = radius
        d = s.n.new('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'; s.l.new(bev.outputs[0], d.inputs[0]); s.l.new(s.geo.outputs['Normal'], d.inputs[1])
        return s.ramp(d.outputs['Value'], .995, .93)
    def recess(s, dist=.09):
        a = s.n.new('ShaderNodeAmbientOcclusion'); a.samples = 4; a.inputs['Distance'].default_value = dist; return s.ramp(a.outputs['AO'], .75, .25)
    def bump(s, h, strength, dist=.01):
        q = s.n.new('ShaderNodeBump'); q.inputs['Strength'].default_value = strength; q.inputs['Distance'].default_value = dist; s.l.new(h, q.inputs['Height'])
        s.l.new(q.outputs[0], s.b.inputs['Normal'])
    def radius(s):
        x = s.xyz(s.co); return s.math('SQRT', s.math('ADD', s.math('MULTIPLY', x[1], x[1]), s.math('POWER', s.math('ABSOLUTE', s.math('SUBTRACT', x[2], Z)), 2))), x[0]

def worn(name, paint, bare=(.33, .33, .335), chips=.5, rough=(.38, .74), frost=1., metallic=0., grime=1., scale=1., primer=1.):
    """Painted or raw metal: irregular chip clusters, directional scratches, grime in seams, rime on upward faces away from the hot barrel."""
    m = N(name); b = m.b
    big, mid, fine = m.noise(2.3 * scale, 4), m.noise(9 * scale, 8, rough=.7), m.noise(60, 4)
    where = m.ramp(big, .47, .62)                               # wear happens in patches, not everywhere
    chip = m.math('MULTIPLY', m.edges(), m.ramp(mid, .44, .52)); chip = m.math('MULTIPLY', chip, m.math('ADD', m.math('MULTIPLY', where, .9), .12))
    flake = m.math('MULTIPLY', m.ramp(mid, .665 - .06 * chips, .68 - .06 * chips), where)
    scr = m.math('MULTIPLY', m.ramp(m.noise(6, 3, (.5, 9, 14)), .70, .73), m.ramp(big, .42, .55))
    spots = m.noise(8.5 * scale, 3, (1, 1, 1.5), .5); lo = .690 - .05 * chips
    # Wear follows contact: specks and chips hug the edges, only a rare big one sits out on a panel.
    near = m.edges(.065); speck = m.math('MULTIPLY', m.ramp(m.noise(34 * scale, 3, rough=.5), .60, .615), near)
    edgechip = m.math('MULTIPLY', m.ramp(spots, .605 - .05 * chips, .612 - .05 * chips), near); rare = m.math('MULTIPLY', m.ramp(m.noise(3.1, 5, rough=.6), .735, .742), min(1, chips * 1.3))
    flake = m.math('MAXIMUM', m.math('MAXIMUM', speck, edgechip), rare); ring = 0.
    fine2 = m.math('MULTIPLY', m.ramp(m.noise(5, 2, (.35, 16, 24)), .685, .70), m.ramp(big, .40, .52)); scr = m.math('MAXIMUM', scr, fine2)
    bareamt = m.math('ADD', chip, m.math('MULTIPLY', flake, chips), True)
    tone = m.mix(m.noise(5 * scale), tuple(c * .72 for c in paint), tuple(min(c * 1.35, 1) for c in paint))
    dirt = m.math('MULTIPLY', m.recess(.12), min(1, 1.0 * grime))
    col = m.mix(dirt, m.mix(bareamt, m.mix(m.math('MULTIPLY', ring, primer), tone, (.075, .040, .026)), bare), (.020, .015, .011))
    streak = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(m.noise(8, 4, (1, 1, .07)), .56, .70), m.ramp(big, .40, .60)), .6 * grime)
    px = m.xyz(m.co)[0]; soot = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(px, .98, 1.40), m.ramp(px, 3.6, 3.0)), m.ramp(m.math('ADD', mid, m.math('MULTIPLY', m.math('SUBTRACT', m.xyz(m.co)[2], .5), 1.2)), .28, .62, .35, 1.))
    col = m.mix(m.math('MAXIMUM', streak, m.math('MULTIPLY', soot, .95 * grime), True), col, (.009, .008, .007))
    ro = m.math('ADD', m.ramp(mid, .3, .7, *rough), m.math('MULTIPLY', dirt, .25), True)
    ro = m.math('SUBTRACT', ro, m.math('MULTIPLY', bareamt, .10), True)
    x = m.xyz(m.co)[0]; up = m.xyz(m.geo.outputs['Normal'])[2]
    cold = m.math('MAXIMUM', m.ramp(x, FIN0 - .75, FIN0 - 1.15), m.ramp(x, FIN1 + .30, FIN1 + .75))
    fr = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(up, .55, 1.0), m.ramp(m.noise(5, 12, rough=.82), .47, .72)), m.math('MULTIPLY', cold, .72 * frost))
    m.put(b.inputs['Base Color'], m.mix(fr, col, (.80, .87, .94)))
    ro = m.math('SUBTRACT', ro, m.math('MULTIPLY', scr, .10), True); ro = m.math('ADD', ro, m.math('MULTIPLY', soot, .45), True)
    zz = m.xyz(m.co)[2]; polish = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(x, -1.05, -.85), m.ramp(x, -.15, -.40)), m.math('MULTIPLY', m.ramp(zz, .22, .32), m.ramp(big, .36, .52))); ro = m.math('SUBTRACT', ro, m.math('MULTIPLY', polish, .24), True)
    wet = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(x, .50, .70), m.ramp(x, 1.10, .92)), m.math('MULTIPLY', m.ramp(up, .2, .8), m.ramp(mid, .42, .52)))
    ro = m.math('SUBTRACT', ro, m.math('MULTIPLY', wet, .42), True)
    m.put(b.inputs['Roughness'], m.math('ADD', ro, m.math('MULTIPLY', fr, .4), True))
    m.put(b.inputs['Metallic'], m.math('MULTIPLY', m.math('MAXIMUM', bareamt, metallic), m.math('SUBTRACT', 1, m.math('MAXIMUM', fr, dirt)), True))
    m.bump(m.math('ADD', m.math('MULTIPLY', fine, .35), m.math('SUBTRACT', m.math('MULTIPLY', fr, .8), m.math('MULTIPLY', bareamt, .5))), .06, .010)
    return m.m

def fin_material(HEAT):
    """Glows at the root and dies out toward the rim, hottest near the muzzle. Cold steel keeps its straw and blue heat stain."""
    m = N('FinSteel'); r, x = m.radius(); mid = m.noise(11, 8, rough=.7)
    along = m.ramp(x, FIN0 - .3, FIN1 + .1, .58, 1.)
    reach = m.math('MULTIPLY', along, HEAT)
    t = m.math('ADD', m.ramp(r, .085, .225), m.math('MULTIPLY', m.math('SUBTRACT', mid, .5), .55))
    g = m.math('SUBTRACT', m.math('MULTIPLY', reach, 1.13), t, True)
    stain = m.mix(m.ramp(t, .05, .40), (.10, .13, .26), (.34, .21, .10)); base = m.mix(m.ramp(t, .30, .75), stain, (.13, .125, .12))
    m.put(m.b.inputs['Base Color'], m.mix(m.ramp(reach, .35, .75), m.mix(m.math('MULTIPLY', m.edges(.02), m.ramp(mid, .45, .55)), base, (.40, .38, .35)), (.035, .018, .014)))
    hotness = m.ramp(reach, .35, .75); m.put(m.b.inputs['Roughness'], m.math('ADD', m.ramp(mid, .3, .7, .34, .62), m.math('MULTIPLY', hotness, .28), True)); m.put(m.b.inputs['Metallic'], m.math('SUBTRACT', 1, m.math('MULTIPLY', hotness, .8)))
    m.put(m.b.inputs['Emission Color'], m.mix(m.ramp(g, .10, .90), (1, .022, .0), (1, .34, .012)))
    m.put(m.b.inputs['Emission Strength'], m.math('MULTIPLY', m.math('POWER', g, 1.25), 1.75)); m.bump(mid, .25, .01); return m.m

def core_material(HEAT):
    m = N('BarrelCore'); _, x = m.radius(); scale = m.noise(8, 9, (.8, 2, 2), .72)
    hot = m.math('MULTIPLY', m.ramp(x, FIN0 - .2, FIN1, .5, 1.), HEAT ** 1.4)
    m.put(m.b.inputs['Base Color'], m.mix(m.ramp(scale, .4, .6), (.05, .045, .045), (.16, .13, .12)))
    m.b.inputs['Metallic'].default_value = .8; m.b.inputs['Roughness'].default_value = .55
    m.put(m.b.inputs['Emission Color'], m.mix(m.ramp(scale, .42, .62), (1, .05, .0), (1, .30, .012)))
    m.put(m.b.inputs['Emission Strength'], m.math('MULTIPLY', m.ramp(scale, .30, .66, .10, 1.7), hot)); return m.m

def wood_material():
    m = N('GripWood'); g = m.noise(5, 8, (5, 5, .8), .65); f = m.noise(26, 5, (4, 4, .35)); hand = m.ramp(m.noise(1.9, 2), .42, .60)
    col = m.mix(m.ramp(g, .32, .68), (.030, .013, .006), (.115, .050, .020)); col = m.mix(m.math('MULTIPLY', m.ramp(f, .56, .66), .6), col, (.018, .008, .004))
    e = m.math('MULTIPLY', m.edges(.03), m.ramp(g, .4, .6)); col = m.mix(e, col, (.21, .115, .055))
    m.put(m.b.inputs['Base Color'], m.mix(m.recess(.06), col, (.010, .006, .004))); m.put(m.b.inputs['Roughness'], m.math('SUBTRACT', m.ramp(f, .3, .7, .66, .84), m.math('MULTIPLY', hand, .36)))
    m.bump(m.math('ADD', g, f), .32, .008); return m.m

def cord_material():
    m = N('Cord'); x = m.xyz(m.co); w = m.n.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 14; w.bands_direction = 'DIAGONAL'; m.l.new(m.co, w.inputs[0])
    strand = w.outputs[1]; dirt = m.noise(5, 8, rough=.7); scorch = m.math('MULTIPLY', m.ramp(m.math('ADD', x[2], m.math('MULTIPLY', m.math('SUBTRACT', dirt, .5), .10)), .205, .262), m.ramp(x[0], 1.95, 2.35))
    col = m.mix(m.ramp(dirt, .35, .65), (.165, .135, .092), (.070, .052, .034)); m.put(m.b.inputs['Base Color'], m.mix(scorch, col, (.012, .009, .007)))
    m.b.inputs['Roughness'].default_value = .95; m.bump(strand, .7, .012); return m.m

def plume_material(name, color, strength, length):
    """Soft hot gas: bright where you look through the middle, fading at the edges and the tip, broken up by noise."""
    m = N(name); x = m.xyz(m.co); lw = m.n.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .5
    core = m.math('POWER', m.math('SUBTRACT', 1, lw.outputs['Facing']), 2.2); fade = m.math('MULTIPLY', m.ramp(x[0], 4.42 + length, 4.45), m.ramp(m.noise(6, 6, (.7, 3, 3), .7), .36, .62))
    a = m.math('MULTIPLY', m.math('MULTIPLY', core, fade), strength); em = m.n.new('ShaderNodeEmission'); em.inputs[0].default_value = (*color, 1); m.put(em.inputs[1], a)
    tr = m.n.new('ShaderNodeBsdfTransparent'); mx = m.n.new('ShaderNodeAddShader'); m.l.new(tr.outputs[0], mx.inputs[0]); m.l.new(em.outputs[0], mx.inputs[1]); m.l.new(mx.outputs[0], m.out.inputs[0]); return m.m

# ---------- extra shapes ----------
def loft(name, rings, mat, bevel=0, seg=3):
    n = len(rings[0]); V = [tuple(p) for r in rings for p in r]; F = []
    for k in range(len(rings) - 1): F += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    F += [tuple(range(n - 1, -1, -1)), tuple(range((len(rings) - 1) * n, len(rings) * n))]
    o = add(name, V, F, mat, bevel, seg)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); return o

def prism(name, stations, mat, bevel=.02):
    """Machined bar: the same (y, z) cross-section idea at each x station."""
    return loft(name, [[(x, y, z) for y, z in sec] for x, sec in stations], mat, bevel)

def body_section(w, top, bot, spine=.085, sh=.12):
    return [(-w, bot + .05), (-w, top - sh), (-spine, top), (spine, top), (w, top - sh), (w, bot + .05), (w - .05, bot), (-w + .05, bot)]

def screw(x, y, z, r, head, slot, turn=None):
    k = 1 if y > 0 else -1; a = random.uniform(0, 3.14)
    tube('Screw', (x, y - .03 * k, z), (x, y + .016 * k, z), r, head, 20, bevel=.006)
    d = Vector((math.cos(a), 0, math.sin(a))) * r * .8; c = Vector((x, y + .0135 * k, z)); tube('ScrewSlot', c - d, c + d, .0055, slot, 6, bevel=0)

def build(HEAT=0, fire=0, seed=4, **place):
    random.seed(seed); gun = group('Blaster', **place)
    PAINT = worn('BlackPaint', (.019, .0215, .026), chips=.75)
    FRAME = worn('OiledSteel', (.060, .056, .050), chips=.35, rough=(.28, .50), metallic=.92, primer=0)
    PARK = worn('Parkerized', (.050, .058, .040), chips=.5, rough=(.55, .8), primer=0)
    SNOW = N('PackedSnow'); SNOW.b.inputs['Base Color'].default_value = (.70, .76, .83, 1); SNOW.b.inputs['Roughness'].default_value = .85; SNOW.b.inputs['Subsurface Weight'].default_value = .6; SNOW.b.inputs['Subsurface Radius'].default_value = (.03, .04, .05); SNOW.bump(SNOW.noise(70, 10, rough=.85), 1.0, .02); at = SNOW.n.new('ShaderNodeAttribute'); at.attribute_name = 'thick'; SNOW.put(SNOW.b.inputs['Alpha'], SNOW.ramp(SNOW.math('ADD', at.outputs['Fac'], SNOW.math('MULTIPLY', SNOW.math('SUBTRACT', SNOW.noise(24, 9, rough=.8), .5), 1.5)), .22, .62)); SNOW = SNOW.m
    STEEL = worn('RawSteel', (.20, .195, .185), chips=.3, metallic=.95, rough=(.32, .6))
    BRASS = worn('TarnishedBrass', (.17, .105, .040), bare=(.42, .28, .12), chips=.25, metallic=.9, rough=(.42, .64))
    OCHRE = worn('OchreStripe', (.42, .19, .035), bare=(.05, .05, .052), chips=1., frost=.3)
    BLACK = metal('Void', (.004, .004, .004), .85, wearamt=0, metallic=0)
    SOOT = metal('Soot', (.010, .009, .008), .95, wearamt=0, metallic=0)
    FIN, CORE, WOOD, CORD = fin_material(HEAT), core_material(HEAT), wood_material(), cord_material()
    G_GAS = glow('GasLevel', (1, .36, .06), 2.4)
    LENS = metal('SightLens', (.30, .10, .015), .06, wearamt=0, metallic=.9)

    # ---- body: a slab-sided machined housing with a flat spine ----
    prism('Body', [(-1.22, body_section(.15, .62, .24)), (-1.05, body_section(.185, .71, .17)), (.55, body_section(.185, .71, .17)), (.78, body_section(.175, .67, .19)), (1.42, body_section(.165, .66, .22)), (1.58, body_section(.125, .62, .32, .06, .08))], PAINT, .02)
    plate('LowerFrame', [(-1.02, .24), (-1.10, .10), (-.84, .03), (.86, .03), (1.06, .13), (1.44, .19), (1.44, .28)], -.128, .128, FRAME, .02)
    prism('SpineRail', [(-.98, [(-.07, .70), (.07, .70), (.055, .745), (-.055, .745)]), (1.30, [(-.07, .65), (.07, .65), (.055, .725), (-.055, .725)])], FRAME, .006)
    for i in range(15): x = .60 + i * .046; plate('SpineCut', [(x, .738), (x + .017, .738), (x + .017, .70), (x, .70)], -.072, .072, BLACK, 0) if i % 5 != 4 else None
    # Left side: stripe, one louvered panel with a missing slat, unequal vents
    plate('StripeL', [(-.40, .20), (-.24, .56), (-.10, .56), (-.26, .20)], .176, .1885, OCHRE, .001); plate('StripeR', [(-.72, .20), (-.56, .56), (-.42, .56), (-.58, .20)], -.1885, -.176, OCHRE, .001)
    plate('LouverBed', [(1.00, .30), (1.00, .54), (1.40, .52), (1.40, .32)], .150, .1715, BLACK, .004)
    for i in range(5):
        if i != 3: z = .325 + i * .044; prism('Louver', [(1.01, [(.160, z), (.196, z + .006), (.196, z + .016), (.160, z + .032)]), (1.39, [(.155, z), (.186, z + .006), (.186, z + .016), (.155, z + .032)])], PAINT, .003)
    for x, l in ((-.92, .10), (-.76, .05)): plate('VentL', [(x, .44), (x + l, .44), (x + l, .50), (x, .50)], .17, .1865, BLACK, .004)
    # Right side: bulged service hatch with a hinge and a latch
    loft('Hatch', [[(x0, y, z) for x0, z in ((-.18 + d, .26 + d), (-.18 + d, .50 - d), (-.10 + d, .565 - d), (.44 - d, .565 - d), (.52 - d, .48 - d), (.52 - d, .26 + d))] for y, d in ((-.16, 0), (-.215, 0), (-.262, .055))], FRAME, .012)
    tube('HatchHinge', (-.14, -.222, .245), (.48, -.222, .245), .021, STEEL, 16); plate('HatchLatch', [(.10, .53), (.10, .60), (.24, .60), (.24, .53)], -.262, -.19, STEEL, .008)
    plate('HatchSlot', [(.02, .36), (.02, .385), (.34, .385), (.34, .36)], -.2645, -.24, BLACK, 0); plate('HatchSlot2', [(.02, .42), (.02, .445), (.21, .445), (.21, .42)], -.2645, -.24, BLACK, 0)
    # Cocking lever folds flat against the right side
    tube('LeverPivot', (-.36, -.17, .40), (-.36, -.225, .40), .050, STEEL, 24); plate('CockLever', [(-.40, .375), (-.40, .43), (-.86, .455), (-.95, .435), (-.95, .40), (-.84, .395)], -.228, -.198, STEEL, .008); tube('LeverKnob', (-.91, -.20, .425), (-.91, -.285, .425), .032, STEEL, 20, bevel=.01)
    for x, z in ((-1.0, .26), (-.62, .10), (-.06, .11), (.74, .10), (1.18, .21), (.90, .56)):
        for k in (1, -1): screw(x, (.183 if z > .22 else .128) * k * (.94 if x > .8 and z > .22 else 1), z, .026, STEEL, BLACK)
    both('Seam', [(-1.0, .243), (1.40, .273), (1.40, .283), (-1.0, .253)], .12, .1855, BLACK, 0)

    # ---- barrel and glowing fins ----
    X = lambda name, x0, x1, r, mat, **k: tube(name, (x0, 0, Z), (x1, 0, Z), r, mat, **k)
    X('FrontCollar', 1.54, 1.70, .142, BRASS, sides=40, bevel=.016); X('Barrel', 3.10, 4.02, .068, STEEL, sides=32); X('BarrelHeat', 1.66, 3.2, .080, CORE, sides=40, bevel=0)
    x = FIN0 + .05; i = 0
    while x < FIN1 - .02:
        t = (x - FIN0) / (FIN1 - FIN0); r = .160 + .052 * math.sin(t * math.pi) - .018 * t; w = .0215 * random.uniform(.9, 1.1)
        f = X('Fin%02d' % i, x - w, x + w, r, FIN, sides=56, inner=.076, bevel=.007); bend = {4: .030, 9: -.022, 12: .018}.get(i, 0)
        n = 56
        for v in f.data.vertices:
            y, z = v.co.y, v.co.z - Z; rr = math.hypot(y, z)
            if rr > .1:
                a = math.atan2(z, y); v.co.x += bend * max(0, math.cos(a - 1.1)) ** 3
                if i in (2, 7, 11) and abs(math.sin((a - i) / 2)) < .07: v.co.y *= .90; v.co.z = Z + z * .90
        x += random.uniform(.079, .096); i += 1
    for k in range(3):
        a = math.radians(90 + 120 * k + 60); y, z = .118 * math.cos(a), .118 * math.sin(a); tube('TieRod', (1.62, y, Z + z), (3.30, y, Z + z), .013, STEEL, 12)
    X('RearCollar', 3.14, 3.27, .132, PAINT, sides=8, bevel=.014); X('BarrelNut', 3.27, 3.36, .096, STEEL, sides=6, bevel=.012)
    # Muzzle: a chopped, asymmetric brake with ports cut right through
    mz = prism('Muzzle', [(3.86, [(-.075, .42), (-.075, .57), (-.04, .60), (.04, .60), (.075, .57), (.075, .42), (.04, .39), (-.04, .39)]), (3.96, [(-.118, .39), (-.118, .60), (-.06, .655), (.06, .655), (.118, .60), (.118, .39), (.06, .345), (-.06, .345)]),
        (4.34, [(-.118, .39), (-.118, .60), (-.06, .655), (.06, .655), (.118, .60), (.118, .39), (.06, .345), (-.06, .345)]), (4.50, [(-.095, .40), (-.095, .53), (-.05, .57), (.05, .57), (.095, .53), (.095, .40), (.05, .365), (-.05, .365)])], PAINT, .012)
    for i in range(3): q = 4.02 + i * .115; cut(mz, [(q, .435), (q + .030, .575), (q + .080, .575), (q + .050, .435)], -.4, .4)
    X('BoreSleeve', 4.0, 4.46, .050, SOOT, sides=24, bevel=0); X('BoreRim', 4.47, 4.52, .058, STEEL, sides=32, inner=.040, bevel=.006); X('Bore', 4.44, 4.515, .041, BLACK, sides=24, bevel=0)
    plate('FrontPost', [(3.50, .555), (3.55, .70), (3.60, .70), (3.68, .555)], -.014, .014, PAINT, .004); both('PostGuard', [(3.48, .54), (3.52, .715), (3.545, .715), (3.56, .54)], .045, .058, PAINT, .004)
    # Gas rod, clamps and cord-wrapped handguard
    tube('GasRod', (1.3, 0, .262), (3.40, 0, .262), .036, STEEL, 24); tube('RodCap', (3.36, 0, .262), (3.47, 0, .262), .050, PAINT, 6, bevel=.01)
    for x in (1.62, 3.20): plate('RodClamp', [(x - .04, .205), (x - .05, Z), (x + .05, Z), (x + .04, .205)], -.056, .056, FRAME, .012); screw(x, .056, .30, .018, STEEL, BLACK); screw(x, -.056, .30, .018, STEEL, BLACK)
    def coil(name, x0, x1, turns, r, thick, wob, lean=0):
        pts = []; m = int(turns * 18)
        for j in range(m + 1):
            a = j / 18 * 2 * math.pi; t = j / m; j1 = mnoise.noise(Vector((t * 9, x0 * 5, turns))) * wob
            pts.append((x0 + (x1 - x0) * t + j1 + lean * math.cos(a), (r + j1 * .25) * math.cos(a), .262 + (r + j1 * .25) * math.sin(a)))
        o = wire(name, pts, thick, CORD, False)   # as a mesh, so the scorch marks land where the heat is
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
        o = bpy.data.objects.new(name, me); kit.scene.collection.objects.link(o); o.parent = kit.parent
    tube('CordBed', (1.86, 0, .262), (2.98, 0, .262), .041, CORD, 20); coil('CordA', 1.85, 2.99, 34, .054, .0165, .012); coil('CordCross', 2.10, 2.72, 3.5, .076, .0145, .02, .02); coil('CordKnot', 2.86, 2.92, 3, .074, .017, .012, .01)
    for j in range(7):
        dx = random.uniform(-.05, .05); L = random.uniform(.10, .26) if j else .34; wire('CordTail', [(2.90, -.07, .22), (2.92, -.09, .14), (2.91 + dx * .4, -.08, .14 - L * .5), (2.93 + dx, -.075 + dx * .5, .14 - L)], .010 if not j else .0035, CORD)
    # ---- short boxy sight, set off to the left on one long saddle ----
    sy = .045; sg = group('Sight', loc=(0, -.095, .70 * .22), under=gun); sg.scale = (1, 1, .78)
    prism('Saddle', [(-.44, [(sy - .075, .70), (sy + .075, .70), (sy + .05, .80), (sy - .05, .80)]), (.36, [(sy - .075, .70), (sy + .075, .70), (sy + .05, .80), (sy - .05, .80)])], FRAME, .010)
    sec = lambda h, w=.095, b=.79: [(sy - w, b + .03), (sy - w, h - .05), (sy - w + .05, h), (sy + w - .02, h), (sy + w, h - .02), (sy + w, b + .03), (sy + w - .03, b), (sy - w + .03, b)]
    sight = prism('SightBox', [(-.42, sec(.945, .075)), (-.30, sec(.985)), (.20, sec(1.01, .10)), (.42, sec(1.03, .105))], PAINT, .012)
    c = prism('SightBore', [(-.6, [(sy - .045, .85), (sy - .045, .925), (sy + .045, .925), (sy + .045, .85)]), (.7, [(sy - .07, .835), (sy - .07, .975), (sy + .07, .975), (sy + .07, .835)])], None, 0); kit.cutters.append(c)
    bo = sight.modifiers.new('bore', 'BOOLEAN'); bo.object = c; bo.solver = 'EXACT'; sight.modifiers.move(1, 0)
    prism('SightHood', [(.40, [(sy - .108, .93), (sy - .108, 1.035), (sy + .108, 1.035), (sy + .108, .93), (sy + .096, .93), (sy + .096, 1.022), (sy - .096, 1.022), (sy - .096, .93)]), (.58, [(sy - .108, 1.0), (sy - .108, 1.045), (sy + .108, 1.045), (sy + .108, 1.0), (sy + .096, 1.0), (sy + .096, 1.032), (sy - .096, 1.032), (sy - .096, 1.0)])], PAINT, .003)
    for xx in (.34, -.36): plate('SightLens', [(xx, .84), (xx + .012, .84), (xx + .035, .97), (xx + .023, .97)], sy - .07, sy + .07, LENS, 0)
    tube('RangeKnob', (.02, sy + .09, .90), (.02, sy + .165, .90), .052, STEEL, 14, bevel=.008); tube('KnobCap', (.02, sy + .16, .90), (.02, sy + .175, .90), .034, PAINT, 20, bevel=.005)
    wire('SightCable', [(-.20, sy - .085, .85), (-.25, sy - .13, .82), (-.32, sy - .175, .70), (-.36, sy - .215, .60), (-.37, sy - .20, .53), (-.37, sy - .13, .515)], .011, BLACK); tube('CableGland', (-.37, sy - .172, .515), (-.37, sy - .07, .515), .036, STEEL, 24, bevel=.006); tube('CableNut', (-.37, sy - .118, .515), (-.37, sy - .07, .515), .050, STEEL, 6, bevel=.005); tube('CableClip', (-.31, sy - .168, .725), (-.325, sy - .180, .685), .017, STEEL, 12, bevel=.003)
    for x in (-.36, .28): screw(x, sy + .068, .745, .018, STEEL, BLACK)
    RET = glow('Reticle', (.25, 1, .62), 3.0); GLZ = metal('CoatedGlass', (.10, .16, .30), .10, wearamt=0, metallic=.85)
    plate('RearGlass', [(-.405, .853), (-.395, .853), (-.395, .923), (-.405, .923)], sy - .043, sy + .043, GLZ, 0); q = Vector((-.409, sy, .888))
    for k in (1, -1): wire('Reticle', [q + Vector((0, .024 * k, -.014)), q + Vector((0, .006 * k, .002))], .0016, RET, False); wire('Reticle', [q + Vector((0, .034 * k, -.018)), q + Vector((0, .034 * k, .014)), q + Vector((0, .026 * k, .022))], .0011, RET, False)
    tube('ReticleDot', q + Vector((0, 0, .008)), q + Vector((-.002, 0, .008)), .0028, RET, 12, bevel=0); kit.parent = gun
    # ---- packed snow with real thickness, gone near the hot barrel ----
    def snowbank(x0, x1, y, z, w, h, sd):
        rs = []; th = []; m = max(16, int((x1 - x0) * 90))
        for k in range(m + 1):
            t = k / m; e = max(.02, math.sin(math.pi * t)) ** .35; x = x0 + (x1 - x0) * t; ring = []
            for j in range(28):
                a = 2 * math.pi * j / 28; th.append(max(math.sin(a), 0) * e * min(1, 5 * t, 5 * (1 - t))); q = 1 + .75 * mnoise.noise(Vector((x * 11, math.cos(a) * 1.1 + sd, math.sin(a) * 1.1))) + .35 * mnoise.noise(Vector((x * 33, math.cos(a) * 3, sd))) + .30 * mnoise.noise(Vector((x * 90, math.cos(a) * 8, sd))); ring.append((x, y + w * e * q * math.cos(a), z + h * e * q * max(math.sin(a), -.3)))
            rs.append(ring)
        o = loft('Snow', rs, SNOW, 0); at = o.data.attributes.new('thick', 'FLOAT', 'POINT'); at.data.foreach_set('value', th)
    for a in ((-.96, -.50, .074, .704, .022, .024, 1), (-.92, -.62, -.075, .702, .020, .020, 2), (-.38, .02, .035, .706, .020, .030, 4), (.10, .40, -.135, .700, .016, .022, 9), (.27, .71, .285, .484, .040, .013, 10), (-1.0, -.45, .150, .243, .022, .012, 7), (-.30, .25, .150, .243, .018, .011, 8), (-.95, -.30, -.150, .243, .020, .012, 11), (.05, .40, -.235, .568, .018, .010, 12), (4.02, 4.30, .0, .650, .040, .016, 13)): snowbank(*a)
    def scratch(x, z, l, ang, side=-1, w=.0016, bend=.0):
        a = math.radians(ang); d = Vector((math.cos(a), math.sin(a))); p = Vector((-d.y, d.x)); up_, dn = [], []
        for k in range(9):
            t = k / 8; c = Vector((x, z)) + d * l * (t - .5) + p * bend * l * (1 - (2 * t - 1) ** 2); h = p * w * math.sin(math.pi * min(1, t * 1.25 if t < .8 else 1)) if t < .8 else p * w * (1 - t) / .2 * .7
            up_.append(tuple(c + h)); dn.append(tuple(c - h))
        plate('Scratch', up_ + dn[::-1], .1853 * side, .1800 * side, STEEL, 0)
    for q in ((-.98, .37, .20, 9, .08), (-.93, .345, .11, -14, .0), (-.86, .355, .05, 22, .0), (-.78, .475, .16, -6, -.06), (-.70, .355, .30, 4, .04), (-.62, .335, .08, -21, .0), (-.47, .345, .13, 17, .05), (.05, .578, .10, -9, .0), (.30, .575, .06, 13, .0), (.12, .572, .04, 24, .0), (.30, .232, .12, 7, .0), (.50, .240, .05, -18, .0)): scratch(q[0], q[1], q[2], q[3], bend=q[4], w=random.uniform(.0009, .0019))
    for q in ((-.55, .40, .24, -8, .05), (-.80, .36, .09, 16, .0), (-.10, .30, .15, 11, .0), (.60, .57, .10, -13, .0)): scratch(q[0], q[1], q[2], q[3], 1, bend=q[4], w=.0013)
    # Panel seam and stamped serial plate on the plain right side
    plate('PanelSeam', [(.72, .27), (.72, .56), (.728, .56), (.728, .27)], -.1835, -.150, BLACK, 0); plate('PanelSeam2', [(.728, .46), (1.36, .44), (1.36, .448), (.728, .468)], -.1800, -.140, BLACK, 0)
    plate('SerialPlate', [(.84, .335), (.84, .405), (1.10, .40), (1.10, .335)], -.1785, -.150, metal('PlateSteel', (.26, .26, .255), .42, wearamt=.4), .003); text('KR4-0817 SKARN', (.86, -.1790, .358), .029, BLACK, -1)
    # ---- gas canister on the left ----
    by, bz = .300, .40
    tube('Bottle', (.12, by, bz), (.86, by, bz), .092, FRAME, 40, bevel=.038); tube('BottleNeck', (.85, by, bz), (.96, by, bz), .036, STEEL, 20); tube('BottleValve', (.94, by, bz), (1.02, by, bz), .052, BRASS, 7, bevel=.008)
    for x in (.24, .74): tube('BottleStrap', (x - .028, by, bz), (x + .028, by, bz), .099, STEEL, 40, bevel=.005); plate('StrapArm', [(x - .028, .34), (x - .028, .46), (x + .028, .46), (x + .028, .34)], .16, .23, PAINT, .006)
    plate('GlassFrame', [(.34, .368), (.34, .432), (.64, .432), (.64, .368)], .37, .398, PAINT, .006); lvl = .26 * (1 - .35 * HEAT); plate('GasGlow', [(.36, .384), (.36, .416), (.36 + lvl, .416), (.36 + lvl, .384)], .38, .4005, G_GAS, .003)
    wire('GasLine', [(1.0, by, bz), (1.16, .305, bz), (1.30, .27, .34), (1.36, .14, .27), (1.46, .03, .262)], .016, STEEL)
    # ---- carved wooden grip ----
    rings = []; m = 46; n = 40
    for k in range(m + 1):
        t = k / m; cx = -.70 - .27 * t; cz = .06 - .82 * t; wx = .175 - .035 * math.sin(t * math.pi) + .045 * max(0, t - .8) * 5; wy = .092 + .034 * math.sin(min(1, t * 1.25) * math.pi) + .026 * max(0, t - .82) * 5; ring = []
        for j in range(n):
            a = 2 * math.pi * j / n; ca, sa = math.cos(a), math.sin(a); e = .72
            gx = wx * math.copysign(abs(ca) ** e, ca); gy = wy * math.copysign(abs(sa) ** .85, sa); d = 0
            if ca > .1 and .10 < t < .72: d -= .020 * (.5 - .5 * math.cos((t - .10) / .62 * 6 * math.pi)) * min(1, ca * 1.6)     # finger shapes
            if abs(sa) > .75 and .26 < t < .74:
                q = ((t * 11 + ca * .9) % 1); d -= .015 * max(0, 1 - abs(q - .5) / .16)                                             # carved grooves
            s = 1 + d / max(math.hypot(gx, gy), .01); ring.append((cx + gx * s + .05 * ca * (1 - t) ** 4, gy * s, cz - .27 * gx * s * (1 - t * .5)))
        rings.append(ring)
    g = loft('Grip', rings, WOOD, 0); sm = g.modifiers.new('sub', 'SUBSURF'); sm.levels = 0; sm.render_levels = 1
    for px, pz in ((-.80, -.06), (-.93, -.56)):
        for k in (1, -1): tube('GripWasher', (px, .06 * k, pz), (px, .119 * k, pz), .034, STEEL, 28, bevel=.006); screw(px, .117 * k, pz, .022, STEEL, BLACK)
    loft('GripHeel', [[(-.985 + a * (.215 + d) * math.cos(j * math.pi / 14), (.128 + d) * math.sin(j * math.pi / 14), z - .06 * math.cos(j * math.pi / 14)) for j in range(28)] for z, d, a in ((-.745, 0, 1), (-.80, .008, 1), (-.83, -.02, 1))], STEEL, .006)
    wire('TriggerGuard', [(-.50, 0, .05), (-.52, 0, -.12), (-.42, 0, -.215), (-.18, 0, -.215), (-.02, 0, -.12), (.03, 0, .05)], .019, STEEL)
    plate('Trigger', [(-.32, .05), (-.23, .05), (-.245, -.03), (-.20, -.125), (-.245, -.135), (-.31, -.04)], -.022, .022, STEEL, .006)
    # ---- power cell ----
    plate('CellWell', [(.17, .06), (.62, .06), (.63, -.06), (.18, -.06)], -.115, .115, PAINT, .014); cell = plate('PowerCell', [(.22, .0), (.58, .0), (.64, -.33), (.27, -.33)], -.092, .092, FRAME, .018)
    for i in range(3): both('CellRib', [(.305 + i * .092, -.09), (.345 + i * .092, -.30), (.372 + i * .092, -.30), (.332 + i * .092, -.09)], .085, .1025, STEEL if i == 1 else PAINT, .004)
    plate('CellFoot', [(.25, -.32), (.255, -.375), (.655, -.375), (.65, -.32)], -.106, .106, PAINT, .010)
    # ---- stock: one offset spar with a padded crutch, not a frame ----
    def spar(x, z, h, w): return [(x, w * math.copysign(abs(math.sin(a)) ** .7, math.sin(a)), z + h * math.copysign(abs(math.cos(a)) ** .7, math.cos(a))) for a in [2 * math.pi * j / 20 for j in range(20)]]
    loft('StockSpar', [spar(-1.08, .27, .085, .085), spar(-1.30, .235, .070, .062), (spar(-1.75, .16, .058, .048)), spar(-2.25, .08, .062, .048), spar(-2.58, .03, .10, .055), spar(-2.72, .01, .19, .062), spar(-2.80, .0, .25, .066)], PARK, .004)
    plate('ButtPad', [(-2.78, .27), (-2.90, .29), (-2.93, .10), (-2.90, -.10), (-2.93, -.30), (-2.80, -.27)], -.080, .080, WOOD, .03)
    loft('CheekPad', [spar(x, z, h, w) for x, z, h, w in ((-1.58, .205, .055, .060), (-1.64, .20, .085, .078), (-2.14, .12, .085, .078), (-2.20, .105, .055, .060))], WOOD, .012); tube('StockPin', (-1.16, -.11, .27), (-1.16, .11, .27), .036, STEEL, 20)
    for x in (-1.72, -2.06): loft('PadBand', [spar(x + d, .20 + (x + d + 1.64) * .16, .0905, .0835) for d in (-.026, .026)], STEEL, .004); screw(x, .0835, .20 + (x + 1.64) * .16, .016, STEEL, BLACK); screw(x, -.0835, .20 + (x + 1.64) * .16, .016, STEEL, BLACK)
    wire('SlingRing', [(1.20 + .045 * math.cos(t * .5), -.15, .15 + .045 * math.sin(t * .5)) for t in range(14)], .010, STEEL, False)
    # ---- recessed needle gauge on the back ----
    gx = -1.25; O = Vector((0, 0, Z - .02)); R = .150
    # Tilted up toward the player's eye, on a wedge block. Everything below hangs off this pivot.
    tilt = math.radians(40); piv = Vector((gx, 0, O.z)); to = Vector((gx + .03, 0, O.z + .10))
    rot = Vector((piv.x * math.cos(tilt) + piv.z * math.sin(tilt), 0, -piv.x * math.sin(tilt) + piv.z * math.cos(tilt)))
    sub = group('GaugePivot', loc=tuple(to - rot), rot=(0, 40, 0), under=gun)
    G = lambda name, x0, x1, r, mat, **k: tube(name, (gx + x0, 0, O.z), (gx + x1, 0, O.z), r, mat, **k)
    ENAMEL = metal('Enamel', (.62, .56, .43), .5, wearamt=0, metallic=0, scale=9); INK = metal('Ink', (.010, .009, .008), .6, wearamt=0, metallic=0); RED = metal('RedZone', (.42, .012, .008), .5, wearamt=0, metallic=0)
    HOTZ = glow('RedGlow', (1, .03, .008), .04 + 9 * max(0, HEAT - .75)); TIP = glow('NeedleTip', (1, .10, .02), 2.2)
    G('GaugeCup', -.02, .10, R + .026, PAINT, sides=48, bevel=.01); G('GaugeBezel', -.095, -.01, R + .022, BRASS, sides=48, inner=R - .018, bevel=.010); G('GaugeFace', -.03, -.018, R - .010, ENAMEL, sides=48, bevel=0)
    for k in range(40): a = 2 * math.pi * k / 40; d = Vector((0, math.cos(a), math.sin(a))); tube('Knurl', Vector((gx - .070, 0, O.z)) + d * (R + .021), Vector((gx - .025, 0, O.z)) + d * (R + .021), .0065, BRASS, 6, bevel=0)
    face = gx - .0315; ang = lambda v: math.radians(222 - 264 * v); D = lambda v: Vector((0, -math.cos(ang(v)), math.sin(ang(v)))) if False else Vector((0, -math.cos(ang(v)), math.sin(ang(v)))); P = lambda v, r: Vector((face, 0, O.z)) + D(v) * r
    for k in range(41): v = k / 40; wire('Tick', [P(v, .122 - (.030 if k % 8 == 0 else .018 if k % 4 == 0 else .010)), P(v, .122)], .0034 if k % 8 == 0 else .0015, INK, False)
    wire('RedArc', [P(.78 + .22 * k / 16, .122) for k in range(17)], .0095, RED, False); wire('RedArcGlow', [P(.78 + .22 * k / 16, .122) + Vector((-.006, 0, 0)) for k in range(17)], .0060, HOTZ, False)
    for v, glyph in ((0, ((0, 0, 0, 1), (0, 1, 1, .5))), (.4, ((0, .5, .5, 1), (.5, 1, 1, .5), (.5, 1, .5, 0), (.15, 0, .85, 0))), (.8, ((0, 0, 1, 1), (0, 1, 1, 0), (0, .5, 1, .5)))):   # our own number marks
        c = P(v, .078)
        for ax, az, bx2, bz2 in glyph: wire('Glyph', [c + Vector((0, -(ax - .5) * .020, (az - .5) * .024)), c + Vector((0, -(bx2 - .5) * .020, (bz2 - .5) * .024))], .0027, INK, False)
    v = min(1, .04 + .93 * HEAT); lift = Vector((-.012, 0, 0)); a0, a1 = P(v, -.034) + lift, P(v, .070) + lift
    tube('DialNeedle', a0, a1, .0080, INK, 8, r1=.0050, bevel=0); tube('DialNeedleTip', a1, P(v, .112) + lift, .0050, TIP, 8, r1=.0016, bevel=0); tube('DialNeedleWeight', P(v, -.040) + lift + Vector((.003, 0, 0)), P(v, -.040) + lift - Vector((.003, 0, 0)), .0095, INK, 16, bevel=0); G('DialPin', -.052, -.03, .0105, BRASS, sides=20, bevel=.002)
    GL = N('GaugeGlass'); fr = GL.math('MULTIPLY', GL.ramp(GL.math('SQRT', GL.math('ADD', GL.math('POWER', GL.math('ABSOLUTE', GL.xyz(GL.co)[1]), 2), GL.math('POWER', GL.math('ABSOLUTE', GL.math('SUBTRACT', GL.xyz(GL.co)[2], O.z)), 2))), .121, .139), GL.ramp(GL.noise(16, 9, rough=.75), .42, .62))
    tr = GL.n.new('ShaderNodeBsdfTransparent'); gs = GL.n.new('ShaderNodeBsdfGlossy'); gs.inputs['Roughness'].default_value = .05; lw = GL.n.new('ShaderNodeFresnel'); lw.inputs[0].default_value = 1.45; m1 = GL.n.new('ShaderNodeMixShader'); GL.l.new(lw.outputs[0], m1.inputs[0]); GL.l.new(tr.outputs[0], m1.inputs[1]); GL.l.new(gs.outputs[0], m1.inputs[2])
    df = GL.n.new('ShaderNodeBsdfDiffuse'); df.inputs[0].default_value = (.75, .82, .9, 1); m2 = GL.n.new('ShaderNodeMixShader'); GL.l.new(GL.math('MULTIPLY', fr, .75), m2.inputs[0]); GL.l.new(m1.outputs[0], m2.inputs[1]); GL.l.new(df.outputs[0], m2.inputs[2]); GL.l.new(m2.outputs[0], GL.out.inputs[0])
    dome = [[(gx - .070 - .020 * (1 - (q / 8) ** 2), .137 * q / 8 * math.cos(2 * math.pi * j / 48), O.z + .137 * q / 8 * math.sin(2 * math.pi * j / 48)) for j in range(48)] for q in range(1, 9)]
    add('GaugeGlass', [p for ring in dome for p in ring], [(q * 48 + j, q * 48 + (j + 1) % 48, (q + 1) * 48 + (j + 1) % 48, (q + 1) * 48 + j) for q in range(7) for j in range(48)], GL.m, 0)
    L = bpy.data.lights.new('GaugeBulb', 'POINT'); L.energy = .085; L.color = (1, .62, .28); L.shadow_soft_size = .02
    for k in range(5): a = 2 * math.pi * k / 5; o = bpy.data.objects.new('GaugeBulb', L); o.location = (gx - .064, .10 * math.cos(a), O.z + .10 * math.sin(a)); kit.scene.collection.objects.link(o); o.parent = sub
    kit.parent = gun
    for k in (1, -1): screw(-1.19, .158 * k, .52, .017, STEEL, BLACK)

    if fire:
        x0 = 4.50; F1, F2, F3 = plume_material('PlumeCore', (1, .78, .45), 12 * fire, .55), plume_material('PlumeMid', (1, .30, .02), 5 * fire, .95), plume_material('PlumeOut', (1, .14, .008), 1.8 * fire, 1.15)
        FS = plume_material('PlumeStreak', (1, .22, .015), 4 * fire, .42)
        def plume(name, d, length, r, mat, start=None):
            d = Vector(d).normalized(); q = d.to_track_quat('X', 'Z'); s = Vector(start or (x0, 0, Z)); rs = []
            for k in range(26):
                t = k / 25; w = r * (math.sin(min(1, t * 1.9 + .12) * math.pi / 2) * (1 - t) ** .8 + .01); ring = []
                for j in range(28):
                    a = 2 * math.pi * j / 28; wb = 1 + .55 * mnoise.noise(Vector((t * 5 + r * 9, math.cos(a) * 1.4, math.sin(a) * 1.4 + d.y * 3))); ring.append(tuple(s + q @ Vector((t * length, w * wb * math.cos(a), w * wb * math.sin(a)))))
                rs.append(ring)
            loft(name, rs, mat, 0)['ghost'] = 1
        plume('FlashCore', (1, 0, 0), .74, .112, F1); plume('FlashMid', (1, .02, .03), 1.0, .17, F2); plume('FlashOut', (1, -.03, .05), 1.25, .30, F3)
        for k in range(7): a = random.uniform(0, 6.28); s = random.uniform(.25, .7); plume('FlashStreak', (1, s * math.cos(a), s * math.sin(a)), random.uniform(.4, .9), random.uniform(.04, .11), FS)
        SP = glow('PortWall', (1, .22, .015), 2.6 * fire)
        SJ = glow('PortJet', (1, .30, .04), 7 * fire)
        for k in (1, -1):
            for i in range(3): plume('PortJet', (.35, k, .15), random.uniform(.26, .42), .020, FS, (4.05 + i * .115, .125 * k, .505)); q = 4.02 + i * .115; plate('PortGlow', [(q, .435), (q + .030, .575), (q + .080, .575), (q + .050, .435)], .054 * k, .058 * k, SP, 0)
        for k in range(26):
            d = Vector((random.uniform(.5, 1), random.uniform(-.5, .5), random.uniform(-.4, .5))).normalized(); s = Vector((x0, 0, Z)) + d * random.uniform(.3, 1.6); l = random.uniform(.02, .09); tube('Spark', s, s + d * l, .0045, SJ, 5, r1=.001, bevel=0)
    return gun

SKY = (.014, .018, .024)
def studio(heat, neutral=False, floor=-.95):
    """Cold overcast light from a big soft sky, a crisp rim behind, no visible horizon (haze hides it)."""
    c = (.8, 0, .35); s = 500
    area((1.5, -5.5, 8), c, 13, 2000 if not neutral else 2600, (.80, .89, 1), 6); area((1, 7, 4.5), c, 11, 1700, (.62, .78, 1), 1.0); area((-7, -4, 1.2), c, 4, 170, (1, .68, .40) if not neutral else (1, 1, 1), 1.4)
    area((1, -10, -.2), c, 12, 300 if not neutral else 700, (.86, .93, 1), 2); area((1, 8, 7), c, 12, 260, (.8, .9, 1), 6); world(SKY if not neutral else (.16, .16, .16))
    me = bpy.data.meshes.new('Floor'); me.from_pydata([(-s, -s, floor), (s, -s, floor), (s, s, floor), (-s, s, floor)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('Floor', me); kit.scene.collection.objects.link(o)
    me.materials.append(metal('FloorM', (.022, .023, .025), .6, wearamt=0, scale=.8, metallic=0))

VIEWS = {   # where the camera stands, what it looks at, lens, f-stop
    'hero': ((5.8, -10.6, 2.9), (.72, 0, .22), 50, 7), 'side': ((.8, -14, .55), (.8, 0, .28), 56, 18), 'left': ((-3.2, 11.6, 2.8), (.70, 0, .22), 52, 8), 'neutral': ((.8, -14, .55), (.8, 0, .28), 56, 18),
    'close': ((4.1, -2.9, 1.5), (2.3, 0, .44), 46, 3.2), 'fire': ((7.6, -9.4, 1.9), (2.3, 0, .35), 44, 7), 'dial': ((-2.35, .36, 1.42), (-1.16, .0, .60), 50, 4), 'grip': ((-2.0, -3.6, .4), (-.55, 0, .0), 48, 4),
    'fps': ((-2.75, .78, 1.52), (5, .95, -.75), 25, 11),
}

def scene(view, heat=0, fire=0):
    build(heat, fire, rot=(0, 0, 4 if view == 'fps' else 0)); studio(heat, view == 'neutral')
    for o in kit.scene.objects:
        if o.type == 'LIGHT': o.visible_camera = False
    if heat > .3:
        for p, e in (((2.5, .42, .80), 5), ((1.45, .16, .84), 2.2), ((1.3, .40, .55), 1.6)): point(p, e * heat ** 2, (1, .30, .05), .12)
    if fire: point((4.95, -.12, .62), 170 * fire, (1, .40, .10), .12); point((4.2, 0, .95), 30 * fire, (1, .45, .14), .08)
    kit.scene.cycles.transparent_max_bounces = 64   # layered flames go black without this
    loc, tgt, lens, f = VIEWS[view]; camera(loc, tgt, lens, f)
    if view == 'left': return {'fog': (SKY, 11.5, 2.2)}
    return {'fog': (SKY, 14.5 if view not in ('close', 'dial', 'grip') else 6, 6)} if view != 'neutral' else {}

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '../models'
    os.makedirs(out, exist_ok=True); kit.reset(); build()
    kit.export(out + '/blaster.glb', {'SM_Blaster_Fins': lambda n: n.startswith(('BarrelHeat', 'Fin')), 'SM_Blaster_Needle': lambda n: n.startswith('DialNeedle'), 'SM_Blaster': lambda n: True}, blend=out + '/blaster.blend')
