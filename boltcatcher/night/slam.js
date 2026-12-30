// Snow thrown up in a ring: three torn curtains that leap, hang and fall. One draw call, alive for just over a second.
import * as THREE from 'three';
import {U} from './looks.js';
export function makeCurtain(scene) {
  const N = 110, M = 9, P = [], I = []; for (let s = 0; s < 3; s++) { const o = P.length / 3; for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) P.push(i / N, j / M, s); for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) { const a = o + i * (M + 1) + j; I.push(a, a + 1, a + M + 1, a + 1, a + M + 2, a + M + 1) } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I);
  const u = {uNoise: U.uNoise, uAt: {value: new THREE.Vector4()}, uAge: {value: 9}, uSeed: {value: 0}, uBeam: {value: new THREE.Vector4()}, uPop: {value: 0}, uTurn: {value: 0}};
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: u, vertexShader: `uniform vec4 uAt; uniform float uAge, uSeed, uTurn; uniform sampler2D uNoise; varying vec3 q; varying vec3 vW; varying float vT; varying float vH;
    void main() { float a = position.x * 6.28318, s = position.z, y = position.y; vec2 d = vec2(cos(a + uTurn), sin(a + uTurn)); float t = uAge / (1.0 + .16 * s); vT = t; float n = texture2D(uNoise, d * (.13 + .05 * s) + uSeed + s * .37).r, k = texture2D(uNoise, d * .55 + uSeed + s * .21).g;
      float leap = max(0., 1. - pow(abs(1. - 2.3 * min(t, 1.)), 2.)), top = (1.7 + 2.3 * smoothstep(.30, .70, n) + 1.1 * (k - .5)) * (1. - .22 * s) * (t < .43 ? leap : mix(1., .25, smoothstep(.43, 1., t)));
      float r = uAt.w * (.80 + .16 * s) + (2.2 + 1.5 * s) * (1. - exp(-t * 2.4)) + y * y * top * .55 + y * (.9 + 1.9 * t) + (n - .5) * 1.2 * y; vH = top * y; vec3 w = vec3(uAt.x + d.x * r, uAt.y - .15 - .9 * smoothstep(.5, 1., t) + top * y, uAt.z + d.y * r); vW = w; q = vec3(a * uAt.w, y, s); gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }`,
    fragmentShader: `uniform sampler2D uNoise; uniform vec4 uBeam; uniform float uSeed, uPop; varying vec3 q, vW; varying float vT, vH;
    void main() { float s = q.z + uSeed * 3., lean = q.x + (q.y * .30) * sin(q.x * .7 + s); vec2 st = vec2(lean * .085 + s, q.y * .10 - vT * .22 + s * .7); float a = texture2D(uNoise, st).r, b = texture2D(uNoise, vec2(lean * .42 + s * 1.7, q.y * .16 - vT * .30)).g, c = texture2D(uNoise, vec2(lean * 1.7, q.y * .55 - vT * .55 + s)).b, f = texture2D(uNoise, vec2(lean * .75, q.y * 1.3 - vT * .8 + s)).a;
      // low down it is clods and packed powder, only the tips are drawn out into streaks
      vec2 cl = vec2(q.x * .16 + s, vH * .16 - vT * .5), c2 = cl * 2.9 + .31; float lump = texture2D(uNoise, cl).g * .55 + texture2D(uNoise, c2).r * .30 + texture2D(uNoise, c2 * 2.7).b * .15, tip = smoothstep(.45, .95, q.y);
      float d = mix(lump, a * .42 + b * .36 + c * .22, tip), cut = mix(.30, .60, pow(q.y, 1.3)) + .26 * vT * vT; float body = smoothstep(cut, cut + .13, d); float fade = smoothstep(1., .80, q.y) * smoothstep(0., .05, q.y) * smoothstep(1., .55, vT) * smoothstep(0., .03, vT); float al = body * fade * (.80 - .14 * q.z);
      vec3 to = vW - cameraPosition; float l = length(to), beam = smoothstep(.80, .97, dot(to / l, uBeam.xyz)) * uBeam.w; if ((al *= smoothstep(.6, 1.8, l)) < .01) discard; vec3 col = vec3(.60, .66, .76) * (.055 + .62 * beam / (1. + l * .06) + uPop) * mix(.30 + 1.25 * smoothstep(.34, .66, lump), .55 + .75 * d, tip); gl_FragColor = vec4(col, al); }`}));
  m.frustumCulled = false; m.visible = false; m.renderOrder = 6; scene.add(m);
  return {go(x, y, z, r, yaw = 0) { u.uTurn.value = Math.atan2(Math.cos(yaw), Math.sin(yaw)); u.uAt.value.set(x, y, z, r); u.uAge.value = 0; u.uSeed.value = Math.random(); m.visible = true }, frame(dt, fwd, on) { if (!m.visible) return; const a = u.uAge.value += dt; if (a > 1.35) m.visible = false; u.uBeam.value.set(fwd.x, fwd.y, fwd.z, on); u.uPop.value = .75 * Math.exp(-a / .10) }};
}
