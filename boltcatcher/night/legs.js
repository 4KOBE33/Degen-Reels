// Your own body, seen when you look down: a miner's parka, padded trousers and snow boots, modelled in gen/build.py and packed in legs.json.
// The body stands a little behind your eyes, so the chest never fills the view. Every boot stays where it was planted, and the hips follow the boots.
import * as THREE from 'three';
import {U, SUN} from './looks.js';
const V3 = THREE.Vector3, Q4 = THREE.Quaternion, clamp = THREE.MathUtils.clamp, damp = THREE.MathUtils.damp, lerp = THREE.MathUtils.lerp, sstep = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x) }, wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const HX = -.30, HY = .94, LZ = .11, LA = .42, LB = .42, AX = -.075, AY = .10, BALL = .070, HEEL = -.14, STAND = .035, SINK = .020, DROP = .56;   // hip line behind the eye, hip height, half hip width, thigh, shin, ankle from the middle of the sole, hinges, how deep a boot settles, how far the hips drop in a crouch
const file = fetch('legs.json').then(r => { if (!r.ok) throw new Error('legs.json ' + r.status); return r.json() });
export const bodyReady = file.catch(() => {});

export function makeBody(X) {
  const o = new THREE.Group(), r = {o, yaw: 0, hip: 0, ph: 0, hy: 0, dip: 0, dv: 0, go: false, settle: false, back: false, ready: false, foot: [0, 1].map(() => ({p: new V3(), a: new V3(), b: new V3(), yaw: 0, ay: 0, t: 1, s0: 0, land: 0, last: 0, pitch: 0, toe: 0, off: 0, forced: false}))};
  X.scene.add(o); o.visible = false;
  // bones: 0 pelvis, 1 belly, then for each side hip, thigh, knee, shin, foot, toe, and 14 arms (shadow only). All are placed directly, none hangs from another.
  const rest = [[HX, HY, 0], [HX, 1.02, 0]]; for (const s of [-1, 1]) rest.push([HX, HY, s * LZ], [HX, HY, s * LZ], [HX, HY - LA, s * LZ], [HX, HY - LA, s * LZ], [HX, AY, s * LZ], [HX - AX + BALL, .012, s * LZ]); rest.push([-.10, 1.40, 0]);
  const bones = rest.map(p => { const b = new THREE.Bone(); b.position.set(...p); o.add(b); return b }), skel = new THREE.Skeleton(bones, rest.map(p => new THREE.Matrix4().makeTranslation(-p[0], -p[1], -p[2])));
  const uFeet = {value: [new THREE.Vector4(), new THREE.Vector4()]}, uRod = {value: Array.from({length: 6}, () => new V3())}, uTop = {value: [new V3(), new V3()]};
  ghost(o, skel); r.done = file.then(m => dress(m, o, skel, {uFeet, uRod, uTop}, r)).catch(e => console.warn('no body: ' + (e.message || e)));

  const t = new V3(), u = new V3(), w = new V3(), ex = new V3(), ey = new V3(), ez = new V3(), M = new THREE.Matrix4(), q = new Q4(), qp = new Q4(), qt = new Q4(), qs = new Q4(), qf = new Q4(), UP = new V3(0, 1, 0), Zp = new V3(0, 0, 1), ax = new V3(), pole = new V3(), hipP = new V3(), an = new V3();
  const fx = y => Math.cos(y), fz = y => -Math.sin(y);                                   // forward for a heading; right is (-fz, fx)
  const lay = (d, p, out) => { ey.copy(d).negate(); ex.copy(p).addScaledVector(ey, -p.dot(ey)).normalize(); ez.crossVectors(ex, ey); return out.setFromRotationMatrix(M.makeBasis(ex, ey, ez)) };
  const heading = (i, py) => py - (i ? .13 : -.13), under = (x, z) => X.ground(x, z) + .10;
  function neutral(i, py, half, out) { const me = X.me, y = r.yaw, s = i ? half : -half; return out.set(me.p.x + fx(y) * HX + fx(py) * (STAND - HX) - fz(py) * s, 0, me.p.z + fz(y) * HX + fz(py) * (STAND - HX) + fx(py) * s) }
  function begin(f, land) { f.t = 0; f.s0 = r.ph; f.land = land; f.a.copy(f.p); f.a.y += f.off; f.off = 0; f.ay = f.yaw }
  function put(f, i, onStep) { const was = f.p.y; f.t = 1; f.last = r.ph; f.forced = false; onStep(f, i ? 1 : -1); f.p.y = under(f.p.x, f.p.z); f.off = clamp(was - f.p.y, -.03, .26) }
  const soft = (x, z) => { const f = X.field, h = Math.max(.6, 4.5 + f.get(x, z) * 10); return Math.min(h * .45, 1.22) * .1 * (1 - .88 * f.attr(x, z, 0)) };   // how far a boot will sink here

  function reset() { const me = X.me; r.yaw = me.yaw + Math.PI / 2; r.hip = 0; r.go = r.settle = false; r.ready = true; r.hy = me.p.y + HY - .035 - DROP * clamp(me.duck || 0, 0, 1); r.dip = r.dv = 0; for (let i = 0; i < 2; i++) { const f = r.foot[i]; neutral(i, r.yaw, .125, f.p); f.yaw = heading(i, r.yaw); f.t = 1; f.pitch = f.toe = f.off = 0; f.forced = false; f.last = r.ph; X.field.step(f.p.x, f.p.z, -f.yaw, i ? 1 : -1, .65); f.p.y = under(f.p.x, f.p.z) } }

  function step(dt, onStep) {
    const me = X.me, vx = me.v.x, vz = me.v.z, speed = Math.hypot(vx, vz), F = r.foot; if (!r.ready || Math.hypot(F[0].p.x - me.p.x, F[0].p.z - me.p.z) > 1.5) reset();
    const turned = wrap(me.yaw + Math.PI / 2 - r.yaw), moving = speed > .3; r.yaw = me.yaw + Math.PI / 2;
    // the hips turn part of the way toward where you walk, so that side steps need no crossed legs
    const way = Math.atan2(-vz, vx), rel = wrap(way - r.yaw); r.back = moving && Math.abs(rel) > (r.back ? 1.45 : 1.9); let want = 0;
    if (moving) want = clamp((r.back ? wrap(rel + Math.PI) : rel) * .5, -.62, .62) * Math.min(1, speed / 1.5); else { r.hip -= turned * .45; want = .4 * clamp((wrap(F[0].yaw - .13 - r.yaw) + wrap(F[1].yaw + .13 - r.yaw)) / 2, -.8, .8) }
    r.hip = clamp(damp(r.hip, want, moving ? 8 : 6, dt), -.8, .8); const py = r.yaw + r.hip, m = moving ? wrap(way - py) : 0, df = moving ? Math.cos(m) : 0, side = Math.abs(Math.sin(m)) * (moving ? 1 : 0);
    const dk = clamp(me.duck || 0, 0, 1), low = DROP * dk, hx = HX - .12 * dk; ax.set(me.p.x + fx(r.yaw) * hx, 0, me.p.z + fz(r.yaw) * hx);      // crouched: the hips drop and move back, the boots stay

    if (me.air) {                                      // knees come up, then reach for the ground
      const h = me.p.y - X.ground(me.p.x, me.p.z), down = me.v.y < 0 ? sstep(.42, .06, h) : 0, up = sstep(4.4, 2.6, me.v.y); r.go = false; r.dip = damp(r.dip, 0, 8, dt); r.dv = 0;
      for (let i = 0; i < 2; i++) { const f = F[i]; f.t = 1; f.land = r.ph; f.forced = false; f.p.x += vx * dt; f.p.y += me.v.y * dt + f.off; f.off = 0; f.p.z += vz * dt; neutral(i, py, .115, w); const k = (1 - down) * up, ahead = (i ? -.10 : .10) * k; w.x += fx(py) * ahead; w.z += fz(py) * ahead; w.y = me.p.y + .10 + k * (i ? .15 : .23) - .04 * (1 - k); f.p.lerp(w, 1 - Math.exp(-dt * 13)); f.yaw += wrap(heading(i, py) - f.yaw) * (1 - Math.exp(-dt * 14)); f.pitch = damp(f.pitch, k * (i ? .55 : .25) - .10 * down, 12, dt); f.toe = damp(f.toe, 0, 14, dt) }
    } else {
      const L = (.30 + .22 * speed) * (1 - .30 * side * side) * (r.back ? .85 : 1), duty = lerp(lerp(.60, .41, sstep(.6, 3.9, speed)), .46, side * side), sw = 2 * (1 - duty), busy = F[0].t < 1 || F[1].t < 1, half = lerp(.125, .098, Math.min(1, speed / 2) * (1 - side)), lead = duty * L * Math.min(1, speed / .6);
      // which boot goes next
      const err = i => { neutral(i, py, half, w); return Math.hypot(w.x - F[i].p.x, w.z - F[i].p.z) }, twist = i => wrap(heading(i, py + (moving ? 0 : wrap(r.yaw - py) * .8)) - F[i].yaw);
      if (moving) { if (!r.go) { r.go = true; r.settle = false; if (!busy) { const k = Math.floor(r.ph + 1e-4) + (r.ph % 1 > .45 ? 1 : 0), b0 = (F[0].p.x - me.p.x) * vx + (F[0].p.z - me.p.z) * vz, b1 = (F[1].p.x - me.p.x) * vx + (F[1].p.z - me.p.z) * vz, s = side > .5 ? (Math.sin(m) > 0 ? 0 : 1) : b0 < b1 ? 0 : 1; F[0].last = F[1].last = r.ph; begin(F[s], k + 1); F[1 - s].land = k + 2 } else for (let i = 0; i < 2; i++) if (F[i].t >= 1) F[i].land = F[1 - i].land + 1 } r.ph += speed / L * dt }
      else { r.go = false; if (busy) r.ph += Math.max(speed / L, 2.7) * dt; else { const e0 = err(0), e1 = err(1), a0 = twist(0), a1 = twist(1), far = r.settle ? .045 : .10, tw = r.settle ? .16 : .50; if (Math.max(e0, e1) > far || Math.max(Math.abs(a0), Math.abs(a1)) > tw) { r.settle = true; const s = Math.max(Math.abs(a0), Math.abs(a1)) > tw ? (Math.abs(a0) > tw * .6 && Math.abs(a1) > tw * .6 ? (a0 > 0 ? 0 : 1) : Math.abs(a0) > Math.abs(a1) ? 0 : 1) : e0 > e1 ? 0 : 1; begin(F[s], Math.floor(r.ph + 1e-4) + 1); if (F[s].land - r.ph < .5) F[s].land++ } else r.settle = false } }
      for (let i = 0; i < 2; i++) { const f = F[i];
        if (f.t >= 1) { const lat = ((f.p.x - ax.x) * -fz(py) + (f.p.z - ax.z) * fx(py)) * (i ? 1 : -1), lost = Math.abs(wrap(heading(i, py) - f.yaw)) > 1.15 || err(i) > .95 || (lat < -.12 && side < .3);
          if (lost) { begin(f, r.ph + (moving ? .8 : .55)); f.forced = true; f.a.sub(ax); const c = Math.cos(turned), s = Math.sin(turned), x = f.a.x * c + f.a.z * s, z = -f.a.x * s + f.a.z * c; f.a.set(x + ax.x, f.a.y, z + ax.z); f.ay += turned; if (moving && F[1 - i].t >= 1) F[1 - i].land = f.land + 1 } else if (moving && (r.ph > f.land - sw || (f.land - r.ph < 1.5 && Math.hypot(f.p.x - hipAt(i, py, 0, LZ, hipP).x, f.p.z - hipP.z) > (F[1 - i].t >= 1 ? .56 : .65)))) begin(f, f.land) }
        else if (turned) { const c = Math.cos(turned), s = Math.sin(turned), x = f.a.x - ax.x, z = f.a.z - ax.z; f.a.x = ax.x + x * c + z * s; f.a.z = ax.z - x * s + z * c; f.ay += turned }
        if (f.t < 1) {                                  // in the air: out of the hole, forward, and down heel first
          if (f.forced && !moving) f.s0 -= dt * 2; f.t = Math.min(1, (r.ph - f.s0) / Math.max(f.land - f.s0, .05)); const left = moving ? (1 - f.t) * (f.land - f.s0) * L : 0, k = sstep(.04, 1, f.t); neutral(i, py, half, w); if (speed > .02) { const g = (left + lead) / speed; w.x += vx * g; w.z += vz * g }
          { const g = F[1 - i], s = i ? 1 : -1, q = g.t < 1 ? g.a : g.p, gap = ((w.x - q.x) * -fz(py) + (w.z - q.z) * fx(py)) * s; if (moving && (g.t >= 1 || g.t < .4) && gap < .13) { w.x += -fz(py) * s * (.13 - gap); w.z += fx(py) * s * (.13 - gap) } }      // never step across the other boot
          f.b.set(w.x, under(w.x, w.z) - soft(w.x, w.z) * .62, w.z); f.p.lerpVectors(f.a, f.b, k); const lift = (.12 + .028 * speed) * (1 - .55 * dk); f.p.y += lift * Math.sin(Math.PI * Math.pow(f.t, .80)) ** .9; const yb = heading(i, py); f.yaw = f.ay + wrap(yb - f.ay) * k;
          const e = Math.exp(-(((f.t - .16) / .24) ** 2)), j = sstep(.55, .95, f.t); f.pitch = damp(f.pitch, Math.max(df, 0) * (e * .72 * (1 - .5 * dk) * Math.min(1, speed / 2) - .30 * j) + Math.max(-df, 0) * .30 * j, 24, dt); f.toe = damp(f.toe, 0, 16, dt);
          if (f.t >= 1) { f.p.set(f.b.x, f.p.y, f.b.z); f.yaw = yb; put(f, i, onStep); f.land = Math.round(f.land) + (moving ? 2 : 1) } }
        else { f.p.y = under(f.p.x, f.p.z); f.off *= Math.exp(-dt * 26); const c = moving ? sstep(.45, 1, (r.ph - f.last) / (2 - sw)) : 0, go = c * Math.min(1, speed / 1.6); f.pitch = damp(f.pitch, go * (.70 * (1 - .4 * dk) * Math.max(df, 0) - .16 * Math.max(-df, 0)), 26, dt); f.toe = Math.max(0, f.pitch) } }
      r.dv += (-190 * r.dip - 21 * r.dv) * dt; r.dip = clamp(r.dip + r.dv * dt, -.02, .22);
    }

    // hips: as high as the planted legs allow
    const full = me.p.y + HY - .035 - low; let hy = full; const wide = LZ, sinP = Math.sin(r.ph * Math.PI), sway = moving && !me.air ? sinP * .5 : 0;
    for (let i = 0; i < 2; i++) { ankle(F[i], an); hipAt(i, py, 0, wide, hipP); const h = Math.hypot(an.x - hipP.x, an.z - hipP.z), top = Math.sqrt(Math.max(.832 * .832 - h * h, .16)) + an.y, f = F[i], ease = me.air ? 1 : f.t < 1 ? sstep(0, .25, f.t) * sstep(1, .55, f.t) : 0; hy = Math.min(hy, top + ease * .30) }
    r.hy = Math.min(damp(r.hy, hy, me.air ? 24 : 15, dt), hy + .004) - 0; const base = r.hy - r.dip;
    o.position.set(me.p.x, me.p.y, me.p.z); const loc = v => v.sub(o.position), roll = moving && !me.air ? -sinP * .03 * Math.min(1, speed / 2) : 0;
    qp.setFromAxisAngle(UP, py); q.setFromAxisAngle(t.set(1, 0, 0), roll); qp.multiply(q); bones[0].position.set(ax.x, base, ax.z).sub(o.position); bones[0].quaternion.copy(qp);
    const by = lerp(full, base, .55); bones[1].position.set(ax.x + fz(r.yaw) * sway * -.02, by + .08, ax.z + fx(r.yaw) * sway * .02).sub(o.position); bones[1].quaternion.setFromAxisAngle(UP, r.yaw + r.hip * .30).multiply(q.setFromAxisAngle(Zp, -.26 * dk));
    for (let i = 0; i < 2; i++) { const f = F[i], b = 2 + i * 6; hipAt(i, py, base, wide, hipP); const th = ankle(f, an); u.subVectors(an, hipP); const d = clamp(u.length(), .30, .8385); u.normalize(); r.miss = Math.max(r.miss || 0, Math.abs(an.distanceTo(hipP) - d));
      const mid = py + wrap(f.yaw - py) * .55 + (i ? -.28 : .28) * dk; pole.set(fx(mid), .02, fz(mid)); w.copy(pole).addScaledVector(u, -pole.dot(u)).normalize(); const x = d / 2, y = Math.sqrt(Math.max(LA * LA - x * x, 0)); t.copy(hipP).addScaledVector(u, x).addScaledVector(w, y); an.copy(hipP).addScaledVector(u, d);
      ez.subVectors(t, hipP).normalize(); lay(u.copy(ez), pole, qt); ez.subVectors(an, t).normalize(); lay(u.copy(ez), pole, qs);
      bones[b].position.copy(hipP).sub(o.position); bones[b].quaternion.slerpQuaternions(qp, qt, .5); bones[b + 1].position.copy(bones[b].position); bones[b + 1].quaternion.copy(qt); bones[b + 2].position.copy(t).sub(o.position); bones[b + 2].quaternion.slerpQuaternions(qt, qs, .5); bones[b + 3].position.copy(bones[b + 2].position); bones[b + 3].quaternion.copy(qs);
      bones[b + 4].position.copy(an).sub(o.position); qf.setFromAxisAngle(UP, f.yaw); q.setFromAxisAngle(Zp, -th); bones[b + 4].quaternion.copy(qf).multiply(q); t.set(BALL - AX, .012 - AY, 0).applyQuaternion(bones[b + 4].quaternion); bones[b + 5].position.copy(bones[b + 4].position).add(t); q.setFromAxisAngle(Zp, -th + f.toe); bones[b + 5].quaternion.copy(qf).multiply(q);
      uRod.value[i * 3].copy(hipP); uRod.value[i * 3 + 1].copy(bones[b + 2].position).add(o.position); uRod.value[i * 3 + 2].copy(an); uFeet.value[i].set(f.p.x, f.p.z, X.base(f.p.x, f.p.z), 0) }
    uTop.value[0].set(ax.x, base - .02, ax.z); uTop.value[1].copy(uTop.value[0]).add(t.set(fx(r.yaw) * -.10, .42, fz(r.yaw) * -.10));
    const B = bones[14]; B.position.set(-.10 * fx(r.yaw), 1.40 - low * 1.1 + (by - full), -.10 * fz(r.yaw)); B.quaternion.setFromAxisAngle(UP, r.yaw).multiply(q.setFromAxisAngle(Zp, clamp(me.pitch, -1.2, .8) * .6));
  }
  function hipAt(i, py, y, wide, out) { const s = i ? wide : -wide; return out.set(ax.x - fz(py) * s, y, ax.z + fx(py) * s) }
  function ankle(f, out) {        // the boot tips about its ball when the heel lifts and about its heel when the toe lifts
    const a = f.pitch, h = a > 0 ? BALL : HEEL, c = Math.cos(a), s = Math.sin(a), dx = AX - h, x = h + dx * c + AY * s, y = -dx * s + AY * c; out.set(f.p.x + fx(f.yaw) * x, f.p.y - .10 - SINK * (f.t >= 1 && !X.me.air ? 1 : sstep(.25, 0, f.t) + sstep(.8, 1, f.t)) + f.off + y, f.p.z + fz(f.yaw) * x); return a }
  return {r, bones, reset, step, get phase() { return r.ph },
    land(onStep) { r.yaw = X.me.yaw + Math.PI / 2; for (let i = 0; i < 2; i++) { const f = r.foot[i]; put(f, i, onStep); f.land = r.ph } r.go = false; r.dv = 4.6 }};
}

/** What the sun sees: a whole person with a hood, arms and the gun. It is never drawn, it only casts the shadow. */
function ghost(o, skel) {
  const P = [], I = [], S = [], a = new V3(), b = new V3(), d = new V3(), e = new V3(), n = new V3();
  const rod = (p, q, r0, r1, bone, flat = 1) => { const at = P.length / 3; a.set(...p); b.set(...q); d.subVectors(b, a).normalize(); e.set(0, 0, 1); if (Math.abs(d.z) > .9) e.set(1, 0, 0); e.addScaledVector(d, -e.dot(d)).normalize(); n.crossVectors(d, e); const row = [[-.8, .55], [0, 1], [1, 1], [1.8, .55]]; row.forEach(([k, s], j) => { const r = (k < .5 ? r0 : r1), c = k < 0 ? [a, -r * .8] : k > 1 ? [b, r * .8] : k ? [b, 0] : [a, 0]; for (let i = 0; i < 8; i++) { const w = i * Math.PI / 4, x = Math.cos(w) * r * s, y = Math.sin(w) * r * s * flat; P.push(c[0].x + d.x * c[1] + e.x * x + n.x * y, c[0].y + d.y * c[1] + e.y * x + n.y * y, c[0].z + d.z * c[1] + e.z * x + n.z * y); S.push(bone) } if (j) for (let i = 0; i < 8; i++) { const u = at + (j - 1) * 8 + i, v = at + (j - 1) * 8 + (i + 1) % 8; I.push(u, v, u + 8, v, v + 8, u + 8) } }); for (let i = 1; i < 7; i++) I.push(at, at + i + 1, at + i, at + 24, at + 24 + i, at + 25 + i) };
  rod([HX, .84, 0], [HX - .035, 1.0, 0], .14, .14, 0, .60); rod([HX - .04, 1.0, 0], [-.34, 1.2, 0], .135, .14, 1, .66); rod([-.33, 1.2, 0], [-.16, 1.40, 0], .15, .20, 1, .72); rod([-.10, 1.46, 0], [-.04, 1.56, 0], .075, .08, 1); rod([-.045, 1.63, 0], [-.02, 1.74, 0], .125, .115, 1);
  rod([-.12, 1.41, .20], [.04, 1.20, .27], .075, .06, 14); rod([.04, 1.20, .27], [.24, 1.31, .13], .058, .05, 14); rod([-.12, 1.41, -.20], [.13, 1.20, -.19], .075, .06, 14); rod([.13, 1.20, -.19], [.44, 1.33, .06], .058, .05, 14); rod([-.02, 1.33, .12], [.42, 1.37, .11], .04, .042, 14); rod([.42, 1.38, .11], [.92, 1.40, .10], .024, .020, 14);
  for (const s of [-1, 1]) { const b = s < 0 ? 2 : 8; rod([HX, .90, s * LZ], [HX, .56, s * LZ], .082, .068, b + 1); rod([HX, .50, s * LZ], [HX, .20, s * LZ], .066, .060, b + 3); rod([HX - .05, .06, s * LZ], [HX + .11, .055, s * LZ], .040, .045, b + 4); rod([HX + .13, .045, s * LZ], [HX + .175, .04, s * LZ], .042, .038, b + 5) }
  const g = new THREE.BufferGeometry(), k = S.length, si = new Uint8Array(k * 4), sw = new Float32Array(k * 4); S.forEach((b, i) => { si[i * 4] = b; sw[i * 4] = 1 }); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('skinIndex', new THREE.BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4)); g.setIndex(I);
  const m = new THREE.SkinnedMesh(g, new THREE.MeshBasicMaterial({colorWrite: false, depthWrite: false, side: THREE.DoubleSide, fog: false})); m.castShadow = true; m.frustumCulled = false; m.name = 'ghost'; m.onBeforeShadow = (r, o, c, sc) => g.setDrawRange(0, sc.isPerspectiveCamera ? 0 : Infinity); m.onAfterShadow = () => g.setDrawRange(0, Infinity); m.bind(skel, new THREE.Matrix4()); o.add(m);
}

const SKIRT = '.112';        // how far the coat keeps from the middle of the thigh
async function dress(m, o, skel, own, r) {
  const s = atob(m.data), by = new Uint8Array(s.length); for (let i = 0; i < by.length; i++) by[i] = s.charCodeAt(i); const B = by.buffer, small = matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches;
  const g = new THREE.BufferGeometry(), at = (k, T, n, norm) => new THREE.BufferAttribute(new T(B, m[k][0], m[k][1]), n, norm), P = Float32Array.from(new Int16Array(B, m.p[0], m.p[1]), v => v / 32767 * m.s);
  g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', at('n', Int8Array, 3, true)); g.setAttribute('uv', at('uv', Uint16Array, 2, true)); g.setAttribute('cav', at('ao', Uint8Array, 1, true)); g.setAttribute('skinIndex', at('bi', Uint8Array, 4)); g.setAttribute('skinWeight', at('bw', Uint8Array, 4, true)); g.setIndex(at('i', Uint16Array, 1));
  const tex = async (k, full, colour, one) => { const blob = new Blob([by.subarray(m[k][0], m[k][0] + m[k][1])], {type: 'image/webp'}), im = await createImageBitmap(blob, {colorSpaceConversion: 'none', premultiplyAlpha: 'none', ...(small && full > 1024 ? {resizeWidth: full / 2, resizeQuality: 'high'} : {})}), t = new THREE.Texture(im); t.flipY = false; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; if (one) { t.format = THREE.RedFormat; t.unpackAlignment = 1 } if (colour) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true; return t };
  const [map, nm, rg] = await Promise.all([tex('c', 2048, true), tex('nm', 2048, false, true), tex('r', 1024)]), mat = new THREE.MeshStandardMaterial({map, roughness: 1, metalness: 0, side: THREE.DoubleSide});
  mat.customProgramCacheKey = () => 'ownbody'; mat.onBeforeCompile = sh => { Object.assign(sh.uniforms, {uNoise: U.uNoise, uT: U.uT, uNM: {value: nm}, uRG: {value: rg}, ...own});
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float cav; varying float vAO, vUp; varying vec3 vW; uniform vec4 uFeet[2]; uniform vec3 uRod[6];').replace('#include <project_vertex>', `float open = 0.;      // the skirt of the coat lies on the thighs and never lets them through
      if (uv.x < .6235 && uv.y > .5093 && uv.y < .9125 && position.y < .99) { float w = smoothstep(.99, .92, position.y); open = w * .66; float R = uv.y < .5194 ? ${SKIRT} - .010 : ${SKIRT}; vec3 q = transformed + modelMatrix[3].xyz; for (int i = 0; i < 6; i += 3) { vec3 a = uRod[i], s = uRod[i + 1] - a, d = q - a; d -= s * clamp(dot(d, s) / dot(s, s), 0., 1.); float l = length(d); if (l < R) { vec3 e = d / max(l, .001), F = normalize(cross(uRod[3] - uRod[0], s)), n = normalize(e + F * 1.6 * smoothstep(-.4, .3, dot(e, F))); float c = dot(d, n), k = (sqrt(max(c * c + R * R - l * l, 0.)) - c) * w; q += n * k; vNormal = normalize(vNormal + (viewMatrix * vec4(n, 0.)).xyz * k * 10.); } } transformed = q - modelMatrix[3].xyz; }
      #include <project_vertex>
      { vAO = max(cav, open); vec3 p = (modelMatrix * vec4(transformed, 1.)).xyz; vW = p; vec2 a = p.xz - uFeet[0].xy, b = p.xz - uFeet[1].xy; vUp = p.y - (dot(a, a) < dot(b, b) ? uFeet[0].z : uFeet[1].z); }`).replace('#include <shadowmap_vertex>', `worldPosition.xyz += vec3(${SUN.toArray().map(v => v.toFixed(4))}) * .9;\n#include <shadowmap_vertex>`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D uNM, uRG; varying float vAO, vUp; varying vec3 vW; uniform vec3 uRod[6], uTop[2]; vec3 gR; float gO; const vec3 SN = vec3(${SUN.toArray().map(v => v.toFixed(4))});
      float rod(vec3 a, vec3 b, float r) { vec3 s = b - a, o = vW - a; float e = dot(s, SN), k = clamp((dot(s, o) - e * dot(o, SN)) / max(dot(s, s) - e * e, 1e-4), 0., 1.), t = max(dot(s * k - o, SN), 0.), d = length(o + SN * t - s * k), w = .006 + t * .035; return smoothstep(r + w, r - w, d) * smoothstep(.05, .15, t); }`)
      .replace('#include <map_fragment>', '#include <map_fragment>\ngR = texture2D(uRG, vMapUv).rgb; gO = vAO * mix(.55, 1., gR.g); diffuseColor.rgb *= mix(.72, 1., gR.g);')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = clamp(gR.r, .2, 1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = gR.b;')
      .replace('#include <normal_fragment_maps>', `{ vec2 k = vec2(texture2D(uNM, vMapUv * vec2(1., .5)).r, texture2D(uNM, vMapUv * vec2(1., .5) + vec2(0., .5)).r) * 2. - 1.004; vec3 q0 = dFdx(-vViewPosition), q1 = dFdy(-vViewPosition); vec2 s0 = dFdx(vMapUv), s1 = dFdy(vMapUv); vec3 a = cross(q1, normal), b = cross(normal, q0), T = a * s0.x + b * s1.x, V = a * s0.y + b * s1.y; float d = max(dot(T, T), dot(V, V)); if (d > 0.) { d = inversesqrt(d); normal = normalize(T * d * k.x + V * d * k.y + normal * sqrt(max(1. - dot(k, k), .04))); } }`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        { float hole = smoothstep(-.16, .05, vUp); reflectedLight.indirectDiffuse *= gO * mix(.68, 1., hole); reflectedLight.indirectSpecular *= gO * gO * mix(.3, 1., hole); vec3 wn = (vec4(normal, 0.) * viewMatrix).xyz; reflectedLight.indirectDiffuse *= 1.3; reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(.34, .33, .37) * (.55 - .45 * wn.y) * gO;      // light thrown back by the snow all round
          float sunny = (1. - rod(uRod[0], uRod[1], .084)) * (1. - rod(uRod[1], uRod[2], .072)) * (1. - rod(uRod[3], uRod[4], .084)) * (1. - rod(uRod[4], uRod[5], .072)) * (1. - rod(uTop[0], uTop[1], .15)) * smoothstep(-.045, .015, vUp) * mix(.35, 1., smoothstep(.15, .6, gO)); reflectedLight.directDiffuse *= sunny; reflectedLight.directSpecular *= sunny; }`) };
  const mesh = new THREE.SkinnedMesh(g, mat); mesh.name = 'body'; mesh.receiveShadow = true; mesh.frustumCulled = false; mesh.bind(skel, new THREE.Matrix4()); o.add(mesh); r.mesh = mesh; r.rod = own.uRod.value;
}
