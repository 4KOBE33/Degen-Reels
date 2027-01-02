// What the dead leave behind: short gifts that turn a bad moment round. Also the breath the night holds when many fall at once.
import * as THREE from 'three';
const V3 = THREE.Vector3, rnd = (a, b) => a + Math.random() * (b - a);
// name, how long it lasts, its colour, its sign
export const GIFTS = {
  over: ['Overdrive', 12, '#ff9a3c', 'M34 88l8-34H24L58 8l-8 32h22Z'],
  one: ['One touch kills', 11, '#ff5548', 'M50 8c22 0 34 14 34 32 0 12-6 19-12 24v16H28V64c-6-5-12-12-12-24C16 22 28 8 50 8ZM36 36a9 9 0 1 0 .1 0ZM64 36a9 9 0 1 0 .1 0Z'],
  ice: ['Whiteout', 8, '#9fe4ff', 'M46 6h8v32l27-16 4 7-27 16 27 16-4 7-27-16v42h-8V52L19 68l-4-7 27-16-27-16 4-7 27 16Z'],
  slow: ['Slow night', 9, '#b79bff', 'M24 10h52v10c0 16-14 22-18 30 4 8 18 14 18 30v10H24V80c0-16 14-22 18-30-4-8-18-14-18-30Z'],
  full: ['Fully loaded', 0, '#5af5e4', 'M50 8l38 40H66v40H34V48H12Z']};
export function makeGifts({scene, me, varl, U, base, halo, sparks, steam, flash, sfx, ice}) {
  const face = ([, , hue, d]) => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), m = g.createRadialGradient(64, 64, 20, 64, 64, 60); m.addColorStop(0, '#0a1622f2'); m.addColorStop(.86, '#0a1622e0'); m.addColorStop(1, '#0a162200'); g.fillStyle = m; g.fillRect(0, 0, 128, 128); g.strokeStyle = hue; g.lineWidth = 5; g.beginPath(); g.arc(64, 64, 52, 0, 6.3); g.stroke(); g.translate(32, 32); g.scale(.64, .64); g.fillStyle = hue; g.fill(new Path2D(d), 'evenodd'); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t };
  const maps = {}; for (const k in GIFTS) maps[k] = face(GIFTS[k]);
  const pool = [0, 1, 2, 3].map(() => { const o = new THREE.Group(), h = new THREE.Sprite(new THREE.SpriteMaterial({map: halo, transparent: true, opacity: .5, blending: THREE.AdditiveBlending, depthWrite: false, fog: false})), s = new THREE.Sprite(new THREE.SpriteMaterial({transparent: true, depthWrite: false, fog: false, map: maps.over})); h.scale.setScalar(2.3); s.scale.setScalar(.58); s.renderOrder = 4; h.renderOrder = 3; o.add(h, s); o.visible = false; scene.add(o); return {o, h, s, p: new V3(), t: 0, k: ''} });
  const el = document.createElement('div'); el.id = 'gift'; el.hidden = true; el.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><path fill-rule="evenodd"/></svg><b></b><i></i>'; document.querySelector('#hud').append(el); const t1 = new V3();
  let since = 0, rest = 0, lastK = '', on = null, falls = [], held = 0, tired = 0, breathRest = 0, was = 0, chip = '';
  const show = (name, hue, d, k) => { const s = name + Math.ceil(k * 60); if (s === chip) return; chip = s; el.hidden = false; el.style.setProperty('--hue', hue); el.style.setProperty('--k', k.toFixed(3)); el.querySelector('path').setAttribute('d', d); el.children[1].textContent = name };
  const Gf = {pool, get on() { return on },
    reset() { since = rest = held = tired = breathRest = 0; falls = []; on = null; me.gOver = me.gOne = me.gSlow = 0; el.hidden = true; chip = ''; for (const g of pool) { g.t = 0; g.o.visible = false } },
    /** Leave one at x, z. */
    drop(x, z, k) { const l = Object.keys(GIFTS).filter(q => q !== lastK), g = pool.find(g => g.t <= 0) || pool.reduce((a, b) => a.t < b.t ? a : b); k ||= l[Math.floor(Math.random() * l.length)]; lastK = k; g.k = k; g.t = 24; g.p.set(x, base(x, z) + 1.05, z); g.s.material.map = maps[k]; g.h.material.color.set(GIFTS[k][2]); g.o.position.copy(g.p); g.o.visible = true; return g },
    give(k, more = 1) { const [name, len] = GIFTS[k]; on = {k, t: len * more || 2.2, all: len * more || 2.2}; me.gOver = me.gOne = me.gSlow = 0; if (k === 'over') { me.gOver = on.t; me.heat = me.lock = me.vent = 0 } if (k === 'one') me.gOne = on.t; if (k === 'slow') me.gSlow = on.t; if (k === 'full') { me.store = 3; me.build = 0; me.nades = 3 } if (k === 'ice') { for (const r of varl.all) if (r.live && r.p.distanceTo(me.p) < 60) ice(r, on.t); flash(t1.copy(me.p).setY(me.p.y + 2), 60, .6, .85, 1) } sfx.ventGood?.(); sfx.wave?.(1.3); return name },
    killed(how, r) { const T = U.uT.value; falls = falls.filter(t => T - t < .4); falls.push(T); if (falls.length >= 5 && tired <= 0) { held = 1.1; tired = 16 }
      since++; if (rest > 0 || since < 7 || !r || Math.random() > .05 + (since - 7) * .012) return; since = 0; rest = 14; Gf.drop(r.p.x, r.p.z) },
    /** How fast the dead move right now. */
    get pace() { return me.gSlow > 0 ? .30 : held > 0 ? .22 : 1 },
    frame(dt, playing) { rest -= dt; held -= dt; tired -= dt; breathRest -= dt; for (const k of ['gOver', 'gOne', 'gSlow']) if (me[k] > 0) me[k] -= dt;
      if (me.pow.breath && me.ads > .3 && was <= .3 && breathRest <= 0) { held = 1.9; breathRest = 7 } was = me.ads;
      if (me.gOver > 0) { me.heat = Math.min(me.heat, .25); me.lock = 0 }
      const T = U.uT.value; for (const g of pool) { if (g.t <= 0) continue; g.t -= dt; const d = Math.hypot(g.p.x - me.p.x, g.p.z - me.p.z); if (playing && d < 1.7 && me.hp > 0) { g.t = 0; Gf.give(g.k); t1.copy(g.p); sparks(t1, 20, [3, 6, 7], 4) } if (g.t <= 0) { g.o.visible = false; continue } const blink = g.t < 5 && Math.sin(T * 13) < -.2; g.o.visible = !blink; g.o.position.y = g.p.y + .10 * Math.sin(T * 2.6 + g.p.x); g.h.material.opacity = .42 + .12 * Math.sin(T * 4); g.h.scale.setScalar(d > 20 ? 3.2 : 2.3) }
      if (on && (on.t -= dt) <= 0) on = null;
      if (on) { const [name, , hue, d] = GIFTS[on.k]; show(name, hue, d, on.t / on.all) } else if (me.rage > 0) show('Berserk', '#ff5a4a', GIFTS.one[3], me.rage / 6); else if (!el.hidden) { el.hidden = true; chip = '' } }};
  Gf.reset(); return Gf;
}
