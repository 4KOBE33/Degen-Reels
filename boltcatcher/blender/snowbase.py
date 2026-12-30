# Things people left on Skarn: the bored-out mining station "Deepcut 9" and the wreck of the ore hauler. All original designs, all built from code.
import math, random
import bpy
import numpy as np
from mathutils import Vector
import kit
from kit import plate, tube, wire, add, group
from snowkit import snow_plain, fabric, painted, emitter, mesh, grid, noise, smooth, fbm

# kit's lights ignore the group being built, so hang them off it here.
def area(*a, **k): o = kit.area(*a, **k); o.parent = kit.parent; o.visible_camera = False; return o
def point(*a, **k): o = kit.point(*a, **k); o.parent = kit.parent; o.visible_camera = False; return o

M = {}
def mats():
    M.clear(); M.update(CAP=snow_plain(), RUST=fabric('CoatRust', (.33, .105, .035)), PINE=fabric('CoatPine', (.05, .135, .125)), UMBER=fabric('CoatUmber', (.27, .17, .065)), TROUSER=fabric('Trouser', (.075, .072, .078), 0), LEATHER=fabric('BootHide', (.085, .052, .034), 0), GLOVE=fabric('Mitten', (.11, .068, .040), 0), SCARF=fabric('Scarf', (.30, .27, .22), .3), CANVAS=fabric('Canvas', (.16, .145, .105), .8), FUR=fabric('Ruff', (.34, .29, .24), .8), VOID=emitter('Void', (.004, .004, .005), 1), GOGGLE=painted('Goggle', (.05, .03, .01), 0, .12, 1, 0, frost=0),
        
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

# The mouth of Deepcut 9: six uneven sides, leaning with the ice that has been pushing on it for years. (y, z) in the door plane.
MOUTH = [(-27, -3), (-34, 19), (-20, 46), (15, 53), (32, 28), (26, -3)]; HEART = (1.5, 25)
def grow(k, dz=0): return [(HEART[0] + (y - HEART[0]) * k, (HEART[1] + (z - HEART[1]) * k + dz) if z > 0 else -4) for y, z in MOUTH]
def inside(y, z, k=1.0):
    """Mask: is (y, z) within the mouth grown by k?"""
    P = grow(k); ok = np.ones(np.shape(y), bool)
    for (y0, z0), (y1, z1) in zip(P, P[1:] + P[:1]): ok &= ((y1 - y0) * (z - z0) - (z1 - z0) * (y - y0)) <= 0
    return ok
def frame6(name, x0, x1, k0, k1, mat, bevel=.4):
    """A six-sided portal frame between two sizes of the mouth, open at the floor, one welded beam per side."""
    A, B = grow(k0), grow(k1)
    for i in range(5): slab_yz(name, [A[i], B[i], B[i + 1], A[i + 1]], x0, x1, mat, bevel)

def rail(pts, h=10, mat='OCHRE'):
    """Handrail through floor points, with posts and a knee bar."""
    P = [Vector(p) for p in pts]; up = Vector((0, 0, h)); wire('Rail', [tuple(p + up) for p in P], .32, M[mat], False); wire('KneeRail', [tuple(p + up * .55) for p in P], .22, M[mat], False)
    for a, b in zip(P, P[1:]):
        n = max(1, round((b - a).length / 9))
        for i in range(n + 1): p = a.lerp(b, i / n); tube('RailPost', p - Vector((0, 0, 3)), p + up, .30, M[mat], 8, bevel=0)
def ladder(p0, p1, side=(0, 1, 0), w=4.2, hoops=True):
    p0, p1, s = Vector(p0), Vector(p1), Vector(side) * w / 2; n = int((p1 - p0).length / 3)
    for k in (-1, 1): tube('LadderRail', p0 + s * k, p1 + s * k, .30, M['OCHRE'], 8, bevel=0)
    for i in range(1, n): p = p0.lerp(p1, i / n); tube('Rung', p - s, p + s, .22, M['GREY'], 6, bevel=0)
    if hoops:
        for i in range(8, n, 4): p = p0.lerp(p1, i / n); wire('Hoop', [tuple(p + s * math.cos(a) * 1.25 + Vector((-4.6 * math.sin(a), 0, 0))) for a in np.linspace(0, math.pi, 9)], .16, M['OCHRE'], False)

def deepcut(loc):
    """The station mouth: a leaning six-sided steel portal gripped by five mismatched ice anchors, three sliding leaves jammed part open. Faces -X, floor z=0."""
    random.seed(9); g = group('Deepcut', loc); zc = 25; I, O, D, GR = M['IRON'], M['OCHRE'], M['DARK'], M['GREY']
    frame6('Portal', -11, 8, 1.0, 1.20, I, .9); frame6('PortalFace', -13, -10, 1.045, 1.11, D); frame6('PortalInner', -4, 9, .93, 1.01, D, .5)
    A, B = grow(1.115), grow(1.165)
    for i in (1, 2, 4): slab_yz('PaintEdge', [tuple(np.add(A[i], np.subtract(A[i + 1], A[i]) * u)) for u in (.12, .80)] + [tuple(np.add(B[i], np.subtract(B[i + 1], B[i]) * u)) for u in (.80, .12)], -11.7, -10.8, O, .15)
    for i in range(5):       # welded gussets and a few big nuts along each beam, spaced by eye
        P, Q = np.array(grow(1.08)[i]), np.array(grow(1.08)[i + 1]); L = np.linalg.norm(Q - P); s = 3 + random.uniform(0, 2)
        while s < L - 3: p = P + (Q - P) * s / L; tube('Nut', (-14.0, *p), (-12.8, *p), .75, GR, 6, bevel=.1); s += random.uniform(5, 11)
    # Five anchors, no two alike: a jaw over the beam, a thick arm, and spikes driven into the glacier
    for ang, r0, L, w, m in ((158, 32, 30, 9.5, O), (116, 27, 21, 6.0, I), (63, 27, 27, 7.5, O), (17, 31, 17, 10.5, I), (196, 33, 14, 7.0, GR)):
        a = math.radians(ang); d = np.array((math.cos(a), math.sin(a))); n = np.array((-d[1], d[0])); c = np.array(HEART); f = lambda r, t: tuple(c + d * r + n * t)
        # find where the beam is in this direction
        r = next(q for q in np.arange(10, 80, .5) if not inside(*(c + d * q), 1.0)); slab_yz('Jaw', [f(r - 1.5, -w * .62), f(r + 5, -w * .70), f(r + 10, -w * .42), f(r + 10, w * .42), f(r + 5, w * .70), f(r - 1.5, w * .62)], -18.5, -9, m, .8)
        slab_yz('JawCap', [f(r + .5, -w * .36), f(r + 7.5, -w * .36), f(r + 7.5, w * .36), f(r + .5, w * .36)], -20, -18, D, .4); slab_yz('Arm', [f(r + 7, -w * .30), f(r + L, -w * .20), f(r + L, w * .20), f(r + 7, w * .30)], -15.5, -5, I if m is not I else O, .6)
        q = f(r + L, 0); tube('Shoe', (-16, *q), (6, *q), w * .42, D, 8, bevel=.4)
        for t in (-1, 1): q = f(r + L - 1, t * w * .55); tube('Spike', (-19 + t, *q), (9, *q), .9, GR, 10, bevel=.1); tube('SpikeHead', (-20 + t, *q), (-18.4 + t, *q), 1.6, GR, 6, bevel=.2)
        for t in (-1, 1): tube('JawPin', (-20.8, *f(r + 4, t * w * .2)), (-19.6, *f(r + 4, t * w * .2)), 1.0, GR, 6, bevel=.15)
    # Three sliding leaves. They meet at the heart of the door; the light between them is the seam. The left one is jammed furthest open.
    P = MOUTH; H = np.array(HEART); hit = lambda ang: next(tuple(H + q * np.array((math.cos(math.radians(ang)), math.sin(math.radians(ang))))) for q in np.arange(5, 90, .25) if not inside(H[0] + q * math.cos(math.radians(ang)), H[1] + q * math.sin(math.radians(ang)), 1.0))
    s1, s2, s3 = hit(38), hit(150), hit(268)
    for pts, (dy, dz), m, m2 in (([s1, P[3], P[2], s2], (.5, 4.5), D, GR), ([s2, P[1], P[0], s3], (-4.0, -1.0), D, GR), ([s3, P[5], P[4], s1], (9.0, -.5), D, I)):
        T = lambda p, k=1.0, o=None: tuple(np.array((dy, dz)) + (np.array(p) - o) * k + o) if o is not None else (p[0] + dy, p[1] + dz)
        full = [HEART] + pts; mid = np.mean(np.array(full), 0); slab_yz('Leaf', [T(p) for p in full], 3, 7.5, m, .5); slab_yz('LeafPlate', [T(p, .80, mid) for p in full], 1.8, 3.6, m2, .5); slab_yz('LeafPlate2', [T(p, .46, mid) for p in full], .9, 2.4, m, .4)
        for p in (pts[0], pts[-1]):      # stepped rubbing strips along the seam, worn paint
            p, h = np.array(p), H; e = (p - h) / np.linalg.norm(p - h); nn = np.array((-e[1], e[0])); nn = nn if np.dot(nn, mid - h) > 0 else -nn; L = np.linalg.norm(p - h)
            for u0, u1, wd in ((1.5, L * .38, 1.7), (L * .42, L * .66, 2.3), (L * .70, L - 2, 1.5)): slab_yz('Strip', [T(h + e * u0 + nn * .1), T(h + e * u1 + nn * .1), T(h + e * u1 + nn * wd), T(h + e * u0 + nn * wd)], 1.6, 3.4, O, .15)
        c = mid + (dy, dz); o = c + (mid - H) / np.linalg.norm(mid - H) * 13; tube('Ram', (-.2, *c), (-.2, *o), 1.3, D, 20, bevel=.2); tube('RamFoot', (-1.6, *c), (2, *c), 2.0, I, 6, bevel=.3)
    # The works: six-sided ribs, lit warm, ore carts, a bulkhead far in
    for i in range(9): x = 14 + i * 17; a_, b_ = grow(.86), grow(.965); [slab_yz('Rib', [a_[j], b_[j], b_[j + 1], a_[j + 1]], x, x + 3.5, M['INNER'], .3) for j in range(5)]
    a_, b_ = grow(.965), grow(.985); [slab_yz('Bore', [a_[j], b_[j], b_[j + 1], a_[j + 1]], 9, 170, M['INNER'], 0) for j in range(5)]
    box('TunnelFloor', (80, 0, -1.2), (180, 56, 2.6), M['INNER'], .2); slab_yz('EndWall', grow(1.0), 165, 168, M['INNER'])
    for i in range(5):
        for k in (-1, 1): box('TunnelLamp', (24 + i * 30, k * 19, zc + 13), (9, .8, 1.2), M['HOT'], .1)
        point((28 + i * 30, 0, zc + 10), 38000 if i else 20000, (1, .47, .17), 5)
    for y, z, r in ((-22, 30, 1.6), (-23, 26, 1.0), (21.5, 33, 2.0)): tube('TunnelPipe', (10, y, z), (165, y, z), r, D, 16)
    for x, y, s in ((60, -9, 9), (78, -10, 9), (52, 13, 7)): box('Cart', (x, y, s * .55), (s * 1.6, s, s), O, .5)
    # A man-sized hatch in the right leaf's side beam, with its own step, rail and lamp
    slab_yz('HatchFrame', [(-46.5, -1), (-46.5, 19.5), (-44, 22), (-38, 22), (-36, 19.5), (-36, -1)], -14.5, -4, D, .4); slab_yz('Hatch', [(-45, 1), (-45, 18.6), (-43.5, 20.2), (-38.7, 20.2), (-37.4, 18.6), (-37.4, 1)], -15.4, -13, O, .4); box('HatchSlit', (-15.6, -41.2, 15.4), (.4, 4, 1.2), M['HOT'], .1); tube('HatchBar', (-16.2, -44, 9.6), (-16.2, -39, 10.6), .4, GR, 10)
    box('HatchStep', (-20, -41, -.4), (11, 12, 1.6), D, .3); rail([(-25, -35.4, 0), (-15.5, -35.4, 0)]); tube('HatchLamp', (-15, -41.2, 24), (-18, -41.2, 23.4), 1.0, M['LAMP'], 16)
    rail([(-14, 40, 0), (-30, 38, 0), (-44, 36, -1)])
    ladder((-15.5, 77.5, -2), (-15.5, 77.5, 26)); rail([(-15, 41, 25), (-15, 67, 25)], 9)
    ladder((2.2, -34, 40), (2.2, -34, 88), hoops=False)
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
    for y in (-24, -7, 12, 27):
        z = np.interp(y, [-34, -20, 15, 32], [20, 50, 58, 32]) + 5; tube('FloodArm', (-10, y, z - 1), (-19, y, z + 5), .5, D, 12); tube('FloodCan', (-18, y, z + 6), (-22, y, z + 3.6), 1.6, D, 24, r1=2.6, inner=0); tube('FloodLens', (-22.05, y, z + 3.6), (-22.3, y, z + 3.45), 2.2, M['LAMP'], 24)
        L = area((-23, y, z + 3), (-62, y * 1.5, 0), 4, 5200, (1, .58, .26)); L.data.spread = math.radians(110)
    # Pipework: a bundle that climbs out of the snow, runs along the face, and into the ice
    for i, (r, m) in enumerate(((2.4, I), (1.5, O), (1.5, GR), (.9, D))):
        z = 34 - i * 5.2; x = -8 - i * .8
        tube('PipeRun', (x, -48, z), (x - 2, -150 + i * 9, z - 5), r, m, 24); capline((x, -48, z), (x - 2, -150 + i * 9, z - 5), r, .9, i)
        for j in range(8): y = -52 - j * 12; tube('Flange', (x - .02 * j * 5 * .2 - (abs(y) - 48) * .02, y, z - (abs(y) - 48) * .05), (x - (abs(y) - 48) * .02, y - 1, z - (abs(y) - 48) * .05), r * 1.45, D, 24, bevel=.1)
        tube('PipeDown', (x, -47 - i * 2.4, z + r), (x, -47 - i * 2.4, -6), r, m, 24); tube('Elbow', (x - r * 1.2, -47 - i * 2.4, z), (x + r * 1.2, -47 - i * 2.4, z), r * 1.35, D, 24, bevel=.2)
    for y in (-66, -92, -118): box('PipeBracket', (-7, y, 22), (7, 2.2, 36), D, .3)
    tube('ValveStem', (-11, -58, 30), (-17, -58, 30), .5, GR, 12); tube('ValveWheel', (-17.4, -58, 30), (-16.6, -58, 30), 3.4, O, 32, inner=2.7, bevel=.15)
    for a in range(3): t = math.radians(a * 60); tube('Spoke', (-17, -58 - 3 * math.cos(t), 30 - 3 * math.sin(t)), (-17, -58 + 3 * math.cos(t), 30 + 3 * math.sin(t)), .28, O, 8)
    for y in (-66, -92, -118): c = kit.parent; group('BracketCap', (-7, y, 40), under=c); cap(7, 2.6, .9, 0, 7); kit.parent = c
    c = kit.parent; group('RoofCap', (-4, y0 + 7, 25), under=c); cap(24, 30, 1.5, 0, 12); kit.parent = c
    # Exhaust stacks above, one breathing steam
    for y, h, r in ((-34, 32, 3.2), (-42, 24, 2.3)):
        tube('Stack', (6, y, 40), (6, y, 58 + h), r, I, 32, bevel=.2); tube('StackCap', (6, y, 58 + h), (6, y, 61 + h), r * 1.35, O, 32, inner=r * .9, bevel=.2)
        for z in (62, 72, 82): 
            if z < 56 + h: tube('StackBand', (6, y, z), (6, y, z + 1), r * 1.14, D, 32, bevel=.1)
    # The worn cutter head, dumped in the snow
    c = Vector((-34, 62, 6)); ax = Vector((-.55, .15, .55)).normalized()
    for i in range(5): tube('Cutter', c + ax * (i * 2.6), c + ax * (i * 2.6 + 2.2), 11 - i * 2.1, I if i % 2 else D, 12, r1=9.6 - i * 2.1, bevel=.4)
    q = ax.to_track_quat('Z', 'Y')
    for i in range(5):
        for j in range(12 - i * 2): t = 2 * math.pi * j / (12 - i * 2) + i * .4; r = 10.6 - i * 2.1; e = Vector((math.cos(t), math.sin(t), 0)); tube('Bit', c + ax * (i * 2.6 + .8) + q @ (e * r), c + ax * (i * 2.6 + 2.4) + q @ (e * (r + 2.0)), .8, GR, 6, r1=.15, bevel=.05)
    kit.parent = None; return g

def cap(a, b, h, z, seed=0, mat=None, round_=False):
    """A pillow of settled snow on a flat top a x b, slumping over the edges."""
    n = max(14, int(a * 2.2)); m = max(12, int(b * 2.2)); U, V = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij')
    if round_: U, V = U * np.sqrt(1 - V * V / 2), V * np.sqrt(1 - U * U / 2)
    X, Y = U * a / 2, V * b / 2; wob = fbm(X / 3 + seed * 7, Y / 3, 3, seed); e = (1 - np.hypot(U, V)) if round_ else np.minimum(1 - np.abs(U), 1 - np.abs(V)); e = np.clip(e * (4 + 1.5 * wob), 0, 1)
    Z = z + h * np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1)) * (1 + .55 * wob) - .25; grid('Cap', X * 1.02, Y * 1.02, Z, mat or M['CAP'])
def capline(p0, p1, r, h, seed=0):
    """Snow lying along the top of a pipe or beam, missing in places where it fell off."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length; n = int(L * 1.2) + 2; s = d.cross(Vector((0, 0, 1))).normalized(); T, A = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, 9), indexing='ij'); on = smooth(.36, .50, noise(T * L / 11 + seed * 3.7, T * 0 + .5, seed)) * smooth(0, .02, T) * smooth(1, .98, T); g = r * .95
    Y = A * g * (.55 + .45 * on); Z = np.sqrt(np.maximum(r * r - Y * Y, 0)) - .12 + on * h * np.sqrt(np.clip(1 - A * A, 0, 1)) * (.7 + .8 * noise(T * L / 4, T * 0, seed + 5)); grid('CapLine', p0.x + d.x * T + s.x * Y, p0.y + d.y * T + s.y * Y, p0.z + d.z * T + Z, M['CAP'])

def flesh(name, segs, mat, voxel=.17, melt=5, fold=0, seed=0):
    """Many tapered limbs melted into one skin. segs = (p0, p1, r0, r1[, flatten along x]). fold = depth of cloth creases."""
    V, F = [], []; n = 18
    for q in segs:
        p0, p1, r0, r1 = Vector(q[0]), Vector(q[1]), q[2], q[3]; sx = q[4] if len(q) > 4 else 1; ax = (p1 - p0); L = ax.length or 1e-3; qd = ax.to_track_quat('Z', 'Y'); rings = [(-r0 * math.cos(a), r0 * math.sin(a)) for a in np.linspace(.12, math.pi / 2, 6)] + [(L + r1 * math.sin(a), r1 * math.cos(a)) for a in np.linspace(0, math.pi / 2 - .12, 6)]; b = len(V); c = (p0 + p1) / 2
        for z, rad in rings:
            for j in range(n): v = p0 + qd @ Vector((rad * math.cos(j * 2 * math.pi / n), rad * math.sin(j * 2 * math.pi / n), z)); V.append((c.x + (v.x - c.x) * sx, v.y, v.z))
        k = len(rings); F += [(b + i * n + j, b + i * n + (j + 1) % n, b + (i + 1) * n + (j + 1) % n, b + (i + 1) * n + j) for i in range(k - 1) for j in range(n)] + [tuple(b + j for j in range(n - 1, -1, -1)), tuple(b + (k - 1) * n + j for j in range(n))]
    o = add(name, V, F, mat, 0); m = o.modifiers.new('melt', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel; m.use_smooth_shade = True; s = o.modifiers.new('soft', 'SMOOTH'); s.factor = .5; s.iterations = melt
    bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me
    if not me.materials: me.materials.append(mat)
    if fold:
        c = np.empty(len(me.vertices) * 3, np.float32); nn = c.copy(); me.vertices.foreach_get('co', c); me.vertices.foreach_get('normal', nn); c = c.reshape(-1, 3); nn = nn.reshape(-1, 3); x, y, z = c.T; w = noise(x * .5 + z * .2, y * .5 - z * .25, seed) * 3.2
        crease = np.abs(noise((x + y * .7) * .75 + w, z * .42 + w * .5, seed + 1) - .5) * 2; hang = np.abs(noise(np.arctan2(y, x) * 2.6 + w * .25, z * .10, seed + 2) - .5) * 2; f = crease * smooth(6, 10, z) + hang * smooth(10, 6, z) * 1.3; c = c + nn * ((np.sqrt(f + .02) - .55) * fold)[:, None]; me.vertices.foreach_set('co', c.ravel()); me.update()
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); return o

POSES = {   # hips (x, y, z), feet, knees, hands, elbows, head turn; x is forward, a side is -1 right / +1 left
    'walk': dict(hip=(.1, 0, 8.6), lean=.7, foot=((-2.3, .9), (2.0, 0)), hand=((1.9, 9.4), (-.9, 8.6)), turn=0),
    'stand': dict(hip=(0, .35, 8.8), lean=.25, foot=((.1, 0), (.9, 0)), hand=((1.6, 9.8), (.5, 8.5)), turn=.5),
    'haul': dict(hip=(.5, 0, 8.0), lean=2.0, foot=((-2.7, .5), (1.6, 0)), hand=((-1.5, 9.0), (2.4, 10.4)), turn=-.2)}
def person(x, y, z, rot=0, coat='RUST', pose='walk', seed=0, lamp=False, load=True):
    """A Skarn miner, 1.8 m: quilted storm coat belted at the waist, scarf and deep hood, wrapped trousers, clumsy boots, rope and tool roll."""
    group('Person', (x, y, z), (0, 0, rot)); rnd = random.Random(seed); C, T, B, GL = M[coat], M['TROUSER'], M['LEATHER'], M['GLOVE']; P = POSES[pose]; hx, hy, hz = P['hip']; ln = P['lean']
    legs, boots, wraps = [], [], []
    for k, (fx, fz) in zip((-1, 1), P['foot']):
        h = Vector((hx, hy + k * .85, hz)); f = Vector((fx, k * (1.15 + .15 * rnd.random()), fz + 1.35)); mid = (h + f) / 2; L = (h - f).length; bend = math.sqrt(max(0, 4.05 ** 2 - (L / 2) ** 2)); kn = mid + Vector((bend + .25, k * .15, 0)); legs += [(h, kn, 1.10, .84), (kn, f + Vector((0, 0, .9)), .82, .74)]
        pitch = .55 if fz > .3 else 0; hl = f + Vector((-.35, 0, -.75 + pitch * .5)); to = f + Vector((1.45, k * .18, -.95 - pitch * .9)); boots += [(f + Vector((0, 0, 1.5)), f + Vector((-.05, 0, 0)), .80, .72), (hl, to, .62, .56), (hl + Vector((0, 0, -.12)), to + Vector((0, 0, -.12)), .60, .55)]
        for j in range(3): c = f + Vector((0, 0, .55 + j * .42)); wraps.append([tuple(c + Vector((.80 * math.cos(a), .80 * math.sin(a), .12 * math.sin(a + j)))) for a in np.linspace(0, 2 * math.pi, 12)])
    flesh('Trousers', legs, T, .16, 4, .12, seed); flesh('Boots', boots, B, .10, 2)
    for w in wraps: wire('BootWrap', w, .10, M['DARK'])
    ch = Vector((hx + ln * .75, hy * .4, hz + 4.2)); nk = Vector((hx + ln, hy * .2, hz + 5.9)); hem = 3.4
    body = [((hx - .15, hy, hz - hem + .5), (hx, hy, hz + .2), 1.75, 1.42, .86), ((hx - .5, hy - .75, hz - hem), (hx, hy - .4, hz), 1.12, 1.1), ((hx + .15, hy + .75, hz - hem + .1), (hx, hy + .4, hz), 1.15, 1.1), ((hx, hy, hz + .4), ch, 1.36, 1.55, .84), (ch + Vector((0, -1.15, .5)), ch + Vector((0, 1.15, .5)), 1.02, 1.02), (ch, nk, 1.35, .85)]; mitts = []; hands = []
    for k, (ax_, az_) in zip((-1, 1), P['hand']):
        s = ch + Vector((0, k * 1.55, .75)); h = Vector((ax_ + ln * .4, k * (1.9 + .25 * rnd.random()), az_)); d = h - s; L = d.length; mx = 5.4
        if L > mx: h = s + d * mx / L; L = mx
        el = (s + h) / 2 + Vector((-.95, k * .55, -.35)).normalized() * math.sqrt(max(.05, 2.85 ** 2 - (L / 2) ** 2)); body += [(s, el, .98, .80), (el, h, .80, .66)]; dr = (h - el).normalized(); mitts += [(h - dr * .1, h + dr * .75, .56, .50), (h + dr * .2, h + dr * .7 + Vector((.42, -k * .1, .1)), .26, .22)]; hands.append(h + dr * .8)
    flesh('Coat', body, C, .16, 5, .34, seed + 3); flesh('Mitts', mitts, GL, .10, 2)
    tn = P['turn']; hd = nk + Vector((.45, 0, 1.25)); fw = Vector((math.cos(tn), math.sin(tn), -.12)); flesh('Hood', [(hd - fw * .45, hd + fw * .35, 1.22, 1.12), (hd + Vector((-.3, 0, .5)), hd + fw * .3 + Vector((0, 0, .55)), .80, .85), (nk + Vector((0, 0, -.2)), hd, 1.15, 1.1)], C, .14, 4, .16, seed + 5)
    flesh('Scarf', [(nk + Vector((.75 * math.cos(a), .95 * math.sin(a), .1)), nk + Vector((.75 * math.cos(a + .7), .95 * math.sin(a + .7), .14 * math.sin(a))), .46, .46) for a in np.linspace(0, 5.6, 9)] + [(nk + Vector((-.9, .5, 0)), nk + Vector((-1.9, .9, -1.9)), .36, .22)], M['SCARF'], .12, 3, .14, seed + 7)
    fc = hd + fw * 1.35; qd = fw.to_track_quat('Z', 'Y'); rng = [fc + qd @ Vector((.86 * math.cos(a), .95 * math.sin(a), 0)) for a in np.linspace(0, 2 * math.pi, 20)]; flesh('Ruff', [(p, q, .27 + .08 * rnd.random(), .27) for p, q in zip(rng, rng[1:])], M['FUR'], .09, 1, .16, seed); tube('Face', fc - fw * .55, fc - fw * .25, .82, M['VOID'], 18, bevel=0); e = fc - fw * .16
    for k in (-1, 1): p = e + qd @ Vector((k * .30, .05, 0)); tube('Goggle', p - fw * .1, p + fw * .12, .25, M['GOGGLE'], 14, bevel=.04)
    wire('Belt', [(hx + 1.32 * math.cos(a), hy + 1.55 * math.sin(a), hz + .35) for a in np.linspace(0, 2 * math.pi, 24)], .17, B, False); box('Buckle', (hx + 1.42, hy, hz + .35), (.25, .7, .5), M['GREY'], .05)
    flesh('Pouch', [((hx + .3, hy - 1.75, hz - .35), (hx + .3, hy - 1.75, hz + .1), .50, .46), ((hx - .7, hy + 1.6, hz - .3), (hx - .7, hy + 1.6, hz + .05), .46, .44)], B, .10, 2)
    if load:
        bk = ch + Vector((-1.75, 0, -.3)); flesh('Pack', [(bk + Vector((0, -.75, -1.3)), bk + Vector((0, -.75, 1.0)), .85, .75), (bk + Vector((0, .75, -1.3)), bk + Vector((0, .75, 1.0)), .85, .75)], M['CANVAS'], .14, 3, .16, seed + 9); flesh('Roll', [(bk + Vector((.1, -1.8, 1.85)), bk + Vector((.1, 1.8, 1.95)), .62, .62)], M['SCARF'], .12, 2, .12, seed)
        for k in (-1, 1): wire('Strap', [tuple(bk + Vector((.3, k * .8, 1.1))), tuple(ch + Vector((.2, k * .85, 1.75))), tuple(ch + Vector((1.45, k * .9, .4))), tuple(ch + Vector((.4, k * 1.45, -1.6)))], .15, B)
        wire('Rope', [tuple(bk + Vector((-.95 - .06 * (j % 3), .55 * math.cos(j * .7), -.2 + .75 * math.sin(j * .7)))) for j in range(28)], .09, M['WOOD'])
    if lamp: p = hands[1] + Vector((0, 0, -1.6)); wire('LampBail', [tuple(hands[1]), tuple(hands[1] + Vector((.2, 0, -.5))), tuple(p + Vector((0, 0, 1.1)))], .05, M['GREY']); tube('HandLamp', p, p + Vector((0, 0, 1.0)), .42, M['LAMP'], 14, bevel=.1); tube('HandLampTop', p + Vector((0, 0, 1.0)), p + Vector((0, 0, 1.3)), .52, M['DARK'], 14, r1=.25, bevel=.05); point(tuple(p + Vector((.6, .5, 0))), 160, (1, .5, .18), .5)
    kit.parent = None

def ore_sled(x, y, z, rot):
    """What made the ruts: a low sledge on two steel runners, half loaded."""
    group('Sled', (x, y, z), (0, 2, rot)); D, O = M['DARK'], M['OCHRE']
    for k in (-1, 1): wire('Runner', [(-9, k * 5.5, .1), (-4, k * 5.5, 0), (4, k * 5.5, 0), (8, k * 5.5, .3), (10.4, k * 5.5, 2.0), (10.8, k * 5.5, 3.6)], .42, D); [tube('SledLeg', (q, k * 5.5, 0), (q, k * 5.0, 2.6), .35, D, 8, bevel=0) for q in (-7, -1, 5)]
    for i in range(6): box('SledSlat', (0, -4.6 + i * 1.84, 2.9), (18, 1.45, .5), M['WOOD'], .08)
    box('SledBin', (-3.5, 0, 5.2), (9, 8, 4.2), O, .3); cap(9, 8, 1.1, 7.3, 4); wire('TowRope', [(10.6, -4, 3.2), (14, -1.5, 1.2), (19, 0, .3), (22, 1.5, .25)], .16, M['CABLE']); kit.parent = None

def debris(place, n=16, seed=8):
    """Hull plates shed along the crash path: place(i) returns (x, y, ground z, size)."""
    rnd = random.Random(seed)
    for i in range(n):
        x, y, z, s = place(i, rnd); group('Shed', (x, y, z + s * .06), (rnd.uniform(-28, 28), rnd.uniform(-28, 28), rnd.uniform(0, 360))); w = s * rnd.uniform(.35, .75); pts = [(-s / 2, -w / 2), (s * rnd.uniform(.2, .5), -w * .5), (s / 2, w * rnd.uniform(0, .4)), (s * .1, w / 2), (-s * .42, w * rnd.uniform(.3, .5))]; t = s * .035
        add('ShedPlate', [(a, b, -t + .08 * abs(a)) for a, b in pts] + [(a, b, t + .08 * abs(a)) for a, b in pts], [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(j, (j + 1) % 5, (j + 1) % 5 + 5, j + 5) for j in range(5)], rnd.choice((M['IRON'], M['GREY'], M['OCHRE'])), .2, 2)
        for q in (-.25, .1): tube('ShedRib', (s * q, -w * .4, t + .08 * abs(s * q)), (s * q, w * .38, t + .08 * abs(s * q)), s * .022, M['DARK'], 8, bevel=0)
    kit.parent = None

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
    if lamp: tube('PoleLamp', (0, 0, h + .2), (0, 0, h + 2.0), .8, M['LAMP'], 16, bevel=.2); tube('PoleHat', (0, 0, h + 2), (0, 0, h + 2.8), 1.35, M['DARK'], 16, r1=.7, bevel=.1); tube('PoleSeat', (0, 0, h - .4), (0, 0, h + .3), 1.1, M['DARK'], 16, bevel=.1); cap(2.9, 2.9, .7, h + 2.7, 5, round_=True)
    kit.parent = None
    if lamp: point((x, y, z + h - 2.5), 1500, (1, .50, .18), 1.0)

def crate(x, y, z, s, rot, tilt=(0, 0), m='TEAL'):
    group('Crate', (x, y, z), (tilt[0], tilt[1], rot)); a, b, h = s; box('CrateBody', (0, 0, h / 2), s, M[m], .18); D = M['IRON']
    for u in (-1, 1):
        for v in (-1, 1): box('CratePost', (u * a / 2, v * b / 2, h / 2), (.9, .9, h + .5), D, .12)
        box('CrateBand', (u * a * .25, 0, h / 2), (.7, b + .5, h + .4), D, .1); box('CrateLatch', (u * a * .25, -b / 2 - .4, h * .72), (1.1, .6, 1.4), M['OCHRE'], .1)
        for z1 in (0, h): box('CrateRail', (0, u * b / 2, z1), (a, .8, .8), D, .1)
    for j in range(3): box('CrateRibs', (0, -b / 2 - .12, h * (.28 + .22 * j)), (a * .42, .3, .5), D, .06)
    if max(abs(tilt[0]), abs(tilt[1])) < 30: cap(a + .4, b + .4, 1.25, h + .35, int(abs(x * 3 + y)) % 97)
    kit.parent = None
def drum(x, y, z, rot=(0, 0, 0), m='OCHRE', r=2.9, h=8.8):
    group('Drum', (x, y, z), rot); tube('DrumBody', (0, 0, 0), (0, 0, h), r, M[m], 40, bevel=.15)
    for t in (.02, .34, .66, .98): tube('DrumHoop', (0, 0, h * t - .2), (0, 0, h * t + .2), r * 1.045, M[m], 40, bevel=.12)
    tube('DrumRim', (0, 0, h - .1), (0, 0, h + .3), r * 1.03, M['DARK'], 40, inner=r * .92, bevel=.06); tube('Bung', (r * .55, 0, h), (r * .55, 0, h + .3), .45, M['DARK'], 12)
    if abs(rot[0]) < 30: cap(r * 2, r * 2, 1.1, h + .15, int(abs(y)) % 90, round_=True)
    kit.parent = None
    if abs(rot[0]) > 60: a = math.radians(rot[2]); c, s = math.sin(a), -math.cos(a); capline((x, y, z), (x + c * h, y + s * h, z + h * math.cos(math.radians(rot[0]))), r, .8, 3)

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
                gone = (i / n if open_ else 1 - i / n) ** 2.2 * 1.1 + .30 * smooth(.56, .70, noise(np.array([i / 2.6 + seed * 9]), np.array([k / 1.7]), 3))[0]
                if q.random() < gone + .06: continue
                a, b = math.radians(15 + 30 * k + 1.2), math.radians(45 + 30 * k - 1.2); out = r * (1.0 + .03 * q.random()); y0, z0 = hexp(a, out); y1, z1 = hexp(b, out); y2, z2 = hexp(a, out - 3); y3, z3 = hexp(b, out - 3)
                X0, X1 = q.choice(((x + 1.2, x + 15.8), (x + 1.2, x + 15.8), (x + 1.2, x + 9.5), (x + 6, x + 16.6), (x - .5, x + 12))); m = q.choice((GR, GR, I, I, I, O if q.random() < .5 else D))
                if q.random() < .10 + gone * .8:      # torn: one end peeled away from the frames
                    u = q.uniform(.10, .45); y1, z1 = y1 * (1 + u), z1 * (1 + u); y3, z3 = y3 * (1 + u), z3 * (1 + u); X1 -= q.uniform(0, 5)
                add('Skin', [(X0, y0, z0), (X1, y0, z0), (X1, y1, z1), (X0, y1, z1), (X0, y2, z2), (X1, y2, z2), (X1, y3, z3), (X0, y3, z3)], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, .4, 2)
                if q.random() < .55:
                    ym, zm = (y0 + y1) / 2, (z0 + z1) / 2; k2 = 1.035; L = q.uniform(3, 11); w = q.uniform(.15, .32)
                    c = Vector((x + q.uniform(4, 12), ym * k2, zm * k2)); t = Vector((0, y1 - y0, z1 - z0)) * w; e = Vector((L / 2, 0, 0)); n_ = Vector((0, ym, zm)).normalized() * q.uniform(1, 3.2)
                    vs = [c - e - t - n_, c + e - t - n_, c + e + t - n_, c - e + t - n_, c - e - t + n_, c + e - t + n_, c + e + t + n_, c - e + t + n_]; add('Greeble', [tuple(v) for v in vs], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], q.choice((D, I, GR)), .3, 2)
            for a in (70, 110, 250): y, z = hexp(math.radians(a), r * 1.06); tube('HullPipe', (x, y, z), (x + 17, y, z), 1.1, D, 8, bevel=0)
    aft = group('Aft', (0, 0, 0), (0, 0, 0), 1, G0); section(-330, 30, 62, aft, True, 1)
    # Tail: the hull pinches into a thrust block, and three unequal engine bells hang off it, each knocked out of line
    tube('ThrustBlock', (-318, 0, -4), (-352, 6, -8), 56, D, 10, r1=30, bevel=2)
    for (y, z), L, R_, (ty, tz), m in (((-20, 10), 74, 33, (-.16, .10), I), ((27, 16), 52, 22, (.42, .26), GR), ((14, -27), 40, 16, (.10, -.50), O)):
        o = Vector((-338, y, z)); ax = Vector((-1, ty, tz)).normalized(); qd = ax.to_track_quat('Z', 'Y'); rn = random.Random(int(R_)); ph = rn.uniform(0, 6); n = 48; prof = [(-.12, .40), (0, .36), (.10, .30), (.22, .36), (.40, .60), (.62, .80), (.82, .93), (1, 1), (1.0, .955), (.82, .88), (.55, .70), (.32, .44), (.20, .24), (.20, .01)]; V = []
        for u, w in prof:
            for j in range(n):     # crushed rim: one side folded in
                a = 2 * math.pi * j / n; c = 1 - .30 * max(0, u - .3) * max(0, math.cos(a - ph)) ** 3 - .05 * u * math.sin(3 * a + ph); V.append(tuple(o + qd @ Vector((R_ * w * c * math.cos(a), R_ * w * c * math.sin(a), L * u - .10 * L * max(0, u - .5) * max(0, math.cos(a - ph))))))
        F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(prof) - 1) for j in range(n)]; add('Bell', V, F, m, .25, 2)
        for u, w in ((.30, .47), (.52, .73), (.74, .89)): wire('BellHoop', [tuple(o + qd @ Vector((R_ * w * 1.04 * math.cos(a), R_ * w * 1.04 * math.sin(a), L * u))) for a in np.linspace(.4, 5.4, 26)], R_ * .035, D, False)
        for j in range(5): a = j * 1.25 + ph; wire('FuelLine', [tuple(o + Vector((22, 4 * math.cos(a), 4 * math.sin(a)))), tuple(o + qd @ Vector((R_ * .62 * math.cos(a), R_ * .62 * math.sin(a), L * .02))), tuple(o + qd @ Vector((R_ * .56 * math.cos(a + .3), R_ * .56 * math.sin(a + .3), L * .26)))], R_ * .035, D)
    for k in (-1, 1): plate('Radiator', [(-300, 40), (-180, 40), (-215, 150), (-285, 168)], 22 * k, 26 * k, GR, .6); [tube('RadRib', (-296 + i * 14, 24 * k + 3 * k, 50), (-283 + i * 8, 24 * k + 3 * k, 158 - i * 2), 1.6, D, 8, bevel=0) for i in range(8)]
    fore = group('Fore', (118, -46, -30), (17, 10, -24), 1, G0); section(0, 290, 58, fore, False, 2)
    for i in range(7): tube('Nose', (290 + i * 17, 0, -i * 3), (308 + i * 17, 0, -i * 3 - 3), 60 - i * i * .95, (I, GR, D)[i % 3], 12, r1=60 - (i + 1) ** 2 * .95, bevel=1)
    plate('Bridge', [(190, 48), (262, 48), (250, 74), (232, 84), (196, 84)], -20, 20, GR, 1.5); plate('BridgeGlass', [(246, 60), (260, 56), (251, 72), (243, 74)], -17, 17, D, .4)
    tube('BridgeMast', (208, 0, 84), (202, 4, 132), 1.6, D, 8, r1=.5)
    kit.parent = G0
    for i in range(46):          # ribs, cables and plates thrown about the gap
        x = rnd.uniform(20, 170); y = rnd.gauss(0, 65); L = rnd.uniform(8, 46); d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.1, 1.0))).normalized() * L; c = Vector((x, y, -58 + rnd.uniform(-4, 9)))
        if i % 3: tube('Spar', c, c + d, rnd.uniform(.8, 2.4), D if i % 2 else I, 8, bevel=.2)
        else: add('Scrap', [tuple(c + Vector(v)) for v in ((0, 0, 0), (d.x, d.y, d.z), (d.x - d.y * .5, d.y + d.x * .5, d.z * .8), (-d.y * .6, d.x * .5, 2))], [(0, 1, 2, 3)], GR if i % 2 else O, 0)
    for i in range(9): y = -50 + i * 12; wire('TornCable', [(26, y, 30 - abs(y) * .5), (44, y + 4, 12 - abs(y) * .5), (50, y + 1, -20), (56 + i * 3, y - 3, -50)], .8, D)
    # The spine buckled when it hit: the tail kinks up and twists, the last frames before the break crumple down.
    def bend(v):
        x, y, z = v.x, v.y, v.z; k = smooth(-60, -190, x); a = math.radians(7.5) * k; y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        z += .20 * max(0, -110 - x) - 26 * smooth(-60, 40, x) ** 2 - 9 * math.exp(-((x + 112) / 16) ** 2) * (1 if z > 0 else .1); y += .10 * max(0, -110 - x) + 5 * math.exp(-((x + 112) / 14) ** 2) * math.copysign(1, y); return x, y, z
    for o in list(aft.children):
        me = o.data
        if o.type == 'MESH':
            for v in me.vertices: v.co = bend(v.co)
            me.update()
        elif o.type == 'CURVE':
            for s in me.splines:
                for p in s.points: p.co = (*bend(p.co), 1)
    kit.parent = None; return G0
