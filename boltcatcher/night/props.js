// The rocks you hide behind and the standing ice: sculpted shapes, many copies, three levels of care by distance.
import * as THREE from 'three';
import {U, solidParts, slumps} from './looks.js';
const V3 = THREE.Vector3, Q = new THREE.Quaternion(), UP = new V3(0, 1, 0), M = new THREE.Matrix4(), E = new THREE.Euler(), P = new V3(), S = new V3();

const picture = async f => { const i = new Image(); i.src = f; await i.decode(); const t = new THREE.Texture(i); t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; t.needsUpdate = true; return t };
const get = async f => { const r = await fetch(f); if (!r.ok) throw new Error(f + ' ' + r.status); return r.arrayBuffer() };
let data; export const ready = Promise.all([get('props.bin').then(async b => { const n = new DataView(b).getUint32(0, true); return [JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))), await new Response(new Blob([new Uint8Array(b, 4 + n)]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer()] }), picture('rock_n.webp'), picture('rock_m.webp')]).then(a => data = a); ready.catch(() => {});

/** Corners share light only with faces that lie nearly level with them, so flat sides stay flat. */
function creased(p, t, extra) {
  const n = t.length / 3, F = new Float32Array(t.length), A = new Float32Array(t.length), at = new Map(), pos = new Float32Array(t.length * 3), nor = new Float32Array(t.length * 3), ex = extra.map(() => new Float32Array(t.length)), a = new V3(), b = new V3(), c = new V3();
  for (let i = 0; i < n; i++) { a.fromArray(p, t[i * 3] * 3); b.fromArray(p, t[i * 3 + 1] * 3).sub(a); c.fromArray(p, t[i * 3 + 2] * 3).sub(a); b.cross(c); b.toArray(A, i * 3); b.normalize().toArray(F, i * 3); for (let j = 0; j < 3; j++) { const v = t[i * 3 + j]; if (!at.has(v)) at.set(v, []); at.get(v).push(i) } }
  for (let i = 0; i < n; i++) for (let j = 0; j < 3; j++) { const v = t[i * 3 + j], k = i * 3 + j; a.set(0, 0, 0); for (const f of at.get(v)) if (F[f * 3] * F[i * 3] + F[f * 3 + 1] * F[i * 3 + 1] + F[f * 3 + 2] * F[i * 3 + 2] > .9) a.x += A[f * 3], a.y += A[f * 3 + 1], a.z += A[f * 3 + 2]; a.normalize().toArray(nor, k * 3); for (let d = 0; d < 3; d++) pos[k * 3 + d] = p[v * 3 + d]; extra.forEach((e, q) => ex[q][k] = e[v]) }
  return [pos, nor, ex];
}
function unpack() {
  const [[meta, buf], rn, rm] = data, out = {}; let o = 0;
  const words = n => { const a = new Uint8Array(buf, o, n), b = new Uint8Array(buf, o + n, n), r = new Int32Array(n); let s = 0; for (let i = 0; i < n; i++) { s += (a[i] | b[i] << 8) << 16 >> 16; r[i] = s } o += n * 2; return r }, bytes = (K, n) => { const r = new K(buf, o, n); o += n; return r };
  for (const k in meta) { const m = meta[k], ice = k[0] === 'i'; out[k] = {h: m.h, levels: m.l.map(([nv, nt], l) => { const xyz = [words(nv), words(nv), words(nv)], p = new Float32Array(nv * 3); for (let i = 0; i < nv; i++) for (let j = 0; j < 3; j++) p[i * 3 + j] = xyz[j][i] / 4095 * m.s + m.c[j];
    const mapped = !ice && !l, n = l ? bytes(Int8Array, nv * 3) : null, ab = mapped ? null : bytes(Uint8Array, nv * 2), t = words(nt * 3), g = new THREE.BufferGeometry(), set = (n, a, s) => g.setAttribute(n, new THREE.BufferAttribute(a, s));
    if (ice) { const [q, r, [x, y]] = creased(p, t, [Float32Array.from(ab.subarray(0, nv), v => v / 255), Float32Array.from(ab.subarray(nv), v => v / 255)]); set('position', q, 3); set('normal', r, 3); set('cav', x, 1); set('cap', y, 1); set('up', Float32Array.from(x, (_, i) => q[i * 3 + 1] / m.h), 1); return g }
    set('position', p, 3); g.setIndex(new THREE.BufferAttribute(Uint16Array.from(t), 1)); if (mapped) { const u = words(nv), v = words(nv), w = new Float32Array(nv * 2); for (let i = 0; i < nv; i++) { w[i * 2] = u[i] / 8191; w[i * 2 + 1] = v[i] / 8191 } set('uv', w, 2); g.computeVertexNormals() }
    else { const N = new Float32Array(nv * 3); for (let i = 0; i < nv; i++) for (let j = 0; j < 3; j++) N[i * 3 + j] = n[j * nv + i] / 127; set('normal', N, 3); set('cav', Float32Array.from(ab.subarray(0, nv), v => v / 255), 1); set('cap', Float32Array.from(ab.subarray(nv), v => v / 255), 1) } return g })} }
  data = [meta, null, rn, rm]; return out;
}

// height of the bare ground, the same two maps the snow is laid on
const LAND = `uniform sampler2D uNear, uFar; varying float vG; float blend(sampler2D t, vec2 p, float n) { p = clamp(p, vec2(0.), vec2(n - 1.01)); ivec2 i = ivec2(p); vec2 f = fract(p); return mix(mix(texelFetch(t, i, 0).r, texelFetch(t, i + ivec2(1, 0), 0).r, f.x), mix(texelFetch(t, i + ivec2(0, 1), 0).r, texelFetch(t, i + ivec2(1, 1), 0).r, f.x), f.y); }
  float landAt(vec2 p) { float k = smoothstep(.6, 4.6, min(min(p.x + 56., p.y + 50.), min(44. - p.x, 50. - p.y))); return mix(blend(uFar, (p + 1024.) / 4., 513.), blend(uNear, (p + vec2(56., 50.)) / .2, 501.), k); }`;
const VERT = `#include <begin_vertex>
  mat3 pm = mat3(modelMatrix) * mat3(instanceMatrix); vW = (modelMatrix * instanceMatrix * vec4(position, 1.)).xyz; vec3 ps = vec3(dot(pm[0], pm[0]), dot(pm[1], pm[1]), dot(pm[2], pm[2])); vM = mat3(pm[0] / ps.x, pm[1] / ps.y, pm[2] / ps.z); vG = vW.y - landAt(vW.xz);`;
const LAMP = {value: [new V3(), new V3()]}, LAMPK = {value: new THREE.Vector2()};      // the two masts at the standing ice, for the light inside it
function material(kind) {      // 0 rock close by, 1 rock far off, 2 ice
  const m = new THREE.MeshStandardMaterial({roughness: .85, metalness: 0}); m.customProgramCacheKey = () => 'prop' + kind; const [, , rn, rm] = data;
  m.onBeforeCompile = sh => { sh.uniforms.uNoise = U.uNoise; sh.uniforms.uSoft = U.uSoft || U.uNoise; if (kind === 2) { sh.uniforms.uLamp = LAMP; sh.uniforms.uLampK = LAMPK } sh.uniforms.uT = U.uT; sh.uniforms.uNear = U.uNear; sh.uniforms.uFar = U.uFar; if (!kind) { sh.uniforms.uRN = {value: rn}; sh.uniforms.uRM = {value: rm} }
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\n${LAND}\nvarying vec3 vW; varying mat3 vM; ${kind ? 'attribute float cav, cap; varying vec4 vA;' : 'varying vec2 vU; varying vec3 vO;'} ${kind === 2 ? 'attribute float up;' : ''}`).replace('#include <begin_vertex>', VERT + (kind ? '\n  vA = vec4(cav, cap, position.y, ' + (kind === 2 ? 'up' : '0.') + '); vM[0] = vM * normal;' : '\n  vU = uv; vO = position;'));
    let f = sh.fragmentShader.replace('#include <common>', `#include <common>\n${solidParts}\nuniform sampler2D uSoft; vec4 soft(vec3 p, vec3 n) { vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z; return texture2D(uSoft, p.zy) * w.x + texture2D(uSoft, p.xz) * w.y + texture2D(uSoft, p.xy) * w.z; }\nvarying float vG; varying vec3 vW; varying mat3 vM; float gR; vec3 gN; ${kind ? 'varying vec4 vA;' : 'varying vec2 vU; varying vec3 vO; uniform sampler2D uRN, uRM;'} ${kind === 2 ? 'float gT, gC; uniform vec3 uLamp[2]; uniform vec2 uLampK;' : ''}`);
    f = f.replace('#include <map_fragment>', kind === 2 ? `
      vec3 N0 = normalize(vM[0] + vec3(1e-5, 2e-5, 1e-5)), V0 = normalize(vW - cameraPosition), c; float thin = clamp(vA.y, 0., 1.), ao = clamp(vA.x, 0., 1.);
      vec4 a = soft(vW * .9, N0), g = tri(vW * 3.1, N0);
      // look into it: two sheets of old cracks and cloud lying below the face
      vec3 R = refract(V0, N0, .76); vec4 q = tri(vW * vec3(.55, .30, .55) + R * .11, N0), w = tri(vW * vec3(.21, .12, .21) + R * .16 + .37, N0);
      float ck = smoothstep(.09, .0, q.a + (a.r - .5) * .16) * smoothstep(.42, .66, w.g + (a.b - .5) * .3), cl = smoothstep(.22, 1.0, w.r * .6 + q.g * .5), vein = smoothstep(.055, .0, w.a);
      c = mix(vec3(.006, .026, .044), vec3(.036, .118, .165), cl); c = mix(c, vec3(.24, .43, .52), ck * .62 + vein * .75); c = mix(c, vec3(.52, .74, .84), smoothstep(.40, .95, thin + (g.r - .5) * .12) * .80); { float F_ = 1. - abs(dot(N0, V0)); c = c * (.62 + .6 * F_) + vec3(.10, .20, .27) * F_ * F_ * F_; }
      // frost: the weather side, the thin edges, the bottom third. The rest stays clear and dark
      float side = dot(N0, normalize(vec3(-.42, .20, -.88)))      /* the drifts trail away from the same wind */, fine = g.b * .55 + texture2D(uNoise, vW.xy * 2.3 + vW.z * 1.7).b * .45, up = clamp(vA.w, 0., 1.), wind = smoothstep(.42, 1.05, side + (w.g - .5) * 1.1 + (a.r - .5) * .5) * .60, rim = smoothstep(.62, .98, thin + (g.r - .5) * .6) * .5, low = smoothstep(.27, .0, up + (w.r - .5) * .55 + (a.g - .5) * .35) * .50, fr = max(max(wind, rim), max(low, smoothstep(.55, .85, N0.y + (a.g - .5) * .3) * .85));
      fr *= smoothstep(-.10, .95, fr * 1.05 + (fine - .5) * .42 + (a.g - .5) * .30);
      fr = max(fr, smoothstep(.16, .02, vG + (a.r - .5) * .30 + (fine - .5) * .2)); c = mix(c, vec3(.30, .40, .48) * (.80 + .4 * g.b), fr * .78); c *= mix(.45, 1., smoothstep(.1, .75, ao)); gR = mix(.20 + a.g * .22, .74, fr); gT = thin; gC = (1. - fr * .60) * (.45 + ck * .9 + vein * .8 + cl * .5);
      gN = normalize(N0 + (a.rgg - .5) * vec3(.16, .10, -.16) + (g.rgb - .5) * vec3(.10, .08, -.10) + (g.gbr - .5) * fr * .5); diffuseColor.rgb = c;` : `
      ${kind ? 'vec3 N0 = normalize(vM[0] + vec3(1e-5, 2e-5, 1e-5)); float ao = clamp(vA.x, 0., 1.), cap = clamp(vA.y, 0., 1.6), edge = .5;' : 'vec3 m = texture2D(uRM, vU).rgb, N0 = normalize(vM * (texture2D(uRN, vU).xyz * 2. - 1.) + vec3(1e-5, 2e-5, 1e-5)); float ao = m.r, cap = m.g, edge = m.b;'}
      vec4 a = soft(vW * .21, N0), d = tri(vW * .83, N0); float la = texture2D(uSoft, vec2((vW.x - vW.z) * .13 + a.g * .3, dot(vW, vec3(.34, .90, .18)) * .62 + a.r * .42 + d.r * .05)).r;      // beds, tilted like the shape
      vec3 c = mix(vec3(.026, .030, .037), vec3(.074, .077, .085), smoothstep(.28, .72, a.r * .62 + d.r * .20 + la * .22)); c = mix(c, vec3(.090, .078, .068), smoothstep(.62, .80, la * .5 + a.g * .6) * .30); c *= vec3(.84, .93, 1.06);
      float speck = smoothstep(.25, .78, d.b); c *= .52 + .34 * d.g + .52 * speck; c *= 1. - .55 * smoothstep(.05, .0, d.a);
      vec3 b = (d.rgb - .5) * vec3(.62, .46, -.62); float gr = d.b, shine = 0.;
      ${kind ? '' : `float dist = length(vW - cameraPosition), near = smoothstep(9., 4.5, dist); vec4 g = tri(vW * 2.1, N0), h = tri(vW * 6.7 + .3, N0);
      // pits, chips and grain, each at its own size
      float pit = smoothstep(.40, .27, g.r * .75 + h.r * .25) * smoothstep(.40, .58, a.g + (d.r - .5) * .6), hair = smoothstep(.040, .0, g.a + (h.r - .5) * .05) * smoothstep(.48, .60, d.r);
      c *= mix(1., (.30 + .80 * smoothstep(.24, .76, g.b) + .62 * smoothstep(.25, .75, h.b)) * (.62 + .76 * smoothstep(.30, .70, g.r)) * (1. - .62 * hair) * (1. - .72 * pit), near); c = mix(c, vec3(.23, .235, .25), near * smoothstep(.62, .74, g.g * .5 + h.g * .25 + g.b * .25) * .55);
      b += near * ((g.rgb - .5) * vec3(1.25, .95, -1.25) + (h.gbr - .5) * vec3(.85, .65, -.85)); b -= near * pit * N0 * .5;
      // three open cracks running through the block, bent by its own shape
      { float px = max(dist * .0016, .0035), size = 1. / length(vM[0]), cut = 0., lip = 0.; for (int i = 0; i < 3; i++) { vec3 q = i == 0 ? vec3(.78, .30, .55) : i == 1 ? vec3(-.52, .44, .73) : vec3(.35, -.72, .60); float e = (dot(vO, q) - (i == 0 ? .10 : i == 1 ? -.16 : -.38) + (a.b - .5) * .30 + (d.r - .5) * .13 + (g.r - .5) * .025) * size, t = abs(e), some = smoothstep(.40, .52, i == 0 ? a.g : i == 1 ? a.r : 1. - a.g), wd = (px + .011 * some * d.g) * some + 1e-4;
          float k = smoothstep(wd * 1.5, wd * .5, t) * some; cut = max(cut, k); lip = max(lip, smoothstep(wd * 5., wd * 1.6, t) * (1. - k) * some * step(0., e)); b += near * normalize(vM * q + 1e-5) * sign(e) * smoothstep(wd * 4., wd, t) * some * .55; }
        c *= 1. - .90 * cut * near; c = mix(c, c * 1.8 + .02, lip * near * .5); }
      gr = mix(d.b, g.b * .5 + h.b * .5, near);`}
      c *= .50 + 1.0 * smoothstep(.12, .95, edge); c = mix(c, vec3(.15, .155, .165), smoothstep(.66, .95, edge + (d.r - .5) * .5) * .5); c *= mix(.30, 1., smoothstep(.08, .72, ao));
      // snow keeps to ledges and hollows, breaks up in grains at its border, and a thin frost runs on past it
      float lie = cap * smoothstep(${kind ? '.10, .45' : '.22, .62'}, N0.y + (a.r - .5) * .4 + (d.g - .5) * .3) + ${kind ? '0.' : 'smoothstep(.42, .12, edge) * smoothstep(.25, .60, N0.y) * .45'}, rag = (d.r - .5) * .75 + (d.b - .5) * .30 + ${kind ? '0.' : '((g.r - .5) * .55 + (g.b - .5) * .45 + (h.b - .5) * .35) * near'}, foot = smoothstep(.34, .0, vG + (a.r - .5) * .50);
      lie = max(lie, foot * 1.05); float sn = smoothstep(.44, .78, lie + rag * (1.1 - lie * .7)), hoar = smoothstep(.12, .62, lie + rag * .8 + (N0.y - .5) * .18) * smoothstep(.40, .66, gr + lie * .18) * .55, dust = smoothstep(.74, 1.05, N0.y + (gr - .5) * .9 + (a.g - .5) * .5) * .35; hoar = max(hoar, dust);
      c = mix(c, vec3(.36, .40, .45), hoar * (1. - sn)); c = mix(c, vec3(.35, .38, .42) * (.62 + .50 * gr + .28 * d.g) * mix(.55, 1., smoothstep(.05, .55, ao)), sn); shine = hoar * (1. - sn) * smoothstep(.35, .75, edge); gR = mix(mix(.90, .78, sn), .42, shine); gN = normalize(N0 + b * (1. - sn * .55)); diffuseColor.rgb = c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = gR;').replace('#include <normal_fragment_maps>', 'normal = normalize((viewMatrix * vec4(gN, 0.)).xyz);')
      .replace('#include <lights_fragment_end>', kind === 2 ? `#include <lights_fragment_end>
      reflectedLight.indirectDiffuse *= ao; reflectedLight.indirectSpecular *= mix(.3, 1., ao) * (1. - fr * .8);
      #if NUM_POINT_LIGHTS > 0
      { vec3 nV = normalize((viewMatrix * vec4(N0, 0.)).xyz), eye = normalize(vViewPosition), body = exp(-(1.02 - gT) * vec3(4.4, 1.55, 1.15)), sum = vec3(0.); float slim = smoothstep(.10, .75, gT);      // lamp light that went through: thick ice keeps the red, thin edges light up
        for (int i = 0; i < NUM_POINT_LIGHTS + 2; i++) { vec3 l, col; float k; if (i < NUM_POINT_LIGHTS) { l = pointLights[i].position + vViewPosition; k = getDistanceAttenuation(max(length(l), .5), pointLights[i].distance, pointLights[i].decay); col = pointLights[i].color; } else { l = (viewMatrix * vec4(uLamp[i - NUM_POINT_LIGHTS], 1.)).xyz + vViewPosition; k = getDistanceAttenuation(max(length(l), .5), 34., 1.6); col = vec3(.55, .82, 1.) * 40. * uLampK[i - NUM_POINT_LIGHTS]; }
          l = normalize(l); float on = pow(clamp(dot(eye, -normalize(l + nV * .30)), 0., 1.), 5.), far = clamp(.5 - .5 * dot(eye, l), 0., 1.), wrap = clamp(.35 - dot(nV, l) * .65, 0., 1.); sum += col * min(k, .16) * (on * (.80 + slim * .9) + wrap * .10 + slim * (.06 + far * far * .42)); }
        reflectedLight.directDiffuse += sum * body * gC; reflectedLight.directSpecular *= .40; }
      #endif` : `#include <lights_fragment_end>
      reflectedLight.indirectDiffuse *= ao; reflectedLight.indirectSpecular *= ao * .5; { float o = mix(.35, 1., smoothstep(.05, .55, ao)); reflectedLight.directDiffuse *= o; reflectedLight.directSpecular *= o; }`);
    sh.fragmentShader = f }; return m;
}

/** A low tail of blown snow, and a thick broken shard. */
function litter() {
  const pos = [], idx = [], N = 14, R = 5; for (let j = 0; j <= R; j++) for (let i = 0; i < N; i++) { const a = i / N * 6.283, q = j / R, w = 1 + .16 * Math.sin(a * 2 + 1) + .10 * Math.sin(a * 5), x = Math.cos(a) * q * w * (Math.cos(a) > 0 ? 1.9 : .9), z = Math.sin(a) * q * w * .85; pos.push(x, (1 - q * q) ** 1.6 * (.85 + .15 * Math.sin(a * 3 + q * 4)) - q * q * .55, z); if (j < R) { const n = j * N + (i + 1) % N, o = j * N + i; idx.push(o, n, o + N, n, n + N, o + N) } }
  const d = new THREE.BufferGeometry(); d.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); d.setIndex(idx); d.computeVertexNormals(); const fill = (g, n, v) => g.setAttribute(n, new THREE.Float32BufferAttribute(new Float32Array(g.attributes.position.count).fill(v), 1)); fill(d, 'cav', 1); fill(d, 'cap', 1.6);
  const s = new THREE.BoxGeometry(1, .62, .55).toNonIndexed(), p = s.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), t = 1 - .45 * (x > 0) * (z > 0) - .25 * (y > 0); p.setXYZ(i, x * t + y * .35, y * (1 + .45 * (x > 0)) + x * .22 * (z > 0), z * t + x * .3) } s.computeVertexNormals(); fill(s, 'cav', .9); fill(s, 'cap', .42); fill(s, 'up', .5);
  return {drift: {h: 1, levels: [d]}, shard: {h: 1, levels: [s]}};
}
/** What stood here before as single blocks round the mine: middle, half sizes, height, turn. */
const BLOCKS = [[-13.05,3.84,0.55,0.32,0.91,2.98],[-12.46,3.35,0.71,0.66,1.29,2.82],[-11.69,2.86,1.37,1.23,2.14,-3.0],[-11.27,2.01,1.14,0.6,1.17,-2.61],[-11.74,1.84,0.4,0.32,0.8,2.75],[-9.19,-29.7,2.95,1.9,4.14,-2.27],[-10.2,-27.94,0.8,0.69,1.46,3.1],[-9.53,-30.83,1.53,1.29,2.23,-2.2],[-8.98,-28.25,1.22,0.77,1.31,2.57],[-6.53,-27.57,0.89,0.56,0.78,-0.88],[10.86,-39.4,4.05,3.41,9.04,2.93],[10.7,-43.42,2.97,1.51,5.51,3.06],[9.42,-42.8,1.41,0.79,2.98,3.1],[11.29,-43.21,2.38,1.82,5.66,-3.04],[12.68,-38.66,2.33,2.11,5.53,2.65],[13.43,-43.03,3.27,1.66,7.48,-3.08],[13.55,-36.5,2.48,1.58,4.54,-0.85],[15.29,-32.37,2.85,2.33,5.07,3.07],[13.05,-32.98,1.58,1.15,2.01,-1.88],[16.43,-32.26,2.08,1.74,3.86,-1.7],[17.23,-34.95,1.35,0.6,2.19,-2.38],[19.54,21.05,0.91,0.59,1.48,3.0],[19.68,20.31,0.69,0.42,0.94,2.37],[20.47,20.86,1.14,0.75,2.23,2.86],[20.54,21.68,1.23,1.1,2.09,-1.62],[20.95,-30.09,1.4,0.82,1.54,3.13],[20.39,-29.74,0.58,0.4,0.78,2.74],[20.36,-30.53,0.43,0.35,0.82,2.73],[21.73,-30.65,0.68,0.33,1.12,2.87],[32.84,18.45,3.45,2.0,6.47,2.8],[34.22,17.03,1.77,1.44,3.13,-0.96],[34.92,20.99,1.74,1.3,2.73,3.03],[34.55,15.89,1.14,0.84,2.34,-2.11],[36.01,17.02,1.47,1.32,1.92,-2.97]];
export const FIELD = [[8.5, -6.5, 1.0, 1.15], [13.5, 4.6, 1.15, 2.1], [19.5, -8, 1.3, 2.3], [21.5, 6.5, 1.0, 1.1], [27, -9.5, 1.2, 1.9], [27.5, 9, 1.1, 1.15], [5, 11.5, 1.2, 2.2], [-6, -8.5, 1.1, 1.2], [-8, 13, 1.25, 2.0], [-18, -6, 1.3, 2.2], [-20, 9, 1.0, 1.15], [3, -18, 1.3, 2.1], [12, 19, 1.1, 1.2], [-3, 24, 1.3, 2.2], [-15, -19, 1.1, 1.2], [23, -20, 1.1, 1.2]];

export function makeProps({scene, base, few}) {
  const shapes = Object.assign(unpack(), litter()), rocks = 'r0 r1 r2 r3 r4 r5'.split(' '), all = [], near = material(0), far = material(1), glassy = material(2), sets = []; let last = [], mast = null, full = 1;
  const hash = (x, z, k) => { const s = Math.sin(x * 12.9898 + z * 78.233 + k * 37.719) * 43758.5453; return s - Math.floor(s) };
  const foot = (x, z, r) => { let lo = base(x, z); for (let i = 0; i < 8; i++) lo = Math.min(lo, base(x + Math.cos(i * .785) * r, z + Math.sin(i * .785) * r)); return lo };
  const put = (k, x, z, rx, rz, h, turn, sink = 0) => { const s = shapes[k], y = foot(x, z, Math.max(rx, rz) * 1.2) + sink * Math.min(rx, rz), top = base(x, z) + h; all.push({k, x, z, r: Math.max(rx, rz, h * .5) * 1.35, y: (y + top) / 2, near: false, m: new THREE.Matrix4().compose(P.set(x, y, z), Q.setFromAxisAngle(UP, turn), S.set(rx, (top - y) / s.h, rz)).elements.slice()}) };
  const pick = (ratio, x, z) => { const l = rocks.slice().sort((a, b) => Math.abs(Math.log(ratio / shapes[a].h)) - Math.abs(Math.log(ratio / shapes[b].h))); return l[hash(x, z, 1) * 3 | 0] };
  const T = {
    rock(x, z, r, h) { const t = hash(x, z, 2) * 6.283; put(pick(h / r, x, z), x, z, r * (.94 + .16 * hash(x, z, 3)), r * (.94 + .16 * hash(x, z, 4)), h, t) },
    /** Standing ice. Its clean side looks at (cx, cz). */
    spike(x, z, r, h, cx, cz, i) { const l = ['i0', 'i1', 'i2', 'i3'].sort((a, b) => Math.abs(Math.log(h / r / shapes[a].h)) - Math.abs(Math.log(h / r / shapes[b].h))), k = l[hash(x, z, 5) < .3 ? 1 : 0]; put(k, x, z, r * (.92 + .14 * hash(x, z, 6)), r * (.92 + .14 * hash(x, z, 7)), h, Math.atan2(z - cz, cx - x) + (hash(x, z, 8) - .5) * .7, .12);
      const away = Math.atan2(z - cz, x - cx), lay = (k, a, d, sx, sy, sz, sink, tip) => { const u = x + Math.cos(a) * d, v = z + Math.sin(a) * d; all.push({k, x: u, z: v, y: base(u, v), r: Math.max(sx * 2, sz), near: false, m: new THREE.Matrix4().compose(P.set(u, base(u, v) + sink, v), Q.setFromEuler(E.set(tip, hash(u, v, 3) * 6.283, tip * .7)), S.set(sx, sy, sz)).elements.slice()}) };
      { const a = away - .8 + hash(x, z, 9) * 1.6, d = r * .75, u = x + Math.cos(a) * d, v = z + Math.sin(a) * d; all.push({k: 'drift', x: u, z: v, y: base(u, v), r: r * 1.8, near: false, m: new THREE.Matrix4().compose(P.set(u, base(u, v) - .02, v), Q.setFromAxisAngle(UP, -.95 + (hash(x, z, 10) - .5) * .5), S.set(r * .72, .20 + .12 * hash(x, z, 11), r * .72)).elements.slice()}) }
      for (let i = 0; i < 6; i++) { const t = hash(x, z, 20 + i), q = .16 + .30 * hash(x, z, 30 + i) ** 2; lay('shard', away + (t - .5) * 4.2, r * (.95 + .75 * hash(x, z, 40 + i)), q * 1.3, q, q, q * .12, (hash(x, z, 50 + i) - .5) * 1.1) }
      LAMP.value[0].set(cx + 1.7, base(cx + 1.2, cz) + 3.9, cz); LAMP.value[1].set(cx - 16, base(cx - 16.5, cz - 5) + 3.9, cz - 5) },
    build() { let soft_;
      for (const [x, z, a, b, h, t] of BLOCKS) { const r = Math.sqrt(a * b); put(pick(h / r, x, z), x, z, a * 1.0, b * 1.0, h, t + (hash(x, z, 9) < .5 ? Math.PI : 0), -.12) } for (const f of FIELD) T.rock(...f);
      for (const k in shapes) { const mine = all.filter(o => o.k === k); if (!mine.length) continue; shapes[k].levels.forEach((g, l) => { const m = new THREE.InstancedMesh(g, k === 'drift' ? soft_ ||= slumps(Object.assign(far.clone(), {onBeforeCompile: far.onBeforeCompile, customProgramCacheKey: far.customProgramCacheKey})) : k[0] !== 'r' ? glassy : l ? far : near, mine.length); m.count = 0; m.receiveShadow = true; m.castShadow = k !== 'drift'; m.frustumCulled = false; m.matrixAutoUpdate = false; m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); scene.add(m); sets.push({m, k, l, list: []}) }) }
      for (const o of all) o.sets = sets.filter(s => s.k === o.k); scene.traverse(o => { const c = o.material && o.material.color; if (!mast && o.material && o.material.isMeshBasicMaterial && c && c.b > 10 && c.r < 6) mast = c }); full = mast ? mast.b : 1;
    },
    /** Which copies are drawn, and how finely. Only the nearest few get the full shape. */
    see(cam) {
      cam.updateMatrixWorld(); fr.setFromProjectionMatrix(M.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); const p = cam.position, now = []; { const [a, b] = LAMP.value, one = Math.hypot(a.x - p.x, a.z - p.z) < Math.hypot(b.x - p.x, b.z - p.z), k = mast ? mast.b / full : 1; LAMPK.value.set(one ? 0 : k, one ? k : 0) } let w = 0, n = 0; for (const s of sets) s.list.length = 0; for (const o of all) o.d = Math.hypot(o.x - p.x, o.z - p.z) - o.r * .7; all.sort((a, b) => a.d - b.d);
      for (const o of all) { if (o.k === 'shard' ? o.d > 30 : o.k[0] !== 'r' ? o.d > 90 : o.d > 105 + o.r * 12) continue; ball.center.set(o.x, o.y, o.z); ball.radius = o.r + 1.2; if (!fr.intersectsSphere(ball)) continue; let l = 0; if (o.k[0] === 'r') { const full = o.d < (o.near ? 14 : 12.5) * (few ? .5 : 1) && n < (few ? 3 : 7); o.near = full; n += full; l = full ? 0 : o.d < 42 ? 1 : 2 } o.sets[l].list.push(o) }
      for (const s of sets) { now.push(s.list.length); for (const o of s.list) now.push(o.m[12], o.m[14]) } if (now.length === last.length && now.every((v, i) => v === last[i])) return; last = now;
      for (const s of sets) { s.list.forEach((o, i) => s.m.instanceMatrix.array.set(o.m, i * 16)); s.m.count = s.list.length; if (s.m.count) s.m.instanceMatrix.needsUpdate = true }
    }, all, sets};
  const fr = new THREE.Frustum(), ball = new THREE.Sphere(); return T;
}
/** Takes the old low blocks round the mine out of a mesh, those far beyond the wall stay. */
export function clear(o) { const g = o.geometry, p = g.attributes.position, i = g.index.array, out = []; for (let k = 0; k < i.length; k += 3) { const x = p.getX(i[k]) * o.scale.x + o.position.x, z = p.getZ(i[k]) * o.scale.x + o.position.z; if (x > 52 || Math.abs(z) > 54) out.push(i[k], i[k + 1], i[k + 2]) } g.setIndex(new THREE.BufferAttribute(new i.constructor(out), 1)) }
