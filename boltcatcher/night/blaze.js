// The body of an explosion: one rolling ball of fire with its own depth, bright inside, sooty at the edges, that
// lifts off the snow and burns out into dark smoke. The loose puffs and sparks around it come from the game itself.
import * as THREE from 'three';
const LIFE = 1.25;
const VS = `varying vec3 vP; uniform vec3 uC; uniform float uS; void main() { vec3 r = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), u = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
  vec3 f = normalize(cameraPosition - uC); vP = uC + (r * position.x + u * position.y) * uS * 1.75 + f * uS * .5; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.); }`;
const FS = `precision highp float; varying vec3 vP; uniform vec3 uC; uniform float uS, uAge, uSeed, uGround;
  float h(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
  float n(vec3 p) { vec3 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); vec2 e = vec2(0., 1.); return mix(mix(mix(h(i), h(i + e.yxx), f.x), mix(h(i + e.xyx), h(i + e.yyx), f.x), f.y), mix(mix(h(i + e.xxy), h(i + e.yxy), f.x), mix(h(i + e.xyy), h(i + e.yyy), f.x), f.y), f.z); }
  void main() { vec3 o = (cameraPosition - uC) / uS, d = normalize(vP - cameraPosition); float a = uAge; // everything in units of the ball's own size
    float b = dot(o, d), c = dot(o, o) - 2.1, q = b * b - c; if (q < 0.) discard; q = sqrt(q); float t0 = max(0., -b - q), t1 = -b + q; if (t1 < 0.) discard;
    const int N = 30; float s = (t1 - t0) / float(N), T = 1.; vec3 sum = vec3(0.); float t = t0 + s * (.35 + .3 * fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453));
    for (int i = 0; i < N; i++, t += s) { vec3 p = o + d * t; if (p.y * uS + uC.y < uGround - .05) break; float r = length(p); if (r > 1.45) continue;
      vec3 w = p * (3.1 - a * .7) + uSeed; w.y -= a * 1.9; w += (vec3(n(w * .7 + 3.), n(w * .7 + 11.), n(w * .7 + 19.)) - .5) * 1.5; float k = n(w) * .50 + n(w * 2.3 + 7.) * .31 + n(w * 5.1 - a * 2.) * .19;
      float e = 1.0 - r + (k - .5) * 1.9 - a * a * .30, den = smoothstep(0., .40, e); if (den < .01) continue;
      float hot = clamp(e * .55 + (k - .5) * 2.2 + .42 - a * .86, 0., 1.); float soot = smoothstep(.56, .06, hot + (k - .5) * .5);
      vec3 col = mix(vec3(.55, .055, .004), vec3(1.25, .24, .014), smoothstep(.10, .58, hot)); col = mix(col, vec3(2.5, .92, .11), smoothstep(.62, 1., hot)); col = mix(col, vec3(.052, .046, .046) * (1. + .9 * p.y), soot);
      float al = 1. - exp(-den * s * (4.2 + 3. * hot) * (1. - smoothstep(.62, 1., a) * .93)); sum += col * al * T; T *= 1. - al; if (T < .02) break; }
    float al = (1. - T) * (1. - smoothstep(.74, 1., a)); if (al < .004) discard; gl_FragColor = vec4(sum * (1. - smoothstep(.74, 1., a)), al); }`;
export function makeBlaze({scene, ground}) {
  const g = new THREE.PlaneGeometry(2, 2), all = [0, 1, 2, 3].map(() => { const m = new THREE.ShaderMaterial({vertexShader: VS, fragmentShader: FS, uniforms: {uC: {value: new THREE.Vector3()}, uS: {value: 1}, uAge: {value: 1}, uSeed: {value: 0}, uGround: {value: 0}}, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor}), o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 3; scene.add(o); return {o, u: m.uniforms, t: 9, p: new THREE.Vector3(), R: 1} }); let at = 0; // drawn once, empty, on the title, so the first grenade doesn't stutter
  return {all, glow: null, go(p, R = 1) { const b = all[at = (at + 1) % all.length]; b.t = 0; b.p.copy(p); b.R = R; b.u.uSeed.value = Math.random() * 90; b.u.uGround.value = ground(p.x, p.z); b.o.visible = true; this.step(0) },
    step(dt) { for (const b of all) if (b.o.visible) { b.t += dt; const a = b.t / LIFE; if (a >= 1) { b.o.visible = false; continue } const grow = 1 - Math.exp(-b.t * 13); b.u.uS.value = b.R * (.35 + 1.15 * grow + .75 * a); b.u.uC.value.set(b.p.x, b.p.y + b.R * (.55 + .35 * grow + 2.1 * a * a + .7 * a), b.p.z); b.u.uAge.value = a; b.o.position.copy(b.u.uC.value); if (dt && a < .8) this.glow?.(b.u.uC.value, b.R, a) } }};
}
