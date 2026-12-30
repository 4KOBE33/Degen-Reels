// What there is to do each round, what you earn for it, and the signs that lead you to the lamps.
import * as THREE from 'three';
const V3 = THREE.Vector3, $ = s => document.querySelector(s), clamp = THREE.MathUtils.clamp;

import {makeMap} from './map.js';

export function makeTasks({scene, places, base, me, torch, say, hud, U, glow, solids, LAND, wallX, varl, cam, sfx, keyName, touch, onLit}) {
  // ---- the lamps: a shaft of light into the sky over each one, and a lit ring on the snow you stand in to charge
  const posts = places.flatMap(p => p.posts.map(q => ({x: q[0], z: q[1], cold: q[3], place: p}))); posts.push({x: 37.5, z: 0, cold: false, mine: true});
  const lit = {transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false};
  const merge = list => { let n = 0; for (const g of list) n += g.attributes.position.count; const P = new Float32Array(n * 3), K = new Float32Array(n), N = new Float32Array(n * 3), C = new Float32Array(n); let k = 0; for (const g of list) { P.set(g.attributes.position.array, k * 3); K.set(g.K, k); if (g.C < 5) N.set(g.attributes.normal.array, k * 3); C.fill(g.C, k, k + g.K.length); k += g.K.length } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('nn', new THREE.BufferAttribute(N, 3)); g.setAttribute('k', new THREE.BufferAttribute(K, 1)); g.setAttribute('c', new THREE.BufferAttribute(C, 1)); return g };
  const shaft = (x, z, c, r = .5, h = 46) => { const g = new THREE.CylinderGeometry(r * 2.2, r, h, 14, 6, true).toNonIndexed(), p = g.attributes.position, y = base(x, z); g.K = new Float32Array(p.count); g.C = c; for (let i = 0; i < p.count; i++) g.K[i] = p.getY(i) / h + .5; g.translate(x, y + h / 2 + 2.6, z); return g };
  const ring = (x, z, c, R = 5.4) => { const g = new THREE.RingGeometry(R - .5, R, 72, 3).toNonIndexed(), p = g.attributes.position; g.K = new Float32Array(p.count); g.C = c + 10; for (let i = 0; i < p.count; i++) { const u = p.getX(i), v = p.getY(i); g.K[i] = (Math.hypot(u, v) - R + .5) / .5; p.setXYZ(i, x + u, base(x + u, z + v) + .07, z + v) } return g };
  const lightMat = () => new THREE.ShaderMaterial({...lit, uniforms: {uT: U.uT, uP: {value: 1}, uBest: {value: new THREE.Vector2(1e4, 1e4)}}, vertexShader: 'attribute vec3 nn; attribute float k, c; varying vec3 vN; varying float vK, vC, vF; varying vec3 vW; void main() { vK = k; vC = c; vN = nn; vW = position; vec4 m = viewMatrix * vec4(position, 1.); vF = -m.z; gl_Position = projectionMatrix * m; }', fragmentShader: 'uniform float uT, uP; uniform vec2 uBest; varying vec3 vN; varying float vK, vC, vF; varying vec3 vW; void main() { bool ring = vC > 5.; float c = ring ? vC - 10. : vC; vec3 col = c < .5 ? vec3(1., .55, .18) : c < 1.5 ? vec3(.30, .75, 1.) : vec3(.45, 1., .30); float a = ring ? smoothstep(0., .8, vK) * (1. - smoothstep(.85, 1., vK)) * (.55 + .25 * sin(uT * 2.2)) : pow(1. - vK, 1.6) * (.10 + .03 * sin(vW.y * .7 - uT * 3.)) * smoothstep(3., 14., vF) * pow(abs(dot(normalize(vN + 1e-5), normalize(vec3(cameraPosition.x - vW.x, 0., cameraPosition.z - vW.z)))), 3.) * 1.25; if (c < .5 && !ring) a *= mix(.75, .20, smoothstep(3., 6., distance(vW.xz, uBest))); gl_FragColor = vec4(col * a * uP * 1.5, 1.); }'});
  const sign = new THREE.Mesh(merge(posts.filter(p => !p.mine).map(p => ring(p.x, p.z, 0))), lightMat()); sign.frustumCulled = false; sign.renderOrder = 3; scene.add(sign);
  const near = () => { let b = null, d = 1e9; for (const p of posts) { const l = p.mine ? Math.max(0, Math.hypot(p.x - me.p.x, p.z - me.p.z) - 7) : Math.hypot(p.x - me.p.x, p.z - me.p.z); if (l < d) { d = l; b = p } } return {p: b, d} };

  // ---- things you go to or pick up
  const cellG = new THREE.CapsuleGeometry(.13, .32, 4, 12), cells = [0, 1, 2, 3].map(() => { const o = new THREE.Group(), a = new THREE.Mesh(cellG, glow(1.2, 4.4, .9)); for (const y of [-.24, .24]) { const m = new THREE.Mesh(new THREE.CylinderGeometry(.16, .16, .09, 14), new THREE.MeshStandardMaterial({color: 0x23262a, roughness: .5, metalness: .7})); m.position.y = y; o.add(m) } o.add(a); o.rotation.z = .5; o.visible = false; scene.add(o); return o });
  const spot = new THREE.Mesh(new THREE.BufferGeometry(), lightMat()); spot.frustumCulled = false; spot.visible = false; spot.renderOrder = 3; scene.add(spot); const show = (list) => { spot.geometry.dispose(); spot.geometry = merge(list); spot.visible = true };
  const clear = (x, z, r = 1.6) => x > LAND.x0 + 5 && z > LAND.z0 + 5 && z < LAND.z1 - 5 && x < wallX(z) - 7 && !solids.some(s => Math.hypot(x - s[0], z - s[1]) < s[2] + r);
  const find = (cx, cz, a, b) => { for (let i = 0; i < 200; i++) { const t = Math.random() * 6.283, d = a + Math.random() * (b - a), x = cx + Math.cos(t) * d, z = cz + Math.sin(t) * d; if (clear(x, z)) return [x, z] } return [cx, cz] };
  let goal = null; const pick = () => goal, choose = () => { const l = places.map(p => ({p, d: Math.hypot(p.x - me.p.x, p.z - me.p.z)})).sort((x, y) => x.d - y.d).filter(o => o.p.posts.length && o.p.name !== 'Listening post'), off = l.filter(o => !lit_.has(o.p)); return (off[0] || l[1 + Math.floor(Math.random() * 3)]).p }, lit_ = places.lit = new Set(), spotOf = p => [p.posts[0][0], p.posts[0][1]];

  /** Each has a line of text, a count to reach, and what moves it on. */
  const KINDS = {
    lamp: () => { const p = pick(20, 90); return {text: 'Get there and touch the lamp', need: 1, at: [p.posts[0][0], p.posts[0][1]], step: o => { if (Math.hypot(o.at[0] - me.p.x, o.at[1] - me.p.z) < 6) o.n = 1 }} },
    smash: () => ({text: `Smash them up close with ${touch ? 'Hit' : keyName.melee}`, need: 4, at: spotOf(goal), here: 1, on: 'melee'}),
    cells: () => { const p = pick(18, 100), n = 4; cells.forEach(c => { const [x, z] = find(p.x, p.z, 8, 24); c.position.set(x, base(x, z) + .45, z); c.visible = true }); show(cells.map(c => ring(c.position.x, c.position.z, 2, 1.1))); return {text: 'Bring in the power cells', need: n, get at() { let b = null, d = 1e9; for (const c of cells) if (c.visible) { const l = c.position.distanceTo(me.p); if (l < d) { d = l; b = c } } return b && [b.position.x, b.position.z] }, step: (o, dt) => { for (const c of cells) if (c.visible) { c.rotation.y += dt * 1.6; if (Math.hypot(c.position.x - me.p.x, c.position.z - me.p.z) < 1.5) { c.visible = false; o.n++; sfx.ventGood?.(); torch.charge = Math.min(1, torch.charge + .15); const l = cells.filter(q => q.visible); if (l.length) show(l.map(q => ring(q.position.x, q.position.z, 2, 1.1))); else spot.visible = false } } }} },
    heads: () => ({text: 'Take their heads off', need: 6, at: spotOf(goal), here: 1, on: 'head'}),
    hold: () => { const p = pick(18, 100), [x, z] = find(p.x, p.z, 14, 24); show([ring(x, z, 2, 6)]); return {text: 'Hold the green ring', need: 20, unit: ' s', at: [x, z], step: (o, dt) => { if (Math.hypot(x - me.p.x, z - me.p.z) < 6.2) o.n += dt }} },
    lead: () => ({text: 'Lead 8 of them there at once', need: 8, at: spotOf(goal), live: true, step: o => { let k = 0; for (const r of varl.all) if (Math.hypot(goal.x - me.p.x, goal.z - me.p.z) < 34 && r.live && r.rise >= 1 && Math.hypot(r.p.x - me.p.x, r.p.z - me.p.z) < 13) k++; o.n = k }}),
    blast: () => ({text: 'Kill 3 with one grenade', need: 3, at: spotOf(goal), here: 1, live: true, on: 'nade'}),
  }, ORDER = ['lamp', 'smash', 'cells', 'heads', 'hold', 'lead', 'blast'];
  const GAINS = [['Flashlight lasts longer', u => u.batt *= 1.35], ['Blaster runs cooler', u => u.cool += .3], ['Heavier smash', u => u.mel += 1], ['Tougher: hits hurt less', u => u.hide *= .8], ['You run faster', u => u.run += .05], ['Grenades come back faster', u => u.nade *= 1.4]];
  const map = makeMap({me, posts, places, LAND, wallX, U}); let now = null, turn = 0, gain = 0, blastT = 0, last = ''; const el = $('#task');
  const T = {get now() { return now }, posts, near,
    rest: 0, reset() { lit_.clear(); T.rest = 0; goal = null; now = null; turn = 0; gain = 0; spot.visible = false; cells.forEach(c => c.visible = false); me.perk = {batt: 1, cool: 0, mel: 0, hide: 1, run: 0, nade: 1}; el.hidden = true },
    /** A new round: a new task, unless you still have one. */
    round() { if (now) return; goal = choose(); const k = ORDER[turn++ % ORDER.length]; now = {n: 0, kind: k, ...Object.getOwnPropertyDescriptors({})}; const d = KINDS[k](); now = Object.defineProperties(now, Object.getOwnPropertyDescriptors(d)); el.className = 'new' },
    did(how) { if (!now || now.on !== how || Math.hypot(goal.x - me.p.x, goal.z - me.p.z) > 36) return; if (how === 'nade') { const t = U.uT.value; if (t - blastT > .4) now.n = 0; blastT = t } now.n++ },
    finish() { const [t, f] = GAINS[gain++ % GAINS.length]; f(me.perk); now = null; spot.visible = false; cells.forEach(c => c.visible = false); const fresh = !lit_.has(goal); lit_.add(goal); T.rest = 14; say(fresh ? `The ${goal.name} has power again` : 'Task done', t); if (fresh) onLit?.(lit_.size); sfx.ventGood?.(); torch.charge = Math.min(1, torch.charge + .35) },
    frame(dt, playing) {
      if (!now && T.rest > 0 && (T.rest -= dt) <= 0) T.round();
      if (now) { now.step?.(now, dt); if (now.n >= now.need) T.finish() }
      el.hidden = !now; if (now) { const n = Math.min(now.need, Math.floor(now.n)), far = now.here && Math.hypot(goal.x - me.p.x, goal.z - me.p.z) > 36, t = `${lit_.has(goal) ? goal.name : 'Power the ' + goal.name}|${now.text}${now.need > 1 ? `  ${n}/${now.need}${now.unit || ''}` : ''}`; if (last !== t) { last = t; const b = document.createElement('b'), [x, y] = t.split('|'); b.textContent = x; el.replaceChildren(b, y) } el.style.opacity = far ? .8 : 1 }
      const L = near(); sign.material.uniforms.uBest.value.set(L.p.x, L.p.z); const low = torch.charge < .4, on = L.d < 6 || L.p.mine && L.d <= 0; T.home = on; T.charging = on && torch.charge <= .995; const full = torch.charge > .995;
      $('#light').className = on && !full ? 'charging' : torch.charge < .25 ? 'low' : ''; $('#lighttext').textContent = on && !full ? 'Recharging' : torch.charge <= .01 ? 'Flashlight dead: get to a lamp' : torch.charge < .25 ? 'Flashlight low' : '';
      map.draw(now?.at, L.p, low);
    }};
  T.reset(); return T;
}
