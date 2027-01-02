// How the dead find you: a field of distances spread out from where you stand, round walls and through doors. Anyone who cannot walk straight at you walks down it.
export function makePaths(solids, N = 72, C = .8) {
  const M = N * N, block = new Uint8Array(M), dist = new Uint16Array(M), queue = [], NB = [[1, 0, 10], [-1, 0, 10], [0, 1, 10], [0, -1, 10], [1, 1, 14], [1, -1, 14], [-1, 1, 14], [-1, -1, 14]]; let ox = 0, oz = 0, px = 1e9, pz = 1e9, old = 9, ready = false;
  const cell = v => Math.floor(v / C), inside = (i, j) => i >= 0 && j >= 0 && i < N && j < N;
  const build = (x, z) => {
    ox = cell(x) - N / 2; oz = cell(z) - N / 2; block.fill(0); dist.fill(65535); const half = N * C / 2;
    for (const s of solids) { if (Math.abs(s[0] - x) > half + 7 || Math.abs(s[1] - z) > half + 7) continue; const r = s[2] + .36, i0 = Math.max(0, cell(s[0] - r) - ox), i1 = Math.min(N - 1, cell(s[0] + r) - ox), j0 = Math.max(0, cell(s[1] - r) - oz), j1 = Math.min(N - 1, cell(s[1] + r) - oz); for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { const a = (i + ox + .5) * C - s[0], b = (j + oz + .5) * C - s[1]; if (a * a + b * b < r * r) block[j * N + i] = 1 } }
    // cheapest first, by tens: a ring of buckets is enough
    const B = queue; for (let i = 0; i < 16; i++) (B[i] ||= []).length = 0; const s = (cell(z) - oz) * N + cell(x) - ox; dist[s] = 0; B[0].push(s); let left = 1;
    for (let d = 0; left > 0 && d < N * 40; d++) { const b = B[d & 15]; for (let q = 0; q < b.length; q++) { const k = b[q]; left--; if (dist[k] !== d) continue; const i = k % N, j = (k - i) / N; for (const [u, v, w] of NB) { const a = i + u, c = j + v; if (!inside(a, c)) continue; const n = c * N + a; if (block[n] || w === 14 && (block[j * N + a] || block[c * N + i])) continue; if (d + w < dist[n]) { dist[n] = d + w; B[(d + w) & 15].push(n); left++ } } } b.length = 0 } ready = true };
  /** Is the straight way from a to b open? */
  const open = (x0, z0, x1, z1, skip = 0) => { const l = Math.hypot(x1 - x0, z1 - z0), n = Math.ceil(l / (C * .6)); for (let k = 1; k < n; k++) { if (k * C * .6 < skip) continue; const t = k / n, i = cell(x0 + (x1 - x0) * t) - ox, j = cell(z0 + (z1 - z0) * t) - oz; if (inside(i, j) && block[j * N + i]) return false } return true };
  return {
    /** For one who is going somewhere else: lays it once round that place. */
    aim(x, z) { px = x; pz = z; build(x, z) },
    /** Once a frame: lays the field again when you have moved on, a few times a second at most. */
    frame(dt, x, z) { old += dt; if (old < .22 || ready && Math.hypot(x - px, z - pz) < C * .8 && old < 4) return; old = 0; px = x; pz = z; build(x, z) },
    /** Sets out.x, out.z to the way to walk from (x, z), or returns false when straight at you is fine (or nothing is known). */
    way(x, z, out) { if (!ready) return false; let i = cell(x) - ox, j = cell(z) - oz; if (!inside(i, j) || open(x, z, px, pz, .5)) return false;
      if (dist[j * N + i] === 65535) { let b = 65535, a = i, c = j; for (let u = -2; u <= 2; u++) for (let v = -2; v <= 2; v++) if (inside(i + u, j + v) && dist[(j + v) * N + i + u] < b) { b = dist[(j + v) * N + i + u]; a = i + u; c = j + v } if (b === 65535) return false; i = a; j = c }
      let gx = (i + ox + .5) * C, gz = (j + oz + .5) * C, got = false; for (let k = 0; k < 9; k++) { let b = dist[j * N + i], a = i, c = j; for (const [u, v, w] of NB) { const I = i + u, J = j + v; if (!inside(I, J)) continue; const d = dist[J * N + I]; if (d < b && !(w === 14 && (block[j * N + I] || block[J * N + i]))) { b = d; a = I; c = J } } if (a === i && c === j) break; i = a; j = c; const X = (i + ox + .5) * C, Z = (j + oz + .5) * C; if (got && !open(x, z, X, Z, .5)) break; gx = X; gz = Z; got = true }
      const dx = gx - x, dz = gz - z, l = Math.hypot(dx, dz); if (l < .05) return false; out.x = dx / l; out.z = dz / l; return true }, block, dist, build};
}
