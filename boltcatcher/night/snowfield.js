// The snow you can walk on and shoot. A browser port of blender/snowsim.py: same footprint, crater, packing and refill rules,
// simplified so each event only touches its own small window. Shape maths is in units of 10 cm (as in the original); storage is in meters.
export const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) };
const clamp01 = x => x < 0 ? 0 : x > 1 ? 1 : x, U = .1;

// Tiling gradient noise, shared by the simulation and the shaders.
function lattice(cells, seed) {
  const g = new Float32Array(cells * cells * 2); let s = seed * 7919 + 17;
  for (let i = 0; i < cells * cells; i++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; const a = s / 4294967296 * 6.2831853; g[i * 2] = Math.cos(a); g[i * 2 + 1] = Math.sin(a) }
  return (x, y) => { const X = Math.floor(x), Y = Math.floor(y), fx = x - X, fy = y - Y, m = (i, j) => { const k = ((((Y + j) % cells) + cells) % cells * cells + (((X + i) % cells) + cells) % cells) * 2; return g[k] * (fx - i) + g[k + 1] * (fy - j) }, q = f => f * f * f * (f * (f * 6 - 15) + 10), a = q(fx), b = q(fy), p = m(0, 0), r = m(0, 1); return (p + (m(1, 0) - p) * a) * (1 - b) + (r + (m(1, 1) - r) * a) * b };
}
const TN = 256, TC = 32, table = new Float32Array(TN * TN);
{ const f = lattice(TC, 5); for (let y = 0; y < TN; y++) for (let x = 0; x < TN; x++) table[y * TN + x] = Math.min(1, Math.max(0, .5 + .75 * f(x * TC / TN, y * TC / TN))) }
export function noise(x, y, seed = 0) {
  x = (x + seed * 5.37) * TN / TC; y = (y + seed * 9.71) * TN / TC; const X = Math.floor(x), Y = Math.floor(y), a = x - X, b = y - Y, M = TN - 1, p = (Y & M) * TN, q = ((Y + 1) & M) * TN, i = X & M, j = (X + 1) & M;
  return (table[p + i] * (1 - a) + table[p + j] * a) * (1 - b) + (table[q + i] * (1 - a) + table[q + j] * a) * b;
}
/** RGBA noise for the shaders. R broad cloudy, G a second one, B fine grain, A broken plates (0 at a crack). */
export function noiseTexture(n = 512) {
  const out = new Uint8Array(n * n * 4), R = [8, 16, 32, 64, 128].map((c, i) => lattice(c, 11 + i)), G = [8, 16, 32, 64, 128].map((c, i) => lattice(c, 31 + i)), B = [64, 128].map((c, i) => lattice(c, 51 + i)), K = 16, px = new Float32Array(K * K * 2);
  let s = 77; for (let i = 0; i < px.length; i++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; px[i] = s / 4294967296 }
  const sum = (L, x, y, c0) => { let v = 0, a = .62; for (let i = 0; i < L.length; i++) { const c = c0 << i; v += L[i](x * c, y * c) * a; a *= .56 } return v };
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const u = x / n, v = y / n, o = (y * n + x) * 4; let d1 = 9, d2 = 9; const a = u * K, b = v * K, A = Math.floor(a), C = Math.floor(b);
    for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) { const k = ((C + j + K) % K * K + (A + i + K) % K) * 2, d = Math.hypot(A + i + px[k] - a, C + j + px[k + 1] - b); if (d < d1) { d2 = d1; d1 = d } else if (d < d2) d2 = d }
    out[o] = 255 * clamp01(.5 + sum(R, u, v, 8)); out[o + 1] = 255 * clamp01(.5 + sum(G, u, v, 8)); out[o + 2] = 255 * clamp01(.5 + sum(B, u, v, 64) * .9); out[o + 3] = 255 * clamp01((d2 - d1) * 1.6) }
  return out;
}
function capsule(u, v, u0, r0, u1, r1) {
  const h = u1 - u0, p = Math.abs(v), q = u - u0, b = (r0 - r1) / h, a = Math.sqrt(1 - b * b), k = -b * p + a * q;
  return k < 0 ? Math.hypot(p, q) - r0 : k > a * h ? Math.hypot(p, q - h) - r1 : p * a + q * b - r0;
}

// Broken crust: flat, tilted plates of uneven size. Returns the height of the plate at (x, y), 0 in the gaps. keep(h) = share of plates that exist there.
const hash = (x, y, s) => { let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s, 1274126177) | 0; h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296 };
function plates(x, y, s, keep) {
  const X = Math.floor(x), Y = Math.floor(y); let a = 9, b = 9, ci = 0, cj = 0, dx = 0, dy = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const u = X + i + .1 + .8 * hash(X + i, Y + j, s) - x, v = Y + j + .1 + .8 * hash(X + i, Y + j, s + 1) - y, d = Math.sqrt(u * u + v * v); if (d < a) { b = a; a = d; ci = X + i; cj = Y + j; dx = u; dy = v } else if (d < b) b = d }
  const k = hash(ci, cj, s + 2); if (k > keep) return 0; const h = hash(ci, cj, s + 3), t = hash(ci, cj, s + 4) * 6.283; return Math.max(0, (.45 + .75 * h * h + (dx * Math.cos(t) + dy * Math.sin(t)) * .85)) * smooth(.04, .20, b - a);
}
// Ready-made holes, in units of their own radius. kind 0 = bolt, 1 = charge. d = [depth 0..1, thrown snow in meters], a = [loose, ice, soot, wipe] bytes.
const KIND = [{ext: 3.4, n: 144, many: 4, size: .30}, {ext: 4.3, n: 400, many: 3, size: 1.12}], casts = [[], []];
function* carve(kind, seed) {
  const {ext, n, size} = KIND[kind], d = new Float32Array(n * n * 2), a = new Uint8Array(n * n * 4), sd = seed * 13 + kind * 57 + 3, blow = kind === 1, u0 = size * 10;
  for (let j = 0; j < n; j++) { for (let i = 0; i < n; i++) {
      const u = ((i + .5) / n * 2 - 1) * ext, v = ((j + .5) / n * 2 - 1) * ext, r = Math.sqrt(u * u + v * v), k = j * n + i; if (r > ext * .985) continue; const cx = u / (r + 1e-6), cy = v / (r + 1e-6), X = u * u0, Y = v * u0;
      const jag = blow ? .34 * (noise(cx * 1.5 + 9, cy * 1.5 + 9, sd) - .5) + .30 * (noise(cx * 4.2 + 9, cy * 4.2 + 9, sd + 1) - .5) + .12 * (noise(X * .55, Y * .55, sd + 8) - .5) : .34 * (noise(cx * .8 + 9, cy * .8 + 9, sd) - .5) + .34 * (noise(X * .55, Y * .55, sd + 8) - .5), q = r / (1 + jag), rough = noise(X * 1.6, Y * 1.6, sd + 2) - .5, tiny = noise(X * 5, Y * 5, sd + 3) - .5; let hole = 0, up = 0;
      if (q < 1) {
        if (blow) { const q1 = clamp01(q + (rough * .26 + tiny * .10) * smooth(.35, .75, q) * smooth(1, .93, q)); let f = Math.min(1, (1 - q1 ** 2.8) ** .85 * 1.30); const L = [0, .13, .29, .52, .74, 1]; for (let m = 1; m < 6; m++) if (f <= L[m] || m === 5) { const t = clamp01((f - L[m - 1]) / (L[m] - L[m - 1])), st = L[m - 1] + (L[m] - L[m - 1]) * smooth(.55, .95, t); f += (st - f) * (.95 * smooth(.34, .50, noise(cx * 2.6 + m * 3, cy * 2.6, sd + 20 + m))) * smooth(1.05, .8, f); break }       // snow layers stand out as broken ledges
          hole = clamp01(f + tiny * .11 * smooth(1, .7, f) - (q < .62 ? .055 * (1 - smooth(.0, .10, Math.abs(noise(X * .42, Y * .42, sd + 6) - .5))) + .05 * (noise(X * .9, Y * .9, sd + 7) - .4) : 0)) }
        else { const e = Math.sqrt((u + .20) ** 2 + (v - .08) ** 2) / (1.16 + jag), m = Math.max(0, 1 - e * e), lump = noise(X * 1.1, Y * 1.1, sd + 21) - .5; hole = clamp01(.62 * m ** 1.1 + .38 * smooth(.55, .15, e) + (lump * .34 + rough * .16 + tiny * .08) * smooth(0, .25, m) * smooth(1, .5, m)) * smooth(1, .86, q) };
      }
      const ray = noise(cx * 3.3 + 50, cy * 3.3 + 50, sd + 4), jet = smooth(.54, .80, ray), out = smooth(ext * .96, ext * .6, r);
      if (q > .93) {
        if (blow) { const lip = smooth(.93, 1.02, q), patch = 2 * smooth(.38, .66, noise(X * .16, Y * .16, sd + 14)), near = Math.exp(-(((q - 1.04) / .22) ** 2)), wide = Math.exp(-Math.max(q - 1.05, 0) / .34), hump = .055 + .075 * noise(cx * 2 + 30, cy * 2 + 30, sd + 5);
          up = lip * (hump * (near * .55 + wide * .75) + .22 * plates(X * .19 + rough * .10, Y * .19 + tiny * .06, sd + 25, .62 * smooth(1.75, 1.1, q)) * smooth(2, 1.1, q) + .15 * plates(X * .36 + rough * .12, Y * .36, sd + 30, .70 * smooth(1.9, 1.05, q)) * smooth(2.3, 1.1, q) * (.6 + .6 * noise(cx * 3, cy * 3, sd + 9)) + .075 * plates(X * .72, Y * .72, sd + 40, (.04 + .38 * smooth(2.3, 1.1, q) + .16 * jet) * patch) * smooth(3.6, 1.6, r) + .032 * plates(X * 1.7, Y * 1.7, sd + 50, (.02 + .20 * smooth(2.8, 1.2, q) + .14 * jet) * patch) * out)
            + lip * out * jet * (.010 + .030 * smooth(3.4, 1.2, r)) * (.5 + noise(X * 2.4, Y * 2.4, sd + 11)) }
        else { const lip = smooth(.93, 1.05, q); up = lip * out * (.050 * Math.exp(-(((q - 1.12) / .24) ** 2)) * (.4 + 1.2 * ray) + .060 * plates(X * 1.25, Y * 1.25, sd + 30, .10 + .75 * smooth(1.9, 1.05, q)) * smooth(2.6, 1.1, q) + .022 * plates(X * 2.9, Y * 2.9, sd + 40, .06 + .5 * smooth(2.8, 1.1, q) + .2 * jet) + .010 * jet * smooth(3, 1.2, r) * (.4 + noise(X * 4, Y * 4, sd + 11))) }
      }
      d[k * 2] = hole; const cap = blow ? .25 : .13; d[k * 2 + 1] = up > 0 ? cap * Math.tanh(up / cap) : 0; const o = k * 4, loose = smooth(blow ? 3.4 : 3, 1, q) * (.12 + .20 * jet), ice = blow ? smooth(.80, .58, q + rough * .55 + tiny * .14) : smooth(.80, .52, q + rough * .4);
      a[o] = 255 * loose * smooth(.85, 1.0, q); a[o + 1] = 245 * ice; a[o + 2] = blow ? 255 * clamp01((.72 * smooth(.52, .80, ray + tiny * .16) * smooth(4.1, 1.1, r) * (.45 + .8 * noise(X * .8, Y * .8, sd + 12)) + .42 * smooth(1.35, .85, q) * (.4 + noise(X * .5, Y * .5, sd + 13))) * smooth(.45, .85, q)) : 70 * smooth(1.5, .9, q) * smooth(.45, .9, q) * ray; a[o + 3] = 255 * Math.max(smooth(1.2, .9, q), .5 * smooth(3, 1, q)) }
    if (j % (blow ? 3 : 6) === 2) yield }
  return {ext, n, d, a, r2: (ext * .985) ** 2};
}
const SN = 256, TP = new Float32Array(SN * SN * 2); { const G = 15, c = SN / G, s = []; for (let i = 0; i < G * G; i++) s.push([(i % G + .12 + .76 * Math.random()) * c, ((i / G | 0) + .12 + .76 * Math.random()) * c, Math.random() - .5, (Math.random() - .5) * .05, (Math.random() - .5) * .05]);       // broken slabs, each at its own height and tilt, repeating
  for (let j = 0; j < SN; j++) for (let i = 0; i < SN; i++) { const X = i / c | 0, Y = j / c | 0; let a = 1e9, b = 1e9, w = null, wx = 0, wy = 0; for (let v = -1; v < 2; v++) for (let u = -1; u < 2; u++) { const q = s[(Y + v + G) % G * G + (X + u + G) % G]; let dx = i - q[0], dy = j - q[1]; dx -= Math.round(dx / SN) * SN; dy -= Math.round(dy / SN) * SN; const d = Math.hypot(dx, dy); if (d < a) { b = a; a = d; w = q; wx = dx; wy = dy } else if (d < b) b = d } const o = (j * SN + i) * 2; TP[o] = w[2] + wx * w[3] + wy * w[4]; TP[o + 1] = smooth(2.6, .4, b - a) } }
let baking = null; const cast = (kind, i) => { const L = casts[kind]; if (L.length < (kind ? 1 : KIND[0].many)) { let g = carve(kind, L.length), s; do s = g.next(); while (!s.done); L.push(s.value); return s.value } return L[i % L.length] };
/** Prepares the casts bit by bit, about 1 to 2 ms a call. Returns false when all are ready. */
export function prepare() { if (soles.length < 6) { soles.push(carveSole(soles.length)); return true } for (const kind of [1, 0]) if (casts[kind].length < KIND[kind].many) { if (!baking || baking.kind !== kind || baking.i !== casts[kind].length) baking = {kind, i: casts[kind].length, g: carve(kind, casts[kind].length)}; const s = baking.g.next(); if (s.done) { casts[kind].push(s.value); baking = null } return true } if (!warm) { warm = new SnowField(1024, .024, -12.3, -12.3); warm.slam(0, 0, 2.1) } if (warm.jobs?.length) { warm.wait = 0; warm.work(1); if (!warm.jobs.length) warm = {}; return true } return false } let warm = null;

// ---- boot prints carved ahead of time, at one sinking depth; step() turns, mirrors and scales them. d = press, dragged, rim; a = packed, loose crumbs, where (1 around, 2 near, 255 under the sole)
const SG = 104, SR = .62, soles = [], soleCast = i => soles[i % 6] || (soles[i % 6] = carveSole(i % 6));
function carveSole(sd) {
  sd = sd * 13.7 + 5; const d = new Float32Array(SG * SG * 3), a = new Uint8Array(SG * SG * 3), weak = noise(sd * 1.31, 7) > .5 ? 1 : -1, sink = 1.15;
  for (let j = 0; j < SG; j++) for (let i = 0; i < SG; i++) {
    const u = ((i + .5) / SG * 2 - 1) * SR / U, v = ((j + .5) / SG * 2 - 1) * SR / U, X = u + sd * 3, Y = v - sd * 2, o = (j * SG + i) * 3, far = Math.hypot(u, v); if (far * U > .6) continue;
    const tear = (noise(X * 1.3, Y * 1.3, sd) - .5) * .13, cv = .10 * Math.cos(u * 1.3) - .06, half = .39 + .15 * smooth(-.35, .75, u) - .13 * Math.exp(-(((u + .28) / .42) ** 2)), s = Math.max(capsule(u, v + cv, -1.12, .41, .98, .56), Math.abs(v + cv) - half);
    const lug = (.5 + .5 * Math.cos((u + .22 * Math.abs(v)) * 6.2832 / .66)) * smooth(-.04, -.16, s) * smooth(.10, .24, Math.abs(u + .30)), sole = 1 + .07 * smooth(-.5, -1, u) + .03 * smooth(.6, 1.3, u) - .09 * Math.exp(-(((u + .28) / .30) ** 2)) - .20 * lug;
    const run = sink * (.16 + .08 * noise(X * .9, Y * .9, sd + 10) + .10 * smooth(-.1, .6, v * weak) * smooth(1.5, .3, Math.abs(u - .1))) + .02, wall = smooth(run * .75, -run * .35, s + tear);
    const press = wall * sink * (s < .1 ? sole : 1), toe = smooth(.26, -.20, capsule(u, v, .9, .60, 1.75, .42) + tear * 1.6) * smooth(2.4, 1.2, u) * .11, heel = smooth(.22, -.16, capsule(u, v, -2, .26, -1, .40) + tear * 1.6) * smooth(-2.4, -1.1, u) * .10;
    const drag = Math.max(Math.max(toe, heel) * sink * (.75 + .5 * noise(X * 3, Y * 3, sd + 2)) - press, 0), clump = noise(X * 1.5, Y * 1.5, sd + 3) * .9 + noise(X * 2.4, Y * 2.4, sd + 4) * .7 - .40, lip = s - run * .7;
    d[o] = press / sink; d[o + 1] = drag / sink; d[o + 2] = smooth(0, .30, lip) * Math.exp(-Math.max(lip, 0) / (.20 + .55 * smooth(.6, 1.8, u))) * Math.max(clump, .03) * (.16 + 3.2 * smooth(.7, 1.9, u)) * (1 - .92 * smooth(.02, .12, drag)) * smooth(6, 4.6, far);
    a[o] = 255 * smooth(.10, -.04, s); a[o + 1] = s < -.05 ? 0 : 1 + 254 * Math.min(1, (.16 + .6 * smooth(.7, 1.9, u)) * Math.exp(-Math.max(s, 0) / .7)); a[o + 2] = s < 0 ? 255 : s < 1 ? 2 : 1 }
  return {d, a};
}

export class SnowField {
  /** n cells a side; origin = corner in meters. dh is the change from the untouched surface. pack, rough and ice are 0..1. */
  constructor(n, cell, ox, oz, depth = .45) {
    Object.assign(this, {n, cell, ox, oz, depth, count: 0}); this.m = n >> 1; this.dh = new Float32Array(n * n); this.at = new Uint8Array(this.m * this.m * 4);
    this.T = 64; this.tn = n / 64; this.live = new Uint8Array(this.tn * this.tn); this.k = n - 1; this.wi = this.wj = 0; this.queue = []; this.dirtyH = []; this.dirtyA = []; this.jobs = [];
  }
  inside(x, z, pad = 0) { const s = this.n * this.cell, a = this.ox + this.wi * this.cell, b = this.oz + this.wj * this.cell; return x > a + pad && z > b + pad && x < a + s - pad && z < b + s - pad }
  /** Keep the square under your feet. Cells are filed by their place in the world modulo n, so nothing is copied: the strip left behind is wiped and used again ahead. */
  follow(x, z) {
    const c = this.cell * 64, t = this.tn, ai = Math.round((x - this.ox) / c) - (t >> 1), aj = Math.round((z - this.oz) / c) - (t >> 1); let di = ai - this.wi / 64, dj = aj - this.wj / 64; if (Math.abs(di) < 3 && Math.abs(dj) < 3) return;
    const wipe = (i, j) => { const k = (j & t - 1) * t + (i & t - 1); if (this.live[k]) this._wipe(k) }; if (Math.abs(di) >= t || Math.abs(dj) >= t) { for (let k = 0; k < t * t; k++) if (this.live[k]) this._wipe(k); this.wi = ai * 64; this.wj = aj * 64; return }
    const i0 = this.wi / 64, j0 = this.wj / 64; for (let s = 0; s < Math.abs(di); s++) { const i = di > 0 ? i0 + s : i0 + t - 1 - s; for (let j = 0; j < t; j++) wipe(i, j0 + j) } for (let s = 0; s < Math.abs(dj); s++) { const j = dj > 0 ? j0 + s : j0 + t - 1 - s; for (let i = 0; i < t; i++) wipe(ai + i, j) } this.wi = ai * 64; this.wj = aj * 64;
  }
  _wipe(k) { const T = this.T, i0 = k % this.tn * T, j0 = Math.floor(k / this.tn) * T, n = this.n; this.live[k] = 0; delete this['t' + k]; const q = this.queue.indexOf(k); if (q >= 0) this.queue.splice(q, 1); for (let j = j0; j < j0 + T; j++) this.dh.fill(0, j * n + i0, j * n + i0 + T); for (let j = j0 >> 1; j < (j0 + T) >> 1; j++) { const o = (j * this.m + (i0 >> 1)) * 4; this.at.fill(0, o, o + T * 2) } const w = [i0, j0, i0 + T, j0 + T]; this.dirtyH.push(w); this.dirtyA.push(w.map(v => v >> 1)) }
  get(x, z) {
    const a = (x - this.ox) / this.cell - .5, b = (z - this.oz) / this.cell - .5, i = Math.floor(a), j = Math.floor(b), n = this.n, I = i - this.wi, J = j - this.wj; if (I < 0 || J < 0 || I >= n - 1 || J >= n - 1) return 0;
    const s = a - i, t = b - j, d = this.dh, K = this.k, u = i & K, v = i + 1 & K, p = (j & K) * n, q = (j + 1 & K) * n; return (d[p + u] * (1 - s) + d[p + v] * s) * (1 - t) + (d[q + u] * (1 - s) + d[q + v] * s) * t;
  }
  attr(x, z, c) { const i = Math.floor((x - this.ox) / this.cell / 2), j = Math.floor((z - this.oz) / this.cell / 2); const I = i - (this.wi >> 1), J = j - (this.wj >> 1), K = this.m - 1; return I < 0 || J < 0 || I >= this.m || J >= this.m ? 0 : this.at[((j & K) * this.m + (i & K)) * 4 + c] / 255 }
  _win(x, z, r) { const n = this.n, c = this.cell, f = (v, o, a) => Math.min(a + n, Math.max(a, Math.floor((v - o) / c))) & ~1; return [f(x - r, this.ox, this.wi), f(z - r, this.oz, this.wj), f(x + r, this.ox, this.wi), f(z + r, this.oz, this.wj)] }
  _touch(w) {
    const n = this.n, cut = (a, b) => { if (b <= a) return []; const u = a & this.k, l = b - a; return u + l > n ? [[u, n], [0, u + l - n]] : [[u, u + l]] }; for (const [a, b] of cut(w[0], w[2])) for (const [c, d] of cut(w[1], w[3])) { this.dirtyH.push([a, c, b, d]); this.dirtyA.push([a >> 1, c >> 1, b >> 1, d >> 1]) }
    for (let j = w[1] >> 6; j <= (w[3] - 1) >> 6; j++) for (let i = w[0] >> 6; i <= (w[2] - 1) >> 6; i++) { const k = (j & this.tn - 1) * this.tn + (i & this.tn - 1); if (!this.live[k]) { this.live[k] = 1; this.queue.push(k) } }
  }
  _paint(w, f) {       // f(x, z, texel offset) edits the half-size attribute map
    for (let j = w[1] >> 1; j < w[3] >> 1; j++) for (let i = w[0] >> 1; i < w[2] >> 1; i++) f(this.ox + (i * 2 + 1) * this.cell, this.oz + (j * 2 + 1) * this.cell, ((j & this.m - 1) * this.m + (i & this.m - 1)) * 4);
  }
  /** Plant a boot. dir = angle in the xz plane, side +1/-1, weight 1 = a person with kit. Returns how far it sank, in meters. */
  step(x, z, dir, side = 1, weight = 1) {
    if (!this.inside(x, z, 1)) return 0;
    const S = soleCast(this.count = (this.count || 0) + 1), c = Math.cos(dir), s0 = Math.sin(dir), n = this.n, w = this._win(x, z, .62), p0 = this.attr(x, z, 0), here = this.get(x, z), h0 = Math.max(.06, this.depth + here) / U;
    const sink = Math.min(h0 * .32, 1.12 * weight ** .6) * (1 - .88 * p0), {d, a} = S, L = SG / (2 * SR), K = this.k, dh = this.dh; let dug = 0, sum = 0;
    const at = (px, pz) => { const rx = px - x, rz = pz - z, i = (rx * c + rz * s0 + SR) * L - .5, j = ((-rx * s0 + rz * c) * side + SR) * L - .5; return i < 0 || j < 0 || i >= SG - 1 || j >= SG - 1 ? -1 : (j | 0) * SG + (i | 0) };
    for (let j = w[1]; j < w[3]; j++) { const pz = this.oz + (j + .5) * this.cell, row = (j & K) * n; for (let i = w[0]; i < w[2]; i++) {
      const px = this.ox + (i + .5) * this.cell, rx = px - x, rz = pz - z; if (rx * rx + rz * rz > .36) continue; const u = (rx * c + rz * s0 + SR) * L - .5, v = ((-rx * s0 + rz * c) * side + SR) * L - .5, iu = u | 0, iv = v | 0; if (u < 0 || v < 0 || iu >= SG - 1 || iv >= SG - 1) continue;
      const fu = u - iu, fv = v - iv, o = (iv * SG + iu) * 3, q = o + SG * 3, A = (1 - fu) * (1 - fv), B = fu * (1 - fv), C = (1 - fu) * fv, D = fu * fv, press = (d[o] * A + d[o + 3] * B + d[q] * C + d[q + 3] * D) * sink, drag = (d[o + 1] * A + d[o + 4] * B + d[q + 1] * C + d[q + 4] * D) * sink, k = row + (i & K), old = dh[k];
      if (press > .02 * sink) { const nu = Math.min(old, here - press * U); dug += (old - nu) * .45; dh[k] = nu } if (drag > .001) { const e = Math.min(drag * U, (this.depth + dh[k]) * .5); dh[k] -= e; dug += e } sum += d[o + 2] } }
    if (sum > 0) { const cap = .042, f = dug * .7 / cap / sum; for (let j = w[1]; j < w[3]; j++) { const pz = this.oz + (j + .5) * this.cell, row = (j & K) * n; for (let i = w[0]; i < w[2]; i++) { const o = at(this.ox + (i + .5) * this.cell, pz); if (o < 0) continue; const r = d[o * 3 + 2]; if (r > 0) dh[row + (i & K)] += cap * Math.tanh(r * f) } } }
    const A = this.at, firm = (.55 + .3 * Math.min(1, weight)); this._paint(w, (px, pz, o) => { const q = at(px, pz) * 3; if (q < 0 || !a[q + 2]) return; A[o] = Math.max(A[o] * (a[q + 2] > 1 ? .9 : 1), a[q] * firm); A[o + 1] = a[q + 1] < 1 ? A[o + 1] * .3 : Math.min(255, A[o + 1] + a[q + 1]); A[o + 2] *= a[q + 2] > 200 ? .3 : 1 });
    this._touch(w); return sink * U;
  }
  /** A bolt lands. (dx, dz) = level part of its unit direction. Returns {radius, thrown} for the spray. The hole is a ready-made cast, turned, scaled and pressed in, so it costs well under a millisecond. */
  shoot(x, z, dx, dz, energy = 1) {
    { const t = (Math.random() - .5) * .9, C = Math.cos(t), S = Math.sin(t); [dx, dz] = [dx * C - dz * S, dx * S + dz * C] }
    const R = .23 * Math.cbrt(energy) * (.88 + .3 * Math.random()), flat = Math.min(1, Math.hypot(dx, dz)), c = flat > .001 ? dx / flat : 1, s = flat > .001 ? dz / flat : 0, tough = 1 - .55 * this.attr(x, z, 0), h0 = Math.max(.05, this.depth + this.get(x, z));
    return this._press(cast(0, this.shots = (this.shots || 0) + 1), x + c * R * .25 * flat, z + s * R * .25 * flat, c, s, R, Math.min(.92 * R * tough, h0 * .84), .30 * R * tough, Math.min(1.2, R / .23), 1 + .28 * flat, .8 * flat);
  }
  /** A charge goes off in the snow: a bowl down to the ice, torn walls in layers, a rim of broken crust and thrown rays. R = radius in meters. */
  blast(x, z, R = 1.12, rim = 1) { const a = Math.random() * 6.283; const t = cast(1, this.shots = (this.shots || 0) + 1), w = this._win(x, z, R * t.ext), out = {radius: R, thrown: 1.3 * R * R}; if (!this.inside(x, z, R * t.ext + .1)) return out;
    const m = R > 1.5 ? 16 : 6, h = Math.ceil((w[3] - w[1]) / m / 2) * 2; for (const i of R > 1.5 ? [7, 8, 6, 9, 5, 10, 4, 11, 3, 12, 2, 13, 1, 14, 0, 15] : [2, 3, 1, 4, 0, 5]) { const b = [w[0], w[1] + i * h, w[2], Math.min(w[3], w[1] + i * h + h)]; if (b[3] > b[1]) this.jobs.push([t, x, z, Math.cos(a), Math.sin(a), R, Math.min(this.depth, .45), 0, rim, 1, 0, b]) } this.wait = 1; return out }
  /** What a slam leaves that a charge does not: slabs on the walls, rubble on the floor, a rim with gaps in it, and cracks. */
  _rubble(x, z, R, sd, b) { const n = this.n, low = -this.depth * .97; for (let j = b[1]; j < b[3]; j++) { const rz = this.oz + (j + .5) * this.cell - z, row = (j & this.k) * n; for (let i = b[0]; i < b[2]; i++) { const rx = this.ox + (i + .5) * this.cell - x, l = Math.sqrt(rx * rx + rz * rz), r = l / R; if (r > 1.75) continue; const k = row + (i & this.k), v1 = noise(rx * .8 + 11, rz * .8 + 11, sd + 8), v2 = noise(rx * 2.3 + 31, rz * 2.3 + 31, sd + 9), big = v1 > .5 ? .62 : 1.35, o = (((j * big + v2 * 22 | 0) & 255) * SN + ((i * big + v1 * 40 | 0) & 255)) * 2, some = smooth(.36, .60, v2 * .6 + v1 * .4), wall = smooth(.46, .74, r) * smooth(1.50, 1.02, r) * (.10 + .90 * some); let h = this.dh[k];
      if (r < 1.12) { const g0 = noise(rx * .55 + 20, rz * .55 + 20, sd + 5) - .5, t = smooth(1.06, .60, r + g0 * .16), st = Math.min(1, Math.max(0, Math.round(t * 3.4 + TP[o] * 1.5 * some + g0 * 1.6 + (v2 - .5) * 1.2) / 3.4)), p = this.depth * (.76 + .20 * smooth(.20, .05, r)) * (t + (st - t) * .80 * smooth(0, .12, t) * smooth(1, .90, t)); h = h * smooth(.93, 1.12, r) - p * (1 - .5 * smooth(1.0, 1.12, r)) }
      if (r > .96 && h > 0) h *= 1 + (.30 + 1.5 * smooth(.34, .66, noise(rx / l * 2.3 + 40, rz / l * 2.3 + 40, sd)) - 1) * smooth(1.74, 1.35, r); if (wall > 0) h += wall * (TP[o] * .24 - TP[o + 1] * .085);
      if (r < .80) { const f = smooth(.80, .58, r), q = ((j * 3 & 255) * SN + (i * 3 & 255)) * 2, g = noise(rx * 1.7 + 60, rz * 1.7 + 60, sd + 3); h += f * (.13 * smooth(.14, .40, r) * (.35 + g) + TP[q] * .075 * smooth(.35, .6, g) + (TP[o] * .08 - TP[o + 1] * .05) * some * some + (v2 - .5) * .07) } this.dh[k] = Math.max(low, h) } } this._touch(b) }
  _crack(ax, az, bx, bz, wide, deep) { const n = this.n, c = this.cell, low = -this.depth * .97, m = wide * 2.6, L2 = (bx - ax) ** 2 + (bz - az) ** 2 || 1, l = Math.sqrt(L2), i0 = Math.floor((Math.min(ax, bx) - m - this.ox) / c), i1 = Math.ceil((Math.max(ax, bx) + m - this.ox) / c), j0 = Math.floor((Math.min(az, bz) - m - this.oz) / c), j1 = Math.ceil((Math.max(az, bz) + m - this.oz) / c);
    for (let j = j0; j < j1; j++) for (let i = i0; i < i1; i++) { const u = this.ox + (i + .5) * c - ax, v = this.oz + (j + .5) * c - az, t = (u * (bx - ax) + v * (bz - az)) / L2; if (t < 0 || t >= 1) continue; const s = (u * (bz - az) - v * (bx - ax)) / l, d = Math.abs(s), k = (j & this.k) * n + (i & this.k); this.dh[k] = Math.max(low, this.dh[k] - deep * smooth(wide, wide * .45, d) + (s > 0 ? deep * .36 * smooth(m, wide, d) * smooth(wide * .8, wide * 1.1, d) : 0)) } }
  slam(x, z, R) { if (!this.inside(x, z, R * 4.4)) return; this.hold = 5; this.blast(x, z, R, 1.25); const sd = Math.random() * 900 | 0, w = this._win(x, z, R * 1.78), m = 14, h = Math.ceil((w[3] - w[1]) / m); for (const i of [6, 7, 5, 8, 4, 9, 3, 10, 2, 11, 1, 12, 0, 13]) { const b = [w[0], w[1] + i * h, w[2], Math.min(w[3], w[1] + i * h + h)]; if (b[3] > b[1]) this.jobs.push(() => this._rubble(x, z, R, sd, b)) }
    this.jobs.push(() => { const N = 13; for (let i = 0; i < N; i++) { let a = (i + Math.random() * .7) / N * 6.283, l = R * .10, px = x + Math.cos(a) * l, pz = z + Math.sin(a) * l; const end = R * (1.25 + Math.random() * .75), at = a; const run = (px, pz, a, l, end, k) => { while (l < end) { const s = .16 + Math.random() * .30, f = 1 - l / end, nx = px + Math.cos(a) * s, nz = pz + Math.sin(a) * s; this._crack(px, pz, nx, nz, k * (.034 + .070 * f), k * (.10 + .12 * f)); px = nx; pz = nz; l += s; a = at + (Math.random() - .5) * 1.5; if (k === 1 && Math.random() < .10) run(px, pz, at + (Math.random() < .5 ? -.8 : .8), l, Math.min(end, l + R * .4), .6) } }; run(px, pz, a, l, end, 1) } this._touch(this._win(x, z, R * 2.1)) }) }
  /** Fire over snow: it sinks and turns to wet ice. */
  melt(x, z, r, k) { if (!this.inside(x, z, 1)) return; const w = this._win(x, z, r), n = this.n, low = -this.depth * .7; for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++) { const px = this.ox + (i + .5) * this.cell, pz = this.oz + (j + .5) * this.cell, e = 1 - Math.hypot(px - x, pz - z) / r + (noise(px * 3, pz * 3, 5) - .5) * .7; if (e > 0) { const q = (j & this.k) * n + (i & this.k); this.dh[q] = Math.max(Math.min(this.dh[q], low), this.dh[q] - k * .035 * Math.min(1, e * 2)) } } this._paint(w, (px, pz, o) => { const e = 1 - Math.hypot(px - x, pz - z) / r + (noise(px * 3, pz * 3, 5) - .5) * .7; if (e > 0) this.at[o + 2] = Math.max(this.at[o + 2], Math.min(255, this.at[o + 2] + 130 * k * Math.min(1, e * 1.6))) }); this._touch(w) }
  /** A charge's hole is pressed in strips, middle first, one or two a frame. */
  work(k = 1) { if (this.hold > 0) this.hold = this.jobs.length ? this.hold - 1 : 0; if (this.wait) { this.wait = 0; return } const t0 = performance.now(); let t = t0, each = 0; while (k-- && this.jobs.length && t - t0 + each < 6) { const j = this.jobs.shift(); typeof j === 'function' ? j() : this._press(...j); const u = performance.now(); each = u - t; t = u } }
  /** Many boots on one spot: the edges break down and it becomes a lumpy path. */
  churn(x, z, r, k = .5) { if (!this.inside(x, z, 1)) return; const W = this._win(x, z, r), m = Math.max(1, Math.ceil(r / .7)), h = Math.ceil((W[3] - W[1]) / m); if (m < 3) this._churn(x, z, r, k, W); else for (let i = 0; i < m; i++) { const b = [W[0], W[1] + i * h, W[2], Math.min(W[3], W[1] + i * h + h)]; if (b[3] > b[1]) this.jobs.push(() => { if (this.inside(x, z, 1)) this._churn(x, z, r, k, b) }) } }
  _churn(x, z, r, k, w) {
    const n = this.n, K = this.k, d = this.dh, o = 2; for (let j = w[1]; j < w[3]; j++) { const J = (j & K) * n, U_ = (j - o & K) * n, D = (j + o & K) * n; for (let i = w[0]; i < w[2]; i++) { const u = this.ox + (i + .5) * this.cell - x, v = this.oz + (j + .5) * this.cell - z, q = (u * u + v * v) / (r * r); if (q >= 1) continue; const I = i & K, a = (d[U_ + I] + d[D + I] + d[J + (i - o & K)] + d[J + (i + o & K)]) * .25; d[J + I] += (a - d[J + I]) * k * (1 - q) } }
    this._paint(w, (px, pz, q) => { const e = 1 - Math.hypot(px - x, pz - z) / r; if (e > 0) { this.at[q] = Math.max(this.at[q], 170 * Math.min(1, e * 2)); this.at[q + 1] = Math.max(this.at[q + 1], 120 * e) } }); this._touch(w);
  }
  /** Blood: drops and streaks thrown along (dx, dz), k = how much; pool = radius of a puddle that spreads instead. */
  bleed(x, z, dx, dz, k = 1, pool = 0) {
    if (!this.inside(x, z, 4)) return; if (Math.hypot(dx, dz) < .01) { const a = Math.random() * 6.283; dx = Math.cos(a); dz = Math.sin(a) } const A = this.at, L = Math.hypot(dx, dz) || 1, c = dx / L, s = dz / L, blot = (bx, bz, r, long, ca, sa, v, wob) => { const w = this._win(bx, bz, r * long + this.cell * 2), sd = bx * 3.1 + bz; this._paint(w, (px, pz, o) => { const u = (px - bx) * ca + (pz - bz) * sa, q = (pz - bz) * ca - (px - bx) * sa, d = Math.hypot(u / long, q) / r, e = 1 - d + (wob ? (noise(px * 2.3 + 40, pz * 2.3 + 40, 5) - .5) * 1.15 : 0); if (e > 0) A[o + 3] = Math.max(A[o + 3], Math.min(255, 255 * v * Math.min(1, e * 1.7))) }); this._touch(w) };
    if (pool) { blot(x, z, pool, 1.25, c, s, 1, true); return }
    for (let i = 0, n = Math.round(6 + 9 * k); i < n; i++) { const h = Math.random(), a = (Math.random() + Math.random() - 1) * (.95 - .5 * h), d = .1 + h * h * (1.2 + 1.9 * k) + Math.random() * .25, ca = c * Math.cos(a) - s * Math.sin(a), sa = s * Math.cos(a) + c * Math.sin(a), r = (i & 1 ? .024 + .018 * Math.random() : .034 + .10 * Math.random() ** 3) * (1 - .3 * h) * (.8 + .4 * k); blot(x + ca * d, z + sa * d, r, (i & 1 ? 4 + 5 * h : 1.6 + 2.6 * h), ca, sa, .45 + .5 * Math.random(), i % 3 === 0) }
    blot(x + c * .22, z + s * .22, .15 + .10 * k, 2.3, c, s, .95, true); if (k > .8) blot(x + c * .55 - s * .16, z + s * .55 + c * .16, .09 + .05 * k, 2.8, c, s, .8, true);
  }
  /** Something small and hard drops in: a dent r wide and d deep. */
  dent(x, z, r, d) {
    if (!this.inside(x, z, 1)) return; const w = this._win(x, z, r * 1.7 + this.cell), n = this.n; for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++) { const q = Math.hypot(this.ox + (i + .5) * this.cell - x, this.oz + (j + .5) * this.cell - z) / r, k = (j & n - 1) * n + (i & n - 1); if (q < 1.7 && this.dh[k] > d - this.depth) this.dh[k] += -d * smooth(1.25, .3, q + (noise(i * .31, j * .31, 3) - .5) * .7) }
    this._touch(w);
  }
  _press(t, x, z, c, s, R, deep, core, rim, long, throwOn, band) {       // t = cast in units of R; long = stretch along the shot; throwOn = more snow lands ahead
    const E = t.ext, S = t.n, D = t.d, out = {radius: R, thrown: 0}; if (!this.inside(x, z, R * E * long + .1)) return out;
    const w = band || this._win(x, z, R * E * long), n = this.n, k0 = S / (2 * E), cu = c / (R * long), su = s / (R * long), cv = c / R, sv = s / R, top = this.depth * .96; let dug = 0;
    for (let j = w[1]; j < w[3]; j++) for (let i = w[0], rz = this.oz + (j + .5) * this.cell - z, row = (j & n - 1) * n; i < w[2]; i++) { const k = row + (i & n - 1);
      const rx = this.ox + (i + .5) * this.cell - x, u = rx * cu + rz * su, v = rz * cv - rx * sv, r2 = u * u + v * v; if (r2 > t.r2) continue;
      const a = (u + E) * k0 - .5, b = (v + E) * k0 - .5, I = a | 0, J = b | 0; if (I < 0 || J < 0 || I >= S - 1 || J >= S - 1) continue; const f = a - I, g = b - J, o = (J * S + I) * 2, q = o + S * 2, m0 = (1 - f) * (1 - g), m1 = f * (1 - g), m2 = (1 - f) * g, m3 = f * g;
      const hole = D[o] * m0 + D[o + 2] * m1 + D[q] * m2 + D[q + 2] * m3, up = D[o + 1] * m0 + D[o + 3] * m1 + D[q + 1] * m2 + D[q + 3] * m3; let h = this.dh[k];
      if (hole > 0) { const z0 = r2 < .16 ? core * smooth(.40, .10, Math.sqrt(r2)) : 0, d = Math.min(hole * deep + z0, Math.max(0, top + h)); h -= d; dug += d } if (up > 0) { const lift = up * rim * (throwOn ? 1 + throwOn * u / (Math.sqrt(r2) + .01) : 1); h += Math.max(lift, 0) * (h > .12 ? .3 : 1) } this.dh[k] = h }
    const A = this.at, Q = t.a; for (let j = w[1] >> 1; j < w[3] >> 1; j++) for (let i = w[0] >> 1; i < w[2] >> 1; i++) { const rx = this.ox + (i * 2 + 1) * this.cell - x, rz = this.oz + (j * 2 + 1) * this.cell - z, u = rx * cu + rz * su, v = rz * cv - rx * sv, I = (u + E) * k0 | 0, J = (v + E) * k0 | 0; if (u < -E || v < -E || I >= S || J >= S) continue;
      const q = (J * S + I) * 4, ice = R > 1.4 ? Q[q + 1] * Math.min(.55, .06 + 1.1 * Math.max(0, noise((x + rx) * 1.1, (z + rz) * 1.1, 7) - .42)) : Q[q + 1], o = ((j & this.m - 1) * this.m + (i & this.m - 1)) * 4; if (!(Q[q] | ice | Q[q + 2] | Q[q + 3])) continue; A[o] *= 1 - Q[q + 3] / 255; A[o + 1] = Math.max(A[o + 1] * (1 - Q[q + 3] / 255), Q[q]); A[o + 2] = Math.max(A[o + 2] * (1 - .3 * Q[q] / 255), ice); A[o + 3] *= 1 - Q[q + 3] / 255 }
    this._touch(w); out.thrown = dug * this.cell * this.cell; return out;
  }
  /** Wind slowly fills everything back in, a few disturbed tiles at a time. rate 1 = about six minutes for a footprint. */
  drift(dt, rate = 1) {
    this.clock = (this.clock || 0) + dt; let todo = Math.min(this.queue.length, 3);
    while (todo--) {
      const k = this.queue.shift(), T = this.T, i0 = k % this.tn * T, j0 = Math.floor(k / this.tn) * T, n = this.n, wait = this.clock - (this.live[k] > 1 ? this['t' + k] : this.clock); if (wait < 3 && this.live[k] > 1) { this.queue.push(k); continue }
      const f = Math.exp(-wait * rate / 130), a = Math.exp(-wait * rate / 170); let most = 0; for (let j = j0; j < j0 + T; j++) for (let i = j * n + i0, e = i + T; i < e; i++) { const v = this.dh[i] *= f; if (v > most) most = v; else if (-v > most) most = -v }
      let red = false; if (most < .0012) for (let j = j0 >> 1; j < (j0 + T) >> 1 && !red; j++) for (let o = (j * this.m + (i0 >> 1)) * 4 + 3, e = o + T * 2; o < e; o += 4) if (this.at[o] > 5) { red = true; break }
      if (most < .0012 && !red) { this.live[k] = 0; delete this['t' + k]; for (let j = j0; j < j0 + T; j++) this.dh.fill(0, j * n + i0, j * n + i0 + T) } else { this.live[k] = 2; this['t' + k] = this.clock; this.queue.push(k) }
      const gone = !this.live[k]; for (let j = j0 >> 1; j < (j0 + T) >> 1; j++) for (let o = (j * this.m + (i0 >> 1)) * 4, e = o + T * 2; o < e; o++) this.at[o] = gone ? 0 : this.at[o] * a;
      const w = [i0, j0, i0 + T, j0 + T]; this.dirtyH.push(w); this.dirtyA.push(w.map(v => v >> 1));
    }
  }
  /** 1 = full speed: about half in deep powder, nearly free on a trodden trail. */
  walkSpeed(x, z) { const p = this.attr(x, z, 0), d = Math.max(0, this.depth + this.get(x, z)) / U; return 1 / (1 + .33 * d * .62 * (1 - p) ** 2) }
}
