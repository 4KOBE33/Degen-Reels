// The front of the game: the thing in the ice on the title screen, and the glass over the last picture when you pause or die.
// It draws on its own small canvas and does nothing at all while you play.
import {deathFrag, HOW, KIND} from './ice.js';
const $ = s => document.querySelector(s), calm = matchMedia('(prefers-reduced-motion: reduce)').matches, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t) };
const vert = `#version 300 es
in vec2 p; out vec2 vUv; void main() { vUv = p * .5 + .5; gl_Position = vec4(p, 0., 1.); }`, head = '#version 300 es\nprecision highp float;\n';
// The picture was rendered twice, once lit from behind and once by a flashlight; here the two lights move.
const titleFrag = `
uniform sampler2D uCold, uWarm, uName, uNameW, uData, uIce; uniform vec2 uRes, uBeam, uFace, uLean; uniform vec4 uFit, uBox; uniform float uT, uBack, uLamp, uGo, uStar, uIn, uNamed, uTall, uLoad, uFog; in vec2 vUv; out vec4 o;
float hs(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1., 0.)), f.x), mix(hs(i + vec2(0., 1.)), hs(i + vec2(1., 1.)), f.x), f.y); }
float fb(vec2 p) { return vn(p) * .55 + vn(p * 2.1 + 7.) * .29 + vn(p * 4.3 + 3.) * .16; }
vec3 sq(vec3 c) { return c * c * 1.6; }
float flakes(vec2 p, float k, float sp) { p *= k; p += vec2(uT * .23 * sp + sin(p.y * .7 + uT * .4) * .25, uT * sp); vec2 i = floor(p), f = fract(p) - .5; float h = hs(i); vec2 q = vec2(hs(i + 3.) - .5, hs(i + 9.) - .5) * .7; float r = .018 + .05 * h * h; return step(.62, h) * smoothstep(r, r * .25, length(f - q)); }
void main() {
  float asp = uRes.x / uRes.y; vec2 uv = vUv; float hole = 1., crack = 0., flashy = 0.; vec3 star = vec3(0.);
  if (uGo > 0.) {                                                                              // it breaks, and the pieces fall away
    vec2 q = vUv - .5; if (asp < 1.) q = vec2(q.y, -q.x); float r = (asp < 1. ? 1. / asp : asp) / 1.6; q *= r > 1. ? vec2(1., 1. / r) : vec2(r, 1.); q += .5;
    vec2 e = vec2(1. / 800., 1. / 500.), t0 = texture(uData, q).rg, t1 = texture(uData, q + vec2(e.x, 0.)).rg, t2 = texture(uData, q + vec2(0., e.y)).rg, tl = (t0 * 2. - 1.) * uStar;
    float d = length((q - vec2(.8406, .415)) * vec2(1.6, 1.)), run = smoothstep(0., .24, uGo) * 1.7, on = smoothstep(run, run - .12, d), gone = smoothstep(.30, 1., uGo), k = .5 + .5 * tl.x;
    crack = smoothstep(.05, .22, length(t1 - t0) + length(t2 - t0)) * on * uStar; star = texture(uIce, q + tl * .06 * gone).rgb * on * uStar * (1. - .6 * gone); star *= star; flashy = exp(-d * 5.) * on * (1. - gone);
    uv += tl * (.018 * on + .30 * gone * gone) + vec2(0., .22 * gone * gone * (.4 + k)); hole = uStar > .5 ? 1. - smoothstep(k * .45, k * .45 + .40, gone) : 1. - gone;
  }
  vec2 iv = (uv - .5) * uFit.xy + uFit.zw + uLean * .006; vec2 wob = vec2(fb(iv * 5. + uT * .05), fb(iv * 5. + 9. - uT * .04)) - .48; iv += wob * .0022;
  vec3 back = sq(texture(uCold, iv).rgb), lamp = sq(texture(uWarm, iv).rgb); { vec2 g = (iv - uFace - vec2(.0, .07)) * vec2(uTall > .5 ? .60 : 1.25, 1.); back = mix(back, vec3(dot(back, vec3(.3, .55, .15))) * vec3(.80, 1.02, 1.18), .12) * (.34 + .68 * exp(-dot(g, g) * 7.)); } lamp = mix(lamp, dot(lamp, vec3(.35, .55, .10)) * vec3(.80, .885, .90), .85); vec2 bd = (vUv - uBeam) * vec2(asp, 1.) / (asp < 1. ? .62 : 1.); float r = length(bd), a = atan(bd.y, bd.x);
  float hot = exp(-r * r * 44.) * 1.1 + .34 * smoothstep(.30, .12, r) + .03 * sin(r * 90. + sin(a * 3.)) * smoothstep(.32, .14, r); hot *= uLamp;
  vec3 c = back * uBack + lamp * hot * 1.5; c += vec3(1., .66, .36) * hot * .006;
  // its eyes give the light back
  vec2 ed = (iv - uFace) * vec2(uTall > .5 ? .462 : 1.6, 1.); c += lamp * exp(-dot(ed, ed) * 900.) * hot * .5; c += vec3(.30, .62, .75) * exp(-dot(ed, ed) * 26000.) * (.5 + .5 * smoothstep(.75, 1., sin(uT * .55)));
  // breath on the inside of the ice
  { vec2 bq = ed + vec2(0., .11); float b = smoothstep(.17, .02, length(bq * vec2(1., 1.25)) + (fb(iv * 14. + uT * .06) - .5) * .13) * uFog; c = mix(c, vec3(.030, .050, .066) * (uBack * 1.5 + .2) + vec3(.22, .14, .075) * hot * .4 + c * .45, b * .75); }
  vec2 v = (vUv - .5) * vec2(1.05, 1.); c *= 1. - .72 * smoothstep(.10, .58, dot(v, v)); c *= 1. - .72 * smoothstep(.40, .02, vUv.y);
  { vec2 q = (vUv - uBox.xy) / uBox.zw + (uv - vUv) * 1.6 - uLean * .003; vec2 e = smoothstep(vec2(-.02), vec2(.03), q) * smoothstep(vec2(1.02), vec2(.97), q); float in_ = e.x * e.y * uNamed; float sh = textureLod(uName, clamp(q + vec2(0., .02), 0., 1.), 4.5).a * in_; c *= 1. - .66 * sh; if (in_ > 0.) { vec4 t = texture(uName, q); float up = smoothstep(0., .5, uIn * 1.5 - fb(q * vec2(9., 3.))); vec3 l = pow(sq(t.rgb), vec3(1.12, 1.10, 1.08)) * (.85 + .85 * uBack) * 1.95; l = mix(l, vec3(dot(l, vec3(.3, .55, .15))) * vec3(.94, 1.02, 1.06), .24) * 1.12; l += sq(texture(uNameW, q).rgb) * hot * .9; c = mix(c, l, t.a * in_ * up); } }
  float fl = flakes(vUv * vec2(asp, 1.), 7., .32) * .8 + flakes(vUv * vec2(asp, 1.) + 5., 12., .22) * .5 + flakes(vUv * vec2(asp, 1.) + 11., 4., .5); c += fl * (vec3(.10, .15, .20) * uBack + vec3(1., .66, .36) * hot * .45 + .008);
  c *= .10 + .90 * uLoad; c = c * (1. - .6 * clamp(star.b * 2., 0., 1.)) + star * 1.5 + crack * vec3(.10, .15, .19) * (.3 + vn(vUv * 60.)) + flashy * vec3(.22, .30, .36);
  c = c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14); c = pow(clamp(c, 0., 1.), vec3(1. / 2.2)); c += (hs(gl_FragCoord.xy + fract(uT) * 61.) - .5) * .016;
  c *= uIn; o = vec4(max(c, 0.) * hole, hole);
}`;

function makeFront() {
  const cv = $('#front'); let gl = null; try { gl = cv.getContext('webgl2', {alpha: true, premultipliedAlpha: true, antialias: false, depth: false, powerPreference: 'high-performance'}) } catch {}
  const me = {ok: !!gl, at: 'load', want: false, t: 0, load() {}, show() {}, grab() {}, go() {}, stock() {}}; if (!gl) { document.body.classList.add('plain'); return me }
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  // programs are built without waiting for them
  const program = src => { const p = gl.createProgram(), add = (t, s) => { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(p, h); return h }, a = add(gl.VERTEX_SHADER, vert), b = add(gl.FRAGMENT_SHADER, head + src); gl.bindAttribLocation(p, 0, 'p'); gl.linkProgram(p); let u = null; return () => { if (!u) { if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getShaderInfoLog(b) || gl.getShaderInfoLog(a) || gl.getProgramInfoLog(p)); u = {}; for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i--;) { const n = gl.getActiveUniform(p, i); u[n.name] = [gl.getUniformLocation(p, n.name), n.type] } } gl.useProgram(p); return u } };
  const progs = {title: program(titleFrag), dead: program(deathFrag)}, tex = {}, pics = {}, set = (u, k, v) => { const e = u[k]; if (!e) return; const [l, t] = e; t === gl.FLOAT ? gl.uniform1f(l, v) : t === gl.FLOAT_VEC2 ? gl.uniform2f(l, ...v) : t === gl.FLOAT_VEC4 ? gl.uniform4f(l, ...v) : gl.uniform1i(l, v) };
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
  const put = (name, src, mips) => { const t = tex[name] ??= gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mips ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); if (mips) gl.generateMipmap(gl.TEXTURE_2D) };
  put('none', new ImageData(new Uint8ClampedArray([0, 0, 0, 255]), 1, 1)); const use = (u, list) => list.forEach(([k, name], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex[name] || tex.none); set(u, k, i) });
  const drop = (...l) => l.forEach(n => { if (tex[n]) { gl.deleteTexture(tex[n]); delete tex[n] } }), TITLE = ['cold', 'warm', 'name', 'namew', 'star', 'starI'];
  const slim = k => (k === 'cold' || k === 'yeti') && innerWidth < innerHeight * .6 ? k + '_tall' : k;
  const pic = name => pics[name] ??= (async () => { const im = new Image(); im.src = name + '.webp'; await im.decode(); return im })().catch(e => { delete pics[name]; throw e });
  const tall = () => innerHeight > innerWidth * 1.25;
  // ---------- the title picture ----------
  let shape = '', ready = 0, busy = false; const fetchTitle = async () => { const s = tall() ? 'tall' : 'wide'; if (busy || (shape === s && tex.cold)) return; busy = true; try { const [c, w, n, nw] = await Promise.all(['title_' + s + '_cold', 'title_' + s + '_warm', 'name_cold', 'name_warm'].map(pic)); if (me.at === 'title' || me.at === 'load') { put('cold', c, true); put('warm', w, true); put('name', n, true); put('namew', nw); if (!ready) ready = performance.now(); shape = s; document.body.classList.remove('flat'); Promise.all([pic('bend_brute'), pic('ice_brute')]).then(([p, i]) => { if (me.at === 'title' || me.at === 'load') { put('starI', i); put('star', p) } }).catch(() => {}) } } catch (e) { console.warn('title picture: ' + e.message); document.body.classList.add('flat') } busy = false };
  // ---------- where the flashlight points: at your pointer, or where it likes ----------
  const beam = {x: .5, y: .62, tx: .5, ty: .66, at: -99}; const aimed = e => { beam.tx = e.clientX / innerWidth; beam.ty = 1 - e.clientY / innerHeight; beam.at = me.t }; addEventListener('pointermove', aimed, {passive: true}); addEventListener('pointerdown', aimed, {passive: true});
  let lampK = 1, backK = 1, dipAt = 4, dip = 0, load = 0, loaded = 0, goT = -1, by = 'pause', bornAt = 0, word = null, last = 0, slimIce = false;
  let cap = 2, slow = 0, seenF = 0;       // the title is drawn at the screen's own sharpness, unless that turns out to be too much for the machine
  const fine = dt => { if (cap < 2 || me.at !== 'title' || !ready || performance.now() - ready < 2500 || dt > .2) return; slow += dt; if (++seenF === 50) { if (slow / 50 > .024) cap = 1.5; slow = seenF = 0 } };
  const size = () => { const top = me.at === 'title' || me.at === 'load', most = top && cap > 1.5 ? 2880 : 2000, pr = Math.min(devicePixelRatio || 1, top ? cap : 1.5, most / innerWidth, most / innerHeight), w = Math.round(innerWidth * pr), h = Math.round(innerHeight * pr); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; word = null } return pr };
  // the headline is drawn once, where the page has it, and then cut into the ice
  const writeWord = pr => { const el = $('#title'), st = getComputedStyle(el), f = parseFloat(st.fontSize), t = document.createElement('canvas'), g = t.getContext('2d'), n = el.firstChild; t.width = cv.width; t.height = cv.height; g.fillStyle = '#000'; g.fillRect(0, 0, t.width, t.height); word = true; if (n?.nodeType === 3) { g.scale(pr, pr); g.fillStyle = by === 'cold' ? '#f00' : '#fff'; g.font = `${st.fontWeight} ${f}px ${st.fontFamily}`; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; if ('letterSpacing' in g) g.letterSpacing = st.letterSpacing;
      const k = g.measureText('H'), s = n.textContent, r = document.createRange(), line = (a, b) => { while (s[a] === ' ') a++; r.setStart(n, a); r.setEnd(n, b); const q = r.getBoundingClientRect(); g.fillText(st.textTransform === 'uppercase' ? s.slice(a, b).trim().toUpperCase() : s.slice(a, b).trim(), q.left, q.top + (q.height + k.fontBoundingBoxAscent - k.fontBoundingBoxDescent) / 2) }; let from = 0, top = null; for (let i = 0; i < s.length; i++) { if (s[i] === ' ') continue; r.setStart(n, i); r.setEnd(n, i + 1); const y = r.getBoundingClientRect().top; if (top !== null && y > top + 6) { line(from, i); from = i } top = y } line(from, s.length); if (by === 'cold') needles(g, t, el.getBoundingClientRect(), pr, f) } put('word', t, true) };
  // frost on the cut letters: needles out of the edge into green, in over the edge into blue
  const needles = (g, t, b, pr, f) => { const x0 = Math.max(0, (b.left - f * .3) * pr | 0), y0 = Math.max(0, (b.top - f * .2) * pr | 0), w = Math.min(t.width - x0, (b.width + f * .6) * pr | 0), h = Math.min(t.height - y0, (b.height + f * .4) * pr | 0); if (w < 9 || h < 9) return; const d = g.getImageData(x0, y0, w, h).data, on = (x, y) => x > 0 && y > 0 && x < w && y < h && d[(y * w + x) * 4] > 127;
    let s = 7; const r = () => (s = s * 16807 % 2147483647) / 2147483647, k = f * pr, lump = (x, y, n) => Math.sin(x / k * n + 1.7 * Math.sin(y / k * n * .8 + 2)) * Math.sin(y / k * n * 1.2 + 1.3 * Math.sin(x / k * n * .7)), step = Math.max(1, Math.round(k / 150)), R = Math.max(2, Math.round(k * .035)); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'lighter'; g.lineCap = 'round';
    const stem = (x, y, a, l, c, wd) => { g.strokeStyle = c; g.lineWidth = wd; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); if (l < k * .035) return; g.lineWidth = wd * .6; g.beginPath(); for (let q = .25; q < .9; q += .16) for (const e of [-1, 1]) { const m = l * (1 - q) * .45, X = x + Math.cos(a) * l * q, Y = y + Math.sin(a) * l * q; g.moveTo(X, Y); g.lineTo(X + Math.cos(a + e) * m, Y + Math.sin(a + e) * m) } g.stroke() };
    for (let y = 1; y < h; y += step) for (let x = 1; x < w; x += step) { if (!on(x, y) || (on(x - step, y) && on(x + step, y) && on(x, y - step) && on(x, y + step))) continue; let nx = 0, ny = 0; for (let i = 0; i < 12; i++) { const a = i * .5236, X = Math.cos(a), Y = Math.sin(a); if (!on(Math.round(x + X * R), Math.round(y + Y * R))) { nx += X; ny += Y } } const a = Math.atan2(ny, nx), p = .5 + .5 * lump(x + 90, y + 40, 7) + .25 * lump(x, y, 23), up = ny < 0 ? 1.15 : .8; if (r() < .30 + .5 * p) stem(x0 + x - Math.cos(a) * 2, y0 + y - Math.sin(a) * 2, a + (r() - .5) * 1.5, k * (.012 + .115 * p * p * up * r() ** 1.6), 'rgba(0,255,0,.55)', k * .0065); const q = .5 + .5 * lump(x - 60, y + 200, 6) + .25 * lump(x + 50, y, 19); if (r() < .16 + .5 * q) stem(x0 + x, y0 + y, a + Math.PI + (r() - .5) * 1.6, k * (.008 + .070 * q * q * r() ** 1.5), 'rgba(0,0,255,.5)', k * .0062) } };

  function title(dt) {
    const t = me.t, u = progs.title(), T = tall(); if (shape && T !== (shape === 'tall')) fetchTitle(); const was = shape === 'tall';
    loaded += (load - loaded) * (1 - Math.exp(-dt * 3)); if (t - beam.at > 5 && goT < 0) { const k = t * .21; beam.tx = .5 + .26 * Math.sin(k * 1.9) + .06 * Math.sin(k * 5.3); beam.ty = (was ? .74 : .66) + .10 * Math.sin(k * 2.7 + 1) }
    const f = 1 - Math.exp(-dt * (t - beam.at > 5 ? 1.6 : 7)); beam.x += (beam.tx - beam.x) * f; beam.y += (beam.ty - beam.y) * f;
    // the lamp behind it is failing
    if (!calm && t > dipAt) { dip = t + .15 + Math.random() * .75; dipAt = t + 3 + Math.random() * 9 } const bad = !calm && t < dip ? (Math.random() < .5 ? .3 : .85) : 1; backK += (bad * (.92 + .10 * Math.sin(t * .5) + .05 * Math.sin(t * 1.7)) - backK) * (1 - Math.exp(-dt * 26)); lampK += ((load < 1 ? .55 : 1) * (.94 + .06 * Math.sin(t * 7.3) * Math.sin(t * 3.1)) - lampK) * (1 - Math.exp(-dt * 8));
    const ia = was ? .462 : 1.6, a = innerWidth / innerHeight, k = a / ia, zoom = 1 - .02 * Math.sin(t * .09), fy = k > 1 ? 1 / k : 1, bx = $('#title').getBoundingClientRect();
    set(u, 'uFit', [(k > 1 ? 1 : k) * zoom, fy * zoom, .5, .5 + (1 - fy) * .26]); set(u, 'uBox', [bx.left / innerWidth, 1 - bx.bottom / innerHeight, Math.max(.001, bx.width / innerWidth), Math.max(.001, bx.height / innerHeight)]);
    set(u, 'uRes', [cv.width, cv.height]); set(u, 'uT', t % 4000); set(u, 'uBeam', [beam.x, beam.y]); set(u, 'uFace', me.face[was ? 1 : 0]); set(u, 'uLean', [(beam.x - .5) * 2, (beam.y - .5) * 2]); set(u, 'uBack', backK); set(u, 'uLamp', lampK); set(u, 'uTall', was ? 1 : 0); set(u, 'uLoad', .35 + .65 * loaded); set(u, 'uFog', calm ? .4 : Math.max(0, Math.sin(t * .8)) ** .6);
    set(u, 'uIn', ready ? ease(0, 900, performance.now() - ready) : 0); set(u, 'uNamed', $('#panel').classList.contains('ctl') ? 0 : 1); let go = 0; if (goT >= 0) { goT += dt; go = clamp(goT / .95); if (go >= 1) { goT = -1; me.show('none'); return } } set(u, 'uGo', go); set(u, 'uStar', tex.star ? 1 : 0);
    use(u, [['uCold', 'cold'], ['uWarm', 'warm'], ['uName', 'name'], ['uNameW', 'namew'], ['uData', 'star'], ['uIce', 'starI']]); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function over(dt, pr) {
    const t = me.t - bornAt, u = progs.dead(), [secs, bend, left, turn] = HOW[by], words = by !== 'pause' && !$('#panel').classList.contains('ctl'); if (words && word === null && document.fonts?.status !== 'loading') writeWord(pr);
    set(u, 'uRes', [cv.width, cv.height]); set(u, 'uT', calm ? 40 : me.t % 4000); set(u, 'uG', tex.ice && tex.iceD ? clamp(t / secs) : 0); set(u, 'uK', KIND.indexOf(by)); set(u, 'uBend', bend); set(u, 'uLeft', left); set(u, 'uTurn', turn); set(u, 'uSlim', slimIce ? 1 : 0); set(u, 'uWord', words && word ? clamp((t - secs * .4) / .8) : 0);
    use(u, [['uFrame', 'frame'], ['uIce', 'ice'], ['uData', 'iceD'], ['uText', 'word']]); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  cv.addEventListener('webglcontextlost', () => { me.ok = false; me.at = 'none'; cv.hidden = true; document.body.classList.add('plain'); document.body.classList.remove('iced') });
  me.face = [[.512, .663], [.523, .651]];                 // where its eye is in the wide and the tall picture
  me.draw = dt => { me.t += dt; fine(dt); const pr = size(); gl.viewport(0, 0, cv.width, cv.height); if (me.at === 'title' || me.at === 'load') title(dt); else if (me.at !== 'none' && tex.frame) over(dt, pr) };
  const loop = now => { if (me.at === 'none') return; requestAnimationFrame(loop); const quick = goT >= 0 || (me.at === 'dead' && me.t - bornAt < 5) || me.t - beam.at < 2; if (now - last < (quick ? 14 : 30)) return; const dt = clamp((now - last) / 1000, 0, .05); last = now; try { me.draw(dt) } catch (e) { console.warn('front: ' + e.message); me.at = 'none'; me.ok = false; cv.hidden = true; document.body.classList.add('plain') } };
  /** How far the loading is, 0..1. */
  me.load = p => { load = Math.max(load, clamp(p)) };
  /** Fetch the ice, one picture at a time, once a game is running. */
  let stocked = false; me.stock = () => { if (stocked) return; stocked = true; (async () => { for (const k of ['glass', 'claw', 'brute', 'spit', 'blast', 'cold', 'yeti']) for (const n of ['ice_' + slim(k), 'bend_' + slim(k)]) try { await pic(n) } catch {} })() };
  me.show = (at, why) => { const wasAt = me.at; if (!me.ok || (at === 'none' && goT >= 0)) return; me.at = at; cv.hidden = at === 'none';
    if (at === 'title') { goT = -1; drop('ice', 'iceD', 'frame', 'word'); fetchTitle() }
    if (at === 'pause' || at === 'dead') { goT = -1; by = at === 'pause' ? 'pause' : HOW[why] ? why : 'claw'; bornAt = me.t; word = null; me.want = true; cv.hidden = true; document.body.classList.remove('iced'); drop('ice', 'iceD', 'frame', ...TITLE); shape = ''; ready = 0; const k = by === 'pause' ? 'glass' : slim(by), mine = bornAt; Promise.all([pic('ice_' + k), pic('bend_' + k)]).then(([a, b]) => { if (me.at !== at || bornAt !== mine) return; put('ice', a); slimIce = k.endsWith('_tall'); put('iceD', b, true); document.body.classList.add('iced'); if (me.t - mine > .3) bornAt = me.t }).catch(() => {}) }
    if (at === 'none') { drop('ice', 'iceD', 'frame', 'word', ...TITLE); shape = ''; ready = 0; word = null; me.want = false; cv.width = cv.height = 1 }
    if (wasAt === 'none' && at !== 'none') { last = performance.now(); requestAnimationFrame(loop) } };
  /** Take the picture the game has just drawn. Has to be called in the same breath as the drawing. */
  me.grab = canvas => { if (!me.ok || (me.at !== 'dead' && me.at !== 'pause')) return; const first = !tex.frame; put('frame', canvas, true); me.want = false; if (first) { try { me.draw(0) } catch {} cv.hidden = false } };
  /** The ice breaks and the game is behind it. */
  me.go = () => { if (!me.ok || me.at !== 'title' || calm || !tex.cold) { goT = -1; return } goT = 0 };
  document.fonts?.ready.then(() => word = null); fetchTitle(); last = performance.now(); requestAnimationFrame(loop); return me;
}
export const front = makeFront();

// ---------- the menu from the keyboard: arrows move, Enter or Space takes the first choice ----------
let shownAt = 0; new MutationObserver(() => shownAt = performance.now()).observe($('#menu'), {attributes: true, attributeFilter: ['data-at', 'hidden']});
addEventListener('keydown', e => { const menu = $('#menu'); if (menu.hidden || $('#go').hidden || $('#panel').classList.contains('ctl')) return; const l = [...$('#go').children].filter(b => b.getClientRects().length), i = l.indexOf(document.activeElement);
  if (/^Arrow/.test(e.code)) { e.preventDefault(); const d = /Down|Right/.test(e.code) ? 1 : -1; l[i < 0 ? (d > 0 ? 0 : l.length - 1) : (i + d + l.length) % l.length]?.focus() }
  else if (/^(Enter|NumpadEnter|Space)$/.test(e.code) && i < 0) { e.preventDefault(); if (!e.repeat && (menu.dataset.at !== 'dead' || performance.now() - shownAt > 900)) l[0]?.click() } });
