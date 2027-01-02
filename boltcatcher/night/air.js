// The air itself. Between your eye and what you see hangs ice dust and low mist, and every lamp, blast and flashlight lights it up.
// One pass over the finished world: it reads how far away each pixel is and adds the light the air sends back on the way.
import * as THREE from 'three';
import {ShaderPass} from 'three/addons/postprocessing/ShaderPass.js';
const V3 = THREE.Vector3, V4 = THREE.Vector4, N = 5, GUN = .5;

export function makeAir({renderer, U, cam, torch, posts, flashes, ground}) {
  const gl = renderer.getContext(), zero = () => Array.from({length: N + 2}, () => new V4());
  const u = {tDiffuse: {value: null}, tDepth: {value: null}, uInv: {value: new THREE.Matrix4()}, uEye: {value: new V3()}, uFloor: {value: 0}, uT: U.uT, uNoise: U.uNoise, uP: {value: zero()}, uC: {value: zero().map(() => new V3())}, uAt: {value: new V3()}, uDir: {value: new V3()}, uOn: {value: 0}, uMist: {value: 1}, uSteps: {value: 10}};
  const pass = new ShaderPass(new THREE.ShaderMaterial({uniforms: u, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: `
    uniform sampler2D tDiffuse, tDepth, uNoise; uniform mat4 uInv; uniform vec3 uEye, uAt, uDir; uniform float uFloor, uT, uOn, uMist, uSteps; uniform vec4 uP[${N + 2}]; uniform vec3 uC[${N + 2}]; varying vec2 vUv;
    float dust(vec3 p) { return texture2D(uNoise, p.xz * .035 + vec2(uT * .021, p.y * .05 + uT * .006)).r * texture2D(uNoise, p.zx * .11 - vec2(uT * .047, p.y * .16)).g * 2.6; }
    void main() {
      vec4 c = texture2D(tDiffuse, vUv); float z = texture2D(tDepth, vUv).r; gl_FragColor = c; if (z < ${GUN.toFixed(3)}) return;
      vec4 w = uInv * vec4(vec3(vUv, z) * 2. - 1., 1.); vec3 d = w.xyz / w.w - uEye; float L = min(length(d), 140.); d = normalize(d);
      float grain = fract(sin(dot(gl_FragCoord.xy + fract(uT) * 61., vec2(12.9898, 78.233))) * 43758.5453); vec3 add = vec3(0.);
      // mist lying on the snow: thick at your ankles, gone above your head, torn into drifts by the wind
      float top = 1.15, k = d.y / top, base = exp(-max(uEye.y - uFloor, 0.) / top), e = abs(k * L) < .001 ? L : (1. - exp(-clamp(k * L, -6., 30.))) / k;
      float m = base * min(e, 220.) * .045, tear = 0.; for (int i = 0; i < 2; i++) { float s = min(L, 40.) * (float(i) + .5) * .5; tear += dust(uEye + d * s); } tear *= .5;
      m *= (.12 + 2.1 * tear * tear) * uMist; float a = (1. - exp(-m)) * .80; c.rgb = mix(c.rgb, vec3(.045, .066, .098), a);
      // each light in the open air: what a ray picks up on its way past it, worked out exactly
      for (int i = 0; i < ${N + 2}; i++) { if (uP[i].w <= .01) continue; vec3 q = uP[i].xyz - uEye; float b = dot(q, d), h = sqrt(max(dot(q, q) - b * b, 0.) + .05), g = (atan((L - b) / h) + atan(b / h)) / h; add += uC[i] * uP[i].w * g * (.16 + .84 * exp(-h * .16)) * (.62 + .62 * tear); }
      // the flashlight: a cone of lit dust in front of you
      if (uOn > .01) { float far = min(L, 30.), sum = 0.; for (float i = 0.; i < 8.; i++) { if (i >= uSteps) break; float x = (i + .5 + (grain - .5) * .05) / uSteps, s = far * x * x, st = 2. * x * far / uSteps; vec3 p = uEye + d * s, q = p - uAt; float l = length(q), v = dot(q, uDir) / max(l, .01), cone = smoothstep(.925, .995, v); sum += cone * cone * (.25 + 2.1 * texture2D(uNoise, p.xz * .06 + vec2(uT * .035, p.y * .09)).r) / (1. + l * l * .035) * smoothstep(.6, 3.5, l) * st; } add += vec3(.80, .90, 1.) * sum * .013 * uOn; }
      add *= mix(.22, 1., smoothstep(5., 45., L)); gl_FragColor = vec4(c.rgb + add, c.a); // what is close stays clear: you have to see what is coming at you
      }`}));
  // the gun is drawn in front of everything, in the near half of the depth range, so the world's own depths survive behind it
  let near = false; const draw = renderer.shadowMap.render; renderer.shadowMap.render = (...a) => { if (near) gl.depthRange(0, 1); draw.apply(renderer.shadowMap, a); if (near) gl.depthRange(0, GUN) };
  const last = []; let list = [];
  return {pass, hand(f) { near = true; gl.depthRange(0, GUN); f(); near = false; gl.depthRange(0, 1) },
    depth(rt) { rt.depthTexture?.dispose(); rt.depthTexture = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); u.tDepth.value = rt.depthTexture },
    frame(level) { if (!pass.enabled) return; u.uInv.value.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse).invert(); u.uEye.value.copy(cam.position); u.uFloor.value = ground(cam.position.x, cam.position.z); u.uSteps.value = level > 1 ? 8 : 5;
      u.uAt.value.copy(torch.light.position); torch.light.target.getWorldPosition(u.uDir.value).sub(torch.light.position).normalize(); u.uOn.value = torch.light.visible ? torch.light.intensity / 17 : 0;
      list = posts.map(q => [q, Math.hypot(q[0] - cam.position.x, q[1] - cam.position.z)]).sort((a, b) => a[1] - b[1]); for (let i = 0; i < N; i++) { const [q, l] = list[i] || []; if (!q) { u.uP.value[i].w = 0; continue } u.uP.value[i].set(q[0], q[2], q[1], THREE.MathUtils.smoothstep(150 - l, 0, 60) * (.34 + .66 * THREE.MathUtils.smoothstep(l, 4, 26))); q[3] ? u.uC.value[i].set(.072, .112, .145) : u.uC.value[i].set(.160, .088, .034) }
      flashes.forEach((l, i) => { u.uP.value[N + i].set(l.position.x, l.position.y, l.position.z, l.intensity > .2 ? 1 : 0); u.uC.value[N + i].set(l.color.r, l.color.g, l.color.b).multiplyScalar(Math.min(l.intensity, 90) * .0011) }) }};
}
