# Things people left on Skarn: the bored-out mining station "Deepcut 9" and the wreck of the ore hauler. All original designs, all built from code.
import math, random
import numpy as np
from mathutils import Vector
import kit
from kit import plate, tube, wire, add, group
from snowkit import painted, emitter, mesh, wisps, wisp_mat, noise, fbm, scatter, rock_mat

# kit's lights ignore the group being built, so hang them off it here.
def area(*a, **k): o = kit.area(*a, **k); o.parent = kit.parent; o.visible_camera = False; return o
def point(*a, **k): o = kit.point(*a, **k); o.parent = kit.parent; o.visible_camera = False; return o

M = {}
def mats():
    M.clear(); M.update(
        IRON=painted('Iron', (.060, .064, .070), .55, .55, .5, .5), OCHRE=painted('Ochre', (.34, .155, .028), .55, .55, .1, .5), DARK=painted('DarkIron', (.022, .024, .028), .35, .6, .4, .45),
        GREY=painted('Grey', (.17, .185, .20), .6, .6, .15, .55), TEAL=painted('Teal', (.035, .115, .125), .6, .55, .1, .55), INNER=painted('Inner', (.10, .085, .07), .5, .6, .2, 0, frost=0),
        CLOTH=painted('Cloth', (.30, .10, .035), .1, .9, 0, .2, wear=(.2, .09, .05)), CABLE=painted('Cable', (.012, .012, .014), 0, .7, 0, .35, frost=.6), WOOD=painted('Bone', (.30, .29, .26), .3, .7, 0, .6),
        LAMP=emitter('Lamp', (1, .52, .19), 34), HOT=emitter('HotStrip', (1, .47, .15), 15), RED=emitter('Beacon', (1, .035, .015), 30), COOL=emitter('Tail', (.55, .80, 1), 7)); return M

def box(name, c, s, mat, bevel=.15, rot=0):
    x, y, z = c; a, b, h = (k / 2 for k in s); ca, sa = math.cos(rot), math.sin(rot)
    V = [(x + u * ca - v * sa, y + u * sa + v * ca, z + w) for w in (-h, h) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))]
    return add(name, V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, bevel, 2)

def ring(name, x0, x1, r0, r1, mat, zc, sides=48, a0=0, a1=360, flat=None, bevel=.3):
    """Arc of a heavy ring around the shaft axis (X). flat = floor height that cuts the bottom."""
    n = sides; full = abs(a1 - a0) >= 360; A = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n if full else n + 1)]; V = []
    for x, r in ((x0, r0), (x0, r1), (x1, r1), (x1, r0)): V += [(x, r * math.cos(a), (zc + r * math.sin(a)) if flat is None else max(zc + r * math.sin(a), flat)) for a in A]
    k = len(A); F = []
    for i in range(k if full else k - 1):
        j = (i + 1) % k
        for q in range(4): w = (q + 1) % 4; F.append((q * k + i, w * k + i, w * k + j, q * k + j))
    if not full: F += [(0, 3 * k, 2 * k, k), (k - 1, 2 * k - 1, 3 * k - 1, 4 * k - 1)]
    return add(name, V, F, mat, bevel, 2)

def slab_yz(name, pts, x0, x1, mat, bevel=.3):
    """Outline in the door plane (y, z), thick along X."""
    ar = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])); pts = pts if ar > 0 else pts[::-1]; n = len(pts)
    return add(name, [(x0, *p) for p in pts] + [(x1, *p) for p in pts], [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, bevel, 2)

def deepcut(loc):
    """A shaft bored by a machine: round throat, three-petal iris door jammed part open, warm works inside. Faces -X, floor at z=0."""
    random.seed(9); g = group('Deepcut', loc); R = 31; zc = 23; I, O, D, GR = M['IRON'], M['OCHRE'], M['DARK'], M['GREY']
    # Throat: stepped collars, thick at the lip
    ring('Lip', -13, -3, R, R + 8, I, zc, 64, bevel=.8); ring('LipBand', -13.6, -12.6, R + 5.2, R + 7.2, O, zc, 64); ring('Collar', -4, 9, R - 1.5, R + 5, D, zc, 64); ring('Track', 2, 10, R - 4, R, I, zc, 64, bevel=.5)
    for i in range(24):       # clamp blocks and studs all round the lip
        a = math.radians(i * 15 + 7.5); c, s = math.cos(a), math.sin(a)
        if zc + (R + 6) * s < -3: continue
        w = 2.0 if i % 3 else 3.4; rr = lambda r, t: (r * c - t * s, zc + r * s + t * c)
        slab_yz('Clamp', [rr(R - .8, -w), rr(R + 9.4, -w * .8), rr(R + 9.4, w * .8), rr(R - .8, w)], -15.2 if i % 3 == 0 else -14.2, -5, O if i % 3 == 0 else I, .45)
        for t in (-.9, .9): p = rr(R + 4, t * w * .5); tube('Stud', (-16.1, *p), (-13, *p), .55, GR, 8, bevel=.1)
    # Iris door: three heavy curved petals, each retracted a bit, the lower right one further (it is jammed)
    for k, (a0, pull) in enumerate(((90, 5.0), (210, 4.0), (330, 11.0))):
        a = math.radians(a0); ox, oz = pull * math.cos(a), pull * math.sin(a); pts = [(0, 0)]
        for i in range(17): b = math.radians(a0 - 60 + 120 * i / 16); pts.append(((R - 1) * math.cos(b), (R - 1) * math.sin(b)))
        def T(r, b, dx=0): return (r * math.cos(b) + ox, zc + r * math.sin(b) + oz)
        slab_yz('Petal', [(p[0] + ox, zc + p[1] + oz) for p in pts], 3.5, 7.5, D, .5)
        for r0, r1, m, x in ((8, 17, I, 2.2), (18.5, 27, GR, 2.6)):      # raised armour plates
            q = [T(r0, a - .80), *[T(r1, a - .86 + 1.72 * i / 10) for i in range(11)], T(r0, a + .80)]; slab_yz('PetalPlate', q, x, 4.2, m, .35)
        for e in (-1, 1):        # toothed seal along each edge, worn ochre
            b = a + e * math.radians(60)
            for j in range(7):
                r = 3 + j * 4; n = Vector((-math.sin(b), math.cos(b))) * -e; c = Vector((math.cos(b), math.sin(b))); o = Vector((ox, zc + oz)); f = lambda r, d: tuple(o + c * r + n * d)
                slab_yz('Tooth', [f(r, -.2), f(r + 2.4, -.2), f(r + 2.0, 2.1), f(r + .4, 2.1)], 2.4, 7.0, O if j % 2 else D, .15)
        p, q = T(R + 1, a), T(12, a); tube('Ram', (1.0, *p), (1.0, *q), 1.5, D, 24, bevel=.2); tube('RamRod', (1.0, *T(20, a)), (1.0, *T(9, a)), .8, GR, 20); tube('RamFoot', (-.2, *T(9, a)), (3, *T(9, a)), 2.3, I, 24, bevel=.3)
    # The works: ribbed tunnel, lit warm, gantry rails, ore carts, a second lit bulkhead far in
    for i in range(9): ring('Rib', 14 + i * 17, 17.5 + i * 17, R - 5, R - 1.5, M['INNER'], zc, 40, bevel=.3)
    ring('Bore', 9, 170, R - 2, R - 1.6, M['INNER'], zc, 40, bevel=0); box('TunnelFloor', (80, 0, -1.2), (180, 50, 2.6), M['INNER'], .2); slab_yz('EndWall', [(R * math.cos(t), zc + R * math.sin(t)) for t in np.linspace(0, 6.28, 25)[:-1]], 165, 168, M['INNER'])
    for i in range(5):
        for k in (-1, 1): box('TunnelLamp', (24 + i * 30, k * 21, zc + 13), (9, .8, 1.2), M['HOT'], .1); 
        point((28 + i * 30, 0, zc + 10), 38000 if i else 20000, (1, .47, .17), 5)
    for y, z, r in ((-22, 30, 1.6), (-23, 26, 1.0), (21.5, 33, 2.0)): tube('TunnelPipe', (10, y, z), (165, y, z), r, D, 16)
    for x, y, s in ((60, -9, 9), (78, -10, 9), (52, 13, 7)): box('Cart', (x, y, s * .55), (s * 1.6, s, s), O, .5)
    # Apron: grated ramp half under snow, bollard lamps
    box('Apron', (-26, 0, -1.6), (42, 50, 2.4), D, .4)
    for y in range(-24, 25, 4): box('ApronRib', (-26, y, -.2), (41, .7, .6), I, .1)
    # Warm spill out of the throat
    a = area((8, 0, zc), (-120, 0, 0), 24, 190000, (1, .50, .20), 24); a.data.spread = math.radians(150)
    for k in (-1, 1): L = area((-44, 30 * k, 34), (4, -6 * k, 24), 5, 5000, (1, .66, .38)); L.data.spread = math.radians(80)      # work lamps on the jammed door
    # Shoulder house: control cabin bolted to the left of the throat, a lit window and a small crew door
    y0 = 47; box('Cabin', (-3, y0 + 7, 11), (20, 26, 24), GR, .8); box('CabinRoof', (-4, y0 + 7, 24), (24, 30, 2), I, .4); box('CabinSkirt', (-3, y0 + 7, 1.5), (21.5, 27.5, 4), O, .4)
    for y in (y0 + 3.5, y0 + 9, y0 + 14.5): box('WinFrame', (-13.2, y, 15.5), (1.2, 5, 5.4), D, .25); box('WinGlow', (-13.7, y, 15.5), (.5, 3.9, 4.2), M['HOT'], .1); box('Mullion', (-14.1, y, 15.5), (.5, .4, 4.4), D, .05)
    box('CrewFrame', (-13.4, y0 - 1.5, 10), (1.6, 11, 22), D, .3); box('CrewDoor', (-14.0, y0 - 1.5, 10), (1.4, 9, 20), O, .4); box('CrewSlit', (-14.9, y0 - 1.5, 15.5), (.4, 5, 1.4), M['HOT'], .1); tube('CrewWheel', (-15.6, y0 - 1.5, 10), (-15.0, y0 - 1.5, 10), 1.5, GR, 24, inner=1.15, bevel=.08)
    # Floodlights on the lip
    for y in (-26, -9, 11, 28):
        z = zc + math.sqrt((R + 8) ** 2 - y * y); tube('FloodArm', (-10, y, z - 1), (-19, y, z + 5), .5, D, 12); tube('FloodCan', (-18, y, z + 6), (-22, y, z + 3.6), 1.6, D, 24, r1=2.6, inner=0); tube('FloodLens', (-22.05, y, z + 3.6), (-22.3, y, z + 3.45), 2.2, M['LAMP'], 24)
        L = area((-23, y, z + 3), (-62, y * 1.5, 0), 4, 5200, (1, .58, .26)); L.data.spread = math.radians(110)
    # Pipework: a bundle that climbs out of the snow, runs along the face, and into the ice
    for i, (r, m) in enumerate(((2.4, I), (1.5, O), (1.5, GR), (.9, D))):
        z = 34 - i * 5.2; x = -8 - i * .8
        tube('PipeRun', (x, -48, z), (x - 2, -150 + i * 9, z - 5), r, m, 24); 
        for j in range(8): y = -52 - j * 12; tube('Flange', (x - .02 * j * 5 * .2 - (abs(y) - 48) * .02, y, z - (abs(y) - 48) * .05), (x - (abs(y) - 48) * .02, y - 1, z - (abs(y) - 48) * .05), r * 1.45, D, 24, bevel=.1)
        tube('PipeDown', (x, -47 - i * 2.4, z + r), (x, -47 - i * 2.4, -6), r, m, 24); tube('Elbow', (x - r * 1.2, -47 - i * 2.4, z), (x + r * 1.2, -47 - i * 2.4, z), r * 1.35, D, 24, bevel=.2)
    for y in (-66, -92, -118): box('PipeBracket', (-7, y, 22), (7, 2.2, 36), D, .3)
    tube('ValveStem', (-11, -58, 30), (-17, -58, 30), .5, GR, 12); tube('ValveWheel', (-17.4, -58, 30), (-16.6, -58, 30), 3.4, O, 32, inner=2.7, bevel=.15)
    for a in range(3): t = math.radians(a * 60); tube('Spoke', (-17, -58 - 3 * math.cos(t), 30 - 3 * math.sin(t)), (-17, -58 + 3 * math.cos(t), 30 + 3 * math.sin(t)), .28, O, 8)
    # Exhaust stacks above, one breathing steam
    for y, h, r in ((-34, 32, 3.2), (-42, 24, 2.3)):
        tube('Stack', (6, y, 40), (6, y, 58 + h), r, I, 32, bevel=.2); tube('StackCap', (6, y, 58 + h), (6, y, 61 + h), r * 1.35, O, 32, inner=r * .9, bevel=.2)
        for z in (62, 72, 82): 
            if z < 56 + h: tube('StackBand', (6, y, z), (6, y, z + 1), r * 1.14, D, 32, bevel=.1)
    # Drill head trophy: the worn cutter that made the shaft, leaning in the snow
    c = Vector((-34, 62, 6)); ax = Vector((-.55, .15, .55)).normalized()
    for i in range(5): tube('Cutter', c + ax * (i * 2.6), c + ax * (i * 2.6 + 2.2), 11 - i * 2.1, I if i % 2 else D, 12, r1=9.6 - i * 2.1, bevel=.4)
    q = ax.to_track_quat('Z', 'Y')
    for i in range(5):
        for j in range(12 - i * 2): t = 2 * math.pi * j / (12 - i * 2) + i * .4; r = 10.6 - i * 2.1; e = Vector((math.cos(t), math.sin(t), 0)); tube('Bit', c + ax * (i * 2.6 + .8) + q @ (e * r), c + ax * (i * 2.6 + 2.4) + q @ (e * (r + 2.0)), .8, GR, 6, r1=.15, bevel=.05)
    kit.parent = None; return g

def mast(x, y, z, h, seed, lean=0, dish=False):
    random.seed(seed); group('Mast', (x, y, z), (lean, lean * .6, random.uniform(0, 90))); w = h * .035 + .8; D, I = M['DARK'], M['IRON']; n = int(h / (w * 1.7))
    C = [(w * math.cos(a), w * math.sin(a)) for a in (0, 2.094, 4.189)]; f = lambda t: 1 - .72 * t
    for a in C: tube('Leg', (*a, -8), (a[0] * f(1), a[1] * f(1), h), .30, I, 8, r1=.18, bevel=0)
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        for k in range(3): a, b = C[k], C[(k + 1) % 3]; tube('Brace', (a[0] * f(t0), a[1] * f(t0), h * t0), (b[0] * f(t1), b[1] * f(t1), h * t1), .13, D, 5, bevel=0); tube('Strut', (a[0] * f(t1), a[1] * f(t1), h * t1), (b[0] * f(t1), b[1] * f(t1), h * t1), .13, D, 5, bevel=0)
    tube('Whip', (0, 0, h), (0, 0, h * 1.28), .16, D, 6, r1=.05, bevel=0); tube('Beacon', (0, 0, h), (0, 0, h + 1.5), .75, M['RED'], 12, bevel=.1)
    for i, z1 in enumerate((h * .93, h * .8, h * .72)): L = h * (.10 + .03 * i); tube('Yagi', (-L, 0, z1), (L, 0, z1), .15, D, 6, bevel=0); [tube('Tine', (-L + 2 * L * j / 6, -1.8, z1), (-L + 2 * L * j / 6, 1.8, z1), .08, D, 5, bevel=0) for j in range(7)]
    if dish: tube('Drum', (0, -w * .4, h * .55), (0, -w * .4 - 3, h * .55), h * .055, M['GREY'], 32, r1=h * .06, bevel=.2)
    for a in range(3): t = a * 2.094 + .5; wire('Guy', [(0, 0, h * .86), (h * .5 * math.cos(t), h * .5 * math.sin(t), -6)], .07, M['CABLE'], False)
    kit.parent = None

def cable(p0, p1, sag, r=.22, flags=0, seed=0, wind=(-.3, -1, 0)):
    """Sagging line hung with torn cloth strips and icicles."""
    p0, p1 = Vector(p0), Vector(p1); rnd = random.Random(seed); at = lambda t: p0.lerp(p1, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
    wire('Line', [tuple(at(i / 18)) for i in range(19)], r, M['CABLE']); w = Vector(wind).normalized(); d = (p1 - p0).normalized(); V, F = [], []
    for i in range(flags):
        c = at((i + .5 + rnd.uniform(-.3, .3)) / flags); L = rnd.uniform(3, 8); wd = rnd.uniform(1.4, 2.4); ph = rnd.uniform(0, 6); b = len(V); n = 14
        for j in range(n + 1):
            t = j / n; q = c + w * L * t * .85 + Vector((0, 0, -L * (.18 * t + .35 * t * t) + math.sin(ph + t * 7) * .5 * t)) + w.cross(Vector((0, 0, 1))) * math.sin(ph + t * 5) * .8 * t
            for s in (0, .5, 1): V.append(tuple(q + d * (s - .5) * wd * (1 - .25 * t) + Vector((0, 0, -.12 * math.sin(3 * s))) + w * (rnd.uniform(-.1, 1.2) if j == n else 0)))
        F += [(b + j * 3 + k, b + j * 3 + k + 1, b + j * 3 + k + 4, b + j * 3 + k + 3) for j in range(n) for k in range(2)]
    if V: mesh('Cloth', V, F, M['CLOTH'])
    for i in range(int((p1 - p0).length / 3)):
        c = at(rnd.random()); tube('Icicle', c, c - Vector((0, 0, rnd.uniform(.4, 1.6))), .12, M['WOOD'], 5, r1=.02, bevel=0)

def pole(x, y, z, h=26, lamp=True, lean=(0, 0)):
    """Trail marker: tells you where the path is when the wind is up."""
    group('Pole', (x, y, z), (lean[0], lean[1], 0)); tube('PoleBody', (0, 0, -6), (0, 0, h), .55, M['DARK'], 12, r1=.42, bevel=.05)
    for a, m in ((.55, 'OCHRE'), (.62, 'WOOD'), (.69, 'OCHRE')): tube('PoleBand', (0, 0, h * a), (0, 0, h * a + 1.5), .72, M[m], 12, bevel=.05)
    if lamp: tube('PoleLamp', (0, 0, h + .2), (0, 0, h + 2.0), .8, M['LAMP'], 16, bevel=.2); tube('PoleHat', (0, 0, h + 2), (0, 0, h + 2.8), 1.35, M['DARK'], 16, r1=.7, bevel=.1); tube('PoleSeat', (0, 0, h - .4), (0, 0, h + .3), 1.1, M['DARK'], 16, bevel=.1)
    kit.parent = None
    if lamp: point((x, y, z + h - 2.5), 1500, (1, .50, .18), 1.0)

def crate(x, y, z, s, rot, tilt=(0, 0), m='TEAL'):
    group('Crate', (x, y, z), (tilt[0], tilt[1], rot)); a, b, h = s; box('CrateBody', (0, 0, h / 2), s, M[m], .18); D = M['IRON']
    for u in (-1, 1):
        for v in (-1, 1): box('CratePost', (u * a / 2, v * b / 2, h / 2), (.9, .9, h + .5), D, .12)
        box('CrateBand', (u * a * .25, 0, h / 2), (.7, b + .5, h + .4), D, .1); box('CrateLatch', (u * a * .25, -b / 2 - .4, h * .72), (1.1, .6, 1.4), M['OCHRE'], .1)
        for z1 in (0, h): box('CrateRail', (0, u * b / 2, z1), (a, .8, .8), D, .1)
    for j in range(3): box('CrateRibs', (0, -b / 2 - .12, h * (.28 + .22 * j)), (a * .42, .3, .5), D, .06)
    kit.parent = None
def drum(x, y, z, rot=(0, 0, 0), m='OCHRE', r=2.9, h=8.8):
    group('Drum', (x, y, z), rot); tube('DrumBody', (0, 0, 0), (0, 0, h), r, M[m], 40, bevel=.15)
    for t in (.02, .34, .66, .98): tube('DrumHoop', (0, 0, h * t - .2), (0, 0, h * t + .2), r * 1.045, M[m], 40, bevel=.12)
    tube('DrumRim', (0, 0, h - .1), (0, 0, h + .3), r * 1.03, M['DARK'], 40, inner=r * .92, bevel=.06); tube('Bung', (r * .55, 0, h), (r * .55, 0, h + .3), .45, M['DARK'], 12); kit.parent = None

def wreck(loc, rot=(0, 0, 0), scale=1):
    """The hauler "Long Tithe": a keel with ore cells slung round it like a honeycomb, snapped in two, ribs open to the sky."""
    rnd = random.Random(5); G0 = group('Wreck', loc, rot, scale); I, D, O, GR = (painted(n, c, .75, .6, .3, .5, scale=.12, frost=.5) for n, c in (('HullI', (.075, .080, .088)), ('HullD', (.020, .022, .026)), ('HullO', (.27, .115, .024)), ('HullG', (.15, .165, .18))))
    def section(x0, x1, r, under, open_=False, seed=0):
        kit.parent = under; q = random.Random(seed); n = int((x1 - x0) / 17); S = 12
        hexp = lambda a, r: (r * math.cos(a) * 1.18, r * math.sin(a) * .92)
        tube('Keel', (x0, 0, -r * .15), (x1, 0, -r * .15), r * .30, D, 12, bevel=1)
        for i in range(n + 1):
            x = x0 + 17 * i; V = []; F = []
            for rr, xx in ((r, -1.6), (r, 1.6), (r * .88, 1.6), (r * .88, -1.6)): V += [(x + xx, *hexp(math.radians(15 + 30 * k), rr)) for k in range(S)]
            for k in range(S):
                for w in range(4): F.append((w * S + k, w * S + (k + 1) % S, ((w + 1) % 4) * S + (k + 1) % S, ((w + 1) % 4) * S + k))
            add('Frame', V, F, D if i % 4 else O, .3, 2)
            if i == n: break
            for k in range(S):          # skin panels between frames; lost near the break, so the ribs show
                gone = (i / n if open_ else 0) ** 2.0 * 1.15; 
                if q.random() < gone + .05: continue
                a, b = math.radians(15 + 30 * k + 1.2), math.radians(45 + 30 * k - 1.2); out = r * (1.0 + .03 * q.random()); y0, z0 = hexp(a, out); y1, z1 = hexp(b, out); y2, z2 = hexp(a, out - 3); y3, z3 = hexp(b, out - 3)
                X0, X1 = x + 1.2, x + 15.8; m = q.choice((GR, GR, I, I, I, O if q.random() < .5 else D))
                add('Skin', [(X0, y0, z0), (X1, y0, z0), (X1, y1, z1), (X0, y1, z1), (X0, y2, z2), (X1, y2, z2), (X1, y3, z3), (X0, y3, z3)], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, .4, 2)
                if q.random() < .55:
                    ym, zm = (y0 + y1) / 2, (z0 + z1) / 2; k2 = 1.035; L = q.uniform(3, 11); w = q.uniform(.15, .32)
                    c = Vector((x + q.uniform(4, 12), ym * k2, zm * k2)); t = Vector((0, y1 - y0, z1 - z0)) * w; e = Vector((L / 2, 0, 0)); n_ = Vector((0, ym, zm)).normalized() * q.uniform(1, 3.2)
                    vs = [c - e - t - n_, c + e - t - n_, c + e + t - n_, c - e + t - n_, c - e - t + n_, c + e - t + n_, c + e + t + n_, c - e + t + n_]; add('Greeble', [tuple(v) for v in vs], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], q.choice((D, I, GR)), .3, 2)
            for a in (70, 110, 250): y, z = hexp(math.radians(a), r * 1.06); tube('HullPipe', (x, y, z), (x + 17, y, z), 1.1, D, 8, bevel=0)
    aft = group('Aft', (0, 0, 0), (0, 0, 0), 1, G0); section(-330, 30, 62, aft, True, 1)
    for k in range(5):           # five engine throats in a fan, the middle one burst
        a = math.radians(-90 + 72 * k); y, z = 34 * math.cos(a), 30 * math.sin(a); tube('Bell', (-330, y, z), (-382, y, z), 13, D, 32, r1=23, inner=11, bevel=.6)
        for t in (-345, -358, -370): tube('BellHoop', (t, y, z), (t - 3, y, z), 17 + (-345 - t) * .28, I, 32, bevel=.4)
    tube('EnginePlate', (-318, 0, 0), (-334, 0, 0), 66, I, 12, r1=58, bevel=1.5)
    for k in (-1, 1): plate('Radiator', [(-300, 40), (-180, 40), (-215, 150), (-285, 168)], 22 * k, 26 * k, GR, .6); [tube('RadRib', (-296 + i * 14, 24 * k + 3 * k, 50), (-283 + i * 8, 24 * k + 3 * k, 158 - i * 2), 1.6, D, 8, bevel=0) for i in range(8)]
    fore = group('Fore', (150, -34, -16), (13, 9, -17), 1, G0); section(0, 290, 58, fore, False, 2)
    for i in range(7): tube('Nose', (290 + i * 17, 0, -i * 3), (308 + i * 17, 0, -i * 3 - 3), 60 - i * i * .95, (I, GR, D)[i % 3], 12, r1=60 - (i + 1) ** 2 * .95, bevel=1)
    plate('Bridge', [(190, 48), (262, 48), (250, 74), (232, 84), (196, 84)], -20, 20, GR, 1.5); plate('BridgeGlass', [(246, 60), (260, 56), (251, 72), (243, 74)], -17, 17, D, .4)
    tube('BridgeMast', (208, 0, 84), (202, 4, 132), 1.6, D, 8, r1=.5)
    kit.parent = G0
    for i in range(46):          # ribs, cables and plates thrown about the gap
        x = rnd.uniform(20, 170); y = rnd.gauss(0, 65); L = rnd.uniform(8, 46); d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.1, 1.0))).normalized() * L; c = Vector((x, y, -58 + rnd.uniform(-4, 9)))
        if i % 3: tube('Spar', c, c + d, rnd.uniform(.8, 2.4), D if i % 2 else I, 8, bevel=.2)
        else: add('Scrap', [tuple(c + Vector(v)) for v in ((0, 0, 0), (d.x, d.y, d.z), (d.x - d.y * .5, d.y + d.x * .5, d.z * .8), (-d.y * .6, d.x * .5, 2))], [(0, 1, 2, 3)], GR if i % 2 else O, 0)
    for i in range(9): y = -50 + i * 12; wire('TornCable', [(26, y, 30 - abs(y) * .5), (44, y + 4, 12 - abs(y) * .5), (50, y + 1, -20), (56 + i * 3, y - 3, -50)], .8, D)
    kit.parent = None; return G0
