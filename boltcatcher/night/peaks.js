// The mountains all around: real massifs with sharp spines and gullies, worn by ice, in three depths.
import * as THREE from 'three';
const fract = x => x - Math.floor(x), hash = (i, j) => fract(Math.sin(i * 127.1 + j * 311.7) * 43758.5453);
/** Value noise with its slope: [value, d/dx, d/dy] into o. */
const o = [0, 0, 0], noise = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, p = u * u * u * (u * (u * 6 - 15) + 10), q = v * v * v * (v * (v * 6 - 15) + 10), dp = 30 * u * u * (u * (u - 2) + 1), dq = 30 * v * v * (v * (v - 2) + 1), a = hash(i, j), b = hash(i + 1, j), c = hash(i, j + 1), d = hash(i + 1, j + 1), k = a - b - c + d; o[0] = a + (b - a) * p + (c - a) * q + k * p * q; o[1] = dp * (b - a + k * q); o[2] = dq * (c - a + k * p); return o[0] };
const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) };
export function peaks(few) {
  // angle, distance, height, half width, how steep
  const M = []; let n = 0; const r = () => fract(Math.sin(++n * 91.7) * 9173.13), put = (count, d0, d1, h0, h1, w0, w1, off) => { for (let i = 0; i < count; i++) { const h = h0 + (h1 - h0) * r() ** 1.3, a = (i + off + (r() - .5) * .7) / count * 6.2832, d = d0 + (d1 - d0) * r(); M.push([Math.cos(a) * d, Math.sin(a) * d, h, h * (w0 + (w1 - w0) * r()), 1.15 + .4 * r(), r() * 9, 3 + Math.floor(r() * 3)]) } };
  put(13, 1560, 1860, 330, 560, 1.05, 1.45, .2); put(11, 1080, 1330, 210, 400, 1.05, 1.5, .6); put(9, 720, 900, 90, 210, 1.1, 1.6, .1);
  for (const [a, d, h, w] of [[-2.79, 1010, 590, 1.0], [-1.40, 1060, 560, 1.02], [.42, 1180, 520, 1.05], [2.18, 1120, 470, 1.1]]) M.push([Math.cos(a) * d, Math.sin(a) * d, h, h * w, 1.3, a * 3, 4]);
  const height = (x, z) => {
    const R = Math.hypot(x, z), wx = (noise(x * .0042 + 3, z * .0042) - .5) * 90, wz = (noise(x * .0042, z * .0042 + 9) - .5) * 90; let h = 0;
    for (const [px, pz, H, W, e, k, arms] of M) { const dx = x + wx - px, dz = z + wz - pz; let d = Math.hypot(dx, dz) / W; if (d > 1.3) continue; const a = Math.atan2(dz, dx), spine = Math.abs(Math.sin(a * arms * .5 + k + .9 * Math.sin(d * 4 + k))); d *= .78 + .36 * Math.pow(1 - spine, .8) * sm(0, .25, d) + .10 * spine; const y = H * Math.pow(Math.max(0, 1 - d), e); h = Math.max(h, y) + .18 * Math.min(h, y) }
    // gullies and side spines: each finer layer fades where the slope is already steep, as worn rock does
    let amp = 1, f = .0062, s = 0, sx = 0, sz = 0, t = 0; for (let i = 0; i < 5; i++) { noise(x * f + 17 * i, z * f - 9 * i); const v = 1 - Math.abs(o[0] * 2 - 1), g = o[0] > .5 ? -2 : 2; sx += o[1] * g * amp * .5; sz += o[2] * g * amp * .5; s += amp * v * v / (1 + .55 * (sx * sx + sz * sz)); t += amp; amp *= .5; const q = x; x = x * .8 - z * .6; z = q * .6 + z * .8; f *= 2.03 }
    const big = sm(0, 260, h); h += (s / t - .28) * (26 + 150 * big) * sm(0, 40, h + 14); const out = sm(470, 760, R); return -6 + Math.max(0, h * out) + 26 * sm(520, 1000, R) * noise(R * .004, h * .01 + 4) };
  const A = few ? 420 : 620, B = few ? 40 : 58, r0 = 340, r1 = 2060, P = new Float32Array(A * B * 3), I = new Uint32Array(A * (B - 1) * 6); let q = 0;
  for (let j = 0; j < B; j++) { const R = r0 * Math.pow(r1 / r0, j / (B - 1)); for (let i = 0; i < A; i++) { const a = (i + (j & 1) * .5) / A * 6.283185, x = Math.cos(a) * R, z = Math.sin(a) * R; P[q++] = x; P[q++] = j ? height(x, z) : -7; P[q++] = z } } q = 0;
  for (let j = 0; j < B - 1; j++) for (let i = 0; i < A; i++) { const i1 = (i + 1) % A, a = j * A + i, b = j * A + i1, c = a + A, d = b + A; if (j & 1) { I[q++] = a; I[q++] = b; I[q++] = d; I[q++] = a; I[q++] = d; I[q++] = c } else { I[q++] = a; I[q++] = b; I[q++] = c; I[q++] = b; I[q++] = d; I[q++] = c } }
  // gullies keep their snow, spines are blown bare
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); const C = new Float32Array(A * B).fill(.5); for (let j = 2; j < B - 2; j++) { const w = 6.283185 / A * r0 * Math.pow(r1 / r0, j / (B - 1)) * 2; for (let i = 0; i < A; i++) { const y = k => P[k * 3 + 1], k = j * A + i; C[k] = Math.min(1, Math.max(0, .5 + ((y(j * A + (i + 2) % A) + y(j * A + (i + A - 2) % A) + y(k + 2 * A) + y(k - 2 * A)) / 4 - y(k)) / w * .9)) } } g.setAttribute('cav', new THREE.BufferAttribute(C, 1)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeVertexNormals(); return g;
}
