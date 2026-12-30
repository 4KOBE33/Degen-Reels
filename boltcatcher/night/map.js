// The small round map: you in the middle, up is the way you face. Lamps, places, rocks, and where the round's task is.
const TAU = Math.PI * 2;
export function makeMap({me, posts, places, LAND, wallX, U}) {
  const el = document.querySelector('#map'), g = el.getContext('2d'), D = 2, S = 132, C = S / 2, R = 53, FAR = 62, K = R / FAR; let last = -9;
  const back = Object.assign(document.createElement('canvas'), {width: S * D, height: S * D}); { const q = back.getContext('2d'); q.scale(D, D); let m = q.createLinearGradient(0, 0, S, S); m.addColorStop(0, '#5d6064'); m.addColorStop(.45, '#24272b'); m.addColorStop(1, '#0c0e11'); q.fillStyle = m; q.beginPath(); q.arc(C, C, 63, 0, TAU); q.fill();
    m = q.createLinearGradient(20, 10, S - 20, S - 10); m.addColorStop(0, '#d9a860'); m.addColorStop(.35, '#7a5326'); m.addColorStop(.6, '#b3803f'); m.addColorStop(1, '#3a2510'); q.strokeStyle = m; q.lineWidth = 3; q.beginPath(); q.arc(C, C, R + 2.5, 0, TAU); q.stroke(); q.lineWidth = 1.2; q.beginPath(); q.arc(C, C, 62, 0, TAU); q.stroke(); m = q.createRadialGradient(C, C, 4, C, C, R); m.addColorStop(0, '#182332'); m.addColorStop(1, '#090d14'); q.fillStyle = m; q.beginPath(); q.arc(C, C, R, 0, TAU); q.fill() }
  /** Redrawn twenty times a second at most. */
  return {draw(at, lamp, low) { const t = U.uT.value; if (t - last < .05 && t > last) return; last = t;
    const c = Math.cos(me.yaw), s = Math.sin(me.yaw), to = (x, z) => { const u = x - me.p.x, v = z - me.p.z; return [(u * c - v * s) * K, (u * s + v * c) * K] }, dot = (x, z, r, col, keep) => { let [a, b] = to(x, z); const l = Math.hypot(a, b); if (l > R - 4) { if (!keep) return; a *= (R - 5) / l; b *= (R - 5) / l } g.fillStyle = col; g.beginPath(); g.arc(a, b, r, 0, TAU); g.fill() };
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, el.width, el.height); g.drawImage(back, 0, 0); g.setTransform(D, 0, 0, D, C * D, C * D); g.save(); g.beginPath(); g.arc(0, 0, R, 0, TAU); g.clip();
    // the edge of the ground, and the cliff
    g.strokeStyle = '#5a6c86'; g.lineWidth = 1.4; g.beginPath(); let p = to(LAND.x0, LAND.z0); g.moveTo(...p); g.lineTo(...to(LAND.x0, LAND.z1)); for (let z = LAND.z1; z >= LAND.z0; z -= 8) g.lineTo(...to(wallX(z), z)); g.lineTo(...to(LAND.x0, LAND.z0)); g.stroke();
    for (const r of places.rocks) dot(r[0], r[1], Math.max(1.1, r[2] * K * 1.1), '#3d4a5e'); g.lineWidth = 1.2; g.strokeStyle = '#7e8da3'; for (const o of places) { const [a, b] = to(o.x, o.z); if (Math.hypot(a, b) < R + 8) { g.save(); g.translate(a, b); g.rotate(me.yaw + .78); g.strokeRect(-4.2, -4.2, 8.4, 8.4); if (places.lit?.has(o)) { g.fillStyle = '#ffb35c'; g.fillRect(-2.6, -2.6, 5.2, 5.2) } g.restore() } }
    for (const q of posts) { const best = q === lamp, k = best && low ? 1 + .45 * Math.sin(t * 9) : 1; dot(q.x, q.z, 5.5 * k, '#ffb35c33', best); dot(q.x, q.z, 2.4, '#ffb35c', best) }
    if (at) { let [a, b] = to(...at); const l = Math.hypot(a, b), far = l > R - 7; if (far) { a *= (R - 8) / l; b *= (R - 8) / l } g.save(); g.translate(a, b); g.rotate(Math.PI / 4); g.fillStyle = '#8dff5c'; g.strokeStyle = '#06100a'; g.lineWidth = 1.4; const k = 3.8 + .8 * Math.sin(t * 4); g.beginPath(); g.rect(-k, -k, k * 2, k * 2); g.fill(); g.stroke(); g.restore() }
    g.restore(); g.fillStyle = '#f3f1ee'; g.beginPath(); g.moveTo(0, -6.5); g.lineTo(4.4, 5); g.lineTo(0, 2.6); g.lineTo(-4.4, 5); g.closePath(); g.fill();
    { const x = Math.sin(me.yaw), y = -Math.cos(me.yaw); g.fillStyle = '#ffb35c'; g.beginPath(); g.arc(x * (R + 6), y * (R + 6), 2, 0, TAU); g.fill() } }};
}
