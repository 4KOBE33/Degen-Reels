// How the blaster behaves: recoil, bloom, heat, the vent timing, catching bolts and throwing them back.
// Everything above the line "screen and gun parts" is plain numbers on one state object, so node can test it (gunplay.test.mjs).
const RAD = Math.PI / 180, clamp = (x, a, b) => Math.min(b, Math.max(a, x)), smooth = t => t * t * (3 - 2 * t);

export const TUNE = {
  speed: 125, life: 1.1,                       // bolt, m/s and s: 40 m away in a third of a second, so you lead a sprinter by about 2 m
  gap: .135, gapHot: .040,                     // seconds between bolts: 7.4 a second cold, 10.5 red hot. Hot is faster but wild
  heat: .046, coolWait: .28, cool: .42,        // about 21 bolts, 2.6 s of holding, to overheat
  lock: 2.6, lockCool: .26,                    // overheated and nothing pressed
  buffer: .22,                                 // a click this early still counts
  bloom: .14, bloomBack: 6, bloomWait: .02,    // seven bolts to full bloom, gone in under .2 s. Five taps a second stay perfect
  spread: .020, aimSpread: .42,                // radians at full bloom: 50 cm at 25 m from the hip, 20 cm aimed
  aimIn: .17, raise: .35,                      // seconds to aim, and how far up a running gun must be to fire
  ventTime: [.75, .35], ventLock: 1.5, zoneAt: .50, zone: .20, grace: .12, jam: .45,     // the sweet zone is .20 s wide
  boost: 3, boostDmg: 1.5, boostHeat: .5, boostGap: .85, boostSpread: .5,
  open: .28, reopen: .24, rest: .40, catchBuffer: .12, catchCool: .22, catchCone: .1, catchReach: .95,      // raiders fire .17 s apart, so one good catch can take the whole burst
  hold: .32, quick: .12, store: 3, chargeDmg: [3, 5, 8], splash: [1.9, 2.4, 2.9], chargeGap: .38,
  easy: {zone: .28, jam: .30, open: .36, rest: .28}, duck: .34};      // easy = the same moves with me.assist on (trackpad). duck = how much a full crouch steadies the gun
// Degrees each bolt pushes the view: right, up. It climbs for five bolts, then leans right, left, right. The same every time, so it can be learned.
export const KICK = [[0, .50], [.03, .52], [-.04, .50], [.06, .46], [.13, .38], [.21, .30], [.27, .24], [.27, .20], [.18, .17], [-.03, .17], [-.19, .17], [-.28, .16], [-.31, .15], [-.27, .15], [-.14, .15], [.05, .15], [.19, .15], [.28, .15], [.31, .15], [.27, .15], [.14, .15], [-.05, .15]];

/** Exact answer for a damped spring, so 30 and 144 frames a second feel the same. f in Hz, z < 1 overshoots. */
export function spring(s, to, f, z, dt) {
  const w = 6.2831853 * f, a = s.x - to; if (z >= 1) { const e = Math.exp(-w * dt), b = s.v + w * a; s.x = to + (a + b * dt) * e; s.v = (s.v - b * w * dt) * e; return s.x }
  const d = w * Math.sqrt(1 - z * z), k = z * w, e = Math.exp(-k * dt), c = Math.cos(d * dt), n = Math.sin(d * dt), b = (s.v + k * a) / d; s.x = to + e * (a * c + b * n); s.v = e * ((b * d - k * a) * c - (a * d + k * b) * n); return s.x;
}
const pick = (g, k) => g.assist ? TUNE.easy[k] : TUNE[k];
/** How long the fins stay open for this player. */
export const openFor = g => pick(g, 'open');
const steady = g => 1 - TUNE.duck * clamp(g.duck || 0, 0, 1);       // the game sets g.duck (0 standing, 1 crouched) and g.assist; a fresh gun leaves both alone
const S = () => ({x: 0, v: 0});
/** A fresh blaster. The game keeps these fields on the player. */
export const newGun = () => ({heat: 0, lock: 0, vent: 0, ventAll: 0, ventFrom: 0, ventAge: 0, jam: 0, tried: false, wasLocked: false, zone: [0, 0], boost: 0, cool: 0, last: 9, burst: 0, bloom: 0, clicks: 0, clickAge: 0,
  open: -1, openEnd: 0, took: 0, rest: 0, catchLate: 0, store: 0, windup: 0, catchHold: 0, aimT: 0, ads: 0, up: 0, side: 0, keepUp: 0, keepSide: 0, camUp: S(), camSide: S(), back: S(), lift: S(), tip: S(), turn: S(), roll: S(), slideX: S(), slideY: S(), look: [0, 0]});

export const gap = g => (TUNE.gap - TUNE.gapHot * g.heat) * (g.boost > 0 ? TUNE.boostGap : 1);
export const spread = g => g.bloom * TUNE.spread * (.7 + .8 * g.heat) * (1 - g.ads * (1 - TUNE.aimSpread)) * (g.boost > 0 ? TUNE.boostSpread : 1) * steady(g);
export const catching = g => g.open >= 0 && g.took === 0;
/** Anything that should bring a running gun up. */
export const busy = g => g.clicks > 0 || g.last < .25 || g.open >= 0 || g.windup > 0;

export function click(g) { g.clicks = Math.min(g.clicks + 1, g.cool > 0 ? 1 : 2); g.clickAge = 0; return g.lock > 0 || g.vent > 0 }

const events = [];
/** Time passes. Returns what happened: 'cooled', 'missed' (a catch that met nothing), 'throw' (let the charged bolt go), 'catch' (a buffered press came due). */
export function tick(g, dt, hold = false, holdCatch = false) {
  events.length = 0; g.keepUp = g.keepSide = 0; const was = g.last; g.last += dt; g.cool -= dt; if (g.clicks && (g.clickAge += dt) > TUNE.buffer) g.clicks = 0; g.boost = Math.max(0, g.boost - dt);
  if (g.vent > 0) { g.vent -= dt; let d = dt; if (g.jam > 0) { const j = Math.min(g.jam, d); g.jam -= j; d -= j } g.ventAge += d; g.heat = Math.max(0, g.ventFrom * (1 - g.ventAge / g.ventAll)); if (g.vent <= 0) { g.vent = g.lock = g.heat = 0; events.push('cooled') } }
  else if (g.lock > 0) { g.lock -= dt; g.heat = Math.max(.35, g.heat - dt * TUNE.lockCool); if (g.lock <= 0) { g.lock = 0; events.push('cooled') } }
  else if (g.last > TUNE.coolWait) g.heat = Math.max(0, g.heat - TUNE.cool * Math.min(dt, g.last - Math.max(was, TUNE.coolWait)));
  if (!hold) { const free = clamp(-g.cool - TUNE.bloomWait, 0, dt); if (free > 0) { g.bloom = Math.max(0, g.bloom - TUNE.bloomBack * free); const k = 1 - Math.exp(-8 * free), stay = Math.min(.35, Math.max(0, g.burst - 1) * .07); g.keepSide = g.side * k * stay; g.keepUp = g.up * k * stay; g.up -= g.up * k; g.side -= g.side * k } }
  // catching
  if (g.rest > 0) { g.rest -= dt; if (g.rest <= 0 && g.catchLate > 0) { g.catchLate = 0; events.push('catch') } } if (g.catchLate > 0) g.catchLate -= dt;
  if (g.open >= 0) { g.open += dt; if (g.open - dt > g.openEnd) { if (!g.took) { g.rest = pick(g, 'rest') - (g.open - g.openEnd); events.push('missed') } g.open = -1; g.took = 0 } }
  // throwing it back: hold the catch, or the quick press
  if (g.windup > 0) { g.windup -= dt; if (g.windup <= 0) { g.windup = 0; if (g.store) events.push('throw') } } else if (holdCatch && g.store && g.cool <= 0) { g.catchHold += dt; if (g.catchHold >= TUNE.hold) { g.catchHold = -9; events.push('throw') } } else if (!holdCatch) g.catchHold = 0;
  return events;
}
/** Is a bolt due now? Holding repeats, a click is remembered. raised = the gun is up from running. */
export const due = (g, hold, raised = true) => (hold || g.clicks > 0) && raised && g.cool <= 0 && g.lock <= 0 && g.vent <= 0 && g.rest <= 0 && g.windup <= 0 && !catching(g);

const kick = (g, up, side, body, calm) => { const c = calm ? .45 : 1; g.up += up * RAD * c; g.side += side * RAD * c; g.camUp.v += up * RAD * c * 14; g.camSide.v += side * RAD * c * 14; g.back.v += 2.5 * body * c; g.lift.v += .32 * body * c; g.tip.v += 3.0 * body * c; g.turn.v -= side * 2.6 * body * c; g.roll.v += (side >= 0 ? 1 : -1) * 1.5 * body * c };
/** Fire one bolt: how far it may stray (radians) and what it does. dt keeps the rate exact when a frame overshoots the moment. */
export function shot(g, dt = 0, {calm = false, moving = 0, air = false} = {}) {
  if (g.last > .25 + gap(g)) g.burst = 0; const out = {spread: spread(g), dmg: g.boost > 0 ? TUNE.boostDmg : 1, over: false}, a = g.ads, late = g.cool > -dt ? g.cool : 0, i = g.burst < KICK.length ? g.burst : 4 + (g.burst - 4) % (KICK.length - 4), k = KICK[i];
  const push = (1 + .5 * g.heat) * (1 - .38 * a) * (g.boost > 0 ? .8 : 1) * steady(g); kick(g, k[1] * push, k[0] * push, (1 + .35 * g.heat) * (1 - .55 * a), calm);
  g.cool = late + gap(g); g.bloom = Math.min(1, g.bloom + TUNE.bloom * (1 + .35 * moving) * (air ? 1.6 : 1)); g.heat += TUNE.heat * (g.boost > 0 ? TUNE.boostHeat : 1); g.burst++; g.last = 0; g.clicks = Math.max(0, g.clicks - 1); if (g.heat >= 1) { g.heat = 1; g.lock = TUNE.lock; g.clicks = 0; out.over = true } return out;
}
/** Let the caught bolts go as one. */
export function throwBack(g, calm = false) { const n = g.store; if (!n) return null; g.store = 0; g.windup = 0; g.open = -1; g.took = 0; g.rest = 0; g.cool = TUNE.chargeGap; g.last = 0; g.burst = 3; g.clicks = 0; kick(g, 1.1 + .45 * n, .25, (1.7 + .3 * n) * (1 - .4 * g.ads), calm); return {n, spread: 0, dmg: TUNE.chargeDmg[n - 1], splash: TUNE.splash[n - 1], splashDmg: n} }
export function quick(g) { if (!g.store || g.windup > 0) return false; g.windup = TUNE.quick; return true }

/** The player's own aim movement eats the recoil first, so pulling against it holds the sight and it never dips afterwards. Returns what is left. */
export function pull(g, dYaw, dPitch) {
  if (g.up > 0 && dPitch < 0) { const t = Math.min(g.up, -dPitch); g.up -= t; g.camUp.x -= t; dPitch += t } const y = -dYaw; if (g.side * y < 0) { const t = Math.sign(g.side) * Math.min(Math.abs(g.side), Math.abs(y)); g.side -= t; g.camSide.x -= t; dYaw -= t } return [dYaw, dPitch];
}

/** R. Starts a vent, or tries for the sweet zone in one: 'start', 'good', 'missed', or '' for nothing. */
export function ventPress(g) {
  if (g.vent > 0) { if (g.tried || g.ventAge < TUNE.grace) return ''; if (g.ventAge >= g.zone[0] && g.ventAge <= g.zone[1]) { g.vent = g.lock = g.heat = 0; g.boost = g.wasLocked ? 0 : TUNE.boost; g.bloom = 0; g.cool = Math.min(g.cool, 0); return 'good' } g.tried = true; g.jam = pick(g, 'jam'); g.vent += g.jam; return 'missed' }
  if (g.heat < .12) return ''; const T = TUNE; g.wasLocked = g.lock > 0; g.ventFrom = g.heat; g.ventAll = g.vent = g.wasLocked ? T.ventLock : T.ventTime[0] + T.ventTime[1] * g.heat; g.ventAge = g.jam = 0; g.tried = false; g.clicks = 0; g.zone = [g.ventAll * T.zoneAt, g.ventAll * T.zoneAt + pick(g, 'zone')]; return 'start';
}
/** The sweet zone in gauge terms, low and high heat, because the needle falls through it. */
export const zoneHeat = g => [g.ventFrom * (1 - g.zone[1] / g.ventAll), g.ventFrom * (1 - g.zone[0] / g.ventAll)];

/** F. The fins open for a moment. A press a touch too early after a miss is remembered. */
export function catchPress(g) { if (g.rest > 0) { g.catchLate = TUNE.catchBuffer; return false } if (g.open >= 0 && !g.took) return false; g.open = 0; g.openEnd = openFor(g); g.took = 0; return true }
/** Were the fins open `ago` seconds before the end of this frame? */
export const isOpen = (g, ago = 0) => g.open >= 0 && g.open - ago >= -1e-9 && g.open - ago <= g.openEnd;
export function caught(g, ago = 0) { g.took++; g.openEnd = Math.max(g.openEnd, g.open - ago + TUNE.reopen); g.store = Math.min(TUNE.store, g.store + 1); g.heat = Math.max(0, g.heat - TUNE.catchCool); if (g.vent > 0) g.ventFrom = Math.max(0, g.ventFrom - TUNE.catchCool); if (g.lock > 0) g.lock = Math.max(.01, g.lock - .9); g.tip.v -= 2.2; g.back.v += 1.2; g.roll.v += 1.6; return g.store }

/** Aim in and out over a fixed time with soft ends. */
export const aim = (g, want, dt) => { g.aimT = clamp(g.aimT + (want ? dt : -dt * 1.15) / TUNE.aimIn, 0, 1); return g.ads = smooth(g.aimT) };
/** View and gun springs. look = how far the view turned (radians), m = {side, ahead (m/s), run}. */
export function motion(g, dt, m, calm) {
  spring(g.camUp, g.up, 8.5, .85, dt); spring(g.camSide, g.side, 8.5, .9, dt); const q = (calm ? .3 : 1) * (1 - .72 * g.ads), rx = dt > 0 ? g.look[0] / dt : 0, ry = dt > 0 ? g.look[1] / dt : 0; g.look[0] = g.look[1] = 0;
  spring(g.back, 0, 5.2, .52, dt); spring(g.lift, 0, 4.6, .45, dt); spring(g.tip, clamp(ry * .011, -.055, .055) * q, 4.8, .5, dt); spring(g.turn, clamp(rx * .013, -.085, .085) * q, 4.0, .55, dt); spring(g.roll, clamp(-m.side * .013 + rx * .012, -.13, .13) * q, 3.4, .5, dt);
  spring(g.slideX, clamp(-rx * .0032 - m.side * .0016, -.022, .022) * q, 3.6, .6, dt); spring(g.slideY, clamp(ry * .0026, -.016, .016) * q, 3.6, .55, dt);
}
export const landed = (g, h, calm) => { const k = calm ? .3 : 1; g.slideY.v -= .42 * h * k; g.tip.v -= .9 * h * k; g.roll.v += .5 * h * k };

/** Touch, and at part strength on a trackpad. How much slower the view turns over a target, and a small pull toward it. err = angle to target, wide = its half width, both radians. */
export function aimHelp(errYaw, errPitch, wide, dt, active, force = 1) { const e = Math.hypot(errYaw, errPitch), near = clamp(1 - (e - wide) / .06, 0, 1), pullK = active && e > wide * .4 ? near * Math.min(1, 2.2 * dt) : 0, cap = .45 * dt; return {slow: 1 - .42 * near * force, yaw: clamp(errYaw * pullK, -cap, cap) * force, pitch: clamp(errPitch * pullK * .6, -cap, cap) * force} }

/** Looks and sounds hang here; every one is safe to leave alone. p is a place in the world. */
export const fx = {shot(o) {}, charged(o) {}, over() {}, dry() {}, ventStart() {}, ventGood(o) {}, ventMiss() {}, cooled() {}, catchOpen() {}, catch(p, n) {}, catchMiss() {}, windup(n) {}, hit(p, o) {}, frame(g, dt) {}};

// ---------- screen and gun parts ----------
const arc = (r, a, b) => { const p = t => `${(r * Math.cos(t * RAD)).toFixed(2)} ${(r * Math.sin(t * RAD)).toFixed(2)}`; return `M${p(a)}A${r} ${r} 0 ${Math.abs(b - a) > 180 ? 1 : 0} ${b > a ? 1 : 0} ${p(b)}` };
/** The crosshair: ticks show the true spread, the right-hand arc is the gauge, the three marks on the left are caught bolts. */
export function reticle(el) {
  const A0 = 52, A1 = -52, R = 46, at = h => A0 + (A1 - A0) * h, L = (R * (A0 - A1) * RAD); el.innerHTML = `<svg viewBox="-80 -80 160 160"><g class="aim"><circle r="1.7" class="dot"/>${[0, 90, 180, 270].map(a => `<path d="M0 0h8" class="tick" data-a="${a}"/>`).join('')}</g><g class="gauge"><path class="rail" d="${arc(R, A0, A1)}"/><path class="heat" d="${arc(R, A0, A1)}" stroke-dasharray="${L} ${L}"/><path class="zone"/><path class="now" d="M${R - 7} 0h14"/></g><g class="store">${[150, 180, 210].map(a => `<path d="M-3.2 -5.5L3.2 0L-3.2 5.5" transform="rotate(${a}) translate(${R} 0)"/>`).join('')}</g><circle class="ring" r="${R - 12}"/><g class="mark"><path d="M9 9L17 17M-9 9L-17 17M9 -9L17 -17M-9 -9L-17 -17"/><circle r="27"/></g></svg><p></p>`;
  const $ = s => el.querySelector(s), ticks = [...el.querySelectorAll('.tick')], gauge = $('.gauge'), heat = $('.heat'), zone = $('.zone'), now = $('.now'), store = $('.store'), pips = [...store.children], ring = $('.ring'), mark = $('.mark'), tip = $('p'), last = {}, set = (k, v, f) => { if (last[k] !== v) { last[k] = v; f(v) } }; let t = 0;
  return {tip: s => set('tip', s, v => tip.textContent = v), mark(kind) { t = {body: .15, head: .22, kill: .34, catch: .30}[kind]; last.mark = ''; mark.setAttribute('class', 'mark'); void el.offsetWidth; mark.setAttribute('class', 'mark ' + kind); el.classList.add('marked') },
    /** px = pixels per radian at the middle of the screen */
    draw(g, dt, px, incoming) {
      if (t > 0 && (t -= dt) <= 0) { mark.setAttribute('class', 'mark'); el.classList.remove('marked') } const s = Math.round((5 + spread(g) * px) * 2) / 2; set('gap', s, v => ticks.forEach(e => e.setAttribute('transform', `rotate(${e.dataset.a}) translate(${v} 0)`))); set('ads', g.ads > .6, v => el.classList.toggle('ads', v));
      const h = Math.round(g.heat * 100) / 100, st = g.vent > 0 ? g.jam > 0 ? 'jam' : 'vent' : g.lock > 0 ? 'over' : g.boost > 0 ? 'boost' : h > .72 ? 'hot' : h > .03 ? 'warm' : 'cold'; set('st', st, v => gauge.setAttribute('class', 'gauge ' + v));
      const fill = st === 'boost' ? Math.round(g.boost / TUNE.boost * 100) / 100 : h; set('fill', fill, v => { heat.setAttribute('stroke-dashoffset', L * (1 - v)); now.setAttribute('transform', `rotate(${at(v)})`) }); set('zone', g.vent > 0 && !g.tried ? zoneHeat(g).map(x => x.toFixed(2)).join() : '', v => { if (v) { const [a, b] = v.split(','); zone.setAttribute('d', arc(R, at(+a), at(+b))) } zone.style.display = v ? '' : 'none' }); set('in', g.vent > 0 && !g.tried && g.ventAge >= g.zone[0] && g.ventAge <= g.zone[1], v => zone.classList.toggle('in', v));
      set('n', g.store, v => { pips.forEach((e, i) => e.setAttribute('class', i < v ? 'on' : '')); store.style.opacity = v ? 1 : 0 }); set('ring', g.open >= 0 ? 'open' : g.rest > 0 ? 'rest' : g.windup > 0 || g.catchHold > .1 ? 'wind' : incoming ? 'due' : '', v => ring.setAttribute('class', 'ring ' + v));
    }};
}
/** Parts bolted on the gun: a sight frame that flips up when you aim, a lit sweet zone on the round gauge, and three cells for caught bolts. */
export const SIGHT = .119;             // height of the middle of the sight above the gun's own zero
export function gunParts(THREE, gun, mats, pivot, axis, rest, sweep) {
  const cav = g => { g.setAttribute('cav', new THREE.Float32BufferAttribute(new Float32Array(g.attributes.position.count).fill(.8), 1)); g.deleteAttribute('uv'); return g }, add = (g, m, to) => { const o = new THREE.Mesh(cav(g), m); o.frustumCulled = false; to.add(o); return o };
  const sight = new THREE.Group(), w = .0165, h = .0135, cut = .0052, foot = .096, pts = k => [[-w + cut, -h], [w - cut, -h], [w, -h + cut], [w, h - cut], [w - cut, h], [-w + cut, h], [-w, h - cut], [-w, -h + cut]].map(([x, y]) => new THREE.Vector2(x + Math.sign(x) * k, y + Math.sign(y) * k + SIGHT - foot)), shape = new THREE.Shape(pts(.0021)); shape.holes.push(new THREE.Path(pts(0)));
  const ring = new THREE.ExtrudeGeometry(shape, {depth: .009, bevelEnabled: true, bevelSize: .0005, bevelThickness: .0005, bevelSegments: 1, curveSegments: 1}); ring.translate(0, 0, -.0045); ring.rotateY(Math.PI / 2); add(ring, mats.BlackPaint, sight); add(new THREE.CylinderGeometry(.0034, .0034, .026, 8).rotateX(Math.PI / 2), mats.TarnishedBrass, sight); add(new THREE.BoxGeometry(.006, .010, .020).translate(0, .004, 0), mats.OiledSteel, sight); sight.position.set(.004, foot, 0); gun.add(sight);
  const lit = new THREE.MeshBasicMaterial({color: new THREE.Color(.35, 2.6, 2.4), side: THREE.DoubleSide, fog: false}), N = 12, zp = new THREE.BufferAttribute(new Float32Array((N + 1) * 6), 3), zg = new THREE.BufferGeometry(), ix = []; for (let i = 0; i < N; i++) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); zg.setAttribute('position', zp); zg.setIndex(ix); const zone = new THREE.Mesh(zg, lit); zone.frustumCulled = false; zone.visible = false; gun.add(zone);
  const e0 = rest.clone().addScaledVector(axis, -rest.dot(axis)).normalize(), e1 = axis.clone().cross(e0), v = new THREE.Vector3(); let key = '';
  const cells = [0, 1, 2].map(i => { const m = new THREE.MeshBasicMaterial({color: 0x04100f, fog: false}); add(new THREE.CapsuleGeometry(.0026, .013, 3, 8).translate(-.002 + i * .0150, .048, -.0192), m, gun); return m });
  return {sight, zone, cells, draw(g, T) {
    sight.rotation.z = -(1 - g.ads) * 1.48; const show = g.vent > 0 && !g.tried, k = show ? g.ventFrom + '|' + g.zone[0] : ''; zone.visible = show; if (k !== key) { key = k; if (show) { const [a, b] = zoneHeat(g); for (let i = 0; i <= N; i++) { const t = (a + (b - a) * i / N) * sweep; for (const [j, r] of [[0, .0066], [1, .0122]]) { v.copy(pivot).addScaledVector(e0, Math.cos(t) * r).addScaledVector(e1, Math.sin(t) * r).addScaledVector(axis, -.0016); zp.setXYZ(i * 2 + j, v.x, v.y, v.z) } } zp.needsUpdate = true } } if (show) { const on = g.ventAge >= g.zone[0] && g.ventAge <= g.zone[1]; lit.color.setRGB(on ? .8 : .02, on ? 5 : .55, on ? 4.6 : .50) }
    cells.forEach((m, i) => { const on = i < g.store, p = g.windup > 0 || g.catchHold > .1 ? 2 : 1 + .15 * Math.sin(T * 5 + i); on ? m.color.setRGB(.10 * p, 1.5 * p, 1.35 * p) : m.color.setRGB(.012, .03, .03) }) }};
}
