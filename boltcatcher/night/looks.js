// Everything about how Skarn looks: sky, haze, snow, ice, rock and painted metal.
import * as THREE from 'three';
export const SUN = new THREE.Vector3(-.42, .40, -.815).normalize();
export const U = {uT: {value: 0}, uArm: {value: new THREE.Vector3(0, 9, 0)}, uWarm: {value: 0}, uNoise: {value: null}, uSoft: {value: null}, uFoot: {value: null}, uNear: {value: null}, uFar: {value: null}, uDirt: {value: null}, uH: {value: null}, uA: {value: null}, uC: {value: new THREE.Vector2()}, uField: {value: new THREE.Vector4()}, uCell: {value: .024}, uM: {value: 96}, uHeat: {value: 0}, uLit: {value: 1}, uCrater: {value: Array.from({length: 12}, () => new THREE.Vector4(0, 0, 0, -99))}, uStain: {value: Array.from({length: 8}, () => new THREE.Vector4(0, 0, 0, -99))}, uFine: {value: 1}, uMelt: {value: [new THREE.Vector4(1e4, 1e4, 0, 0), new THREE.Vector4(1e4, 1e4, 0, 0)]}};

const COMMON = /* glsl */`
uniform float uT; uniform sampler2D uNoise;
const vec3 SUN = vec3(${SUN.x.toFixed(4)}, ${SUN.y.toFixed(4)}, ${SUN.z.toFixed(4)});
vec3 skyCol(vec3 d) {                 // night: a faint cold glow low in the sky, brighter under the moon, near black above
  float h = max(d.y, 0.), s = clamp(dot(normalize(d.xz + 1e-5), normalize(SUN.xz)) * .5 + .5, 0., 1.);
  vec3 hor = mix(vec3(.0030, .0046, .0085), vec3(.0095, .0150, .0250), pow(s, 3.)), mid = mix(vec3(.0014, .0025, .0058), vec3(.0030, .0056, .0115), s * s);
  return mix(mix(hor, mid, smoothstep(0., .28, h)), vec3(.0006, .0011, .0032), smoothstep(.2, .9, h));
}
vec4 tri(vec3 p, vec3 n) { vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z; return texture2D(uNoise, p.zy) * w.x + texture2D(uNoise, p.xz) * w.y + texture2D(uNoise, p.xy) * w.z; }
`;
export const solidParts = `#ifndef SKARN\n#define SKARN\n${COMMON}\n#endif`;
// One haze for every material: thin air everywhere, blowing ice dust near the ground, coloured by the sky behind it.
THREE.ShaderChunk.fog_pars_vertex = `#ifdef USE_FOG\nvarying vec3 vRay;\n#endif`;
THREE.ShaderChunk.fog_vertex = `#ifdef USE_FOG\nvRay = mvPosition.xyz * mat3(viewMatrix);\n#endif`;
THREE.ShaderChunk.fog_pars_fragment = `#ifdef USE_FOG\nvarying vec3 vRay;\nuniform float fogDensity; uniform vec3 fogColor;\n#ifndef SKARN\n#define SKARN\n${COMMON}\n#endif\n#endif`;
THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
{ float d = length(vRay); vec3 dir = vRay / d; float far = max(d - 7., 0.), y = cameraPosition.y + vRay.y;
  float gust = texture2D(uNoise, (cameraPosition.xz + vRay.xz) * .0035 - uT * vec2(.010, .017)).r;
  float dust = min(exp(-max(y, -2.) / 7.), 1.4) * mix(.35, 1.7, smoothstep(.3, .7, gust));
  float f = 1. - exp(-(far / 2300. + far * dust / 420.) * fogDensity);
  gl_FragColor.rgb = mix(gl_FragColor.rgb, skyCol(vec3(dir.x, max(dir.y, .015), dir.z)) * .94, f); }
#endif`;
const share = (sh, ...k) => k.forEach(n => sh.uniforms[n] = U[n]);

/** Lets a plain three.js material sit in the haze. */
export const hazy = m => { m.onBeforeCompile = sh => share(sh, 'uT', 'uNoise'); return m };

export function sky() {
  return new THREE.Mesh(new THREE.SphereGeometry(3000, 48, 32), new THREE.ShaderMaterial({side: THREE.BackSide, depthWrite: false, fog: false, uniforms: {uT: U.uT, uNoise: U.uNoise}, vertexShader: 'varying vec3 vD; void main() { vD = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `varying vec3 vD; ${COMMON}
  void main() { vec3 d = normalize(vD), c = skyCol(d); float s = clamp(dot(normalize(d.xz), normalize(SUN.xz)) * .5 + .5, 0., 1.), z = d.y;
    vec2 q = d.xz / max(z + .10, .03); q = vec2(dot(q, vec2(.36, .93)) * .035, dot(q, vec2(-.93, .36)) * .10) + uT * .00012; float n = texture2D(uNoise, q).r * .7 + texture2D(uNoise, q * 2.7).g * .3;
    float f = smoothstep(.50, .68, n) * smoothstep(.015, .16, z) * smoothstep(.95, .4, z) * .7; c = mix(c, mix(vec3(.002, .003, .006), vec3(.012, .017, .026), s * s), f);
    float sd = dot(d, SUN); { vec3 g = d * 210., id = floor(g), r = fract(sin(vec3(dot(id, vec3(127.1, 311.7, 74.7)), dot(id, vec3(269.5, 183.3, 246.1)), dot(id, vec3(113.5, 271.9, 124.6)))) * 43758.5453); float b = step(.9965, r.x) * smoothstep(.42, .05, length(fract(g) - .5 - (r.yzx - .5) * .4)); c += mix(vec3(.7, .85, 1.2), vec3(1.2, .95, .75), r.y) * b * (.12 + 1.6 * pow(r.z, 7.)) * smoothstep(.03, .30, z) * (1. - f) * (.75 + .25 * sin(uT * (2. + 5. * r.y) + r.z * 40.)); }
    c += vec3(.05, .07, .10) * pow(max(sd, 0.), 24.) * .5 + vec3(.10, .13, .17) * pow(max(sd, 0.), 700.);
    // The moon and the giant are drawn flat on the picture, so they stay round wherever they stand on the screen.
    vec3 e = mat3(viewMatrix) * d; vec2 pp = e.xy / min(e.z, -.02); 
    { vec3 k = mat3(viewMatrix) * SUN; vec2 q = (pp - k.xy / min(k.z, -.02)) / .0335; float rr = dot(q, q);
      if (k.z < -.05 && e.z < -.02 && rr < 1.1) { vec3 n = vec3(q, sqrt(max(1. - rr, 0.))); vec2 g = q / (1. + n.z);
        float sea = smoothstep(.40, .62, texture2D(uNoise, g * .17 + .31).r * .75 + texture2D(uNoise, g * .5 + .1).g * .25), fine = texture2D(uNoise, g * 1.9).r, pit = 0.;
        for (int o = 0; o < 3; o++) { float z = o == 0 ? 3.2 : o == 1 ? 6.5 : 13.; vec2 a = g * z + float(o) * 7.3, id = floor(a); vec3 r = fract(sin(vec3(dot(id, vec2(127.1, 311.7)), dot(id, vec2(269.5, 183.3)), dot(id, vec2(419.2, 371.9)))) * 43758.5453);
          vec2 w = fract(a) - .5 - (r.xy - .5) * .4; float R = mix(.10, .28, r.z), l = length(w) / R; pit += (smoothstep(.75, 1., l) * smoothstep(1.35, 1., l) * .30 - smoothstep(1., .5, l) * .16 + dot(w / R, vec2(.55, -.5)) * smoothstep(1.05, .7, l) * .30) * step(.35, r.z) / float(o + 1); }
        float lit = smoothstep(-.02, .85, dot(n, normalize(vec3(-.42, .30, .80)))), t = (.98 - .42 * sea) * (.82 + .36 * fine) * (1. + pit); c = mix(c, vec3(.98, 1.02, 1.10) * t * mix(.05, 1.12, lit), smoothstep(1., .955, rr)); } }
    // Skarn's parent world: a banded giant with a thin tilted ring
    { vec3 ctr = normalize(vec3(.90, .40, .20)), k = mat3(viewMatrix) * ctr; const float R = .115;
      if (k.z < -.05 && e.z < -.02) { vec2 a = (pp - k.xy / k.z) / R, ax = normalize((mat3(viewMatrix) * normalize(cross(ctr, vec3(0., 1., 0.)))).xy); a = vec2(dot(a, ax), dot(a, vec2(-ax.y, ax.x))); a = vec2(a.x * .914 + a.y * .407, a.y * .914 - a.x * .407); float rr = dot(a, a);
        if (rr < 5.6) { float u = a.x, v = a.y, nz = sqrt(max(1. - rr, 0.)), ins = smoothstep(1., .972, rr), veil = smoothstep(.02, .30, z); vec3 n = vec3(u, v, nz), L = normalize(vec3(-.80, .30, .42));
          float la = v * .985 + nz * .17, lo = atan(u, nz) * .5, w1 = texture2D(uNoise, vec2(lo * .22, la * .30)).r - .5, w2 = texture2D(uNoise, vec2(lo * .9 + .3, la * 1.1)).g - .5, y = la + w1 * .055 + w2 * .020;
          float bd = texture2D(uNoise, vec2(.37, y * .34)).r * .62 + texture2D(uNoise, vec2(.71, y * 1.15)).r * .38, k1 = smoothstep(.34, .66, bd); vec2 st = vec2(lo - .10, (la + .30) * 1.9); float eye = exp(-dot(st, st) * 95.);
          vec3 skin = mix(vec3(.013, .017, .027), vec3(.034, .038, .047), k1); skin = mix(skin, vec3(.044, .040, .040), eye * .8) * (.88 + .5 * w2); float lam = dot(n, L), lit = smoothstep(-.10, .95, lam) * (.55 + .45 * nz);
          float yr = v / .17, sh = length(vec2(u + .10, yr * .9 + 1.15)); lit *= 1. - .55 * smoothstep(1.40, 1.50, sh) * smoothstep(2.10, 1.95, sh) * step(v, .25);  // the ring's shadow on it
          float rim = pow(1. - nz, 3.) * smoothstep(-.1, .5, lam); c = mix(c, skin * lit * 1.25 + vec3(.010, .016, .028) * rim + c * .25, ins * veil * .94);
          float rg = sqrt(u * u + v * v / .0289), f1 = texture2D(uNoise, vec2(rg * .30, .3)).r, f2 = texture2D(uNoise, vec2(rg * 1.7, .8)).r, den = smoothstep(1.30, 1.36, rg) * smoothstep(2.24, 2.18, rg) * mix(.30, 1., smoothstep(.36, .62, f1 * .55 + f2 * .45));
          den *= 1. - .92 * smoothstep(1.845, 1.86, rg) * smoothstep(1.915, 1.90, rg); den *= mix(.55, 1., smoothstep(1.35, 1.55, rg)); float behind = ins * step(0., v), dark = smoothstep(.0, .35, u) * step(0., v) * smoothstep(1.02, .96, abs(v * .9 - u * .10) / .30 + .0) ;
          c = mix(c, vec3(.040, .044, .053) * (.85 + .3 * f2) * (1. - .85 * dark), den * (1. - behind) * veil * .62); } } }
    if (d.y < 0.) c = mix(c, vec3(.012, .017, .028), smoothstep(0., -.08, d.y)); gl_FragColor = vec4(c, 1.); }`}));
}

/** The ground. Nested grids around the player, each twice as coarse as the last, raised by the terrain maps and the live snow. */
export function snow(M) {
  U.uM.value = M; const mat = new THREE.MeshStandardMaterial({roughness: .75, envMapIntensity: 1});
  mat.onBeforeCompile = sh => {
    share(sh, 'uT', 'uNoise', 'uNear', 'uFar', 'uDirt', 'uH', 'uA', 'uC', 'uField', 'uCell', 'uM', 'uCrater', 'uStain', 'uFine', 'uMelt', 'uSoft', 'uFoot');
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
      attribute float lv; uniform sampler2D uNear, uFar, uH; uniform vec2 uC; uniform vec4 uField; uniform float uCell, uM; varying vec3 vW; varying vec2 vG; varying vec3 vHole; vec3 P0; vec2 G0;
      vec3 bsp(sampler2D t, vec2 p, int n) { vec2 b = floor(p), f = p - b; ivec2 i = ivec2(b) - 1; vec2 g = 1. - f, f2 = f * f, f3 = f2 * f;
        vec2 w[4]; w[0] = g * g * g / 6.; w[1] = (3. * f3 - 6. * f2 + 4.) / 6.; w[2] = (-3. * f3 + 3. * f2 + 3. * f + 1.) / 6.; w[3] = f3 / 6.; vec2 d[4]; d[0] = -g * g * .5; d[1] = 1.5 * f2 - 2. * f; d[2] = -1.5 * f2 + f + .5; d[3] = f2 * .5;
        vec3 r = vec3(0.); for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) { float h = texelFetch(t, clamp(i + ivec2(x, y), ivec2(0), ivec2(n - 1)), 0).r; r += h * vec3(w[x].x * w[y].y, d[x].x * w[y].y, w[x].x * d[y].y); } return r; }
      vec3 ground(vec2 p) { vec2 e = min(p - vec2(-56., -50.), vec2(44., 50.) - p); float k = smoothstep(.6, 4.6, min(e.x, e.y)); vec3 f = vec3(0.), n = vec3(0.);
        if (k < 1.) { f = bsp(uFar, (p + 1024.) / 4., 513); f.yz /= 4.; } if (k > 0.) { n = bsp(uNear, (p - vec2(-56., -50.)) / .2, 501); n.yz /= .2; } return mix(f, n, k); }
      void skarn() { float c = uCell * exp2(lv), c2 = 2. * c; vec2 o = floor(uC / c2 + .5) * c2, g = position.xz; float t = clamp((max(abs(g.x), abs(g.y)) / uM - .78) / .16, 0., 1.); g -= (g - 2. * floor(g * .5)) * t; vec2 p = o + g * c;
        vec3 h = ground(p); vec2 q = (p - uField.xy) / uField.z; float dh = 0., away = max(abs(p.x - uC.x), abs(p.y - uC.y)); if (c < .35 && away < 45.) dh = textureLod(uH, q, 0.).r * smoothstep(45., 41., away);
        P0 = vec3(p.x, h.x + dh, p.y); G0 = h.yz; float ci = c * .5; vHole = lv < .5 ? vec3(0., 0., -1.) : vec3(floor(uC / c + .5) * c, uM * ci - ci * .25); }`)
      .replace('#include <beginnormal_vertex>', 'skarn(); vec3 objectNormal = normalize(vec3(-G0.x, 1., -G0.y));').replace('#include <begin_vertex>', 'vec3 transformed = P0; vW = P0; vG = G0;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      #ifndef SKARN\n#define SKARN\n${COMMON}\n#endif
      uniform sampler2D uH, uA, uDirt; uniform vec2 uC; uniform vec4 uField; uniform vec4 uCrater[12], uStain[8]; uniform float uFine; uniform sampler2D uSoft, uFoot; uniform vec4 uMelt[2]; float gPit = 0., gMelt = 0., gIn = 0., gCrust = 0., gPow = 0.; vec3 gFlat = vec3(0., 1., 0.); varying vec3 vW; varying vec2 vG; varying vec3 vHole; vec4 at; float gWet = 0., gDeep = 0., gShade = 1., gAO = 1., gIce = 0.; vec3 gHot = vec3(0.), gBlood = vec3(0.);
      float dH(vec2 p) { vec2 q = (p - uField.xy) / uField.z; return texture2D(uH, q).r; }
      float gCalm = 1., gRidge = 0., gRip = 0., gGrain = 1.; vec2 gWarp = vec2(0.);
      void gritMasks(vec2 p, float fade) { vec2 w = vec2(dot(p, vec2(.5, .866)), dot(p, vec2(-.866, .5))); gCalm = (1. - at.x) * (1. - at.z); gGrain = mix(mix(.62, .10, gPow), 1.15, gCrust);
        float a = texture2D(uNoise, w * vec2(.03, .08) + .77).g, b = texture2D(uNoise, w * vec2(.21, .30) + .63).b, far = mix(.12, 1., fade * fade * fade);
        gRidge = (1. - gPow) * (1. - gCrust * .7) * .0017 * mix(.2, 1., fade * fade) * mix(.55, 1., fade) * smoothstep(.34, .58, a) * mix(.3, 1., smoothstep(.42, .62, b)) * gCalm; gRip = .0030 * gPow * gCalm * fade * fade * smoothstep(.36, .60, 1. - a); }
      float grit(vec2 p, float fade) { vec2 w = vec2(dot(p, vec2(.5, .866)), dot(p, vec2(-.866, .5))); w += (texture2D(uNoise, w * .012).rg - .5) * vec2(1., 1.5); float big = texture2D(uSoft, w * vec2(.048, .088)).r;
        float h = (smoothstep(.36, .74, big) * mix(.024, .015, fade * fade) + (texture2D(uSoft, p * vec2(.47, .53)).r - .5) * mix(.0015, .007, fade * fade * fade) + (texture2D(uNoise, p * .085).g - .5) * mix(.004, .013, fade) * gGrain) * gCalm;
        if (gRidge > .00006) { float s1 = texture2D(uNoise, w * vec2(.085, .50) + .37).g; h += smoothstep(.50, .56, s1) * smoothstep(.86, .56, s1) * .6 * gRidge * smoothstep(.40, .62, texture2D(uNoise, p * .043 + .29).b); }
        if (gRip > .0001) h += smoothstep(.34, .70, texture2D(uSoft, w * vec2(.19, .52) + big * .34).g) * gRip;
        if (fade > .02) { vec2 z = vec2(p.x * .8 - p.y * .6, p.x * .6 + p.y * .8); float n1 = texture2D(uNoise, p * 1.3).b, n2 = texture2D(uSoft, z * .15 + .19).r, n3 = texture2D(uNoise, z * 2.9 + .4).g; h += (n1 - .5) * mix(.0036, .034, at.y) * (1. - at.z) * fade * mix(gGrain, 1., at.y) + ((n2 - .5) * mix(.052, .034, gCrust) + (n3 - .5) * .0021 * fade) * gCalm * fade; }
        if (at.y > .02) h += (texture2D(uNoise, p * .9).r - .5) * .05 * at.y * (1. - at.z) * fade;
        if (gCrust > .02) h += (smoothstep(.38, .60, texture2D(uNoise, p * .13 + .17).r) * .015 + smoothstep(.46, .70, texture2D(uNoise, p * .31 + .53).g) * .003 * fade) * gCrust * gCalm;
        if (gMelt > .01) h -= gMelt * .020 * (.7 + .6 * texture2D(uNoise, p * 1.7).r);
        return at.z > .01 ? h + (texture2D(uNoise, p * 1.1).r - .5) * .06 * at.z : h; }`)
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n if (max(abs(vW.x - vHole.x), abs(vW.z - vHole.y)) < vHole.z) discard;')
      .replace('#include <map_fragment>', `
        vec2 P = vW.xz; float dist = distance(vW, cameraPosition), lum = 0.;
        #if NUM_POINT_LIGHTS > 0
          for (int i = 0; i < NUM_POINT_LIGHTS; i++) { vec3 lc = pointLights[i].color; lum += max(lc.r, max(lc.g, lc.b)) * getDistanceAttenuation(length(pointLights[i].position + vViewPosition), pointLights[i].distance, pointLights[i].decay); }
        #endif
        #if NUM_SPOT_LIGHTS > 0
          for (int i = 0; i < NUM_SPOT_LIGHTS; i++) { vec3 sl = spotLights[i].position + vViewPosition; float sd = length(sl); lum += max(spotLights[i].color.r, spotLights[i].color.b) * getDistanceAttenuation(sd, spotLights[i].distance, spotLights[i].decay) * smoothstep(spotLights[i].coneCos - .02, spotLights[i].penumbraCos, dot(sl / sd, spotLights[i].direction)); }
        #endif
        float lit = smoothstep(.002, .010, lum); vec2 q = (P - uField.xy) / uField.z; float inF = smoothstep(45., 41., max(abs(P.x - uC.x), abs(P.y - uC.y))); at = texture2D(uA, q) * inF;
        float h0 = dH(P) * inF; float gBurn = smoothstep(-.035, -.13, h0) * at.z; float dirt = 0.; vec2 dq = (P - vec2(-56., -50.)) / 100.2; if (all(greaterThan(dq, vec2(0.))) && all(lessThan(dq, vec2(1.)))) dirt = texture2D(uDirt, dq).r;
        float used = abs(h0); if (lit > 0. && inF > 0.) used += abs(dH(P + vec2(.27, .0))) + abs(dH(P + vec2(-.135, .234))) + abs(dH(P - vec2(.135, .234))); if (used > .0006 && lit > 0. && inF > 0. && dist < 32. && uFine > 0.) {       // a low sun throws long shadows out of every footprint
          float j = fract(sin(dot(gl_FragCoord.xy, vec2(12.99, 78.23))) * 43758.5) * .5;
          float a = 0.; for (int i = 0; i < 6; i++) { if (uFine < 2. && (i & 1) == 1) continue; float th = float(i) * 1.047 + j * 2.; a += dH(P + vec2(cos(th), sin(th)) * .13) + dH(P + vec2(cos(th), sin(th)) * .30); } gPit = smoothstep(-.012, -.105, h0) * mix(1., .55, smoothstep(9., 18., dist)); gAO = clamp(1. - max(a / (uFine < 2. ? 6. : 12.) - h0, 0.) * 12., .20, 1.) * clamp(1. + max(h0, 0.) * 1.5, 1., 1.15); }
        { float pa = texture2D(uNoise, P * .0125 + .13).r, pb = texture2D(uNoise, P * .031 + .61).g, m = pa * .65 + pb * .35; gPow = smoothstep(.44, .56, m); gCrust = smoothstep(.45, .38, m); }
        if (lit > 0.) for (int i = 0; i < 2; i++) { vec4 k = uMelt[i]; vec2 w = P - k.xy; float r = length(w); if (r > k.z + 1.6 || k.z < .1) continue; vec2 u = w / max(r, .01); float n1 = texture2D(uNoise, u * .21 + k.xy * .037).r, n2 = texture2D(uNoise, P * .55).g, n3 = texture2D(uNoise, P * 2.1).b, hw = (.13 + .34 * smoothstep(.32, .62, n1)) * smoothstep(.29, .37, n1 * .6 + n2 * .4);
          float dd = abs(r - k.z + (n2 - .5) * .7 + (n3 - .5) * .16); gMelt = max(gMelt, smoothstep(hw, hw * .2, dd) * step(.02, hw)); gIn = max(gIn, smoothstep(k.z + .1, k.z - 1.4, r) * smoothstep(.30, .55, n2 * .6 + n3 * .4)); }
        gIce = max(at.z, gMelt * .42); float cr = texture2D(uNoise, vec2(dot(P, vec2(.5, .866)), dot(P, vec2(-.866, .5))) * vec2(.085, .50) + .37).g; vec3 col = mix(vec3(.80, .86, .95) + smoothstep(.46, .60, cr) * vec3(.04, .035, .02) * (1. - gPow) + gPow * vec3(.04, .03, .015), vec3(.78, .84, .90), at.x * .7); col = mix(col, vec3(.27, .235, .21), dirt * (.45 + .4 * texture2D(uNoise, P * .23).r)); col = mix(col, mix(vec3(.045, .17, .26), vec3(.30, .50, .60), smoothstep(.35, .7, texture2D(uNoise, P * .7).r) * smoothstep(-.42, -.12, h0)), gIce * .92); col *= 1. - .13 * gCrust; col = mix(col, col * vec3(.60, .64, .71), smoothstep(-.01, -.09, h0) * (1. - gIce) * .85); col *= mix(vec3(.80, .89, 1.03), vec3(1.), smoothstep(.95, .72, gAO) < .5 ? 1. : .9); col *= (1. - .20 * gIn * (1. - gMelt)) * (1. - .62 * texture2D(uFoot, P / 400. + .5).r); if (gIce > .03) { float c1 = abs(texture2D(uNoise, P * .19 + .4).r - .5), c2 = abs(texture2D(uNoise, P * .57 + .13).g - .5); col = mix(col, vec3(.62, .80, .88), gIce * (smoothstep(.016, .0, c1) * .75 + smoothstep(.020, .0, c2) * .38 * smoothstep(14., 5., dist))); } col = mix(col, vec3(.030, .055, .080) + .05 * smoothstep(.45, .7, texture2D(uNoise, P * 5.).r), gBurn); diffuseColor.rgb = col;
        { float raw = at.w; if (raw > .015) { float n = texture2D(uNoise, P * 2.9).r, f = texture2D(uNoise, P * 9.).b, v = raw + (n - .5) * .34 + (f - .5) * .22 * smoothstep(20., 4., dist); { float n1 = texture2D(uNoise, P * .9 + .2).r, n2 = texture2D(uNoise, P * 3.7).g; v *= 1. - .55 * smoothstep(.55, .76, n1 * .75 + n2 * .25) * smoothstep(.75, .40, raw); } gWet = smoothstep(.17, mix(.32, .60, smoothstep(.35, .65, texture2D(uNoise, P * .6).b)), v) * smoothstep(.015, .08, raw); gDeep = smoothstep(.42, .86, v); vec3 seep = mix(vec3(.30, .070, .062), vec3(.080, .006, .007), smoothstep(.24, .46, v)); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1., .56, .54), smoothstep(.02, .20, raw) * .85); diffuseColor.rgb = mix(diffuseColor.rgb, mix(seep, vec3(.050, .004, .006), gDeep), gWet); } }
        for (int i = 0; i < 12; i++) { vec4 k = uCrater[i]; float age = uT - k.w; if (age < 9. && k.z != 0.) { float r = distance(P, k.xy) / abs(k.z); if (r < 1.7) { float heat = exp(-pow(r / .40, 2.2)) * exp(-age / .8); if (k.z < 0.) { gHot += vec3(2.2, 2.6, 3.) * exp(-r * r * 26.) * exp(-age / .06); } else gHot += (vec3(9., 1.5, .16) * heat + vec3(9., 5., 2.) * pow(heat, 5.)) * smoothstep(-.02, -.10, h0 + .05) + vec3(.9, .20, .03) * exp(-r * 2.) * exp(-age / .5); } } }`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(mix(.78 + .10 * gPow - .26 * gCrust - .34 * gIn, .16, gIce * .9), mix(.55, .30, gDeep), gWet);')
      .replace('#include <normal_fragment_begin>', `float faceDirection = 1.; float e = max(.016, dist * .0016), fd = smoothstep(17., 4., dist); vec2 X = vec2(e, 0.), Z = vec2(0., e); vec2 gr = vG; if (lit > 0.) { gritMasks(P, fd); float g0 = grit(P, fd); gr += vec2(grit(P + X, fd) - g0, grit(P + Z, fd) - g0) / e * smoothstep(160., 30., dist) * mix(.30, 1., smoothstep(.07, .46, abs(cameraPosition.y - vW.y) / dist)) * (1. - .75 * gDeep) * lit; }
        if (used > .0006 && lit > 0. && inF > 0.) { float f = max(.034, dist * .0022); vec2 A = vec2(f, 0.), B = vec2(0., f); vec2 pg = vec2(dH(P + A) - dH(P - A), dH(P + B) - dH(P - B)) / (2. * f) * inF; gr += pg / (1. + .95 * length(pg)) * mix(1., .35, smoothstep(9., 18., dist)); }
        vec3 wn = normalize(vec3(-gr.x, 1., -gr.y)); vec3 normal = normalize((viewMatrix * vec4(wn, 0.)).xyz); gFlat = normalize((viewMatrix * vec4(normalize(vec3(-vG.x, 1., -vG.y)), 0.)).xyz); vec3 nonPerturbedNormal = normal;`)
      .replace('#include <normal_fragment_maps>', '')
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        { vec3 dd = reflectedLight.directDiffuse; dd *= mix(vec3(1.), vec3(.27, .29, .335), gPit); dd *= 1. - .45 * gBurn; float l = dot(dd, vec3(.3, .5, .2)), clean = (1. - gWet) * (1. - dirt * .7); dd = mix(dd, vec3(l) * vec3(.985, 1., 1.02), .36 * clean); dd *= mix(vec3(1.), mix(vec3(.62, .665, .74), vec3(.985, 1.005, 1.03), smoothstep(.45, 1., dot(wn, normalize(vec3(-vG.x, 1., -vG.y))) * 6. - 5.)), mix(.8, .45, gCrust) * clean); reflectedLight.directDiffuse = dd * mix(vec3(.46, .50, .56), vec3(1.), gShade) / (1. + .95 * l) * .86; } reflectedLight.directSpecular *= mix(.35, 1., max(gIce, gWet)) * (1. - .55 * gBurn); reflectedLight.indirectDiffuse *= gAO; reflectedLight.indirectSpecular *= gAO * mix(.5, 1., gIce);
        vec3 vd = normalize(cameraPosition - vW); reflectedLight.directDiffuse += diffuseColor.rgb * vec3(.5, .7, 1.) * .012 * gShade * pow(max(dot(-vd, SUN), 0.), 3.) * (1. - gIce);      // light coming through the crests
        if (lit > 0. && dist < 10. && uFine > 0.) { vec2 c = floor(P * 260.); vec3 r = fract(sin(vec3(dot(c, vec2(127.1, 311.7)), dot(c, vec2(269.5, 183.3)), dot(c, vec2(419.2, 371.9)))) * 43758.5453); vec3 rn = normalize(wn + (r - .5) * 1.5); reflectedLight.directSpecular += vec3(3.) * min(reflectedLight.directDiffuse.g * 1.4, 1.) * max(smoothstep(.9982, .9998, dot(normalize(vd + SUN), rn)), smoothstep(.9988, .9999, dot(vd, normalize(wn + (r.zxy - .5) * 2.6))) * smoothstep(9., 4., dist)) * smoothstep(.02, .12, reflectedLight.directDiffuse.r) * smoothstep(10., 3., dist) * (1. - gIce); }`)
      .replace('#include <lights_physical_pars_fragment>', THREE.ShaderChunk.lights_physical_pars_fragment.replace('vec3 irradiance = dotNL * directLight.color;', 'vec3 irradiance = dotNL * directLight.color; reflectedLight.directDiffuse += saturate(dot(gFlat, directLight.direction)) * .58 * pow(1. - smoothstep(0., .9, dotNL / max(.02, saturate(dot(gFlat, directLight.direction)))), 1.5) * (gAO * 1.3 - .3) * directLight.color * RECIPROCAL_PI * vec3(.80, .85, .93) * (1. - gIce);'))
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += gHot;')
      .replace('#include <opaque_fragment>', `vec2 sw = vec2(dot(P, vec2(.5, .866)), dot(P, vec2(-.866, .5))); float sk = texture2D(uNoise, sw * vec2(.018, .11) - vec2(uT * .075, 0.)).r * texture2D(uNoise, sw * vec2(.05, .30) - vec2(uT * .16, .3)).g;       // powder skimming over the surface
        outgoingLight = mix(outgoingLight, skyCol(normalize(vRay * vec3(1., 0., 1.) + vec3(0., .02, 0.))) * .8 + reflectedLight.directDiffuse * .35 + .003, smoothstep(.27, .46, sk) * .42 * smoothstep(3., 22., dist));\n#include <opaque_fragment>`);
  };
  // Cut into twelve wedges around the player, so what is behind you is never drawn. Lighter picture levels use fewer, larger squares over the same distance.
  const N = 12, g = new THREE.Group(), cell = U.uCell.value, sets = [];
  const build = (M, lv, hole, core) => { const at = new THREE.InstancedBufferAttribute(new Float32Array(lv), 1), part = Array.from({length: N + 1}, () => ({P: [], I: [], id: new Map()})), v = (q, x, z) => { const k = x * 4096 + z; let i = q.id.get(k); if (i === undefined) { i = q.P.length / 3; q.id.set(k, i); q.P.push(x, 0, z) } return i };
    for (let z = -M; z < M; z++) for (let x = -M; x < M; x++) { if (hole && x >= -hole && x < hole && z >= -hole && z < hole) continue; const near = core && x >= -core && x < core && z >= -core && z < core, q = part[near ? N : Math.floor((Math.atan2(z + .5, x + .5) / (2 * Math.PI) + 1) * N) % N], a = v(q, x, z), b = v(q, x + 1, z), c = v(q, x, z + 1), e = v(q, x + 1, z + 1); (x + z) & 1 ? q.I.push(a, c, b, b, c, e) : q.I.push(a, c, e, a, e, b) }
    return part.map(({P, I}, k) => { if (!I.length) return null; const geo = new THREE.InstancedBufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); geo.setIndex(I); geo.setAttribute('lv', at); geo.instanceCount = lv.length; const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.receiveShadow = true; m.visible = false; m.userData.wedge = k < N ? (k + .5) / N * 2 * Math.PI : null; g.add(m); return m }).filter(Boolean) };
  const c0 = new THREE.Vector3(); let now = -1;
  /** Shows the wedges the camera can see. level = picture level 0 to 2. */
  g.aim = (cam, level) => { const k = level > 1 ? 1 : level ? .714 : .571, m = Math.round(M * k / 4) * 4; const set = sets[m] ??= [...build(m, [0], 0, 24), ...build(m, [1, 2, 3, 4, 5, 6, 7, 8, 9], m / 2 - 3, 0)]; if (now !== m) { if (sets[now]) for (const o of sets[now]) o.visible = false; now = m; U.uM.value = m; U.uCell.value = cell * M / m }
    const e = cam.matrixWorld.elements, face = Math.atan2(-e[10], -e[8]), up = Math.abs(Math.asin(Math.max(-1, Math.min(1, -e[9])))), h = cam.fov * Math.PI / 360; let wide = Math.PI; if (up + h < 1.45) { wide = 0; for (const x of [-1, 1]) for (const y of [-1, 1]) { c0.set(x * Math.tan(h) * cam.aspect, y * Math.tan(h), -1).transformDirection(cam.matrixWorld); let a = Math.abs(Math.atan2(c0.z, c0.x) - face); if (a > Math.PI) a = 2 * Math.PI - a; wide = Math.max(wide, a) } }
    for (const o of set) { if (o.userData.wedge === null) { o.visible = true; continue } let a = Math.abs(o.userData.wedge - face) % (2 * Math.PI); if (a > Math.PI) a = 2 * Math.PI - a; o.visible = a < wide + Math.PI / N + .14 } };
  return g;
}

/** Things that stand outside. kind: 0 painted metal, 1 glacier, 2 basalt, 3 far peaks, 4 snow cap, 5 blaster. */
export function solid(kind, color = [1, 1, 1], {rust = .5, snow = .55, frost = .35, rough = .55, metal = .2, scale = 1} = {}) {
  const m = new THREE.MeshStandardMaterial({color: new THREE.Color(...color), roughness: rough, metalness: metal, side: kind == 1 || kind == 4 ? THREE.DoubleSide : THREE.FrontSide});
  m.defines = {KIND: kind}; m.customProgramCacheKey = () => 'solid' + kind; const own = {uK: {value: new THREE.Vector4(rust, snow, frost, scale)}};
  m.onBeforeCompile = sh => { share(sh, 'uT', 'uNoise', 'uHeat', 'uFar'); Object.assign(sh.uniforms, own);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float cav; uniform sampler2D uFar; varying float vBase; varying float vCav; varying vec3 vW, vN, vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvCav = cav; vO = position; vW = (modelMatrix * vec4(position, 1.)).xyz; vN = normalize(mat3(modelMatrix) * normal); { vec2 g = (vW.xz + 1024.) / 4., b = floor(g), f = g - b; ivec2 i = clamp(ivec2(b), ivec2(0), ivec2(511)); vBase = mix(mix(texelFetch(uFar, i, 0).r, texelFetch(uFar, i + ivec2(1, 0), 0).r, f.x), mix(texelFetch(uFar, i + ivec2(0, 1), 0).r, texelFetch(uFar, i + ivec2(1, 1), 0).r, f.x), f.y); if (vW.x > -60. && vW.x < 48. && vW.z > -54. && vW.z < 54.) vBase = -99.; }');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\n#ifndef SKARN\n#define SKARN\n${COMMON}\n#endif\nuniform vec4 uK; uniform float uHeat; varying float vCav, vBase; varying vec3 vW, vN, vO; float gR, gM = 0.; vec3 gB = vec3(0.);`)
      .replace('#include <map_fragment>', `
        vec3 N0 = normalize(vN) * (gl_FrontFacing ? 1. : -1.), c = diffuseColor.rgb; float s = uK.w; gR = roughness; gM = metalness;
        #if KIND == 1
          vec4 a = tri(vW * .055, N0), b = tri(vW * vec3(.35, .05, .35), N0), f = tri(vW * .33, N0); float milk = smoothstep(.40, .66, a.r), band = texture2D(uNoise, vec2(vW.x + vW.z, vW.y * 9.) * .012 + a.g * .05).r;
          c = mix(vec3(.075, .125, .175), vec3(.27, .38, .47), smoothstep(.25, .85, vCav)); c = mix(c, vec3(.46, .55, .63), milk * .45); c = mix(c, vec3(.72, .82, .88), smoothstep(.05, .0, a.a) * .35); c = mix(c, vec3(.05, .055, .065), smoothstep(.56, .74, band) * .28); gR = mix(.42, .62, milk); gB = (vec3(a.r, b.g, b.r) - .5) * .9 + (f.rgg - .5) * vec3(.35, .25, -.35);
          float sn = smoothstep(.56, .84, N0.y * 1.15 + (a.g - .5) * .45 + (f.r - .5) * .35); c = mix(c, vec3(.66, .77, .93), sn); gR = mix(gR, .8, sn);
        #elif KIND == 2 || KIND == 3
          float k = KIND == 3 ? .0016 : .16; vec4 a = tri(vW * k, N0), f = tri(vW * k * 6., N0); float la = texture2D(uNoise, vec2((vW.x + vW.z) * k * .1, vW.y * k * 2.6 + a.r * .1)).g;
          c = mix(vec3(.016, .017, .022), vec3(.060, .057, .062), smoothstep(.3, .7, a.r)); c = mix(c, vec3(.095, .074, .062), smoothstep(.52, .7, la) * .5); gR = .75; gB = (vec3(a.g, f.g, a.r) - .5) * (KIND == 2 ? .7 : 1.3) + (f.rgg - .5) * vec3(.9, .4, -.9);
          if (KIND == 2) { vec4 d = tri(vW * .42, N0), g = tri(vW * 2.3, N0); float ck = smoothstep(.055, .0, d.a); c *= mix(.7, 1.45, g.r * .6 + d.g * .4) * (1. - ck * .75); gB += (g.rgb - .5) * vec3(.75, .5, -.75) + (d.gbr - .5) * vec3(.8, .5, -.8); c = mix(c, vec3(.16, .15, .15), smoothstep(.60, .72, g.g * .5 + d.b * .55) * .5); } float sn = KIND == 3 ? smoothstep(.52, .80, N0.y + (a.g - .5) * .7 + (f.r - .5) * .45) : smoothstep(.60, .80, N0.y + (a.g - .5) * .30 + (f.r - .5) * .16); c = mix(c, vec3(.84, .88, .93), sn);
        #elif KIND == 4
          vec4 a = tri(vW * .7, N0), f = tri(vW * 5.3, N0), w = texture2D(uNoise, vec2(dot(vW.xz, vec2(.50, .87)) * .22, dot(vW.xz, vec2(-.87, .50)) * 1.5 + a.r * .25)); c = vec3(.69, .805, 1.03) * (.88 + .16 * f.r + .06 * w.g); gR = .78 + .15 * f.g; float in_ = 1.; if (vCav > 2.5) { in_ = vCav - 3.; if (in_ < .06 + .50 * a.g + .60 * (f.r - .5)) discard; in_ = smoothstep(.15, .95, in_); c *= .84; } gB = (a.rgg - .5) * vec3(.42, .2, -.42) + (f.rgg - .5) * vec3(.34, .15, -.34) + vec3(-.87, 0., .50) * (w.r - .5) * .22; gB += (vec3(0., 1., 0.) - N0) * (1. - in_) * .9; c *= mix(vec3(.93, .96, .98), vec3(1.), in_);
        #elif KIND == 5
          vec4 a = tri(vO * uK.w * .6, N0), f = tri(vO * uK.w * 3.1, N0); float chip = smoothstep(.645, .70, f.g * .72 + a.r * .36) * .8, up = smoothstep(.35, .95, normalize(vNormal * mat3(viewMatrix)).y);
          c = mix(c * .82, c * 1.35, a.g); chip *= .5; c = mix(c, vec3(.24, .245, .26), chip * uK.x); gM = mix(gM, .95, chip * uK.x); gR = clamp(gR + (f.r - .5) * .35 - chip * .1, .12, .95); float fr = smoothstep(.50, .80, a.g * .75 + f.r * .25) * up * uK.z; c = mix(c, vec3(.62, .70, .78), fr); gR = mix(gR, .85, fr); gM *= 1. - fr; gB = (f.rgg - .5) * vec3(.10, .08, -.10); c *= mix(.35, 1., smoothstep(.1, .8, vCav));
        #else
          vec4 a = tri(vW * .09 * s, N0), f = tri(vW * .55 * s, N0), g = tri(vW * 1.9 * s, N0); float on = step(.01, uK.x), along = vW.x * N0.z - vW.z * N0.x, wall = 1. - abs(N0.y);
          float run = texture2D(uNoise, vec2(along * .31, vW.y * .022 + .4)).r, thin = texture2D(uNoise, vec2(along * 1.3, vW.y * .06)).g, old = smoothstep(.40, .68, a.g);      // water and rust run down a wall in thin lines
          c *= mix(.80, 1.12, g.g * .5 + f.g * .5) * mix(1., .72, old); float grime = wall * smoothstep(.50, .74, run * .6 + thin * .4) * (.35 + .65 * old); c = mix(c, c * vec3(.42, .37, .33), grime * .75);
          float worn = smoothstep(.50, .70, a.b * .62 + thin * .38 + .16 * smoothstep(.9, .1, vW.y - vBase)), w = g.r * .46 + f.b * .54 - .13 + .13 * worn + .085 * smoothstep(1.2, 1.9, vCav), chip = smoothstep(.600, .616, w) * on, halo = smoothstep(.545, .600, w) * on; c = mix(c, vec3(.115, .050, .021), (halo * .55 + wall * smoothstep(.60, .74, thin * .55 + run * .45) * .5) * min(1., uK.x * 1.7)); c = mix(c, mix(vec3(.060, .052, .048), vec3(.105, .048, .022), smoothstep(.42, .60, g.b)), chip);
          if (on < .5) { float grain = texture2D(uNoise, vec2(along * .9, vW.y * .10)).r; c *= mix(.80, 1.10, grain) * mix(.88, 1.06, g.g); c = mix(c, c * vec3(.62, .55, .45), smoothstep(.5, .75, a.g) * .55); }
          gR = clamp(gR + (g.b - .5) * .28 + grime * .18 + chip * .1, .2, .95); gM = clamp(gM * .6 + chip * .35, 0., 1.); float rime = smoothstep(.60, .85, f.b * .4 + a.r * .75) * uK.z * .7; c = mix(c, vec3(.62, .70, .78), rime); gB = (f.rgg - .5) * vec3(.10, .07, -.10) + (g.rgg - .5) * vec3(.13, .09, -.13) * (1. + chip);
          float sn = smoothstep(1.05 - uK.y, 1.25 - uK.y, N0.y + (f.g - .5) * .8) * step(.01, uK.y); { float up = vW.y - vBase, n = texture2D(uNoise, vec2(vW.x + vW.z, vW.x - vW.z) * .045).r, lip = .05 + .55 * max(n - .34, 0.) + (texture2D(uNoise, vec2(vW.x + vW.z, vW.x - vW.z) * .4).g - .5) * .07; sn = max(sn, smoothstep(lip + .06, lip - .06, up) * step(.01, uK.y)); c *= mix(.62, 1., smoothstep(0., .8, up)); } c = mix(c, vec3(.82, .87, .94), sn); gR = mix(gR, .85, sn); gM *= 1. - sn;
        #endif
        diffuseColor.rgb = c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = gR;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = gM;')
      .replace('#include <normal_fragment_maps>', 'normal = normalize(normal + (viewMatrix * vec4(gB, 0.)).xyz);')
      .replace('#include <lights_fragment_end>', kind != 5 ? '#include <lights_fragment_end>\nreflectedLight.directDiffuse /= 1. + 1.25 * max(reflectedLight.directDiffuse.r, reflectedLight.directDiffuse.b);\n#if KIND == 4\n{ float l_ = dot(reflectedLight.directDiffuse, vec3(.3, .5, .2)); reflectedLight.directDiffuse = mix(reflectedLight.directDiffuse, vec3(l_) * vec3(.985, 1., 1.02), .36); }\n#endif\n' : kind == 5 ? '#include <lights_fragment_end>\n{ float o = mix(.08, 1., vCav); reflectedLight.indirectDiffuse *= o; reflectedLight.indirectSpecular *= o; float q = smoothstep(.05, .55, vCav); reflectedLight.directDiffuse *= q; reflectedLight.directSpecular *= q; }' : '#include <lights_fragment_end>')
      .replace('#include <emissivemap_fragment>', kind == 5 && scale < 0 ? `{ float r = length(vec2(vO.y - .050, vO.z)), k = clamp((.0215 - r) / .012, 0., 1.), h = uHeat * uHeat * (3. - 2. * uHeat), v = h * (.30 + .9 * k); totalEmissiveRadiance += vec3(5.5, 1.05, .06) * v * v + vec3(6., 4., 1.2) * pow(v, 5.) * .8; }` : '');
    if (kind == 5) sh.fragmentShader = sh.fragmentShader.replaceAll('uK.w', 'abs(uK.w)'); };
  if (kind == 5 && scale < 0) m.customProgramCacheKey = () => 'solidfin'; return m;
}

// any plain material gets the sky's own values too, so that its fog has a texture to read
THREE.Material.prototype.onBeforeCompile = sh => { for (const k in U) if (!(k in sh.uniforms)) sh.uniforms[k] = U[k] };

/** For a thin shell of snow laid on the ground: where the ground under it is dug out, it slumps in and is gone. */
export function slumps(m) { const was = m.onBeforeCompile, key = m.customProgramCacheKey?.() || ''; m.customProgramCacheKey = () => key + 'slump'; m.onBeforeCompile = (sh, r) => { was?.(sh, r); share(sh, 'uH', 'uC', 'uField'); sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform sampler2D uH; uniform vec2 uC; uniform vec4 uField;').replace('#include <project_vertex>', `{ mat4 M_ = modelMatrix;
#ifdef USE_INSTANCING
  M_ = modelMatrix * instanceMatrix;
#endif
  vec2 p_ = (M_ * vec4(transformed, 1.)).xz; float in_ = step(max(abs(p_.x - uC.x), abs(p_.y - uC.y)), 42.), dug_ = 0.; for (int i = 0; i < 5; i++) { vec2 o_ = i == 0 ? vec2(0.) : i == 1 ? vec2(.22, 0.) : i == 2 ? vec2(-.22, 0.) : i == 3 ? vec2(0., .22) : vec2(0., -.22); dug_ = max(dug_, -textureLod(uH, (p_ + o_ - uField.xy) / uField.z, 0.).r); } transformed.y -= in_ * smoothstep(.07, .20, dug_) * 1.6 / length(M_[1].xyz); }
#include <project_vertex>`) }; return m }
