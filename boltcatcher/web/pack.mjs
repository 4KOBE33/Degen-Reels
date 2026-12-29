import fs from 'fs'; import {MeshoptSimplifier as S} from 'meshoptimizer'; await S.ready; S.useExperimentalFeatures = true;
const parts = []; let off = 0; const meta = {meshes: {}, maps: {}};
const put = a => { const b = Buffer.from(a.buffer, a.byteOffset, a.byteLength); const o = off; parts.push(b); off += b.length; const pad = (4 - off % 4) % 4; if (pad) { parts.push(Buffer.alloc(pad)); off += pad } return o };
function mesh(name, d, target) {      // d = rows of px py pz nx ny nz cav, three rows a triangle
  const n = d.length / 7, map = new Map(), idx = new Uint32Array(n), P = [], N = [], C = [];
  for (let i = 0; i < n; i++) { const o = i * 7, k = [0, 1, 2].map(j => Math.round(d[o + j] * 1e4)).join() + '|' + [3, 4, 5].map(j => Math.round(d[o + j] * 8)).join(); let v = map.get(k);
    if (v === undefined) { v = P.length / 3; map.set(k, v); P.push(d[o], d[o + 1], d[o + 2]); N.push(d[o + 3], d[o + 4], d[o + 5]); C.push(d[o + 6]) } idx[i] = v }
  let I = idx, p = new Float32Array(P), a = new Float32Array(N), err = 0;
  if (target && n / 3 > target) [I, err] = S.simplifyWithAttributes(I, p, 3, a, 3, [.3, .3, .3], null, target * 3, 1, ['Permissive']);
  const re = new Int32Array(P.length / 3).fill(-1), order = []; I = I.map(v => re[v] < 0 ? (re[v] = order.push(v) - 1) : re[v]);
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const v of order) for (let j = 0; j < 3; j++) { lo[j] = Math.min(lo[j], p[v * 3 + j]); hi[j] = Math.max(hi[j], p[v * 3 + j]) }
  const c = lo.map((l, j) => (l + hi[j]) / 2), s = Math.max(...lo.map((l, j) => (hi[j] - l) / 2)) || 1, V = new Int16Array(order.length * 4), M = new Int8Array(order.length * 4);
  order.forEach((v, i) => { const l = Math.hypot(a[v * 3], a[v * 3 + 1], a[v * 3 + 2]) || 1; for (let j = 0; j < 3; j++) { V[i * 4 + j] = Math.round((p[v * 3 + j] - c[j]) / s * 32767); M[i * 4 + j] = Math.round(a[v * 3 + j] / l * 127) } M[i * 4 + 3] = Math.round(C[v] * 127) });
  const big = order.length > 65535, ix = big ? new Uint32Array(I) : new Uint16Array(I);
  meta.meshes[name] = {c: c.map(x => +x.toFixed(5)), s: +s.toFixed(5), v: put(V), n: put(M), i: put(ix), nv: order.length, ni: I.length, big: +big}; console.log(name, n / 3, '->', I.length / 3, 'verts', order.length, 'err', err.toFixed(4)) }
const T = {Glacier: 60000, Peaks_far: 64000, Basalt: 20000, HullD: 14000, HullO: 4000, HullI: 6000, HullG: 5000, Cable: 7000, SnowCap: 10000, DarkIron: 22000, Ochre: 15000, Grey: 11000, Iron: 9000};
const man = JSON.parse(fs.readFileSync('raw/man.json'));
for (const k in man) { const b = fs.readFileSync(`raw/${k}.f32`); mesh(k, new Float32Array(b.buffer, b.byteOffset, b.length / 4), T[k]) }
// the approved blaster
const g = fs.readFileSync('/home/user/Degen-Reels/boltcatcher/models/blaster.glb'), jl = g.readUInt32LE(12), j = JSON.parse(g.subarray(20, 20 + jl)), bin = g.subarray(28 + jl);
const acc = i => { const a = j.accessors[i], v = j.bufferViews[a.bufferView], o = (v.byteOffset || 0) + (a.byteOffset || 0), n = a.count * ({SCALAR: 1, VEC2: 2, VEC3: 3})[a.type], K = {5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array}[a.componentType]; return new K(bin.buffer.slice(bin.byteOffset + o, bin.byteOffset + o + n * K.BYTES_PER_ELEMENT)) };
const BT = {RawSteel: 9000, PackedSnow: 5000, Cord: 8000, FinSteel: 9000, Void: 2500, BlackPaint: 6000, GripWood: 2500, TarnishedBrass: 2600, OiledSteel: 2000};
j.meshes.forEach((m, mi) => m.primitives.forEach(p => { const P = acc(p.attributes.POSITION), N = acc(p.attributes.NORMAL), I = acc(p.indices), d = new Float32Array(I.length * 7); I.forEach((v, i) => { for (let k = 0; k < 3; k++) { d[i * 7 + k] = P[v * 3 + k] * .1; d[i * 7 + 3 + k] = N[v * 3 + k] } }); const nm = j.materials[p.material].name; mesh('gun:' + (mi == 2 ? 'needle:' : '') + nm, d, mi == 2 ? 0 : BT[nm]) }));
const rd = (f, K) => { const b = fs.readFileSync('raw/' + f); return new K(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)) };
meta.maps = {near: put(rd('near.i2', Int16Array)), far: put(rd('far.i2', Int16Array)), dirt: put(rd('dirt.u1', Uint8Array)), wall: put(rd('wall.i2', Int16Array))};
const out = '/home/user/Degen-Reels/boltcatcher/web/'; meta.data = Buffer.concat(parts).toString('base64'); fs.writeFileSync(out + 'world.json', JSON.stringify(meta)); console.log((off / 1e6).toFixed(2), 'MB', Object.values(meta.meshes).reduce((a, m) => a + m.ni / 3, 0), 'tris');
const nd = meta.meshes; for (const k in nd) if (k.includes('needle')) console.log(k, nd[k].c, nd[k].s);
