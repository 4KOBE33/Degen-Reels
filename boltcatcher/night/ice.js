// The ice that closes over the last thing you saw. One look for each way to die; also the frosted glass of the pause screen.
export const ENDS = {
  claw: ['Torn apart', 'They got their hands on you.'],
  brute: ['Crushed', 'The big one only had to hit you once.'],
  yeti: ['Broken', 'Nothing that big should move that fast.'],
  spit: ['Frozen solid', 'It spat, and the ice did the rest.'],
  cold: ['You froze', 'Past the red lamps nobody comes back.'],
  blast: ['Blown up', 'You were too close to the grenade.'],
};
/** How each one freezes: seconds until it is shut, how far it bends the picture, how much of the picture is left, turned or not on tall screens. */
export const HOW = {claw: [2.4, 1, .85, 0], brute: [1.7, 1.5, .95, 1], spit: [1.25, 1.2, .7, 1], cold: [4.2, .8, .5, 0], blast: [2.5, 1.1, .85, 0], yeti: [1.6, 1.6, .95, 0], pause: [.7, .35, .8, 0]};
export const KIND = ['claw', 'brute', 'spit', 'cold', 'blast', 'pause', 'yeti'];
export const deathFrag = `
uniform sampler2D uFrame, uIce, uData, uText; uniform vec2 uRes; uniform float uT, uG, uK, uBend, uLeft, uTurn, uWord, uSlim; in vec2 vUv; out vec4 o;
float hs(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1., 0.)), f.x), mix(hs(i + vec2(0., 1.)), hs(i + vec2(1., 1.)), f.x), f.y); }
float fb(vec2 p) { return vn(p) * .55 + vn(p * 2.1 + 7.) * .29 + vn(p * 4.3 + 3.) * .16; }
bool is(float k) { return abs(uK - k) < .5; }
void main() {
  // lay the ice over the screen: turned on tall screens, stretched a little and cut a little on the others
  float asp = uRes.x / uRes.y; vec2 p = vUv - .5, s = vec2(1.); bool turn = asp < 1. && uTurn > .5; if (turn) p = vec2(p.y, -p.x); float r = (turn ? 1. / asp : asp) / 1.6; s = r > 1. ? vec2(1., 1. / sqrt(r)) : vec2(sqrt(r) * (asp < 1. ? .92 : 1.), 1.);
  bool slim = uSlim > .5; if (slim) { float k = asp / .4625; s = k < 1. ? vec2(k, 1.) : vec2(1., 1. / k); p.y += k < 1. ? 0. : .5 - .5 * k; }
  float ease = smoothstep(0., 1., uG); vec2 iv = p * s * (1.03 - .03 * ease) + .5 + vec2(sin(uT * .05), cos(uT * .041)) * .0035;
  if (asp < 1. && !turn && !slim) iv += smoothstep(1., .55, asp) * (is(3.) ? vec2(.255, .262) : is(0.) ? vec2(.14, 0.) : is(1.) ? vec2(.33, -.17) : is(6.) ? vec2(-.19, 0.) : vec2(0.)); iv = 1. - abs(1. - abs(iv)); if (is(3.) && asp < 1. && !slim) iv.y = min(iv.y, 1.86 - iv.y); if (is(6.) && !turn && !slim) iv.y = 1. - (1. - iv.y) * mix(1., .70, smoothstep(1., .55, asp));   // on tall screens, keep the marks in the picture
  vec3 dt = textureLod(uData, iv, 0.).rgb; vec2 n = (dt.xy * 2. - 1.) * vec2(1., -1.); if (turn) n = vec2(-n.y, n.x);
  float when = mix(textureLod(uData, iv, 3.).b, dt.z, .25) * 1.05, w = is(3.) ? .30 : is(1.) || is(6.) ? .05 : .11, g = smoothstep(when, when + w, uG * (1.1 + w)), rim = g * (1. - g) * 4.;
  vec3 ice = texture(uIce, iv).rgb; if (is(5.)) ice *= .75;
  float heat = is(4.) ? smoothstep(1.02, .30, length((vUv - vec2(.5, .02)) * vec2(1.25, 1.) * vec2(min(asp, 1.2) / 1.2, 1.)) + (fb(vUv * 5.) - .5) * .25) : 0.; if (is(4.)) ice = mix(dot(ice, vec3(.3, .55, .15)) * vec3(.70, .92, 1.08), ice * vec3(1.12, .92, .74), heat);
  // the light behind it wanders
  float sweep = .86 + .22 * sin(uT * .23 + vUv.x * 3.1 + vUv.y * 1.7) + .08 * sin(uT * .61 - vUv.x * 5.); if (is(4.)) sweep *= .90 + .10 * vn(vec2(uT * 5., 1.)) + .10 * vn(vec2(uT * 11., 4.)); if (is(3.)) sweep = .82 + (sweep - .86) * .3; ice *= sweep; if (is(3.)) ice = ice * ice * (3. - 2. * ice) * vec3(.86, .98, 1.);
  float L = dot(ice, vec3(.3, .55, .15)), thick = clamp(L * 1.5, 0., 1.);
  vec2 at = vUv + n * .052 * uBend * g * vec2(1. / max(asp, 1.), 1.); float lod = g * (is(5.) ? 1.3 + thick * 3. : .4 + thick * 4.5);
  vec3 c = textureLod(uFrame, at, lod).rgb; if (g > .01) { float q = g * .0022 * uBend; c.r = textureLod(uFrame, at + n * q * 2., lod).r; c.b = textureLod(uFrame, at - n * q * 2., lod).b; }
  float fl = dot(c, vec3(.3, .55, .15)), dn = 1. / (1. + 2.8 * fl * fl * g); c *= dn; fl *= dn;                 // bright spots must not swallow the words
  vec3 cold = is(4.) ? mix(vec3(.72, .98, 1.22), vec3(1.2, .80, .50), heat) : is(0.) ? vec3(1.02, .92, .98) : vec3(.72, .98, 1.22); c = mix(c, fl * cold, .62 * g) * mix(1., uLeft, g);
  c += (is(4.) ? mix(vec3(.006, .013, .021), vec3(.026, .010, .003), heat) : vec3(.006, .013, .021)) * g;                    // light caught inside the slab
  c = c * (1. - .92 * thick * g) + ice * g; c += vec3(.55, .75, .9) * rim * (is(4.) ? .08 : .26) * (.4 + thick);
  if (is(3.)) c = mix(c, ice, .9 * g);
  if (is(3.)) { float d = fb(vUv * vec2(asp, 1.) * 3. + vec2(uT * .10, uT * .02)), e = fb(vUv * vec2(asp, 1.) * 7. - vec2(uT * .22, 0.)); c = mix(c, vec3(.60, .76, .80), smoothstep(.42, .95, d * .75 + e * .35) * .20 * g); }
  if (is(4.)) { vec2 q = vUv * vec2(asp, 1.) * 2.6; float st = fb(q + vec2(fb(q * .8 + uT * .10) * 1.3, -uT * .34)); st = smoothstep(.46, .95, st) * smoothstep(1.05, .1, vUv.y); c += vec3(.36, .27, .21) * st * g * .6; }
  // the corners stay dark, and the middle stays clear enough to read
  vec2 v = (vUv - .5) * vec2(1.1, 1.); if (!is(3.)) c *= 1. - .62 * smoothstep(.16, .62, dot(v, v)) * g; else c *= 1. - .74 * smoothstep(.07, .52, dot(v, v)) * (.35 + .65 * g);
  if (is(5.)) c *= .70;
  if (!is(5.)) { float mid = smoothstep(.62, .12, length((vUv - vec2(.5, .47)) * vec2(min(asp, 1.25), 1.15))); c *= 1. - (is(3.) ? .34 : .60) * mid * g; }
  if (uWord > 0.) {
    vec2 px = 1. / uRes; vec2 tv = vUv + n * (is(0.) ? .012 : is(3.) ? .0022 : .0035); float m = textureLod(uText, tv, 0.).r, soft = textureLod(uText, vUv, 3.2).r, far = textureLod(uText, vUv, 5.2).r, ed = textureLod(uText, tv + px * vec2(-1.6, 1.9), .6).r - textureLod(uText, tv - px * vec2(-1.6, 1.9), .6).r;
    float grain = fb(gl_FragCoord.xy * .045), fine = vn(gl_FragCoord.xy * .55), frost = .55 * grain + .45 * textureLod(uIce, vec2(vUv.x, .85 + .14 * abs(fract(vUv.y / .28) * 2. - 1.)), 0.).g * 1.6, show = smoothstep(0., .35, uWord * 1.35 - grain);
    vec3 ink = mix(vec3(.50, .66, .78), vec3(.92, .97, 1.), clamp(frost * 1.25 + .12, 0., 1.)) * (.86 + .20 * fine); float hold = .93;
    if (is(0.)) { float low = textureLod(uText, vUv + vec2(0., -.030), 3.5).r, g2 = fb(gl_FragCoord.xy * vec2(.021, .012) + 40.), st = smoothstep(.50, .74, g2 * .62 + (1. - low) * .40 + (fine - .5) * .10); ink = mix(ink, ink * mix(vec3(.40, .10, .09), vec3(.17, .025, .025), smoothstep(.45, .75, grain + (1. - low) * .3)), st * .92); hold *= 1. - smoothstep(.52, .64, length(n)); }
    if (is(1.) || is(6.)) {                                    // clean ice, split where the pane is split
      vec2 e = 1.5 / vec2(textureSize(uData, 0)); vec3 d1 = textureLod(uData, iv + vec2(e.x, 0.), 0.).rgb, d2 = textureLod(uData, iv + vec2(0., e.y), 0.).rgb; float cr = smoothstep(.05, .20, length(d1.xy - dt.xy) + length(d2.xy - dt.xy));
      vec2 q = gl_FragCoord.xy / uRes.y * 8.; q += (vec2(vn(q * 2.3), vn(q * 2.3 + 9.)) - .5) * .22; vec2 a = vec2(9.), w1 = floor(q); vec2 r1 = vec2(0.); for (int i = 0; i < 9; i++) { vec2 b = w1 + vec2(float(i % 3) - 1., float(i / 3) - 1.); vec2 z = b + vec2(hs(b), hs(b + 17.)) - q; float l = dot(z, z); if (l < a.x) { a.y = a.x; a.x = l; r1 = b; } else if (l < a.y) a.y = l; }
      float seam = 1. - smoothstep(.0, .030, sqrt(a.y) - sqrt(a.x)), cell = hs(r1 + 3.); cr = max(cr, seam * step(.25, cell)); ink = mix(vec3(.60, .76, .86), vec3(.95, .985, 1.), clamp(.55 + .2 * frost + .4 * (cell - .3), 0., 1.)) * (.93 + .09 * fine); ink = mix(ink, vec3(.05, .14, .21), cr * .88); }
    if (is(4.)) ink = mix(vec3(1., .46, .13), vec3(.93, .96, 1.), smoothstep(.20, .85, 1. - heat + (frost - .4) * .7)) * (.9 + .16 * fine);
    if (is(3.)) {
      // cut a hand deep into clear ice: a dark wall above, a lit edge below, cracks and air inside
      float u = min(uRes.y / 635., uRes.x / 720.); vec2 fp = gl_FragCoord.xy / u, lean = vec2((vUv.x - .5) * .9, 1.) * px * u; float up = 1., dn2 = 1., sd = 1.; for (int i = 1; i <= 12; i++) { float k = float(i); if (up == 1. && textureLod(uText, tv + lean * k * 1.25, 0.).r < .5) up = k / 13.; if (dn2 == 1. && textureLod(uText, tv - lean * k * .62, 0.).r < .5) dn2 = k / 13.; if (sd == 1. && textureLod(uText, tv + vec2(vUv.x < .5 ? -1. : 1., 0.) * px * u * k * .6, 0.).r < .5) sd = k / 13.; }
      float body = vn(fp * .011 + 4.) * .6 + vn(fp * .027) * .4, pulse = .94 + .06 * sin(uT * .7); vec3 thru = textureLod(uIce, iv - n * .05 + vec2(.02, -.03), 2.).rgb;
      ink = mix(vec3(.045, .175, .205), vec3(.31, .60, .635), smoothstep(.22, .80, body + (1. - up) * -.2 + (1. - dn2) * .25)) * pulse; ink = mix(ink, thru * thru * vec3(.62, .95, 1.), .32);
      // fine cracks, each a hair of light
      { vec2 q = fp * .024; q += (vec2(vn(q * 1.7), vn(q * 1.7 + 9.)) - .5) * .22; vec2 a = vec2(9.), w1 = floor(q), r1 = vec2(0.), r2 = r1; for (int i = 0; i < 9; i++) { vec2 b = w1 + vec2(float(i % 3) - 1., float(i / 3) - 1.), z = b + vec2(hs(b), hs(b + 17.)) - q; float l = dot(z, z); if (l < a.x) { a.y = a.x; r2 = r1; a.x = l; r1 = b; } else if (l < a.y) { a.y = l; r2 = b; } }
        float gap = sqrt(a.y) - sqrt(a.x), keep = step(.52, hs(r1 + r2)); ink += vec3(.50, .72, .76) * (1. - smoothstep(.0, .030, gap)) * keep * .75; ink *= 1. - .22 * (1. - smoothstep(.0, .16, gap)) * keep; ink *= .90 + .20 * hs(r1 + 5.); }
      // air, caught as it rose
      for (int l = 0; l < 2; l++) { float k = l == 0 ? 9. : 17.; vec2 q = fp / k + float(l) * 7.3, b = floor(q), h = vec2(hs(b + 2.), hs(b + 31.)); float have = step(l == 0 ? .80 : .85, hs(b + 53.)), R = .07 + .17 * h.x * h.y + .04; vec2 z = (q - b - .28 - h * .44) * vec2(1., .72); float e = length(z), ring = smoothstep(R, R * .82, e) * smoothstep(R * .35, R * .95, e); ink += have * (ring * vec3(.30, .46, .48) + smoothstep(R * .42, 0., length(z - vec2(-.35, .38) * R)) * vec3(.65, .80, .82)); }
      ink = mix(ink, vec3(.006, .040, .055), (1. - smoothstep(.10, .85, up)) * .94); ink = mix(ink, vec3(.012, .07, .09), (1. - smoothstep(.1, .8, sd)) * .55); ink += vec3(.52, .74, .77) * (1. - smoothstep(.06, .42, dn2)) * step(.35, up) * (.55 + .5 * body);
      // frost needles, grown over the edge both ways
      vec2 fr = vec2(textureLod(uText, vUv, 0.).g, textureLod(uText, vUv, 0.).b); ink = mix(ink, vec3(.70, .84, .88) * (.86 + .2 * fine), min(fr.y, 1.) * .88); hold = 1.;
      c *= 1. - .20 * max(soft - m, 0.) * show; c = mix(c, vec3(.72, .87, .91) * (.85 + .2 * fine), min(fr.x, 1.) * .80 * show); if (uSlim < .5) c *= 1. - .22 * smoothstep(.02, .45, textureLod(uText, vUv, 6.).r) * show; }
    c *= 1. - (is(3.) ? .0 : .60) * max(max(soft, far * .8) - m, 0.) * show; c = mix(c, ink, m * hold * show); c += ed * (is(3.) ? -.10 : is(4.) ? .20 : .24) * show * vec3(.85, .95, 1.);
  }
  c += (hs(gl_FragCoord.xy + fract(uT) * 61.) - .5) * .012; o = vec4(max(c, 0.), 1.);
}`;
