// The flashlight under your barrel: a warm-white spot with a real reflector pattern, true shadows, and a beam you can see in the blowing ice.
import * as THREE from 'three';
const V3 = THREE.Vector3, damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));

/** What a real reflector throws: a hot middle, a dimmer spill, faint rings and one or two flaws. */
function pattern(n = 512) {
  const c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const u = (i + .5) / n * 2 - 1, v = (j + .5) / n * 2 - 1, r = Math.hypot(u, v), a = Math.atan2(v, u), hot = Math.exp(-((r / .17) ** 2)), sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }, spill = .16 * sm(.44, .24, r) + .135 * sm(.98, .40, r), ring = .022 * Math.sin(r * 76 + Math.sin(a * 3) * .5) * Math.exp(-(((r - .26) / .1) ** 2)), flaw = .02 * Math.sin(a * 7 + 1) * Math.exp(-(((r - .2) / .08) ** 2)); const k = r > .96 ? 0 : Math.min(1, hot * .78 + spill + ring + flaw), o = (j * n + i) * 4; im.data[o] = 255 * k ** .4545; im.data[o + 1] = 250 * k ** .4545; im.data[o + 2] = 238 * k ** .4545; im.data[o + 3] = 255 }
  x.putImageData(im, 0, 0); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export function makeTorch(scene, U, touch) {
  const POWER = 14.5, light = new THREE.SpotLight(0xf4f0ea, POWER, 52, .80, .5, .26); light.map = pattern(); light.castShadow = true; light.shadow.mapSize.set(touch ? 512 : 1024, touch ? 512 : 1024); light.shadow.camera.near = .3; light.shadow.camera.far = 60; light.shadow.bias = -.0006; light.shadow.normalBias = .04; light.shadow.radius = 2; scene.add(light, light.target);
  // the beam itself, only what the ice dust in it sends back to you
  const LEN = 16, g = new THREE.CylinderGeometry(1, .02, 1, 28, 1, true); g.translate(0, .5, 0); g.rotateX(-Math.PI / 2);
  const beam = new THREE.Mesh(g, new THREE.ShaderMaterial({transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: {uT: U.uT, uNoise: U.uNoise, uOn: {value: 1}}, vertexShader: 'varying vec3 vW, vN; varying float vL; void main() { vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vL = -position.z; vN = normalize(mat3(modelMatrix) * vec3(position.xy, 0.)); gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: 'uniform float uT, uOn; uniform sampler2D uNoise; varying vec3 vW, vN; varying float vL; void main() { float f = abs(dot(normalize(vN), normalize(cameraPosition - vW))), n = texture2D(uNoise, vW.xz * .09 + vec2(uT * .09, vW.y * .13)).r * texture2D(uNoise, vW.zy * .21 - vec2(uT * .13, uT * .03)).g; gl_FragColor = vec4(vec3(1., .95, .86) * pow(f, 3.5) * (.015 + .42 * n) * smoothstep(0., .06, vL) * pow(1. - vL, 1.7) * uOn, 1.); }'}));
  beam.frustumCulled = false; const R = Math.tan(.285) * LEN; beam.scale.set(R, R, LEN); scene.add(beam);
  const d = new V3(), at = new V3(), off = new V3(), want = new THREE.Quaternion(), held = new THREE.Quaternion(); let first = true, power = 1;
  const T = {on: true, light, beam, charge: 1, dim: 1, fault: 1,
    /** How brightly a puff of snow at p is lit: moon, mine lamps, your beam. */
    at(p) { off.copy(p).sub(light.position); const l = Math.max(.4, off.length()), c = off.dot(d) / l, m = Math.hypot(p.x - 42, p.z); return .014 + .5 * Math.exp(-m / 9) + (c > .86 ? Math.min(.34, 3.4 / l) * (c - .86) / .14 * power : 0) }, toggle() { T.on = !T.on; return T.on },
    /** It hangs from the gun, so it lags a little behind quick turns. */
    aim(cam, me, dt, level, near = 99, wall = 99) {
      T.dim = damp(T.dim, Math.min(1, Math.max(.62 - .30 * (me.ads || 0), near / (6 + 4 * (me.ads || 0)))), 9, dt);        // your eyes adjust when something fills the beam
      cam.getWorldQuaternion(want); if (first) { held.copy(want); first = false } else held.slerp(want, 1 - Math.exp(-22 * dt)); T.out = damp(T.out ?? 1, Math.min(1, Math.max(0, (wall - .7) / 2)), 10, dt); off.set(.17 * (1 - .8 * (me.ads || 0)) * T.out, -.20 * T.out, .55 - .85 * T.out).applyQuaternion(want); at.copy(cam.position).add(off); d.set(0, .012, -1).applyQuaternion(held);
      power = damp(power, T.on ? T.fault ?? 1 : 0, 40, dt); const t = U.uT.value, low = T.charge < .2 ? .55 + .45 * Math.min(1, Math.abs(Math.sin(t * 9) + Math.sin(t * 23.7) * .8) * 2) : 1; light.intensity = POWER * power * low * T.dim * (.5 + .5 * T.out); light.position.copy(at); light.target.position.copy(at).addScaledVector(d, 10); light.target.updateMatrixWorld();
      light.castShadow = level > 0; light.shadow.radius = level > 1 ? 3 : 2; beam.position.copy(at); beam.quaternion.copy(held); beam.visible = power > .02 && T.out > .6; beam.material.uniforms.uOn.value = power * low;
    }};
  return T;
}
