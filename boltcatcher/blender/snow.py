# Skarn, the frozen world. The ground near the camera is the real simulation from snowsim.py, turned into geometry.
#   python shot.py snow vista|tracks|crater|base|fps out.jpg      Z = 0 is the floor of the station; it faces -X.
import math, random
import numpy as np
import bpy
from mathutils import Vector
import kit, snowkit as sk, snowbase as sb
from snowsim import SnowField, walk, noise, smooth
from snowkit import fbm, ridged

DEPTH = 4.5; WIND = np.array([.50, -.866]); STATION = 430.0; patches = []; QUALITY = 1.0

# ---------- the lie of the land ----------
def terrain(x, y):
    x, y = np.asarray(x, np.float32), np.asarray(y, np.float32); r = np.hypot(x, y); a = x * WIND[0] + y * WIND[1]; b = -x * WIND[1] + y * WIND[0]
    path = np.exp(-(y / 60) ** 2) * smooth(-300, 0, x) * smooth(STATION + 60, STATION, x); near = 1 - .8 * path
    z = fbm(x / 330, y / 330, 4, 3) * 21 * near * smooth(0, 500, r + 90) + fbm(x / 1700, y / 1700, 3, 8) * 80 * smooth(700, 2600, r) + fbm(x / 70, y / 70, 3, 12) * 4.2 * near
    # Sastrugi: hard ridges the wind has carved, long along the wind, undercut on one side
    w = fbm(x / 40, y / 40, 3, 21) * 9; k = noise(a / 46 + 3, (b + w) / 10.5, 5) + .45 * noise(a / 20, (b + w * .7) / 4.6, 6); f = np.abs((k * 2.1) % 1 - .32); f = np.where((k * 2.1) % 1 < .32, f / .32, f / .68)
    z = z + (1 - f) ** 1.6 * 1.05 * (.35 + .65 * smooth(.35, .65, noise(x / 90, y / 90, 31))) * (1 - .55 * path)
    # Fine ripples across the wind
    rp = a + fbm(x / 7, y / 7, 3, 41) * 2.6; z = z + (np.abs((rp / 1.55) % 1 - .35) * -.07 + .025) * smooth(.40, .62, noise(x / 26, y / 26, 44)) * smooth(260, 60, r)
    wall = cliff_x(y) - x; z = z + 15 * np.exp(-np.abs(wall - 4) / 24) * smooth(24, 72, np.abs(y - 4)) * smooth(330, 200, y) * (.6 + .8 * noise(y / 26, x / 40, 50))
    return z.astype(np.float32)

def cliff_x(y): y = np.asarray(y, float); return STATION + 3 + fbm(y / 260, y * 0 + 4, 3, 60) * 46 * smooth(60, 220, np.abs(y)) + (np.maximum(y - 130, 0) / 100) ** 2 * 85 + (np.maximum(-y - 250, 0) / 300) ** 2 * -60

def surface(x, y):
    """Terrain plus whatever the simulation did to it."""
    z = terrain(x, y); A = {k: np.zeros_like(z) for k in ('pack', 'ice', 'heat', 'rough')}
    for s in patches:
        lo = s.origin; hi = lo + np.array(s.depth.shape) * s.cell; e = np.minimum(np.minimum(x - lo[0], hi[0] - x), np.minimum(y - lo[1], hi[1] - y)); i = e > 0
        if not i.any(): continue
        f = smooth(0, 1.2, e[i]); z[i] += (s.sample(s.depth, x[i], y[i]) - DEPTH) * f
        for k in A: A[k][i] = np.maximum(A[k][i], s.sample(getattr(s, k), x[i], y[i]) * f)
    return z, A
def height(x, y): return float(surface(np.array([x], np.float32), np.array([y], np.float32))[0][0])

def ground(cam, look, half, near, mat, fine, far=9000):
    """One seamless sheet whose cells grow with distance, so there is detail wherever the lens can see it."""
    q = QUALITY; r = [near]
    while r[-1] < far: d = r[-1]; r.append(d + d * (fine if d < 90 else fine * (1 + 2.2 * min((d - 90) / 900, 1))) / q)
    r = np.array(r); n = int(2 * half / (fine * .42) * q); a = look + np.linspace(-half, half, n); R, A = np.meshgrid(r, a, indexing='ij'); X = (cam[0] + R * np.cos(A)).astype(np.float32); Y = (cam[1] + R * np.sin(A)).astype(np.float32)
    Z, at = surface(X, Y); lim = 70 * fine / .0035
    m = r < lim
    if m.any():      # crumbs and clods too small for the simulation grid
        x, y = X[m], Y[m]; rg = at['rough'][m] * (1 - at['ice'][m]); fade = smooth(lim, lim * .4, R[m]); g = np.abs(noise(x * 5.5, y * 5.5, 70) - .5) * .5 + (noise(x * 13, y * 13, 71) - .5) * .20 + (noise(x * 29, y * 29, 72) - .5) * .08
        Z[m] += (g * rg * .34 + (noise(x * 8, y * 8, 73) - .5) * .016 + (noise(x * 21, y * 21, 74) - .5) * .012) * fade
    print('ground', X.shape, flush=True); return sk.grid('Ground', X, Y, Z, mat, at)

def cliff(mat):
    ys = np.linspace(-1250, 420, int(1500 * QUALITY)); v = np.r_[np.linspace(0, 1, int(420 * QUALITY)), 1 + np.linspace(.004, 1, int(170 * QUALITY)) ** 1.7]; V, Y = np.meshgrid(v, ys, indexing='ij')
    H = (128 + fbm(Y / 190, Y * 0, 4, 80) * 70 + fbm(Y / 28, Y * 0 + 3, 3, 84) * 12) * smooth(440, 90, Y); f = np.clip(V, 0, 1); b = np.clip(V - 1, 0, 1); Z = -20 + (H + 20) * f
    st = smooth(95, 50, np.hypot(Y - 14, (Z - 20) * 1.15))                                   # cut back square around the station
    col = ridged(Y / 62 + fbm(Y / 90, Z / 120, 2, 90) * .5, Z / 230, 5, 86); blk = np.floor(noise(Y / 24, Z / 46, 92) * 6 + noise(Y / 11, Z / 17, 93) * 1.6) / 6; fin = fbm(Y / 9, Z / 14, 5, 95)
    D = (col - .35) * 52 + (blk - .5) * 30 + fin * 5.5; D = D * (1 - st * .93) * np.minimum(1, .35 + f)
    X = cliff_x(Y) + Z * .16 - D * (1 - smooth(0, .12, b)) - 9 * smooth(.90, 1, f) * (1 - b) + b * 1100; X = np.where((st > .5) & (V <= 1), np.maximum(X, STATION + 1.5), X)
    Z = Z + 9 * np.sin(np.clip(b * 9, 0, 1) * math.pi / 2) + b * 170 * smooth(440, 90, Y) + fbm(X / 150, Y / 150, 4, 97) * 26 * smooth(0, .1, b) - smooth(150, 420, Y) * 40
    o = sk.grid('Cliff', X, Y, Z, mat, {'cav': np.clip(.5 + D / 46, 0, 1)}); me = o.data
    import bmesh; bm = bmesh.new(); bm.from_mesh(me); kill = [p for p in bm.faces if math.hypot((c := p.calc_center_median()).y, c.z - 23) < 34 and c.x < STATION + 60]; bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(me); bm.free()
    return o

def mountains(mat, a0=-75, a1=78, r0=4300, r1=21000):
    q = QUALITY; r = np.geomspace(r0, r1, int(1150 * q)); a = np.radians(np.linspace(a0, a1, int(1700 * q))); R, A = np.meshgrid(r, a, indexing='ij'); X, Y = (R * np.cos(A)).astype(np.float32), (R * np.sin(A)).astype(np.float32)
    wx, wy = fbm(X / 3000, Y / 3000, 3, 101) * 1500, fbm(X / 3000, Y / 3000, 3, 111) * 1500; h = ridged((X + wx) / 4300, (Y + wy) / 4300, 10, 120, .52, 2.13, 1.7); teeth = ridged((X + wx * .4) / 1100, (Y + wy * .4) / 1100, 7, 140, .56, 2.1, 1.5)
    env = smooth(4500, 8500, R) * (.50 + .75 * noise(X / 5200, Y / 5200, 150)) * (.55 + .45 * smooth(.3, .7, noise(A * 3.2, A * 0 + 1, 7)))
    Z = env * (h ** 1.25 * 5200 + teeth * h * 1250) - 60 + 30 * smooth(4300, 5200, R); print('mountains', X.shape, flush=True); return sk.grid('Mountains', X, Y, Z, mat)

def crag(x, y, s, seed, mat, tall=1.4, parts=4, sub=5):
    """Broken basalt: several stones, each the space left by a dozen random cleaving planes."""
    rng = np.random.default_rng(seed); v, f = sk.ico(sub); Vs, Fs = [], []; z0 = float(terrain(np.array([x]), np.array([y]))[0])
    for k in range(parts):
        n = rng.normal(size=(17, 3)); n /= np.linalg.norm(n, axis=1)[:, None]; d = rng.uniform(.50, 1.0, 17); t = v @ n.T; rad = np.min(np.where(t > .05, d / np.maximum(t, .05), 9), 1).clip(0, 1.6); p = v * rad[:, None]
        g = s * (1 if k == 0 else rng.uniform(.3, .75)); p = p * np.array([1, rng.uniform(.6, 1), tall * rng.uniform(.8, 1.3)]); u = p * 3 + seed + k * 9
        p = p + v * ((ridged(u[:, 0] + u[:, 2] * .7, u[:, 1] - u[:, 2] * .5, 5, 160) - .4) * .30)[:, None]; tl = rng.uniform(-.35, .35, 2); p[:, 0] += p[:, 2] * tl[0]; p[:, 1] += p[:, 2] * tl[1]
        off = rng.uniform(-1, 1, 2) * s * (.0 if k == 0 else 1.1); Vs.append(p * g + np.array([x + off[0], y + off[1], z0 + g * tall * .12])); Fs.append(f + k * len(v))
    return sk.mesh('Crag', np.concatenate(Vs), np.concatenate(Fs), mat, True)

# ---------- loose and flying snow ----------
def clods(s, n, mat, lo=.03, hi=.22, seed=1, inside=None):
    """Crumbs thrown by boots and bolts: placed where the simulation says the surface is broken."""
    rng = np.random.default_rng(seed); w = (s.rough ** 2.2 * (1 - np.clip(s.heat * 3, 0, 1))).ravel().astype(float)
    if w.sum() <= 0: return
    i = rng.choice(w.size, n, p=w / w.sum()); x = s.X.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell; y = s.Y.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell; S = lo * (hi / lo) ** (rng.random(n) ** 3.2); z, _ = surface(x.astype(np.float32), y.astype(np.float32))
    sk.scatter('Clods', np.stack([x, y, z + S * .30], -1), S, mat, 2, seed, .07, cleave=9)

def flakes(cam, look, n, mat, near=4, far=130, half=.75, seed=2, size=.022, smear=.35, zlo=-15, zhi=30):
    rng = np.random.default_rng(seed); r = near * (far / near) ** rng.random(n); a = look + rng.uniform(-half, half, n); el = rng.uniform(-.45, .42, n); P = np.stack([cam[0] + r * np.cos(a), cam[1] + r * np.sin(a), cam[2] + r * np.tan(el)], -1)
    P = P[(P[:, 2] < cam[2] + zhi)]; n = len(P); gz, _ = surface(P[:, 0].astype(np.float32), P[:, 1].astype(np.float32)); ok = P[:, 2] > gz + .05; P = P[ok]; n = len(P)
    S = size * rng.lognormal(0, .45, n) * (1 + np.linalg.norm(P - np.array(cam), axis=1) / 45); st = np.stack([np.full(n, WIND[0]), np.full(n, WIND[1]), rng.normal(-.12, .18, n)], -1) * (S / size * smear * rng.uniform(.2, 1.2, n))[:, None]
    o = sk.scatter('Flakes', P, S, mat, 1, seed, .2, st); o.visible_shadow = False; return o

def drift_sheets(cam, look, spec, mat, seed=3):
    """Snow running over the ground: thin soft sheets that face the camera. spec = (distance, count, width, height)."""
    rnd = random.Random(seed); Q = []
    for dist, n, w, h in spec:
        for _ in range(n):
            a = look + rnd.uniform(-.65, .65); d = dist * rnd.uniform(.7, 1.4); x, y = cam[0] + d * math.cos(a), cam[1] + d * math.sin(a); s = Vector((math.sin(a), -math.cos(a), 0)) * w * rnd.uniform(.6, 1.3) / 2; z = height(x, y) - h * .16; H = h * rnd.uniform(.5, 1.4); c = Vector((x, y, z)); up = Vector((0, 0, H)); Q.append([c - s, c + s, c + s + up, c - s + up])
    return sk.wisps('Drift%d' % seed, Q, mat)

def plumes(pts, mat, L, H, seed=5):
    """Banners of snow torn off a crest by the wind."""
    rnd = random.Random(seed); Q = []; w = Vector((*WIND, 0))
    for p in pts: p = Vector(p); l = w * L * rnd.uniform(.6, 1.5); h = Vector((0, 0, H * rnd.uniform(.6, 1.3))); b = p - l * .12 - h * .30; Q.append([b, b + l + h * .22, b + l + h * 1.5, b + h * .75])
    return sk.wisps('Plume%d' % seed, Q, mat)

# ---------- everything around the station ----------
def station(small=True):
    sb.mats(); sb.deepcut((STATION, 0, 0)); rnd = random.Random(11); X = STATION
    g = lambda x, y: height(x, y)
    for x, y, h, sd, ds, up in ((X + 46, -72, 112, 1, True, 1), (X + 74, -20, 88, 2, False, 1), (X + 60, 96, 74, 3, True, 1), (X - 62, 104, 78, 4, False, 0)): sb.mast(x, y, 132 if up else g(x, y), h, sd, rnd.uniform(-2, 2), ds)
    sb.cable((X + 46, -72, 215), (X - 62, 104, 72), 26, .28, 13, 1); sb.cable((X - 62, 104, 66), (X - 14, 50, 26), 7, .22, 8, 2); sb.cable((X - 62, 104, 58), (X - 170, 62, 26 + g(X - 170, 62)), 8, .2, 14, 3); sb.cable((X - 8, -46, 47), (X - 96, -72, 27 + g(X - 96, -72)), 7, .2, 12, 4)
    for x, y in ((X - 170, 62), (X - 96, -72)): sb.pole(x, y, g(x, y), 28, False, (rnd.uniform(-6, 6), rnd.uniform(-6, 6)))
    for i, x in enumerate((X - 60, X - 118, X - 178, X - 238, X - 300)): y = 25 * (-1) ** i + 3; sb.pole(x, y, g(x, y), 25, True, (rnd.uniform(-7, 7), rnd.uniform(-7, 7)))
    for dx, dy, s, r, t, m in ((-42, -40, (17, 11, 10), 14, (4, -7), 'TEAL'), (-50, -57, (13, 10, 9), -28, (-9, 6), 'OCHRE'), (-39, -41, (10, 8, 7), 40, (0, 0), 'GREY'), (-76, 47, (18, 12, 11), -20, (8, 10), 'TEAL'), (-92, -49, (12, 9, 8), 63, (-14, 3), 'GREY'), (-30, 84, (15, 11, 10), 8, (3, 3), 'OCHRE')):
        x, y = X + dx, dy; sb.crate(x, y, g(x, y) - 2.6 + (9.8 if dx == -39 else 0), s, r, t, m)
    for dx, dy, r, m, lift in ((-30, -36, (0, 0, 0), 'OCHRE', -1), (-27, -43, (3, 2, 40), 'TEAL', -1.4), (-36, -31, (88, 0, 30), 'OCHRE', 1.4), (-60, -36, (76, 10, -50), 'OCHRE', .4), (-70, 38, (0, 9, 0), 'GREY', -3), (-66, 33, (90, 0, 72), 'OCHRE', 1.0), (-112, 40, (70, 20, 10), 'TEAL', -.6), (-24, 36, (0, 0, 0), 'OCHRE', -1.5)):
        x, y = X + dx, dy; sb.drum(x, y, g(x, y) + lift, r, m)
    # Icicles along the lip
    for i in range(90): a = rnd.uniform(.12, math.pi - .12); r = 31.2 + rnd.uniform(0, 7.5); y, z = r * math.cos(a), 23 + r * math.sin(a); L = rnd.uniform(1, 7) * rnd.random() + .8; kit.tube('Icicle', (X - 13.2 + rnd.uniform(0, 1), y, z), (X - 13.2, y, z - L), .32, ICE[0], 7, r1=.03, bevel=0)
    kit.point((X + 6, -34, 96), 9000, (1, .5, .2), 3)
ICE = [None]
def ice_simple():
    m, g = sk.material('Icicle'); return sk.finish(m, g, g.node('BsdfPrincipled', {'Base Color': (.55, .74, .84), 'Roughness': .12, 'IOR': 1.31, 'Transmission Weight': .35}))

def boulders(rock, spots):
    for i, (x, y, s, t, n) in enumerate(spots): crag(x, y, s, 200 + i * 7, rock, t, n)
OUT = [(150, 330, 30, 1.7, 5), (105, 395, 44, 1.6, 6), (210, 300, 14, 1.3, 4), (1500, 620, 90, 1.5, 6), (205, -215, 15, 1.2, 4), (330, -185, 30, 1.7, 5), (900, 330, 80, 1.6, 6), (150, 118, 7, 1.2, 4), (118, -70, 5, 1.0, 3), (1050, 1250, 130, 1.5, 6), (-90, 300, 26, 1.5, 5), (-120, -30, 14, 1.4, 5)]
RIDGE = lambda: [(STATION - 6 + random.uniform(0, 20), y, 130 + random.uniform(-14, 12)) for y in range(-420, 60, 34)]

def scene(view, heat=0, fire=0):
    random.seed(1); np.random.seed(1); patches.clear(); H = sk.HAZE; H.update(start=60, dist=11000, low=1500, height=60, amount=1.0); close = view in ('tracks', 'crater'); opts = dict(bloom=.7, exposure=.0 if close else .3)
    # ---- run the simulation first: everything else sits on its result ----
    if view == 'tracks':
        s = SnowField((46, 24), .05, DEPTH, (2, -11), 4); walk(s, [(3.5, -1.2), (14, .2), (26, 2.2), (47, 7.5)], seed=5); walk(s, [(30, -11), (33, -2), (47, 4)], seed=8, weight=.8); s.update(.2); patches.append(s)
        t = SnowField((190, 80), .28, DEPTH, (47, -30), 5); walk(t, [(48, 7.7), (90, 20), (150, 22), (236, 6)], seed=9); t.update(.1); patches.append(t); cam = (-1.5, -3.4, 8.2); tgt = (12.5, .9, 1.2); lens = 28; look = math.atan2(3.6, 17)
    elif view == 'crater':
        s = SnowField((34, 34), .05, DEPTH, (-15, -17), 7); walk(s, [(-14, 9), (4, 8), (18, 13)], seed=4); s.update(3, (6, -3)); s.shoot((8, -7.5, 0), (1, .2, -.5), .5); s.update(9, (4, -2)); s.shoot((0, 0, 0), (.9, .25, -.6), 1.5); s.update(.35); patches.append(s); cam = (-7.6, -3.5, 7.0); tgt = (.45, .1, -.5); lens = 31; look = math.atan2(4.3, 10.8)
    elif view == 'fps':
        s = SnowField((80, 60), .10, DEPTH, (2, -30), 7); walk(s, [(3, 4.2), (30, 5), (82, -1)], seed=2); walk(s, [(3, 10), (22, 14), (46, 11), (82, 3)], seed=6, weight=.85); s.update(4, (6, -9))
        for x, y, e, dt in ((62, -14, 2.0, 5), (47, 18, 1.4, 5), (33, -8.5, 1.3, 3), (21, -1.2, 1.0, 1.6), (39, 1.5, 1.8, .4)): s.shoot((x, y, 0), (1, -.05, -.32), e); s.update(dt)
        patches.append(s); t = SnowField((332, 90), .35, DEPTH, (81, -45), 9); walk(t, [(82, -1), (170, 6), (260, -4), (410, 1)], seed=3); walk(t, [(82, 3), (200, 10), (300, 2), (410, -3)], seed=4); t.shoot((104, 14, 0), (1, 0, -.4), 5); t.shoot((128, -12, 0), (1, 0, -.4), 3); t.update(9); patches.append(t); cam = (0, 0, 17); tgt = (60, 5, 13.0); lens = 25; look = .07
    elif view == 'base':
        t = SnowField((190, 110), .22, DEPTH, (222, -62), 9)
        for i, (y0, y1) in enumerate(((-52, 2), (-44, -4), (6, 3), (14, -2), (-30, 0))): walk(t, [(224, y0), (320, y1 * 2 + y0 * .3), (411, y1)], seed=30 + i)
        t.shoot((318, -34, 0), (1, 0, -.4), 5); t.update(9); patches.append(t); cam = (262, -76, 17); tgt = (424, 9, 33); lens = 27; look = math.atan2(85, 162)
    else: cam = (-140, -350, 74); tgt = (700, 420, 88); lens = 28; look = math.atan2(770, 840)
    cam = (cam[0], cam[1], cam[2] + (height(cam[0], cam[1]) if view != 'vista' else 0)); 
    if view != 'vista': tgt = (tgt[0], tgt[1], tgt[2] + (0 if view == 'base' else height(3.5, 3.5) if view == 'crater' else float(terrain(np.array([tgt[0]]), np.array([tgt[1]]))[0])))
    H['low'] = 3600 if view == 'vista' else 1500; H['start'] = {'tracks': 30, 'crater': 25, 'vista': 150}.get(view, 80)
    # ---- materials, light, air ----
    pl = {'vista': (24, 19), 'fps': (-14, 15), 'base': (8, 24)}.get(view); sk.world(pl); sk.sun({'crater': 2.0, 'fps': 4.8}.get(view, 4.6), el={'vista': 11}.get(view, sk.SUN_EL))
    snow = sk.snow_mat('Snow', view != 'vista', .28 if close else 0, .08, .12); rock = sk.rock_mat('Basalt', .32); peak = sk.rock_mat('Peaks', .0045, .60, .17, True); ICE[0] = ice_simple()
    ground(cam, look, .85 if close else .80 if view != 'vista' else .72, {'tracks': 3.2, 'crater': 2, 'vista': 90, 'base': 14, 'fps': 7}[view], snow, .0030 if close else .0032)
    q0 = QUALITY; globals()['QUALITY'] = q0 * (.5 if close else 1); mountains(peak); cliff(sk.glacier_mat()); globals()['QUALITY'] = q0; station(); boulders(rock, OUT)
    sb.wreck((1060, 910, height(1060, 910) + 62), (6, 6, -12), 1.45)
    dust = sk.wisp_mat('Dust', (.44, .45, .60), .55, (2.6, 1.0)); lit = sk.wisp_mat('DustLit', (.88, .66, .62), .60, (2.2, 1.3), 4); random.seed(4)
    plumes(RIDGE(), lit, 130, 34); steam = sk.wisp_mat('Steam', (.80, .62, .60), .75, (1.6, 1.4), 9); plumes([(STATION + 6, -34, 94), (STATION + 6, -34, 97), (STATION + 6, -42, 85)], steam, 90, 30, 8)
    if not close: drift_sheets(cam, look, {'vista': ((700, 9, 420, 26), (1500, 10, 900, 60), (3200, 8, 2400, 170)), 'base': ((60, 4, 60, 5), (130, 8, 120, 9)), 'fps': ((110, 5, 90, 5), (240, 9, 170, 12), (380, 6, 220, 16))}[view], dust)
    else: drift_sheets(cam, look, ((70, 5, 70, 5), (200, 8, 180, 14)), dust)
    pw = sk.powder_mat(); flakes(cam, look, {'vista': 420, 'base': 1700, 'fps': 1800}.get(view, 1100), pw, **(dict(near=45, far=400, smear=.09, size=.03) if view == 'vista' else dict(near=8, smear=.05, size=.007)))
    # ---- per view ----
    loose = sk.snow_mat('Loose', True, .4 if close else 0, .07, .10)
    if view in ('tracks', 'fps'): clods(patches[0], 5200 if view == 'tracks' else 5000, loose, .025 if close else .04, .17 if close else .30)
    if view == 'crater':
        clods(s, 5000, loose, .018, .19); rng = np.random.default_rng(3); z0 = height(3.5, 3.5); c = np.array([.35, .1, z0 - 1.0])
        def burst(n, v0, sz, sm, mat, sub, jag, seed, up=(.35, 1.0)):
            rg = np.random.default_rng(seed); th = rg.uniform(0, 6.283, n); lean = np.array([.55, .15]); v = v0 * rg.uniform(.25, 1, n) ** .8; e = rg.uniform(*up, n) * 1.35; d = np.stack([np.cos(th) * np.cos(e) + lean[0] * .5, np.sin(th) * np.cos(e) + lean[1] * .5, np.sin(e)], -1); P = c + d * v[:, None] + np.stack([np.cos(th), np.sin(th), th * 0], -1) * rg.uniform(.3, 2.0, n)[:, None]; P[:, 2] -= v * v * .055
            S = sz * rg.lognormal(0, .6, n); ok = P[:, 2] > z0 + .1; return sk.scatter('Burst', P[ok], S[ok], mat, sub, seed, jag, d[ok] * (S[ok] * sm)[:, None], {'hot': np.exp(-np.linalg.norm(P[ok] - c, axis=1) / 1.6)}, cleave=9 if sub > 1 else 0)
        hotp = sk.powder_mat('HotPowder', glow=(1, .28, .05), k=1.2); burst(260, 4.8, .06, .2, loose, 2, .07, 11); burst(13000, 3.9, .0042, 2.0, hotp, 1, .3, 12); burst(2200, 5.6, .0075, 2.5, hotp, 1, .3, 13); L = kit.point((.35, .12, z0 - 1.2), 130, (1, .27, .04), .35)
        for i, (n, w, h, dn, col, wm) in enumerate(((7, 4.6, 5.2, .20, (.30, .32, .44), (1.5, .52, .16)), (6, 7.5, 6.5, .24, (.26, .30, .44), (.55, .30, .24)))):
            m = sk.wisp_mat('Puff%d' % i, col, dn, (1.5, 1.6), 20 + i, 8, wm); Q = []; f = Vector((math.sin(look), -math.cos(look), 0)); b = Vector((math.cos(look), math.sin(look), 0))
            for k in range(n): o = Vector((.3, .1, z0 - .9)) + b * rng.uniform(-.8, 1.4) + f * rng.uniform(-.7, .7); s_ = f * w * rng.uniform(.35, .6); u = Vector((WIND[0] * .35, WIND[1] * .35, 1)) * h * rng.uniform(.6, 1.1); Q.append([o - s_, o + s_, o + s_ * 1.3 + u, o - s_ * 1.3 + u])
            sk.wisps('Puff%d' % i, Q, m)
    if view == 'fps':
        import blaster; blaster.build(heat or .55, fire, loc=(cam[0] + 3.9, -1.10, cam[2] - 1.50), rot=(1, 1.5, 5.0)); kit.parent = None
        for x, y in ((39, 1.5), (21, -1.2)): kit.point((x, y, height(x, y) + .9), 60 if x > 30 else 14, (1, .25, .04), .4)
    F = {'tracks': (.7, 12), 'crater': (.55, 10.8), 'fps': (2.2, 45)}.get(view, (None, None)); o = kit.camera(cam, tgt, lens, F[0], F[1]); o.data.clip_end = 60000; o.data.clip_start = .1
    c = kit.scene.cycles; c.transparent_max_bounces = 24; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.caustics_reflective = c.caustics_refractive = False
    return opts
