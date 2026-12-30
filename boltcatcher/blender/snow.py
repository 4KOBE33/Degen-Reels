# Skarn, the frozen world. The ground near the camera is the real simulation from snowsim.py, turned into geometry.
#   python shot.py snow vista|tracks|crater|base|fps out.jpg      Z = 0 is the floor of the station; it faces -X.
import math, random
import numpy as np
import bpy
from mathutils import Vector
import kit, snowkit as sk, snowbase as sb
from snowsim import SnowField, walk, noise, smooth, plates, _hash, clamp01
from snowkit import fbm, ridged

DEPTH = 4.5; WIND = np.array([.50, -.866]); STATION = 430.0; patches = []; QUALITY = 1.0; drifts = []; CRUST = []
WRECK = (1060., 910.); TAIL = np.array([math.cos(math.radians(168)), math.sin(math.radians(168))])        # where it lies, and the way it came from

def saw(p, sharp=.80):
    """A wind ridge in section: long soft climb, short sharp drop."""
    f = p % 1; return np.where(f < sharp, smooth(0, 1.15, f / sharp) / smooth(0, 1.15, 1.), smooth(1, sharp, f))

# ---------- the lie of the land ----------
def terrain(x, y):
    x, y = np.asarray(x, np.float32), np.asarray(y, np.float32); r = np.hypot(x, y); a = x * WIND[0] + y * WIND[1]; b = -x * WIND[1] + y * WIND[0]
    path = np.exp(-(y / 60) ** 2) * smooth(-300, 0, x) * smooth(STATION + 60, STATION, x); near = 1 - .8 * path
    z = fbm(x / 330, y / 330, 4, 3) * 21 * near * smooth(0, 500, r + 90) + fbm(x / 1700, y / 1700, 3, 8) * 80 * smooth(700, 2600, r) + fbm(x / 70, y / 70, 3, 12) * 4.2 * near
    # Sastrugi: ridges carved by the wind, 3-15 cm. Every ridge has its own height, fades in and out along its length, and joins its neighbours.
    for lam, amp, sd in ((15., 1.25, 5), (7.5, .70, 6), (3.6, .26, 7)):
        if lam < 5: amp = amp * smooth(200, 60, r)
        ph = (b + fbm(x / (lam * 3.2), y / (lam * 3.2), 3, sd * 9) * lam * 1.9) / lam + noise(a / (lam * 2.4), b / (lam * 1.6), sd + 60) * 1.9; one = noise(np.floor(ph) * 7.31 + .5, a / (lam * 2.1), sd + 70)
        z = z + saw(ph) * amp * smooth(.44, .80, one) * smooth(.36, .62, noise(x / (lam * 5) + sd, y / (lam * 5), sd + 80)) * (1 - .55 * path)
    wall = cliff_x(y) - x; z = z + 15 * np.exp(-np.abs(wall - 4) / 24) * smooth(24, 72, np.abs(y - 4)) * smooth(330, 200, y) * (.6 + .8 * noise(y / 26, x / 40, 50))
    z = z + 11 * np.exp(-np.abs(wall - 14) / 30) * smooth(60, 110, np.abs(y)) * smooth(400, 250, y) * (.3 + noise(y / 40, x / 60, 53))        # snow slumped off the glacier
    # The way in: trodden down to a shallow trench
    yc = 2 + 4 * np.sin(x / 47); q = np.abs(y - yc); on = smooth(215, 290, x) * smooth(STATION + 4, STATION - 12, x); z = z + on * (-2.3 * smooth(17, 7, q + noise(x / 9, y / 9, 55) * 7) + 1.1 * np.exp(-((q - 19) / 5) ** 2) * noise(x / 6, y / 6, 56))
    s_ = y - yc - 1.6 * np.sin(x / 23); rut = sum(np.exp(-((s_ - k) / .62) ** 4) - .45 * np.exp(-((np.abs(s_ - k) - 1.15) / .42) ** 2) for k in (-5.5, 5.5)); far = smooth(150, 230, x) * smooth(STATION - 20, STATION - 42, x)
    z = z - far * (.62 * rut * (.6 + .7 * noise(x / 13, y / 40, 61)) + smooth(15, 9, q) * (.75 * smooth(.56, .70, noise(x / 2.7, y / 1.5, 62)) + .22 * noise(x * .9, y * .9, 63)))
    # Anything standing in the wind scoops a hollow in front and grows a tail of snow behind
    for ox, oy, rad, h in drifts:
        i = np.hypot(x - ox, y - oy) < rad * 11
        if not i.any(): continue
        dx, dy = x[i] - ox, y[i] - oy; u = (dx * WIND[0] + dy * WIND[1]) / rad; v = (-dx * WIND[1] + dy * WIND[0]) / rad; d = np.hypot(u, v)
        z[i] += h * smooth(11, 7, d) * (np.exp(-(v / (.75 + .10 * np.maximum(u, 0))) ** 2) * smooth(-.6, 1.0, u) * np.exp(-np.maximum(u - .8, 0) / 2.6) + .55 * np.exp(-((d - 2.5) / .6) ** 2) * smooth(.6, -.8, u) - .75 * np.exp(-((d - 1.45) / .42) ** 2) * smooth(1.0, -.5, u))
    if drifts:      # the hauler ploughed a long scar, since softened by drifting; the wind has banked snow up its far side
        dx, dy = x - WRECK[0], y - WRECK[1]; u = dx * TAIL[0] + dy * TAIL[1]; v = -dx * TAIL[1] + dy * TAIL[0]; v = v + 24 * fbm(u / 190, u * 0, 3, 57); lon = smooth(290, 430, u) * smooth(2300, 800, u)
        z = z + lon * (-36 * np.exp(-(v / 70) ** 2) + 30 * np.exp(-((np.abs(v) - 108) / 34) ** 2) * (.45 + 1.1 * noise(u / 60, v / 50, 58)))
        side = np.where(v < 0, 1.0, .42); z = z + 58 * side * np.exp(-((np.abs(v) - 88) / 46) ** 2) * smooth(560, 380, u) * smooth(-620, -200, u) * (.55 + .8 * noise(u / 120, v / 90, 59))
        i = (x > 130) & (x < 640) & (y > 130) & (y < 1130)
        if i.any():
            gx, gy = x[i], y[i]; q, al = gouge(gx, gy); q = q + (noise(gx / 14, gy / 14, 64) - .5) * 13; k = smooth(1, .8, al) * (.75 + .5 * noise(gx / 45, gy / 45, 65))
            z[i] += k * (-15 * smooth(27, 9, q) + 12 * np.exp(-((q - 36) / 9) ** 2) * (.55 + .8 * noise(gx / 24, gy / 24, 66)))
    return z.astype(np.float32)

GOUGE = np.array([(500, 1015), (470, 900), (448, 780), (430, 660), (412, 560), (386, 470), (346, 385), (296, 312), (246, 250), (200, 198)], float)      # it slewed round as it slid: the furrow runs in from the plain to the engines
def gouge(x, y):
    """(distance from the furrow's line, 0..1 along it from the wreck outwards)"""
    best = np.full(np.shape(x), 1e6, np.float32); along = np.zeros_like(best); n = len(GOUGE) - 1
    for k in range(n):
        a, d = GOUGE[k], GOUGE[k + 1] - GOUGE[k]; t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1); q = np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]); near = q < best; best = np.where(near, q, best); along = np.where(near, (k + t) / n, along)
    return best, along

def trodden(x, y):
    """How dirty the snow is: boots, soot and oil carried out of the station."""
    yc = 2 + 4 * np.sin(x / 47); q = np.abs(y - yc) + (noise(x / 7, y / 7, 55) - .5) * 9; s_ = np.abs(np.abs(y - yc - 1.6 * np.sin(x / 23)) - 5.5)
    g_ = np.zeros(np.shape(x), np.float32); i = (x > 130) & (x < 640) & (y > 130) & (y < 1130)
    if np.any(i): d, al = gouge(x[i], y[i]); d = d + (noise(x[i] / 10, y[i] / 10, 67) - .5) * 16; g_[i] = smooth(62, 14, d) * smooth(1, .8, al) * (.85 + .7 * noise(x[i] / 7, y[i] / 7, 68))
    return np.clip(g_ + smooth(110, 200, x) * smooth(25, 12, q) * (.72 + .45 * noise(x / 3.2, y / 3.2, 54) + .40 * smooth(1.1, .3, s_)) * smooth(STATION + 30, STATION, x), 0, 1)

def crusted(x, y):
    """Where the wind has baked a crust and since broken it: patches a metre or two across."""
    z = smooth(.57, .66, fbm(x / 13 + 3, y / 9, 3, 78) * .55 + .5)
    if CRUST: z = np.max([smooth(1.15, .55, np.hypot((x - a) / b, (y - c) / d) + (noise(x / 1.7, y / 1.7, 82) - .5) * .7) for a, c, b, d in CRUST], 0)
    return z

def cliff_x(y): y = np.asarray(y, float); return STATION + 3 + fbm(y / 260, y * 0 + 4, 3, 60) * 46 * smooth(60, 220, np.abs(y)) + (np.maximum(y - 130, 0) / 100) ** 2 * 85 + (np.maximum(-y - 250, 0) / 300) ** 2 * -60

def surface(x, y):
    """Terrain plus whatever the simulation did to it."""
    z = terrain(x, y); A = {k: np.zeros_like(z) for k in ('pack', 'ice', 'heat', 'rough', 'wet')}
    for s in patches:
        lo = s.origin; hi = lo + np.array(s.depth.shape) * s.cell; e = np.minimum(np.minimum(x - lo[0], hi[0] - x), np.minimum(y - lo[1], hi[1] - y)); i = e > 0
        if not i.any(): continue
        f = smooth(s.cell, s.cell + 1.6, e[i])      # reads are only valid a cell inside the edge
        z[i] += (s.sample(s.depth, x[i], y[i]) - DEPTH) * f
        for k in A: A[k][i] = np.maximum(A[k][i], s.sample(getattr(s, k), x[i], y[i]) * f)
    return z, A
def height(x, y): return float(surface(np.array([x], np.float32), np.array([y], np.float32))[0][0])

def shards(x, y, seed):
    """Like snowsim.plates, but also says where in its plate each point is."""
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); best = [np.full(np.shape(x), 9., np.float32) for _ in range(2)]; out = [np.zeros_like(best[0]) for _ in range(3)]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            a, b = _hash(ix + i, iy + j, seed), _hash(ix + i, iy + j, seed + 1); dx, dy = x - (ix + i + a), y - (iy + j + b); d = np.hypot(dx, dy); n = d < best[0]
            best[1] = np.where(n, best[0], np.minimum(best[1], d)); best[0] = np.where(n, d, best[0])
            for o, v in zip(out, (_hash(ix + i, iy + j, seed + 2), dx, dy)): o[:] = np.where(n, v, o)
    return out[0], best[1] - best[0], out[1], out[2]

def slabs(cam, look, n, reach, mat, seed=9):
    """Loose crust plates lying on the snow, 5-30 cm wide and 1-3 cm thick, one edge propped up so there is real shade beneath."""
    rng = np.random.default_rng(seed); V, F = [], []; k = 0; c = 0
    while k < n and c < n * 60:
        c += 1; d = 5 + (reach - 5) * rng.random() ** .7; a = look + rng.uniform(-.62, .62); x, y = cam[0] + d * math.cos(a), cam[1] + d * math.sin(a); p = np.float32([x]), np.float32([y])
        if crusted(*p)[0] < rng.uniform(.05, .7): continue
        z, A = surface(*p)
        if A['rough'][0] > .15 or A['pack'][0] > .1: continue
        s = .27 * (5.2 ** (rng.random() ** 1.7)); m = rng.integers(4, 7); th = np.sort(rng.uniform(0, 6.283, m) * .35 + np.arange(m) * 6.283 / m); rad = s * rng.uniform(.65, 1.1, m); P = np.stack([rad * np.cos(th), rad * np.sin(th) * rng.uniform(.6, 1)], -1); t = rng.uniform(.09, .22); tilt = rng.normal(0, .06, 2)
        lift = P @ tilt; z0 = z[0] + (.10 if k % 2 else -.01) - lift.min() * .3; q = P * .93; b = len(V); V += [(x + u, y + v, z0 + h - t) for (u, v), h in zip(q, lift)] + [(x + u, y + v, z0 + h + rng.uniform(-.012, .012)) for (u, v), h in zip(P, lift)] + [(x, y, z0 + .012)]
        F += [(b + i, b + (i + 1) % m, b + (i + 1) % m + m) for i in range(m)] + [(b + i, b + (i + 1) % m + m, b + i + m) for i in range(m)] + [(b + i + m, b + (i + 1) % m + m, b + 2 * m) for i in range(m)] + [(b, b + i + 1, b + i) for i in range(1, m - 1)]; k += 1
    if V:
        o = sk.mesh('CrustSlabs', [q for q in V], [(*f, f[2])[:3] for f in F], mat, True); m = o.modifiers.new('worn', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .022 if reach < 50 else .06; m.use_smooth_shade = True; m = o.modifiers.new('soft', 'SMOOTH'); m.factor = .6; m.iterations = 4

def ground(cam, look, half, near, mat, fine, far=9000):
    """One seamless sheet whose cells grow with distance, so there is detail wherever the lens can see it."""
    q = QUALITY; r = [near]
    while r[-1] < far: d = r[-1]; r.append(d + d * (fine if d < 90 else fine * (1 + 2.2 * min((d - 90) / 900, 1))) / q)
    r = np.array(r); n = int(2 * half / (fine * .42) * q); a = look + np.linspace(-half, half, n); R, A = np.meshgrid(r, a, indexing='ij'); X = (cam[0] + R * np.cos(A)).astype(np.float32); Y = (cam[1] + R * np.sin(A)).astype(np.float32)
    Z, at = surface(X, Y); lim = 70 * fine / .0035
    m = r < lim
    if m.any():      # crumbs and clods too small for the simulation grid
        x, y = X[m], Y[m]; at.update({k: np.zeros_like(Z) for k in ('crust', 'grain')}); rg = at['rough'][m] * (1 - at['ice'][m]); fade = smooth(lim, lim * .4, R[m]); g = np.abs(noise(x * 5.5, y * 5.5, 70) - .5) * .5 + (noise(x * 13, y * 13, 71) - .5) * .20 + (noise(x * 29, y * 29, 72) - .5) * .08
        # Three kinds of untouched surface: smooth powder, wind crust that breaks off in low steps, and grainy blown patches
        calm = (1 - np.clip(rg * 1.6, 0, 1)) * (1 - np.clip(at['pack'][m] * 2, 0, 1)) * (1 - at['ice'][m]); zone = crusted(x, y); H = 0; cr = 0
        ex, ey = x + (noise(x * 3.1, y * 3.1, 83) - .5) * .10 + (noise(x * 9, y * 9, 85) - .5) * .07, y + (noise(x * 3.1, y * 3.1, 84) - .5) * .10 + (noise(x * 9, y * 9, 86) - .5) * .07
        bury = .015 + .13 * smooth(.38, .62, noise(x / 1.9, y / 1.4, 87))      # powder has blown over about half of them
        for sc, off, thick in ((.62, 0, .15), (1.35, 40, .10)):      # big plates, then broken ones between them; corners crumbled round, every plate tilted its own way
            cell, edge, dx, dy = shards(ex * sc + off, ey * sc, 77 + off); lip = clamp01(edge / (.055 if sc < 1 else .11)); keep = (cell > (.24 if sc < 1 else .45)) * np.sqrt(1 - (1 - lip) ** 2); tx, ty = np.cos(cell * 400), np.sin(cell * 400)
            H = np.maximum(H, keep * (thick * (.5 + cell) + (dx * tx + dy * ty) * .16)); cr = np.maximum(cr, keep)
        H = np.logaddexp(H * 70, bury * 70 * smooth(.1, .6, zone)) / 70 - math.log(2) / 70; cr = cr * smooth(.0, .06, H - bury)
        solid = smooth(.05, .55, zone); grain = smooth(.40, .72, noise(x / 9, y / 6.5, 79)) * (1 - zone)
        Z[m] += (g * rg * .30 + (H * solid + (noise(x * 2.2, y * 2.2, 73) - .5) * .014 + (noise(x * 24, y * 24, 74) - .5) * .003 * grain) * calm) * fade; at['crust'][m] = cr * solid * calm; at['grain'][m] = grain * calm
        # A height field can only drape down a wall. Pushing the wall in and out sideways breaks it into lumps instead of streaks.
        k = int(m.sum()); z = Z[:k]; dr = np.gradient(z, axis=0) / np.gradient(R[:k], axis=0); da = np.gradient(z, axis=1) / (R[:k] * (a[1] - a[0])); st = np.hypot(dr, da); n_ = lambda f, s: noise((X[:k] + z * .8) * f, (Y[:k] - z * 1.15) * f, s) - .5
        push = -(n_(2.4, 90) * .22 + n_(6, 91) * .04) * (1 - at['crust'][:k]) * smooth(.5, 1.6, st) * (1 - .55 * at['ice'][:k]) * smooth(.40, .22, at['pack'][:k]) * fade.reshape(z.shape) / np.maximum(st, 1e-3); ca, sa = np.cos(A[:k]), np.sin(A[:k]); X[:k] += push * (dr * ca - da * sa); Y[:k] += push * (dr * sa + da * ca)
    at['dirt'] = trodden(X, Y)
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
    i = rng.choice(w.size, n, p=w / w.sum()); x = s.X.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell; y = s.Y.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell; S = lo * (hi / lo) ** (rng.random(n) ** 3.6); z, _ = surface(x.astype(np.float32), y.astype(np.float32))
    sk.scatter('Clods', np.stack([x, y, z + S * .30], -1), S, mat, 2, seed, .07, cleave=9)

def wall_crumbs(s, n, mat, lo=.018, hi=.10, seed=4):
    """Lumps that broke off the walls of the prints and stuck there, and a few that rolled onto the sole marks."""
    rng = np.random.default_rng(seed); g = np.hypot(*np.gradient(s.depth, s.cell)); w = (smooth(.8, 2, g) + .022 * (s.firm > .3) * (g < .8)) * (1 - s.ice); w = w.ravel().astype(float); i = rng.choice(w.size, n, p=w / w.sum()); x, y = s.X.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell, s.Y.ravel()[i] + rng.uniform(-.5, .5, n) * s.cell; S = lo * (hi / lo) ** (rng.random(n) ** 2.2); z = surface(x.astype(np.float32), y.astype(np.float32))[0]
    sk.scatter('WallCrumbs', np.stack([x, y, z + S * .15], -1), S, mat, 2, seed, .10, cleave=8)

def flakes(cam, look, half, groups, seed=2):
    """Falling snow as soft spots that face the lens. groups = (count, nearest, farthest, size, opacity); all of it leans the same way."""
    rng = np.random.default_rng(seed); Q, O = [], []; mat = sk.flake_mat(); wind = np.array([WIND[0], WIND[1], -.42])
    for n, r0, r1, size, op in groups:
        r = r0 * (r1 / r0) ** rng.random(n); a = look + rng.uniform(-half, half, n); e = rng.uniform(-.42, .42, n); d = np.stack([np.cos(a), np.sin(a), np.tan(e)], -1); P = np.array(cam) + d * r[:, None]; gz, _ = surface(P[:, 0].astype(np.float32), P[:, 1].astype(np.float32)); d /= np.linalg.norm(d, axis=1)[:, None]
        w = wind[None] + rng.normal(0, .10, (n, 3)); w -= (w * d).sum(1)[:, None] * d; w /= np.linalg.norm(w, axis=1)[:, None]; v = np.cross(d, w); S = size * rng.lognormal(0, .42, n); L = S * rng.uniform(1.05, 1.7, n)
        for i in np.nonzero(P[:, 2] - S > gz)[0]: p, s, u = P[i], w[i] * L[i] / 2, v[i] * S[i] / 2; Q.append([p - s - u, p + s - u, p + s + u, p - s + u]); O.append(rng.uniform(.6, 1.3) * op)
    return sk.wisps('Flakes', Q, mat, {'o': np.clip(O, 0, .75)})

def skim(cam, look, spec, mat, seed=6):
    """Sheets of powder hissing along the ground, lying along the wind. spec = (distance, count, length, height)."""
    rnd = random.Random(seed); Q = []; w = Vector((*WIND, 0))
    for dist, n, L, h in spec:
        for _ in range(n):
            a = look + rnd.uniform(-.6, .6); d = dist * rnd.uniform(.6, 1.5); x, y = cam[0] + d * math.cos(a), cam[1] + d * math.sin(a); l = w * L * rnd.uniform(.6, 1.4); u = Vector((0, 0, h * rnd.uniform(.6, 1.4))); p = Vector((x, y, height(x, y) - h * .15)); q = p + l; q.z = height(q.x, q.y) - h * .15; Q.append([p, q, q + u, p + u]) if clear(p, q) else None
    return sk.wisps('Skim', Q, mat)

def side_(a, b, c): return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
def clear(p, q):
    """A flat sheet of powder that cuts through a rock shows as a line, so none may touch one."""
    for ox, oy, s, _, n in OUT:
        a = np.array([ox - p[0], oy - p[1]]); d = np.array([q[0] - p[0], q[1] - p[1]]); t = np.clip(a @ d / max(d @ d, 1e-6), 0, 1)
        if np.hypot(*(a - d * t)) < s * 2.9: return False
    for e in FOLK:       # nor hang between the lens and somebody's boots
        c = EYE[:2]; w = (p[0] - q[0], p[1] - q[1]); p2, q2 = (p[0] + w[0] * .2, p[1] + w[1] * .2), (q[0] - w[0] * .2, q[1] - w[1] * .2)
        if side_(p2, q2, c) * side_(p2, q2, e) < 0 and side_(c, e, p2) * side_(c, e, q2) < 0: return False
    return True

def drift_sheets(cam, look, spec, mat, seed=3):
    """Snow running over the ground: thin soft sheets that face the camera. spec = (distance, count, width, height)."""
    if not spec: return
    rnd = random.Random(seed); Q = []
    for dist, n, w, h in spec:
        for _ in range(n):
            a = look + rnd.uniform(-.65, .65); d = dist * rnd.uniform(.7, 1.4); x, y = cam[0] + d * math.cos(a), cam[1] + d * math.sin(a); s = Vector((math.sin(a), -math.cos(a), 0)) * w * rnd.uniform(.6, 1.3) / 2; z = height(x, y) - h * .16; H = h * rnd.uniform(.5, 1.4); c = Vector((x, y, z)); up = Vector((0, 0, H)); Q.append([c - s, c + s, c + s + up, c - s + up]) if clear(c - s, c + s) else None
    return sk.wisps('Drift%d' % seed, Q, mat)

def plumes(pts, mat, L, H, seed=5):
    """Banners of snow torn off a crest by the wind."""
    rnd = random.Random(seed); Q = []; w = Vector((*WIND, 0))
    for p in pts: p = Vector(p); l = w * L * rnd.uniform(.6, 1.5); h = Vector((0, 0, H * rnd.uniform(.6, 1.3))); b = p - l * .12 - h * .30; Q.append([b, b + l + h * .22, b + l + h * 1.5, b + h * .75])
    return sk.wisps('Plume%d' % seed, Q, mat)

# ---------- everything around the station ----------
def bank():
    """Register what stands in the snow, so the terrain can drift against it."""
    X = STATION; drifts.clear(); P = [(X - 58, -53, 9, 4.2), (X - 68, -72, 7, 3.4), (X - 76, 47, 10, 4.6), (X - 92, -49, 7, 3.6), (X - 30, 84, 8, 4), (X - 34, -58, 3.4, 2), (X - 46, -62, 4, 2.2), (X - 74, -40, 4, 2), (X - 70, 38, 3.4, 2), (X - 66, 33, 4, 2.2), (X - 112, 40, 4, 2), (X - 34, 62, 12, 5), (X - 5, 60, 14, 4)]
    P += [(X - q, 25 * (-1) ** i + 3, 1.5, 1.7) for i, q in enumerate((60, 118, 178, 238, 300))] + [(X - 170, 62, 1.5, 1.6), (X - 96, -72, 1.5, 1.6), (X - 62, 104, 4, 2.5)] + [(X - 8, y, 4, 4) for y in (-66, -92, -118)]
    drifts.extend(P + [(x, y, s * 1.05, s * .42) for x, y, s, _, _ in OUT if s < 60])

FOLK = [(STATION - 38, 17), (STATION - 45, 11), (STATION - 88, -15), (STATION - 99, 9)]; EYE = [0, 0, 0]
def miner(x, y, rot, coat, pose, seed, lamp, load):
    """Stands a miner in the snow, not on it: boots 12 cm down, with a collar of pushed-up crumbs round each."""
    a = math.radians(rot); ca, sa = math.cos(a), math.sin(a); F = [(x + ca * (fx + .5) - sa * k * 1.2, y + sa * (fx + .5) + ca * k * 1.2) for k, (fx, _) in zip((-1, 1), sb.POSES[pose]['foot'])]; z = min(height(*f) for f in F) - 1.2; sb.person(x, y, z, rot, coat, pose, seed, lamp, load)
    rng = np.random.default_rng(seed); n = 260; f = np.array(F)[rng.integers(0, 2, n)]; th = rng.uniform(0, 6.283, n); q = 1 + rng.exponential(.28, n); X, Y = f[:, 0] + q * (1.35 * np.cos(th) * ca - .85 * np.sin(th) * sa), f[:, 1] + q * (1.35 * np.cos(th) * sa + .85 * np.sin(th) * ca); S = .06 * 5 ** (rng.random(n) ** 1.6) / q ** .5
    sk.scatter('Collar', np.stack([X, Y, surface(X.astype(np.float32), Y.astype(np.float32))[0] + S * .1], -1), S, bpy.data.materials.get('Snow'), 2, seed, .10, cleave=8)

def station(small=True):
    sb.mats(); sb.deepcut((STATION, 0, 0)); rnd = random.Random(11); X = STATION
    g = lambda x, y: height(x, y)
    for x, y, h, sd, ds, up in ((X + 46, -72, 112, 1, True, 1), (X + 74, -20, 88, 2, False, 1), (X + 60, 96, 74, 3, True, 1), (X - 62, 104, 78, 4, False, 0)): sb.mast(x, y, 132 if up else g(x, y), h, sd, rnd.uniform(-2, 2), ds)
    sb.cable((X + 46, -72, 215), (X - 62, 104, 72), 26, .28, 13, 1); sb.cable((X - 62, 104, 66), (X - 14, 50, 26), 7, .22, 8, 2); sb.cable((X - 62, 104, 58), (X - 170, 62, 26 + g(X - 170, 62)), 8, .2, 14, 3); sb.cable((X - 8, -46, 47), (X - 96, -72, 27 + g(X - 96, -72)), 7, .2, 12, 4)
    for x, y in ((X - 170, 62), (X - 96, -72)): sb.pole(x, y, g(x, y), 28, False, (rnd.uniform(-6, 6), rnd.uniform(-6, 6)))
    for i, x in enumerate((X - 60, X - 118, X - 178, X - 238, X - 300)): y = 25 * (-1) ** i + 3; sb.pole(x, y, g(x, y), 25, True, (rnd.uniform(-7, 7), rnd.uniform(-7, 7)))
    for dx, dy, s, r, t, m in ((-58, -53, (17, 11, 10), 14, (4, -7), 'TEAL'), (-68, -72, (13, 10, 9), -28, (-9, 6), 'OCHRE'), (-57, -53, (10, 8, 7), 40, (0, 0), 'GREY'), (-76, 47, (18, 12, 11), -20, (8, 10), 'TEAL'), (-92, -49, (12, 9, 8), 63, (-14, 3), 'GREY'), (-30, 84, (15, 11, 10), 8, (3, 3), 'OCHRE')):
        x, y = X + dx, dy; sb.crate(x, y, g(x, y) - 2.6 + (9.8 if dx == -57 else 0), s, r, t, m)
    for dx, dy, r, m, lift in ((-34, -58, (0, 0, 0), 'OCHRE', -1), (-29, -65, (3, 2, 40), 'TEAL', -1.4), (-46, -62, (88, 0, 30), 'OCHRE', 1.4), (-74, -40, (76, 10, -50), 'OCHRE', .4), (-70, 38, (0, 9, 0), 'GREY', -3), (-66, 33, (90, 0, 72), 'OCHRE', 1.0), (-112, 40, (70, 20, 10), 'TEAL', -.6), (-24, 36, (0, 0, 0), 'OCHRE', -1.5)):
        x, y = X + dx, dy; sb.drum(x, y, g(x, y) + lift, r, m)
    # Icicles along the top beams of the portal
    A = sb.grow(1.0)
    for i in range(80): j = rnd.choice((1, 2, 2, 3)); u = rnd.random(); y = A[j][0] + (A[j + 1][0] - A[j][0]) * u; z = A[j][1] + (A[j + 1][1] - A[j][1]) * u; L = rnd.uniform(1, 7) * rnd.random() + .8; kit.tube('Icicle', (X - 10.6 + rnd.uniform(0, 1), y, z + .4), (X - 10.6, y, z - L), .32, ICE[0], 7, r1=.03, bevel=0)
    # People, for size
    for dx, y, rot, c, p, sd, lamp, load in ((-38, 17, 205, 'RUST', 'stand', 3, False, False), (-45, 11, 28, 'PINE', 'stand', 5, True, False), (-88, -15, 12, 'RUST', 'walk', 8, True, True), (-99, 9, -4, 'UMBER', 'haul', 9, False, True)): miner(X + dx, y, rot, c, p, sd, lamp, load)
    sb.ore_sled(X - 141, 3 + 4 * math.sin((X - 141) / 47), g(X - 141, 5) + .35, 2)
    def shed(i, rnd):
        while True:
            k = rnd.random() ** 1.3 * (len(GOUGE) - 1.6); j = int(k); a = GOUGE[j] + (GOUGE[j + 1] - GOUGE[j]) * (k - j); x, y = a[0] + rnd.gauss(0, 34), a[1] + rnd.gauss(0, 20)
            if clear((x, y), (x + 1, y)): return x, y, g(x, y), rnd.uniform(12, 40)
    sb.debris(shed, 30)
    # Ice fallen from the glacier, half drifted over
    rng = np.random.default_rng(12); y = np.r_[rng.uniform(-420, -60, 130), rng.uniform(95, 360, 90)]; x = cliff_x(y) - 4 - rng.exponential(17, len(y)); S = np.clip(1.3 * rng.pareto(1.6, len(y)) + 1.0, 1, 15); z = terrain(x.astype(np.float32), y.astype(np.float32)); sk.scatter('IceFall', np.stack([x, y, z + S * .18], -1), S, ICE[1], 3, 5, .03, cleave=11, attrs={'cav': rng.uniform(.3, .8, len(y))})
    kit.point((X + 6, -34, 96), 9000, (1, .5, .2), 3)
ICE = [None, None]
def ice_simple():
    m, g = sk.material('Icicle'); return sk.finish(m, g, g.node('BsdfPrincipled', {'Base Color': (.55, .74, .84), 'Roughness': .12, 'IOR': 1.31, 'Transmission Weight': .35}))

def boulders(rock, spots):
    for i, (x, y, s, t, n) in enumerate(spots): crag(x, y, s, 200 + i * 7, rock, t, n)
OUT = [(150, 330, 30, 1.7, 5), (105, 395, 44, 1.6, 6), (210, 300, 14, 1.3, 4), (1500, 620, 90, 1.5, 6), (205, -215, 15, 1.2, 4), (330, -185, 30, 1.7, 5), (900, 330, 80, 1.6, 6), (150, 118, 7, 1.2, 4), (118, -70, 5, 1.0, 3), (1050, 1250, 130, 1.5, 6), (-90, 300, 26, 1.5, 5), (-120, -30, 14, 1.4, 5)]
RIDGE = lambda: [(STATION - 6 + random.uniform(0, 20), y, 130 + random.uniform(-14, 12)) for y in range(-420, 60, 34)]

def tint_fins(nt):
    """Hottest at the muzzle: yellow-orange there, falling to deep red at the body, every rim darker than its root."""
    L = nt.links; N_ = nt.nodes; x = N_['Separate XYZ'].outputs['X']; mr = N_.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; L.new(x, mr.inputs[0]); mr.inputs[1].default_value = 1.75; mr.inputs[2].default_value = 2.45; r = mr.outputs[0]
    for sock, lo, hi in ((6, (.42, .004, .0005, 1), (1, .055, .002, 1)), (7, (1, .045, .002, 1), (1, .62, .11, 1))):
        c = N_.new('ShaderNodeMix'); c.data_type = 'RGBA'; L.new(r, c.inputs[0]); c.inputs[6].default_value = lo; c.inputs[7].default_value = hi; L.new(c.outputs[2], N_['Mix.004'].inputs[sock])
    e = N_['Principled BSDF'].inputs['Emission Strength']; old = e.links[0].from_socket; k = N_.new('ShaderNodeMapRange'); L.new(r, k.inputs[0]); k.inputs[3].default_value = .26; k.inputs[4].default_value = 2.4; m = N_.new('ShaderNodeMath'); m.operation = 'MULTIPLY'; L.new(old, m.inputs[0]); L.new(k.outputs[0], m.inputs[1]); L.new(m.outputs[0], e)

def daylight(cam, heat):
    """Scene-only adjustments to the finished KR-4 so it holds up in open daylight. blaster.py itself is untouched."""
    root = bpy.data.objects['Blaster']; parts = [o for o in root.children_recursive]; col = bpy.data.collections.new('KR4 lights'); [col.objects.link(o) for o in parts if o.type != 'LIGHT']; bpy.context.view_layer.update(); M = root.matrix_world; at = lambda p: tuple(M @ Vector(p)); nodes = lambda n: bpy.data.materials[n].node_tree.nodes
    # Paint: same chips, scratches and soot, colour moved to its cool blue-grey; edges brighter; more rime on top
    for name, dark, light in (('BlackPaint', (.040, .054, .074), (.074, .098, .130)), ('OiledSteel', (.062, .070, .082), (.112, .124, .140)), ('Parkerized', (.044, .054, .060), (.080, .096, .104))):
        n = nodes(name); n['Mix'].inputs[6].default_value = (*dark, 1); n['Mix'].inputs[7].default_value = (*light, 1); n['Mix.002'].inputs[7].default_value = (.56, .58, .61, 1); n['Math.032'].inputs[1].default_value = 1.25
    def lamp(kind, p, tgt, e, c, size=1, sy=None):       # lights only the gun
        o = kit.area(at(p), at(tgt), size, e, c, sy) if kind == 'A' else kit.point(at(p), e, c, size); o.visible_camera = False; o.light_linking.receiver_collection = col; return o
    lamp('A', (.6, .3, -2.4), (.6, 0, .4), 26, (.50, .70, 1), 4, 2)              # snow bounce from below
    lamp('A', (-.8, 2.6, 2.2), (.6, 0, .5), 34, (.62, .80, 1), 4.5, .7); lamp('A', (2.6, -.6, 3.0), (.8, 0, .6), 16, (.80, .90, 1), 3, .5)      # sky along the flat side and the spine
    k = max(0, (heat - .35) / .55)
    if k > .2:
        f = nodes('FinSteel'); b = f['Principled BSDF']; f['Math.018'].inputs[1].default_value = 1.75 * (1 + 2.6 * k); f['Map Range.009'].inputs[2].default_value = .52; tint_fins(bpy.data.materials['FinSteel'].node_tree)
        c = nodes('BarrelCore')['Mix.001']; c.inputs[6].default_value = (1, .30, .02, 1); c.inputs[7].default_value = (1, .66, .16, 1); h = nodes('BarrelCore')['Math.007']; h.inputs[1].default_value = h.inputs[1].default_value * (1 + 2.8 * k)
        for p, e, s in (((1.62, .30, .62), 1.2, .06), ((1.70, 0, .95), 1.6, .08), ((1.95, .34, .40), 2.8, .08), ((2.4, .36, .55), 2.0, .1), ((1.45, .42, .78), 1.6, .1)): lamp('P', p, None, e * k * k, (1, .20, .025), s)
        # Heat shimmer: clear air that bends light a little above the fins
        m, g = sk.material('Shimmer'); s, t = g.attr('s'), g.attr('t'); n = g.bump(g.noise(g.vec(s * 7, t * 4, 3), 1, 3, .5, .8), .9, .05); air = g.node('BsdfRefraction', {0: (1, 1, 1), 'Roughness': 0.0, 'IOR': 1.005, 'Normal': n}); a = s.step(0, .25) * s.step(1, .75) * t.step(0, .15) * t.step(1, .35); sk.finish(m, g, g.shade(a, g.node('BsdfTransparent'), air), False)
        view = (Vector(at((2.4, 0, .8))) - Vector(cam)).normalized(); up = Vector((0, 0, 1)); side = view.cross(up).normalized(); c0 = Vector(at((2.45, 0, .62))); sk.wisps('Shimmer', [[c0 - side * .62, c0 + side * .62, c0 + side * .7 + up * 1.15, c0 - side * .7 + up * 1.15]], m)
        st = sk.wisp_mat('FinSteam', (.80, .82, .88), .85 * k, (1.1, 1.8), 33); Q = []; drift = Vector((.10, -.34, 1))
        for i in range(3): p = Vector(at((2.0 + i * .42, 0, .62))); L = 1.1 + .4 * (i % 2); Q.append([p - side * .24, p + side * .24, p + drift * L + side * .55, p + drift * L - side * .55])
        sk.wisps('FinSteam', Q, st)

def scene(view, heat=0, fire=0):
    random.seed(1); np.random.seed(1); patches.clear(); drifts.clear(); CRUST.clear(); wz = height(*WRECK); bank(); H = sk.HAZE; H.update(start=60, dist=11000, low=1500, height=60, amount=1.0); close = view in ('tracks', 'crater'); opts = dict(bloom=.7, exposure={'tracks': .12, 'crater': .22, 'base': .20}.get(view, .02))
    # ---- run the simulation first: everything else sits on its result ----
    if view == 'tracks':
        CRUST.extend(((16.2, 5.2, 4.2, 2.6), (20.5, -8.6, 3.6, 3.4))); s = SnowField((46, 24), .035, DEPTH, (2, -11), 4); walk(s, [(8.6, -1.5), (16, .2), (26, 2.2), (47, 7.5)], seed=5); walk(s, [(30, -11), (33, -2), (47, 4)], seed=8, weight=.8); s.update(.2); patches.append(s)
        t = SnowField((190, 80), .28, DEPTH, (47, -30), 5); walk(t, [(48, 7.7), (90, 20), (150, 22), (236, 6)], seed=9); t.update(.1); patches.append(t); cam = (5.4, -3.5, 10.0); tgt = (12.1, -.35, .2); lens = 24; look = math.atan2(3.6, 17)
    elif view == 'crater':
        s = SnowField((34, 34), .05, DEPTH, (-15, -17), 7); walk(s, [(-14, 9), (4, 8), (18, 13)], seed=4); s.update(3, (6, -3)); s.shoot((8, -7.5, 0), (1, .2, -.5), .5); s.update(9, (4, -2)); s.shoot((0, 0, 0), (.9, .25, -.6), 1.5); s.update(.35); patches.append(s); cam = (-7.2, -3.4, 7.6); tgt = (.5, .1, -.55); lens = 29; look = math.atan2(4.3, 10.8)
    elif view == 'fps':
        s = SnowField((80, 60), .10, DEPTH, (2, -30), 7); walk(s, [(3, 4.2), (30, 5), (82, -1)], seed=2); walk(s, [(3, 10), (22, 14), (46, 11), (82, 3)], seed=6, weight=.85); s.update(4, (6, -9))
        for x, y, e, dt in ((62, -14, 2.0, 5), (47, 18, 1.4, 5), (33, -8.5, 1.3, 3), (21, -1.2, 1.0, 9), (39, 1.5, 3.8, .3)): s.shoot((x, y, 0), (1, -.05, -.32), e); s.update(dt)
        patches.append(s); t = SnowField((332, 90), .35, DEPTH, (81, -45), 9); walk(t, [(82, -1), (170, 6), (260, -4), (410, 1)], seed=3); walk(t, [(82, 3), (200, 10), (300, 2), (410, -3)], seed=4); t.shoot((104, 14, 0), (1, 0, -.4), 5); t.shoot((128, -12, 0), (1, 0, -.4), 3); t.update(9); patches.append(t); cam = (0, 0, 17); tgt = (60, 5, 13.0); lens = 25; look = .07
    elif view == 'base':
        t = SnowField((190, 110), .22, DEPTH, (222, -62), 9)
        for i, (y0, y1) in enumerate(((-52, 2), (-44, -4), (6, 3), (14, -2), (-30, 0), (1, 6), (9, 9), (4, -5), (10, 1), (-3, 4))): walk(t, [(224, y0), (320, y1 * 2 + y0 * .3), (411, y1)], seed=30 + i)
        t.shoot((318, -34, 0), (1, 0, -.4), 5); t.update(9); patches.append(t); cam = (262, -76, 17); tgt = (424, 9, 33); lens = 27; look = math.atan2(85, 162)
    else: cam = (-140, -350, 74); tgt = (700, 420, 88); lens = 28; look = math.atan2(770, 840)
    cam = (cam[0], cam[1], cam[2] + (height(cam[0], cam[1]) if view != 'vista' else 0)); 
    if view != 'vista': tgt = (tgt[0], tgt[1], tgt[2] + (0 if view == 'base' else height(3.5, 3.5) if view == 'crater' else float(terrain(np.array([tgt[0]]), np.array([tgt[1]]))[0])))
    EYE[:] = cam; H['low'] = 3600 if view == 'vista' else 1500; H['start'] = {'tracks': 30, 'crater': 25, 'vista': 150}.get(view, 80)
    # ---- materials, light, air ----
    pl = {'vista': (24, 19), 'fps': (-14, 15), 'base': (8, 24)}.get(view); sk.world(pl); sk.sun({'crater': 5.0, 'fps': 6.2}.get(view, 8.5), el={'vista': 11}.get(view, sk.SUN_EL))
    snow = sk.snow_mat('Snow', view != 'vista', .6 if close else 0, .12, .14, **({'glow': .38} if view == 'fps' else {})); rock = sk.rock_mat('Basalt', .32); peak = sk.rock_mat('Peaks', .0045, .60, .17, True); ICE[0] = ice_simple(); ICE[1] = sk.glacier_mat()
    ground(cam, look, {'tracks': 1.75, 'crater': 1.25}[view] if close else .80 if view != 'vista' else .72, {'tracks': 1.6, 'crater': 1.6, 'vista': 90, 'base': 14, 'fps': 7}[view], snow, .0034 if close else .0032, 260 if close else 9000)
    q0 = QUALITY; globals()['QUALITY'] = q0 * (.25 if close else 1); mountains(peak); cliff(ICE[1]); globals()['QUALITY'] = q0; station(); boulders(rock, OUT)
    sb.wreck((*WRECK, wz + 26), (6, 1.5, -12), 1.45)
    dust = sk.wisp_mat('Dust', (.44, .45, .60), .55, (2.6, 1.0)); lit = sk.wisp_mat('DustLit', (.88, .66, .62), .60, (2.2, 1.3), 4); random.seed(4)
    plumes(RIDGE(), lit, 130, 34); steam = sk.wisp_mat('Steam', (.80, .62, .60), .75, (1.6, 1.4), 9); plumes([(STATION + 6, -34, 94), (STATION + 6, -34, 97), (STATION + 6, -42, 85)], steam, 90, 30, 8)
    if not close: drift_sheets(cam, look, {'vista': ((700, 9, 420, 26), (1500, 10, 900, 60), (3200, 8, 2400, 170)), 'base': ((60, 4, 60, 5), (130, 8, 120, 9)), 'fps': ()}[view], dust)
    else: drift_sheets(cam, look, ((70, 5, 70, 5), (200, 8, 180, 14)), dust)
    fl = {'vista': ((420, 60, 260, .42, .45), (700, 260, 900, 1.1, .40), (5, 22, 40, 2.2, .14)), 'fps': ((800, 28, 160, .10, .50), (150, 9, 28, .065, .45)), 'base': ((800, 28, 170, .11, .50), (130, 9, 28, .075, .42), (7, 3.2, 6, .30, .13))}.get(view, ((260, 10, 60, .035, .50), (60, 5, 10, .030, .40), (5, 2.2, 3.4, .16, .12)))
    flakes(cam, look, .75, fl); thin = sk.wisp_mat('Thin', (.60, .62, .74), .55, (3.4, .9), 12, 7); warm = sk.wisp_mat('ThinLit', (.98, .84, .76), .42, (4.2, .9), 15, 7)
    sp = {'vista': ((520, 16, 260, 7), (1100, 14, 520, 16)), 'fps': ((45, 10, 34, 1.3), (300, 12, 150, 5)), 'base': ((60, 10, 40, 1.8), (120, 12, 80, 3.2)), 'tracks': ((48, 8, 30, 1.3), (90, 10, 60, 2.4))}.get(view, ((22, 6, 16, .7),)); skim(cam, look, sp, thin); skim(cam, look, sp, warm, 7)
    # ---- per view ----
    loose = sk.snow_mat('Loose', True, .6 if close else 0, .10, .10)
    if view in ('tracks', 'fps'): clods(patches[0], 2300 if view == 'tracks' else 4200, loose, .025 if close else .04, .17 if close else .30)
    if view == 'tracks': wall_crumbs(patches[0], 1500, loose)
    if view in ('tracks', 'fps'): slabs(cam, look, 34 if view == 'tracks' else 60, 34 if view == 'tracks' else 70, loose)
    if view == 'crater':
        clods(s, 5200, loose, .014, .12); z0 = height(3.5, 3.5); c = np.array([.35, .1, z0 - .7]); rg = np.random.default_rng(21); lean = np.array([.45, .12]); rays = np.sort(rg.uniform(0, 6.283, 17)); reach = rg.uniform(.55, 1.25, 17)
        def throw(n, v0, spread, seed, el=(.30, 1.0)):       # everything leaves along the same few rays, which is what makes streaks
            q = np.random.default_rng(seed); k = q.integers(0, 17, n); th = rays[k] + q.normal(0, spread, n); e = q.uniform(*el, n); v = v0 * reach[k] * q.uniform(.12, 1, n) ** .75; d = np.stack([np.cos(th) * np.cos(e) + lean[0] * .5, np.sin(th) * np.cos(e) + lean[1] * .5, np.sin(e)], -1)
            P = c + d * v[:, None] + np.stack([np.cos(th), np.sin(th), th * 0], -1) * 1.5; P[:, 2] -= v * v * .06; return P, d
        P, d = throw(15000, 5.2, .055, 12); ok = P[:, 2] > z0 + .05; S = .0040 * rg.lognormal(0, .55, ok.sum()); sk.scatter('Dustgrains', P[ok], S, sk.powder_mat('Grains', (.62, .65, .69)), 1, 3, .3, d[ok] * (S * 3)[:, None])
        P, d = throw(34, 4.0, .10, 14, (.45, 1.1)); ok = P[:, 2] > z0 + .4; sk.scatter('Slabs', P[ok], rg.uniform(.10, .34, ok.sum()), loose, 3, 5, .03, cleave=7, squash=.34)
        th = rg.uniform(0, 6.283, 46); q = rg.uniform(3.2, 7.5, 46); X, Y = (q * np.cos(th) + .4).astype(np.float32), (q * np.sin(th) + .1).astype(np.float32); S = rg.uniform(.10, .38, 46); sk.scatter('Fallen', np.stack([X, Y, surface(X, Y)[0] + S * .16], -1), S, loose, 3, 6, .03, cleave=7, squash=.32)
        st = [sk.streak_mat('Streak%d' % i, col, dn, (5, 1.3), i) for i, (col, dn) in enumerate((((.60, .64, .75), .62), ((.98, .86, .78), .55)))]; view_d = Vector((math.cos(look), math.sin(look), -.55)).normalized()
        for m, mat in enumerate(st):
            Q = []
            for k in range(17):
                if k % 2 != m and k % 5: continue
                e = rg.uniform(.60, 1.05); d = Vector((math.cos(rays[k]) * math.cos(e) + lean[0] * .5, math.sin(rays[k]) * math.cos(e) + lean[1] * .5, math.sin(e))).normalized(); a = Vector((math.cos(rays[k]) * 1.9 + .35, math.sin(rays[k]) * 1.9 + .1, z0 + .30)); L = 4.6 * reach[k]; w = d.cross(view_d).normalized(); Q.append([a - w * .22, a + w * .22, a + d * L + w * 1.05, a + d * L - w * 1.05])
            sk.wisps('Streaks%d' % m, Q, mat)
        i = np.argmax(s.heat); hx, hy = float(s.X.flat[i]), float(s.Y.flat[i]); kit.point((hx - .3, hy, height(hx, hy) + .7), 22, (1, .30, .06), .4).visible_glossy = False
        steam2 = sk.wisp_mat('BowlSteam', (.60, .63, .72), .30, (1.3, 1.7), 20, 8, (.92, .60, .42)); Q = []; f = Vector((math.sin(look), -math.cos(look), 0)); b = Vector((math.cos(look), math.sin(look), 0))
        for k in range(7): o = Vector((.4, .1, z0 - 1.6)) + b * rg.uniform(-.5, 1.2) + f * rg.uniform(-.5, .5); s_ = f * rg.uniform(.7, 1.3); u = Vector((WIND[0] * .45, WIND[1] * .45, 1)) * rg.uniform(2.6, 5.4); Q.append([o - s_, o + s_, o + s_ * 1.5 + u, o - s_ * 1.5 + u])
        sk.wisps('BowlSteam', Q, steam2)
    if view == 'fps':
        import blaster; hot = heat or .55; blaster.build(hot, fire, loc=(cam[0] + 3.9, -1.10, cam[2] - 1.50), rot=(1, 1.5, 5.0)); kit.parent = None; daylight(cam, hot)
        i = np.argmax(np.where(patches[0].X < 50, patches[0].heat, 0)); hx, hy = float(patches[0].X.flat[i]), float(patches[0].Y.flat[i]); kit.point((hx - .8, hy, height(hx, hy) + 1.0), 22, (1, .30, .05), .4).visible_glossy = False
    F = {'tracks': (.7, 12), 'crater': (.55, 10.8), 'fps': (2.2, 45)}.get(view, (None, None)); o = kit.camera(cam, tgt, lens, F[0], F[1]); o.data.clip_end = 60000; o.data.clip_start = .1
    c = kit.scene.cycles; c.transparent_max_bounces = 40; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.caustics_reflective = c.caustics_refractive = False
    return opts
