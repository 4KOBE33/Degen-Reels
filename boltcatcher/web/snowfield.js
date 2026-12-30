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

export class SnowField {
  /** n cells a side; origin = corner in meters. dh is the change from the untouched surface. pack, rough and ice are 0..1. */
  constructor(n, cell, ox, oz, depth = .45) {
    Object.assign(this, {n, cell, ox, oz, depth, count: 0}); this.m = n >> 1; this.dh = new Float32Array(n * n); this.at = new Uint8Array(this.m * this.m * 4);
    this.T = 64; this.tn = n / 64; this.live = new Uint8Array(this.tn * this.tn); this.queue = []; this.dirtyH = []; this.dirtyA = [];
  }
  inside(x, z, pad = 0) { const s = this.n * this.cell; return x > this.ox + pad && z > this.oz + pad && x < this.ox + s - pad && z < this.oz + s - pad }
  get(x, z) {
    const a = (x - this.ox) / this.cell - .5, b = (z - this.oz) / this.cell - .5, i = Math.floor(a), j = Math.floor(b), n = this.n; if (i < 0 || j < 0 || i >= n - 1 || j >= n - 1) return 0;
    const s = a - i, t = b - j, d = this.dh, k = j * n + i; return (d[k] * (1 - s) + d[k + 1] * s) * (1 - t) + (d[k + n] * (1 - s) + d[k + n + 1] * s) * t;
  }
  attr(x, z, c) { const i = Math.floor((x - this.ox) / this.cell / 2), j = Math.floor((z - this.oz) / this.cell / 2); return i < 0 || j < 0 || i >= this.m || j >= this.m ? 0 : this.at[(j * this.m + i) * 4 + c] / 255 }
  _win(x, z, r) { const n = this.n, c = this.cell, f = (v, o) => Math.min(n, Math.max(0, Math.floor((v - o) / c))) & ~1; return [f(x - r, this.ox), f(z - r, this.oz), f(x + r, this.ox), f(z + r, this.oz)] }
  _touch(w) {
    this.dirtyH.push(w); this.dirtyA.push([w[0] >> 1, w[1] >> 1, w[2] >> 1, w[3] >> 1]);
    for (let j = w[1] >> 6; j <= (w[3] - 1) >> 6; j++) for (let i = w[0] >> 6; i <= (w[2] - 1) >> 6; i++) { const k = j * this.tn + i; if (k >= 0 && k < this.live.length && !this.live[k]) { this.live[k] = 1; this.queue.push(k) } }
  }
  _paint(w, f) {       // f(x, z, texel offset) edits the half-size attribute map
    for (let j = w[1] >> 1; j < w[3] >> 1; j++) for (let i = w[0] >> 1; i < w[2] >> 1; i++) f(this.ox + (i * 2 + 1) * this.cell, this.oz + (j * 2 + 1) * this.cell, (j * this.m + i) * 4);
  }
  /** Plant a boot. dir = angle in the xz plane, side +1/-1, weight 1 = a person with kit. Returns how far it sank, in meters. */
  step(x, z, dir, side = 1, weight = 1) {
    if (!this.inside(x, z, 1)) return 0;
    const sd = ++this.count % 97, c = Math.cos(dir), s0 = Math.sin(dir), n = this.n, w = this._win(x, z, .62), p0 = this.attr(x, z, 0), here = this.get(x, z), h0 = Math.max(.06, this.depth + here) / U;
    const sink = Math.min(h0 * .45, 1.58 * weight ** .6) * (1 - .88 * p0), weak = noise(sd * 1.31, 7) > .5 ? 1 : -1, L = [], rimW = []; let dug = 0, sum = 0;
    const shape = (px, pz) => {
      const rx = (px - x) / U, ry = (pz - z) / U, u = rx * c + ry * s0, v = (-rx * s0 + ry * c) * side, X = px / U, Y = pz / U, tear = (noise(X * 2.2, Y * 2.2, sd) - .5) * .13 + (noise(X * 7, Y * 7, sd + 1) - .5) * .08;
      const cv = .10 * Math.cos(u * 1.3) - .06, half = .50 + .20 * smooth(-.35, .75, u) - .13 * Math.exp(-(((u + .28) / .42) ** 2)), s = Math.max(capsule(u, v + cv, -1.06, .50, .88, .70), Math.abs(v + cv) - half); return [u, v, s, tear, X, Y] };
    for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++) {
      const px = this.ox + (i + .5) * this.cell, pz = this.oz + (j + .5) * this.cell; if (Math.hypot(px - x, pz - z) > .6) { rimW.push(0); continue }
      const [u, v, s, tear, X, Y] = shape(px, pz), k = j * n + i;
      const lug = (.5 + .5 * Math.cos((u + .22 * Math.abs(v)) * 6.2832 / .66)) * smooth(-.04, -.16, s) * smooth(.10, .24, Math.abs(u + .30)), sole = 1 + .07 * smooth(-.5, -1, u) + .03 * smooth(.6, 1.3, u) - .09 * Math.exp(-(((u + .28) / .30) ** 2)) - .20 * lug;
      const run = sink * (.13 + .13 * noise(X * 1.7, Y * 1.7, sd + 10) + .24 * smooth(-.1, .6, v * weak) * smooth(1.5, .3, Math.abs(u - .1))) + .02; let wall = clamp01(1 - (s + tear * 1.3) / run); if (s + tear * .4 < 0) wall = 1;
      const press = wall * sink * (s < .1 ? sole : 1), toe = smooth(.26, -.20, capsule(u, v, 1, .52, 2.9, .26) + tear * 1.6) * smooth(3.3, 1.1, u) * .5, heel = smooth(.22, -.16, capsule(u, v, -2, .26, -1, .40) + tear * 1.6) * smooth(-2.4, -1.1, u) * .26;
      const drag = Math.max(Math.max(toe, heel) * sink * (.75 + .5 * noise(X * 3, Y * 3, sd + 2)) - press, 0), old = this.dh[k];
      if (press > .02 * sink) { const nu = Math.min(old, here - press * U); dug += (old - nu) * .45; this.dh[k] = nu } if (drag > 0) { const d = Math.min(drag * U, (this.depth + this.dh[k]) * .5); this.dh[k] -= d; dug += d }
      const clump = noise(X * 1.5, Y * 1.5, sd + 3) * .9 + noise(X * 4.5, Y * 4.5, sd + 4) * .7 + noise(X * 11, Y * 11, sd + 5) * .35 - .55, lip = s - run * .9;
      const r = smooth(0, .16, lip) * Math.exp(-Math.max(lip, 0) / (.20 + .55 * smooth(.6, 1.8, u))) * Math.max(clump, .03) * (.16 + 3.2 * smooth(.7, 1.9, u)) * (1 - .92 * smooth(.02, .12, drag)) * smooth(6, 4.6, Math.hypot(u, v)); rimW.push(r); sum += r }
    if (sum > 0) { let q = 0; const cap = .042; for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++) { const r = rimW[q++]; if (r > 0) this.dh[j * n + i] += cap * Math.tanh(r / sum * dug * .7 / cap) } }
    const A = this.at, firm = 255 * (.55 + .3 * Math.min(1, weight)); this._paint(w, (px, pz, o) => { const [u, v, s] = shape(px, pz); if (Math.hypot(u, v) > 6) return; const e = smooth(.10, -.04, s);
      A[o] = Math.max(A[o] * (s < 1 ? .9 : 1), e * firm); A[o + 1] = Math.min(255, s < -.05 ? A[o + 1] * .3 : A[o + 1] + 255 * (.16 + .6 * smooth(.7, 1.9, u)) * Math.exp(-Math.max(s, 0) / .7)); A[o + 2] *= 1 - .7 * smooth(.05, -.05, s) });
    this._touch(w); return sink * U;
  }
  /** A bolt lands. (dx, dz) = level part of its unit direction. Returns {radius, thrown} for the spray. */
  shoot(x, z, dx, dz, energy = 1) {
    const R = 2.3 * Math.cbrt(energy), sd = ++this.count % 89 + 100; if (!this.inside(x, z, R * U * 4)) return {radius: R * U, thrown: 0};
    const flat = Math.min(1, Math.hypot(dx, dz)), fx = flat > .001 ? dx / flat : 1, fz = flat > .001 ? dz / flat : 0, w = this._win(x, z, R * U * 4), n = this.n, h0 = Math.max(.05, this.depth + this.get(x, z)) / U, tough = 1 - .55 * this.attr(x, z, 0), deep = Math.min(1.05 * R * tough, h0 * .84); let dug = 0, sum = 0; const rim = new Float32Array((w[2] - w[0]) * (w[3] - w[1]));
    const polar = (px, pz) => { const rx = (px - x) / U, ry = (pz - z) / U, u = rx * fx + ry * fz - .25 * R * flat, v = -rx * fz + ry * fx, r = Math.hypot(u / (1 + .28 * flat), v), l = Math.hypot(u, v) || 1, cx = u / l, cy = v / l, X = px / U, Y = pz / U; return [r, r / (R * (1 + .34 * (noise(cx * 1.8 + 9, cy * 1.8 + 9, sd) - .5) + .16 * (noise(X * .75, Y * .75, sd + 8) - .5))), cx, cy, X, Y] };
    const far = (R * U * 4.3) ** 2; let q = 0; for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++, q++) {
      const wx = this.ox + (i + .5) * this.cell, wz = this.oz + (j + .5) * this.cell; if ((wx - x) ** 2 + (wz - z) ** 2 > far) continue; const [r, d, cx, cy, X, Y] = polar(wx, wz), k = j * n + i;
      if (d < 1) { const core = smooth(.40, .10, d), rag = d < .3 ? 1 : 1 + (.22 * (noise(X * 1.6, Y * 1.6, sd + 2) - .5) + .14 * (noise(X * 5, Y * 5, sd + 3) - .5)), b = Math.min((1 - d ** 3) ** .8 * deep * rag + core * .35 * R, Math.max(0, (this.depth + this.dh[k]) / U * .96)) * U; this.dh[k] -= b; dug += b * (1 - core * .8) }
      if (d > .93) { const ray = noise(cx * 3.4 + 50, cy * 3.4 + 50, sd + 4) ** 2 * 1.9 + .15, clod = Math.max(noise(X * 1.3, Y * 1.3, sd + 5) + noise(X * 3.6, Y * 3.6, sd + 6) * .8 + noise(X * 9, Y * 9, sd + 7) * .4 - .75, .02); const a = Math.max(d, .93) ** -3.4 * smooth(3.9, 2.6, r / R) * (1 + .8 * flat * cx) * ray * clod; rim[q] = a; sum += a } }
    const cap = .075 * Math.cbrt(energy); q = 0; if (sum > 0) for (let j = w[1]; j < w[3]; j++) for (let i = w[0]; i < w[2]; i++, q++) if (rim[q]) this.dh[j * n + i] += cap * Math.tanh(rim[q] / sum * dug * .62 / cap);
    const A = this.at; this._paint(w, (px, pz, o) => { const [r, d] = polar(px, pz); if (r / R > 3.9) return; A[o] *= smooth(.8, 1.1, d); A[o + 1] = Math.min(255, A[o + 1] + 255 * smooth(3.4, .8, d) * .9) * (1 - .9 * smooth(1, .8, d)); A[o + 2] = Math.max(A[o + 2] * (d > 1 ? .8 : 1), 242 * smooth(1.06, .84, d)) });
    this._touch(w); return {radius: R * U, thrown: dug * this.cell * this.cell};
  }
  /** Wind slowly fills everything back in, a few disturbed tiles at a time. rate 1 = about six minutes for a footprint. */
  drift(dt, rate = 1) {
    this.clock = (this.clock || 0) + dt; let todo = Math.min(this.queue.length, 3);
    while (todo--) {
      const k = this.queue.shift(), T = this.T, i0 = k % this.tn * T, j0 = Math.floor(k / this.tn) * T, n = this.n, wait = this.clock - (this.live[k] > 1 ? this['t' + k] : this.clock); if (wait < 3 && this.live[k] > 1) { this.queue.push(k); continue }
      const f = Math.exp(-wait * rate / 130), a = Math.exp(-wait * rate / 170); let most = 0; for (let j = j0; j < j0 + T; j++) for (let i = j * n + i0, e = i + T; i < e; i++) { const v = this.dh[i] *= f; if (v > most) most = v; else if (-v > most) most = -v }
      if (most < .0012) { this.live[k] = 0; delete this['t' + k]; for (let j = j0; j < j0 + T; j++) this.dh.fill(0, j * n + i0, j * n + i0 + T) } else { this.live[k] = 2; this['t' + k] = this.clock; this.queue.push(k) }
      const gone = !this.live[k]; for (let j = j0 >> 1; j < (j0 + T) >> 1; j++) for (let o = (j * this.m + (i0 >> 1)) * 4, e = o + T * 2; o < e; o++) this.at[o] = gone ? 0 : this.at[o] * a;
      const w = [i0, j0, i0 + T, j0 + T]; this.dirtyH.push(w); this.dirtyA.push(w.map(v => v >> 1));
    }
  }
  /** 1 = full speed: about half in deep powder, nearly free on a trodden trail. */
  walkSpeed(x, z) { const p = this.attr(x, z, 0), d = Math.max(0, this.depth + this.get(x, z)) / U; return 1 / (1 + .33 * d * .62 * (1 - p) ** 2) }
}
