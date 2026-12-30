# The snow mechanic: a height field you can walk on, shoot, melt and let the wind refill. Numpy only, no Blender.
# 1 unit = 10 cm. Every field is one 2D texture, so this ports straight to a render target / compute shader.
#   mass   snow per cell, counted as depth of solid ice (this is what is conserved)
#   depth  how high the snow stands. density = mass / depth: .30 = fresh powder, .80 = trodden hard
#   heat   0..1+ glow left by a bolt      wet    melted water waiting to refreeze     ice  0..1 glassy crust
#   bond   0..1 grains pressed into each other, so walls beside a boot or a blast stand up without being dense
#   firm   0..1 how hard the top ~12 cm is pressed. A boot crushes the layer right under it, not the whole snowpack evenly
#   rough  0..1 how broken up the surface is (only used for looks: crumbs, clods, sparkle)
import numpy as np

LOOSE, HARD = .30, .80

def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1274126177) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff).astype(np.float32) / 65535

def noise(x, y, seed=0):
    """Smooth gradient noise, about 0..1 around .5. Each seed is turned by its own angle so octaves never line up."""
    k = seed * 1.7 + .6; c, s = np.cos(k), np.sin(k); x, y = x * c - y * s, x * s + y * c
    ix, iy = np.floor(x), np.floor(y); fx, fy = x - ix, y - iy; ix, iy = ix.astype(np.int64), iy.astype(np.int64)
    sx, sy = (f * f * f * (f * (f * 6 - 15) + 10) for f in (fx, fy)); g = []
    for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)):
        a = _hash(ix + i, iy + j, seed) * 6.2831853; g.append(np.cos(a) * (fx - i) + np.sin(a) * (fy - j))
    return np.clip(.5 + .75 * ((g[0] + (g[1] - g[0]) * sx) * (1 - sy) + (g[2] + (g[3] - g[2]) * sx) * sy), 0, 1)

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def clamp01(x): return np.clip(x, 0, 1)

def plates(x, y, seed=0):
    """Splits the plane into irregular slabs. Returns (random number per slab, distance to the nearest crack)."""
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); d1 = np.full(np.shape(x), 9., np.float32); d2 = d1.copy(); who = np.zeros_like(d1)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            px, py = ix + i + _hash(ix + i, iy + j, seed), iy + j + _hash(ix + i, iy + j, seed + 1); d = np.hypot(px - x, py - y); new = d < d1
            d2 = np.where(new, d1, np.minimum(d2, d)); who = np.where(new, _hash(ix + i, iy + j, seed + 2), who); d1 = np.where(new, d, d1)
    return who, d2 - d1

def capsule(u, v, u0, r0, u1, r1):
    """Signed distance to two circles joined by a skin: heel at u0, ball of the foot at u1."""
    h = u1 - u0; p = np.abs(v); q = u - u0; b = (r0 - r1) / h; a = np.sqrt(1 - b * b); k = -b * p + a * q
    d = p * a + q * b - r0
    d = np.where(k < 0, np.hypot(p, q) - r0, d); return np.where(k > a * h, np.hypot(p, q - h) - r1, d)

class SnowField:
    def __init__(self, size=(40, 40), cell=.1, depth=4.5, origin=(0, 0), seed=1):
        nx, ny = int(round(size[0] / cell)), int(round(size[1] / cell))
        self.cell, self.origin, self.seed = cell, np.array(origin, float), seed
        self.X = (origin[0] + (np.arange(nx) + .5) * cell)[:, None].repeat(ny, 1).astype(np.float32)
        self.Y = (origin[1] + (np.arange(ny) + .5) * cell)[None].repeat(nx, 0).astype(np.float32)
        self.depth = np.full((nx, ny), depth, np.float32) if np.isscalar(depth) else np.array(depth, np.float32)
        self.mass = self.depth * LOOSE
        self.heat, self.wet, self.ice, self.bond, self.firm, self.rough = (np.zeros((nx, ny), np.float32) for _ in range(6))
        self.lost = 0.0          # vapour and spray that left the world, in the same unit as total()
        self.count = 0

    # ---- reading ----
    @property
    def density(self): return np.where(self.depth > 1e-4, self.mass / np.maximum(self.depth, 1e-4), LOOSE)
    @property
    def pack(self):
        """What a foot or a shader meets: the hardness of the surface layer, or of the whole column if that is harder."""
        return np.maximum(np.clip((self.density - LOOSE) / (HARD - LOOSE), 0, 1), self.firm)
    def total(self): return float((self.mass.sum(dtype=np.float64) + self.wet.sum(dtype=np.float64)) * self.cell ** 2)
    def volume(self): return float(self.depth.sum(dtype=np.float64) * self.cell ** 2)

    def _win(self, p, r):
        i = ((np.asarray(p[:2], float) - self.origin) / self.cell).astype(int); n = int(r / self.cell) + 2
        return tuple(slice(max(0, min(k - n, m)), max(0, min(k + n, m))) for k, m in zip(i, self.depth.shape))

    def sample(self, f, x, y):
        """Bilinear read; returns 0 outside the field."""
        i = (np.asarray(x) - self.origin[0]) / self.cell - .5; j = (np.asarray(y) - self.origin[1]) / self.cell - .5
        n, m = f.shape; ok = (i >= 0) & (j >= 0) & (i < n - 1) & (j < m - 1); i, j = np.where(ok, i, 0), np.where(ok, j, 0)
        a, b = i.astype(int), j.astype(int); s, t = i - a, j - b
        return np.where(ok, (f[a, b] * (1 - s) + f[a + 1, b] * s) * (1 - t) + (f[a, b + 1] * (1 - s) + f[a + 1, b + 1] * s) * t, 0)

    # ---- moving snow about ----
    def _take(self, w, dm):
        """Remove mass from a window at its own density; returns what was really removed."""
        dm = np.minimum(np.maximum(dm, 0), self.mass[w] * .995); keep = 1 - dm / np.maximum(self.mass[w], 1e-6)
        self.depth[w] *= keep; self.mass[w] *= keep; return dm

    def _give(self, w, weight, amount, density=.42, cap=.5):
        """Drop `amount` of mass (summed over cells) spread by weight. No spot rises more than about `cap`; the excess tumbles further out."""
        s = float(weight.sum())
        if s <= 0: return self._lose(amount)
        dm = weight / s * amount; top = cap * density
        for p in (.6, .35, .2):
            soft = top * np.tanh(dm / top); left = float((dm - soft).sum())
            if left < 1e-6 * amount: break
            wide = weight ** p; dm = soft + wide * (left / float(wide.sum()))
        self.mass[w] += dm; self.depth[w] += dm / density
        self.rough[w] = np.clip(self.rough[w] + dm * 9, 0, 1)
    def _lose(self, cells): self.lost += float(cells) * self.cell ** 2

    def step(self, pos, direction, weight=1.0, side=1):
        """Plant a boot. pos = centre of the sole, weight 1 = a person with kit, side +1 left / -1 right."""
        d = np.array(direction[:2], float); d /= np.hypot(*d); self.count += 1; sd = self.seed * 31 + self.count
        w = self._win(pos, 5.5); X, Y = self.X[w], self.Y[w]
        if not X.size: return 0.0
        rx, ry = X - pos[0], Y - pos[1]; u = rx * d[0] + ry * d[1]; v = (-rx * d[1] + ry * d[0]) * side
        # Snow tears rather than cuts, so the outline wobbles a little.
        tear = (noise(X * 2.2, Y * 2.2, sd) - .5) * .13 + (noise(X * 7, Y * 7, sd + 1) - .5) * .08
        # Outline of a winter boot, 33 cm: narrow heel, waisted arch, broad toe, bent slightly inward.
        c = .10 * np.cos(u * 1.3) - .06; half = .50 + .20 * smooth(-.35, .75, u) - .13 * np.exp(-((u + .28) / .42) ** 2); s = np.maximum(capsule(u, v + c, -1.06, .50, .88, .70), np.abs(v + c) - half)
        h, rho = self.depth[w].copy(), self.density[w]; pack = self.pack[w]
        here = s < 0
        if not here.any(): return 0.0
        h0, p0 = float(np.median(h[here])), float(pack[here].mean())
        sink = min(h0 * .45, 1.29 * weight ** .6) * (1 - .88 * p0)          # packed snow holds you up
        # Sole: heel strikes deepest, arch rides high, and bar lugs leave a tread.
        lug = smooth(-.35, .25, np.cos((u + .22 * np.abs(v)) * 2 * np.pi / .30)) * smooth(.22, .36, noise(X * 2.6, Y * 2.6, sd + 12)) * smooth(-.05, -.12, s) * smooth(.10, .24, np.abs(u + .30))
        shape = 1 + .07 * smooth(-.5, -1.0, u) + .03 * smooth(.6, 1.3, u) - .09 * np.exp(-((u + .28) / .30) ** 2) - .110 * lug + .02 * (noise(X * 6, Y * 6, sd + 13) - .5)
        # The walls lean back 60-75 degrees; one side of every print has slumped further, down to a ramp of loose snow.
        weak = 1 if _hash(np.array([sd]), np.array([7]), 3)[0] > .5 else -1; run = sink * (.16 + .16 * noise(X * 1.7, Y * 1.7, sd + 10) + .24 * smooth(-.1, .6, v * weak) * smooth(1.5, .3, np.abs(u - .1)))
        wall = clamp01(1 - (s + tear * 1.3) / run); wall = np.where(s + tear * .4 < .0, 1, wall * (1 + .10 * np.sin(np.pi * wall)) .clip(0, 1)); wall = clamp01(wall + 4 * wall * (1 - wall) * ((noise(X * 3.4, Y * 3.4, sd + 14) - .5) * .35 + (noise(X * 8, Y * 8, sd + 15) - .5) * .12)); press = np.minimum(wall, 1) * sink * np.where(s < .1, shape, 1)
        # Lifting the foot rakes a shallow furrow ahead of the toe; the heel scuffs one behind.
        toe = smooth(.26, -.20, capsule(u, v, 1.0, .52, 2.9, .26) + tear * 1.6) * smooth(3.0, 1.1, u) * .15
        heel = smooth(.22, -.16, capsule(u, v, -2.0, .26, -1.0, .40) + tear * 1.6) * smooth(-2.4, -1.1, u) * .26
        drag = np.maximum(np.maximum(toe, heel) * sink * (.75 + .5 * noise(X * 3, Y * 3, sd + 2)) - press, 0)
        floor = np.minimum(h, np.maximum(h0 - press, .12)); down = np.where(press > .02 * sink, h - floor, 0)
        # Part of the snow under the boot is squeezed denser, the rest is shoved aside. Whatever cannot be squeezed must move.
        shove = .30 * down * rho + np.maximum((h - down) * -HARD + self.mass[w] - .30 * down * rho, 0)
        dug = float(self._take(w, np.where(down > 0, shove, 0)).sum()); self.depth[w] = np.where(down > 0, floor, self.depth[w])
        dug += float(self._take(w, drag * rho).sum())
        # The walls next to the boot are pressed too, which is why they stand up straight.
        self.bond[w] = np.maximum(self.bond[w], smooth(1.6, .7, s) * .9)
        crush = clamp01((self.density[w] * (1 + .70 * down / 1.2) - LOOSE) / (HARD - LOOSE)); self.firm[w] = np.maximum(self.firm[w] * (down < .05), crush * (.62 + .38 * np.maximum(lug, s > -.05)) * smooth(.10, -.04, s))
        # Slabs: the crust round the hole cracks into plates; some sag towards the hole, and the cracks shed crumbs onto the floor.
        wob = noise(X * 3, Y * 3, sd + 8) * .35; cell, edge = plates(X * .95 + sd + wob, Y * .95 - wob, sd + 6); near = smooth(1.7, .8, s) * (s > .55) * (1 - pack) * smooth(.46, .56, noise(X * .8, Y * .8, sd + 9))
        sag = near * np.where(cell > .50, (cell - .50) * 1.5, 0); self.depth[w] = np.maximum(self.depth[w] * (1 - .16 * sag), self.mass[w] / HARD)
        crumbs = float(self._take(w, near * smooth(.055, .01, edge) * .10 * self.density[w]).sum()); chute = smooth(.45, .10, s) * smooth(-.35, -.02, s) * np.maximum(clamp01(noise(X * 2.4, Y * 2.4, sd + 7) - .42), 0)
        self._give(w, chute, crumbs, cap=.30)
        # The rim: most of the snow is thrown ahead of the toe, a little is squeezed up at the sides.
        clump = noise(X * 1.5, Y * 1.5, sd + 3) * .9 + noise(X * 4.5, Y * 4.5, sd + 4) * .7 + noise(X * 11, Y * 11, sd + 5) * .35 - .55
        lip = s - run * .9; rim = smooth(.0, .16, lip) * np.exp(-np.maximum(lip, 0) / (.20 + .55 * smooth(.6, 1.8, u))) * np.maximum(clump, .03) * (.10 + 2.4 * smooth(.8, 1.9, u))
        rim *= 1 - .92 * smooth(.02, .12, drag)                     # the scuffs stay open
        self._give(w, rim, dug, cap=.26)
        self.rough[w] = np.clip(np.where(s < -.05, self.rough[w] * .3, self.rough[w] + (.16 + .60 * smooth(.7, 1.9, u)) * np.exp(-np.maximum(s - run, 0) / .7) * (s > run * .5) + (drag > .03) * .22 + .34 * (s > .02) * (s < run)), 0, 1)
        self.ice[w] *= 1 - .7 * smooth(.05, -.05, s); return sink

    def shoot(self, pos, direction, energy=1.0):
        """A bolt lands: blows a crater, throws the snow outward, leaves a glowing melted throat."""
        d = np.array(direction, float); d /= np.linalg.norm(d); flat = float(np.hypot(d[0], d[1])); self.count += 1; sd = self.seed * 77 + self.count
        R = 2.3 * energy ** (1 / 3); w = self._win(pos, R * 5.5); X, Y = self.X[w], self.Y[w]
        if not X.size: return {'radius': R, 'thrown': 0.0, 'melted': 0.0}
        rx, ry = X - pos[0], Y - pos[1]; f = d[:2] / flat if flat > 1e-3 else np.array([1.0, 0]); u = rx * f[0] + ry * f[1]; v = -rx * f[1] + ry * f[0]
        u = u - .25 * R * flat; r = np.hypot(u / (1 + .28 * flat), v); th = np.arctan2(v, u)
        # Lobed, torn outline. Noise is read round a circle so it closes on itself.
        ring = noise(np.cos(th) * 1.8 + 9, np.sin(th) * 1.8 + 9, sd) - .5; ring2 = noise(X * .75, Y * .75, sd + 8) - .5
        q = r / (R * (1 + .26 * ring + .06 * ring2)); h0 = float(np.median(self.depth[w][r < R])) if (r < R).any() else 0
        tough = 1 - .55 * float(self.pack[w][r < R].mean()) if (r < R).any() else 1
        bowl = np.maximum(1 - q ** 2.3, 0) ** .95 * min(1.05 * R * tough, h0 * .80)
        steps = 1 + .22 * (noise(X * 1.6, Y * 1.6, sd + 2) - .5) + .14 * (noise(X * 5, Y * 5, sd + 3) - .5)      # slabs breaking off the wall
        bowl *= np.where(q < .30, 1, 1 + (steps - 1) * .12)
        # Meltwater and hot gas eat smooth hollows into the ice, meeting in soft edges.
        for k, a in ((.85, .26), (1.9, .07)): bowl += a * smooth(0, .55, plates(X * k, Y * k, sd + 11)[1]) * smooth(1.0, .82, q) * smooth(.12, .35, q) * R * .55
        qh = np.hypot(u - .82 * R * flat ** 3, v) / R; core = smooth(.40, .10, qh)      # a flat shot burns into the far wall, a steep one straight down
        rho = self.density[w]; bowl = np.minimum(bowl + core * .55 * R, self.depth[w] * .97); melt_part = core * .8
        dm = self._take(w, bowl * rho); melted = float((dm * melt_part).sum()); thrown = float(dm.sum()) - melted
        rim = smooth(.70, .92, q) * smooth(1.16, .98, q); ws = float(rim.sum()); self.wet[w] += dm * melt_part * .25 + (rim * (melted * .10 / ws) if ws else 0); self._lose(melted * (.65 if ws else .75))                  # some of the melt stays as water, the rest is steam
        # Ejecta: a thick collar at the lip, thinning quickly, in rays and clods, pushed on in the direction of the shot.
        ray = noise(np.cos(th) * 3.4 + 50, np.sin(th) * 3.4 + 50, sd + 4) ** 2 * 1.9 + .15
        clod = np.maximum(noise(X * 1.3, Y * 1.3, sd + 5) + noise(X * 3.6, Y * 3.6, sd + 6) * .8 + noise(X * 9, Y * 9, sd + 7) * .4 - .75, .02)
        fall = np.where(q > .93, np.maximum(q, .93) ** -3.4, 0) * smooth(5, 3.2, r / R) * (1 + .8 * flat * np.cos(th))
        gone = .08 * thrown; self._lose(gone); self._give(w, fall * ray * clod, thrown - gone, .45, .75 * energy ** (1 / 3))
        self.rough[w] = np.clip(self.rough[w] + smooth(3.4, .8, q) * .9, 0, 1) * (1 - core) * (1 - .9 * smooth(1.0, .8, q)); self.firm[w] *= q > 1
        # Shock hardens the bowl so its walls hold.
        self.bond[w] = np.maximum(self.bond[w], smooth(1.35, 1.0, q) * .95); self.ice[w] = np.maximum(self.ice[w], smooth(1.02, .88, q + .10 * ring2) * .95)      # the flash glazes the walls
        self.heat[w] = np.maximum(self.heat[w], 1.15 * energy ** .25 * np.exp(-(np.hypot((u - (.82 * flat ** 3 + .30 * flat ** 8) * R) * (1 + 1.4 * flat ** 8), v) / R / (.30 - .05 * flat ** 8)) ** 2.2))
        return {'radius': R, 'thrown': thrown * self.cell ** 2, 'melted': melted * self.cell ** 2}

    # ---- time ----
    def update(self, dt, wind=(0, 0), slump=12):
        # Hot snow keeps melting; as it cools the water freezes into a clear crust.
        hot = self.heat > 0
        if hot.any():
            w = tuple(slice(k.min(), k.max() + 1) for k in np.nonzero(hot)); H = self.heat[w]
            dm = self._take(w, np.maximum(H - .25, 0) * .10 * min(dt, 2)); self.wet[w] += dm * .5; self._lose(float(dm.sum()) * .5)
            self.ice[w] = np.maximum(self.ice[w], smooth(.10, .55, H)); self.rough[w] *= 1 - np.clip(H * 2, 0, 1)
            H = H * np.exp(-dt / 3.2)                                                   # glow is gone after about 10 s
            self.heat[w] = np.where(H < .02, 0, H)
        cold = (self.wet > 0) & (self.heat < .25)
        frz = np.where(cold, self.wet * (1 - np.exp(-dt / 2.0)), 0)
        if frz.any():
            self.wet -= frz; self.mass += frz; self.depth += frz / .9; self.ice = np.maximum(self.ice, np.clip(frz * 30, 0, 1) * (self.heat < .25))
        for _ in range(slump): 
            if not self._slump(): break
        speed = float(np.hypot(*wind))
        if speed > 0: self._drift(dt, np.array(wind, float) / speed, speed)

    def _slump(self):
        """Loose snow slides once it is steeper than about 42 degrees. Trodden and frozen snow stands almost upright."""
        hold = .9 + 7 * np.maximum(self.pack, self.bond) + 8 * self.ice; most = 0
        for ax in (0, 1):
            a = [slice(None)] * 2; b = [slice(None)] * 2; a[ax] = slice(0, -1); b[ax] = slice(1, None); a, b = tuple(a), tuple(b)
            dh = self.depth[a] - self.depth[b]; over = np.maximum(np.abs(dh) - np.where(dh > 0, hold[a], hold[b]) * self.cell, 0)
            if not over.any(): continue
            most = max(most, float(over.max())); mv = over * .24
            rho = self.density; dn = np.where(dh > 0, np.minimum(mv, self.depth[a] * .2), 0); up = np.where(dh < 0, np.minimum(mv, self.depth[b] * .2), 0)
            md, mu = dn * rho[a], up * rho[b]
            self.depth[a] += up - dn; self.depth[b] += dn - up; self.mass[a] += mu - md; self.mass[b] += md - mu
        return most > .02 * self.cell

    def _drift(self, dt, d, speed):
        """Wind scours loose snow off the bumps and drops it in the lee of edges, so tracks slowly fill in."""
        def shift(f, k):
            i, j = int(round(d[0] * k)), int(round(d[1] * k)); n, m = f.shape
            return f[np.clip(np.arange(n) - i, 0, n - 1)][:, np.clip(np.arange(m) - j, 0, m - 1)]
        k = 1 / self.cell; up = sum(shift(self.depth, k * s) for s in (.4, .8, 1.4, 2.2)) / 4   # average height just upwind
        shelter = np.maximum(up - self.depth, 0); bare = np.maximum(self.depth - up, 0) + .02
        want = np.clip(shelter * (1 - np.exp(-dt * speed * .0022)), 0, None) * LOOSE; need = float(want.sum())
        if need <= 0: return
        src = bare * (1 - self.pack) * (1 - self.ice); src *= need / max(float(src.sum()), 1e-9)
        src = np.minimum(src, self.mass * .02 * min(dt, 5)); got = float(src.sum()); w = (slice(None),) * 2
        self._take(w, src); dm = want * (got / need); self.mass += dm; self.depth += dm / LOOSE      # nothing is created
        fill = np.clip(dm / .03, 0, 1); self.rough *= (1 - fill) * np.exp(-dt * speed * .0004); self.ice *= 1 - fill; self.bond *= 1 - fill; self.firm *= 1 - fill

    # ---- gameplay ----
    def walk_speed(self, pos):
        """1 = full speed. Wading through deep powder is about half; a trodden trail is nearly free; ice is quick but slippery."""
        w = self._win(pos, .7); X, Y = self.X[w], self.Y[w]
        if not X.size: return 1.0
        k = np.hypot(X - pos[0], Y - pos[1]) < .7
        sink = float((self.depth[w] * .62 * (1 - self.pack[w]) ** 2)[k].mean()); return 1 / (1 + .33 * sink)

def walk(field, pts, stride=7.0, width=1.05, weight=1.0, seed=3, first=1):
    """Tread a line of alternating prints along a path; returns [(x, y, dir, side)]."""
    rng = np.random.default_rng(seed); P = np.array(pts, float); seg = np.hypot(*np.diff(P, axis=0).T); L = np.r_[0, np.cumsum(seg)]; out = []; side = first
    for s in np.arange(1, L[-1] - .5, stride):
        s += rng.uniform(-1.1, 1.1); c = np.array([np.interp(s, L, P[:, i]) for i in (0, 1)]); e = np.array([np.interp(s + 1.5, L, P[:, i]) for i in (0, 1)]) - np.array([np.interp(s - 1.5, L, P[:, i]) for i in (0, 1)])
        a = np.arctan2(e[1], e[0]) + side * rng.uniform(.06, .22); n = np.array([-np.sin(a), np.cos(a)]) * side * (width + rng.uniform(-.2, .25)); d = (np.cos(a), np.sin(a))
        field.step(c + n, d, weight * rng.uniform(.88, 1.15), side); out.append((*(c + n), a, side)); side = -side
    return out
