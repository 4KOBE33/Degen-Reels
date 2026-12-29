// Bonk Pack: everything drawn in code. Icons, the pack, the monsters and the rooms they live in.
const Art = (() => {
  const INK = '#1a0a12', TAU = Math.PI * 2;
  const COL = [['#ff2e4d', '#a80f2b'], ['#31b4ff', '#0f67c4'], ['#ffc928', '#d07f00'], ['#52dd4b', '#1c8f35'], ['#b565ff', '#6c29c9']];
  const oval = (c, x, y, a, b, r = 0) => { c.beginPath(); c.ellipse(x, y, a, b, r, 0, TAU); };
  const ink = (c, w, fill) => { c.fillStyle = fill; c.fill(); if (w) { c.lineWidth = w; c.strokeStyle = INK; c.lineJoin = c.lineCap = 'round'; c.stroke(); } };
  const line = (c, w, col = INK) => { c.lineWidth = w; c.strokeStyle = col; c.lineJoin = c.lineCap = 'round'; c.stroke(); };
  function eye(c, x, y, r, lx = 0, ly = 0, iris = '#1a0a12', veins = false) {
    oval(c, x, y, r, r); ink(c, r * 0.22, '#fffdf4');
    if (veins) { c.beginPath(); for (const a of [2.4, 3.3, 4.1, 0.6, 5.6]) { c.moveTo(x + Math.cos(a) * r * 0.9, y + Math.sin(a) * r * 0.9); c.lineTo(x + Math.cos(a + 0.16) * r * 0.6, y + Math.sin(a + 0.16) * r * 0.6); } line(c, r * 0.07, '#e0243f'); }
    oval(c, x + lx * r * 0.4, y + ly * r * 0.4, r * 0.48, r * 0.48); c.fillStyle = iris; c.fill();
    oval(c, x + lx * r * 0.4, y + ly * r * 0.4, r * 0.25, r * 0.25); c.fillStyle = INK; c.fill();
    oval(c, x + lx * r * 0.4 - r * 0.16, y + ly * r * 0.4 - r * 0.18, r * 0.12, r * 0.12); c.fillStyle = '#fff'; c.fill();
  }

  // ---------- the five icons, drawn in a box from -1 to 1 ----------
  const ICONS = [
    (c) => { // plump heart with a sleepy face
      c.beginPath(); c.moveTo(0, 0.88); c.bezierCurveTo(-1.35, 0.02, -0.92, -0.95, -0.3, -0.78); c.quadraticCurveTo(-0.08, -0.72, 0, -0.5); c.quadraticCurveTo(0.08, -0.72, 0.3, -0.78); c.bezierCurveTo(0.92, -0.95, 1.35, 0.02, 0, 0.88); ink(c, 0.12, COL[0][0]);
      oval(c, -0.46, -0.44, 0.2, 0.12, -0.6); c.fillStyle = '#ffffffc0'; c.fill();
      c.beginPath(); c.arc(-0.27, -0.04, 0.11, 0.2, Math.PI - 0.2); c.moveTo(0.38, 0); c.arc(0.27, -0.04, 0.11, 0.2, Math.PI - 0.2); c.moveTo(0.1, 0.2); c.arc(0, 0.18, 0.1, 0.2, Math.PI - 0.2); line(c, 0.08);
      oval(c, -0.45, 0.16, 0.1, 0.06); c.fillStyle = '#ff9fb0'; c.fill(); oval(c, 0.45, 0.16, 0.1, 0.06); c.fill();
    },
    (c) => { // big blue eye with a lid
      eye(c, 0, 0.02, 0.84, 0.1, 0.1, COL[1][0]);
      c.beginPath(); c.arc(0, 0.02, 0.84, Math.PI * 1.06, Math.PI * 1.94); c.quadraticCurveTo(0, -0.62, -0.82, -0.14); ink(c, 0.12, COL[1][0]);
      c.beginPath(); for (const x of [-0.5, 0, 0.5]) { c.moveTo(x * 0.95, -0.74 + Math.abs(x) * 0.36); c.lineTo(x * 1.3, -1 + Math.abs(x) * 0.42); } line(c, 0.11);
    },
    (c) => { // skull
      c.beginPath(); c.moveTo(-0.42, 0.42); c.bezierCurveTo(-1.05, 0.3, -0.98, -0.86, 0, -0.88); c.bezierCurveTo(0.98, -0.86, 1.05, 0.3, 0.42, 0.42); c.lineTo(0.38, 0.82); c.quadraticCurveTo(0, 0.95, -0.38, 0.82); c.closePath(); ink(c, 0.12, COL[2][0]);
      oval(c, -0.33, -0.06, 0.23, 0.27, 0.15); c.fillStyle = INK; c.fill(); oval(c, 0.33, -0.06, 0.23, 0.27, -0.15); c.fill();
      c.beginPath(); c.moveTo(0, 0.18); c.lineTo(-0.1, 0.38); c.lineTo(0.1, 0.38); c.closePath(); c.fill();
      c.beginPath(); for (const x of [-0.18, 0, 0.18]) { c.moveTo(x, 0.58); c.lineTo(x, 0.84); } line(c, 0.07);
      c.beginPath(); c.moveTo(0.2, -0.84); c.lineTo(0.3, -0.6); c.lineTo(0.18, -0.5); c.lineTo(0.3, -0.38); line(c, 0.07, COL[2][1]);
      oval(c, -0.42, -0.52, 0.2, 0.1, -0.6); c.fillStyle = '#ffffffb0'; c.fill();
    },
    (c) => { // potion flask
      c.beginPath(); c.moveTo(-0.24, -0.62); c.lineTo(-0.24, -0.2); c.bezierCurveTo(-1.05, 0.1, -0.9, 0.9, 0, 0.9); c.bezierCurveTo(0.9, 0.9, 1.05, 0.1, 0.24, -0.2); c.lineTo(0.24, -0.62); c.closePath(); ink(c, 0.12, '#d9ffe0');
      c.beginPath(); c.moveTo(-0.68, 0.18); c.quadraticCurveTo(-0.3, 0, 0, 0.16); c.quadraticCurveTo(0.35, 0.32, 0.68, 0.18); c.bezierCurveTo(0.85, 0.85, 0.3, 0.83, 0, 0.83); c.bezierCurveTo(-0.3, 0.83, -0.85, 0.85, -0.68, 0.18); c.fillStyle = COL[3][0]; c.fill();
      oval(c, -0.2, 0.46, 0.13, 0.15); c.fillStyle = INK; c.fill(); oval(c, 0.2, 0.46, 0.13, 0.15); c.fill();
      c.beginPath(); c.moveTo(-0.16, 0.7); c.lineTo(0.16, 0.7); line(c, 0.08);
      c.beginPath(); c.roundRect(-0.32, -0.94, 0.64, 0.34, 0.1); ink(c, 0.12, '#b5713a');
      oval(c, 0.05, -0.12, 0.09, 0.09); c.fillStyle = COL[3][0]; c.fill();
    },
    (c) => { // bat
      for (const s of [-1, 1]) { c.save(); c.scale(s, 1); c.beginPath(); c.moveTo(0.18, -0.12); c.quadraticCurveTo(0.45, -0.72, 0.98, -0.5); c.quadraticCurveTo(0.86, 0, 0.94, 0.42); c.quadraticCurveTo(0.72, 0.16, 0.58, 0.5); c.quadraticCurveTo(0.42, 0.24, 0.2, 0.46); c.closePath(); ink(c, 0.12, COL[4][1]); c.restore(); }
      c.beginPath(); c.moveTo(-0.4, -0.3); c.lineTo(-0.4, -0.86); c.lineTo(-0.1, -0.5); c.lineTo(0.1, -0.5); c.lineTo(0.4, -0.86); c.lineTo(0.4, -0.3); c.bezierCurveTo(0.62, 0.85, -0.62, 0.85, -0.4, -0.3); ink(c, 0.12, COL[4][0]);
      eye(c, -0.18, -0.12, 0.16); eye(c, 0.18, -0.12, 0.16);
      c.beginPath(); c.moveTo(-0.2, 0.18); c.lineTo(0.2, 0.18); c.lineTo(0.13, 0.38); c.lineTo(0.06, 0.18); c.lineTo(-0.06, 0.18); c.lineTo(-0.13, 0.38); c.closePath(); ink(c, 0.05, '#fff');
    },
  ];
  function special(c, s, t) {
    if (s === 'h' || s === 'v') { // a saw through the icon, pointing the way it cuts
      if (s === 'v') c.rotate(Math.PI / 2);
      for (const d of [-1, 1]) { c.beginPath(); c.moveTo(d * 0.62, -0.42); c.lineTo(d * 1.12, 0); c.lineTo(d * 0.62, 0.42); c.closePath(); ink(c, 0.12, '#fff'); }
      c.beginPath(); c.rect(-0.62, -0.13, 1.24, 0.26); ink(c, 0.09, '#fff');
    }
    if (s === 'b') { // lit fuse
      c.beginPath(); c.arc(0, 0, 1.02, 0, TAU); line(c, 0.24); c.setLineDash([0.34, 0.2]); c.lineDashOffset = -t * 0.9; line(c, 0.14, '#ff7a1a'); c.setLineDash([]);
    }
  }
  function maw(c, t) { // the match-five mouth: eats every icon of one kind
    c.save(); c.rotate(t * 0.5); c.beginPath(); for (let i = 0; i < 20; i++) { const a = i * TAU / 20, r = i % 2 ? 0.78 : 1.02; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); ink(c, 0.12, '#ff3e8a'); c.restore();
    oval(c, 0, 0, 0.62, 0.62); ink(c, 0.08, '#3a0418');
    c.save(); c.rotate(-t * 0.8); for (let i = 0; i < 9; i++) { c.rotate(TAU / 9); c.beginPath(); c.moveTo(0.6, -0.17); c.lineTo(0.24, 0); c.lineTo(0.6, 0.17); c.closePath(); c.fillStyle = '#fff'; c.fill(); } c.restore();
    COL.forEach((g, i) => { const a = i * TAU / 5 + t; oval(c, Math.cos(a) * 0.14, Math.sin(a) * 0.14, 0.07, 0.07); c.fillStyle = g[0]; c.fill(); });
  }
  // Icons are drawn once and stamped after that, so phones keep up.
  let cache = new Map();
  function icon(c, p, x, y, r, t = 0) {
    const live = p.c < 0 || p.s;
    if (!live) {
      const key = p.c + ':' + Math.round(r * 4); let m = cache.get(key);
      if (!m) { if (cache.size > 40) cache.clear(); const d = 3, w = Math.ceil(r * 2.5 * d); m = document.createElement('canvas'); m.width = m.height = w; const q = m.getContext('2d'); q.translate(w / 2, w / 2); q.scale(r * d, r * d); ICONS[p.c](q); cache.set(key, m); }
      c.drawImage(m, x - r * 1.25, y - r * 1.25, r * 2.5, r * 2.5); return;
    }
    c.save(); c.translate(x, y); c.scale(r, r);
    if (p.c < 0) maw(c, t); else { c.save(); c.scale(0.82, 0.82); ICONS[p.c](c); c.restore(); special(c, p.s, t); }
    c.restore();
  }

  // ---------- your pack ----------
  function pal(c, i, t = 0, mad = false) {
    const [a, b] = COL[i], br = Math.sin(t * 3 + i) * 0.03;
    c.save(); c.scale(1 + br, 1 - br);
    if (i === 4) for (const s of [-1, 1]) { c.save(); c.scale(s, 1); c.rotate(Math.sin(t * 6) * 0.12); c.beginPath(); c.moveTo(0.5, 0); c.quadraticCurveTo(0.85, -0.8, 1.2, -0.45); c.quadraticCurveTo(1, 0, 1.1, 0.4); c.quadraticCurveTo(0.85, 0.15, 0.55, 0.45); c.closePath(); ink(c, 0.09, b); c.restore(); }
    if (i === 0) for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 0.62, -0.4); c.quadraticCurveTo(s * 0.98, -0.7, s * 0.8, -1.02); c.quadraticCurveTo(s * 0.5, -0.9, s * 0.26, -0.66); c.closePath(); ink(c, 0.09, '#fff3d6'); }
    if (i === 4) for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 0.66, -0.3); c.lineTo(s * 0.66, -1.05); c.lineTo(s * 0.18, -0.62); c.closePath(); ink(c, 0.09, a); }
    c.beginPath();
    if (i === 3) { c.moveTo(-0.8, 0.8); c.bezierCurveTo(-1, -0.4, -0.5, -0.7, -0.1, -0.72); c.quadraticCurveTo(0.1, -1.1, 0.28, -0.7); c.bezierCurveTo(0.7, -0.6, 1, -0.2, 0.82, 0.8); c.quadraticCurveTo(0.62, 1.02, 0.42, 0.8); c.quadraticCurveTo(0.2, 1, 0, 0.82); c.quadraticCurveTo(-0.25, 1.02, -0.45, 0.8); c.quadraticCurveTo(-0.62, 1, -0.8, 0.8); }
    else if (i === 2) { c.moveTo(-0.46, 0.5); c.bezierCurveTo(-1.1, 0.35, -1, -0.86, 0, -0.88); c.bezierCurveTo(1, -0.86, 1.1, 0.35, 0.46, 0.5); c.lineTo(0.44, 0.9); c.lineTo(-0.44, 0.9); c.closePath(); }
    else c.ellipse(0, 0.08, 0.84, 0.8, 0, 0, TAU);
    ink(c, 0.1, a);
    const l = Math.sin(t * 0.9 + i * 2) * 0.6;
    if (i === 1) { eye(c, 0, -0.08, 0.54, l, 0, b); c.beginPath(); c.arc(0, 0.5, 0.2, 0.2, Math.PI - 0.2); line(c, 0.08); }
    else if (i === 2) { oval(c, -0.34, -0.08, 0.26, 0.28); c.fillStyle = INK; c.fill(); oval(c, 0.34, -0.08, 0.26, 0.28); c.fill(); for (const s of [-1, 1]) { oval(c, s * 0.34 + l * 0.08, -0.06, 0.09, 0.09); c.fillStyle = '#fff'; c.fill(); } c.beginPath(); for (const x of [-0.22, 0, 0.22]) { c.moveTo(x, 0.55); c.lineTo(x, 0.88); } line(c, 0.07); }
    else {
      eye(c, -0.29, -0.14, 0.24, l, 0); eye(c, 0.29, -0.14, 0.24, l, 0);
      if (i === 0 || mad) { c.beginPath(); c.moveTo(-0.58, -0.48); c.lineTo(-0.12, -0.3); c.moveTo(0.58, -0.48); c.lineTo(0.12, -0.3); line(c, 0.12); }
      c.beginPath(); c.moveTo(-0.46, 0.24); c.quadraticCurveTo(0, 0.4, 0.46, 0.24); c.quadraticCurveTo(0.36, 0.72, 0, 0.72); c.quadraticCurveTo(-0.36, 0.72, -0.46, 0.24); ink(c, 0.08, '#5a1530');
      for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 0.36, 0.28); c.lineTo(s * 0.24, i === 0 ? 0.62 : 0.5); c.lineTo(s * 0.12, 0.33); c.closePath(); c.fillStyle = '#fff'; c.fill(); }
    }
    c.restore();
  }

  // ---------- monsters: one per room, the third is the boss ----------
  const SKIN = [['#ff9ecb', '#d9639c'], ['#8ee06a', '#4da438'], ['#ffb05c', '#db7726'], ['#9db4ff', '#5f78dc'], ['#d6a3ff', '#9a5fd6']];
  const NAMES = [['Gurgle', 'Stitch', 'Big Momma Fuzz'], ['Lumpy', 'Mister Nub', 'The Landlord'], ['Drool', 'Pudge', 'King Wobble'], ['Wally', 'Sad Kevin', 'Aunt Fuzzle'], ['Bixby', 'Oink', 'The Big Yawn'],
    ['Fizz', 'Uncle Lint', 'Captain Snore'], ['Doodle', 'Bort', 'Duchess Grump'], ['Mumbles', 'Tofu', 'Sir Burpington'], ['Plop', 'Nancy', 'The Night Manager'], ['Squidge', 'Tiny Dave', 'Emperor Fluff']];
  const nameOf = (st, room) => NAMES[(st - 1) % NAMES.length][room];
  const dizzy = (c, x, y, r, t) => { oval(c, x, y, r, r); ink(c, r * 0.22, '#fffdf4'); c.beginPath(); for (let a = 0; a < 11; a += 0.4) c.lineTo(x + Math.cos(a + t * 5) * r * a / 14, y + Math.sin(a + t * 5) * r * a / 14); line(c, r * 0.15); };
  function star(c, x, y, r, col, w = 0.05, a0 = 0) { c.beginPath(); for (let i = 0; i < 10; i++) { const a = a0 + i * Math.PI / 5 - Math.PI / 2, q = i % 2 ? r * 0.5 : r; c.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); } c.closePath(); ink(c, w, col); }
  // life goes from 1 to 0. The more it's bonked, the woozier it gets.
  function monster(c, st, room, life, t, hurt) {
    const [a, b] = SKIN[(st + room * 2 + Math.floor((st - 1) / 5)) % 5], boss = room === 2, br = Math.sin(t * 2.4) * 0.03 + hurt * 0.16, kind = (st + room) % 3, woozy = life < 0.35;
    c.save(); c.scale(1 + br, 1 - br); if (hurt) c.rotate(Math.sin(t * 40) * hurt * 0.09); if (woozy) c.rotate(Math.sin(t * 2.2) * 0.08);
    for (const s of [-1, 1]) { // arms, paws and feet
      const y = woozy ? 0.45 : -0.36 + Math.sin(t * 3 + s) * 0.1;
      c.beginPath(); c.moveTo(s * 0.72, 0.1); c.quadraticCurveTo(s * 1.18, 0.14, s * 1.12, y); line(c, 0.36); line(c, 0.24, b);
      oval(c, s * 1.12, y - 0.06, 0.2, 0.19); ink(c, 0.07, b); oval(c, s * 1.12, y - 0.04, 0.09, 0.08); c.fillStyle = '#ffffff90'; c.fill();
      oval(c, s * 0.4, 0.96, 0.29, 0.16); ink(c, 0.08, b);
    }
    if (boss) for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 0.68, -0.5); c.quadraticCurveTo(s * 1.04, -0.78, s * 0.82, -1.14); c.quadraticCurveTo(s * 0.6, -0.96, s * 0.24, -0.84); c.closePath(); ink(c, 0.08, '#fff3d6'); }
    else { c.beginPath(); c.moveTo(0, -0.85); c.quadraticCurveTo(0.05 + br, -1.05, 0.12 + Math.sin(t * 3) * 0.05, -1.16); line(c, 0.09); oval(c, 0.12 + Math.sin(t * 3) * 0.05, -1.2, 0.11, 0.11); ink(c, 0.06, '#ffc928'); }
    c.beginPath();
    if (kind === 0) { c.moveTo(-0.8, 0.75); c.bezierCurveTo(-1.15, -0.2, -0.75, -0.95, 0, -0.95); c.bezierCurveTo(0.75, -0.95, 1.15, -0.2, 0.8, 0.75); c.quadraticCurveTo(0, 1.12, -0.8, 0.75); }
    else if (kind === 1) { c.moveTo(-0.95, 0.5); c.bezierCurveTo(-1, 0, -0.6, -0.1, -0.64, -0.5); c.bezierCurveTo(-0.64, -1.08, 0.64, -1.08, 0.64, -0.5); c.bezierCurveTo(0.6, -0.1, 1, 0, 0.95, 0.5); c.bezierCurveTo(0.9, 1.1, -0.9, 1.1, -0.95, 0.5); }
    else c.roundRect(-0.84, -0.88, 1.68, 1.8, 0.62);
    ink(c, 0.09, a); c.save(); c.clip();
    oval(c, 0.62, 0.45, 0.6, 1.1, 0.3); c.fillStyle = b + '55'; c.fill();
    oval(c, 0, 0.78, 0.52, 0.42); c.fillStyle = '#ffffff60'; c.fill();
    for (const [x, y, q] of [[-0.62, 0.42, 0.1], [-0.45, 0.62, 0.06], [0.62, -0.02, 0.08]]) { oval(c, x, y, q, q); c.fillStyle = b + '99'; c.fill(); }
    c.restore();
    if (life < 0.7) { c.save(); c.translate(0.42, -0.72); c.rotate(0.5); c.beginPath(); c.roundRect(-0.25, -0.085, 0.5, 0.17, 0.08); ink(c, 0.05, '#ffe0b8'); c.fillStyle = '#e8a868'; c.fillRect(-0.075, -0.06, 0.15, 0.12); c.restore(); }
    const look = Math.sin(t * 1.1) * 0.7, ey = kind === 1 ? -0.46 : -0.3;
    const eyes = (st + room) % 4 === 1 ? [[0, 0.38]] : (st + room) % 4 === 3 ? [[-0.4, 0.2], [0, 0.26], [0.4, 0.2]] : [[-0.3, 0.27], [0.3, 0.27]];
    eyes.forEach(([x, r]) => {
      if (woozy) dizzy(c, x, ey, r, t);
      else if (hurt > 0.35) { c.beginPath(); c.moveTo(x - r * 0.7, ey - r * 0.6); c.lineTo(x + r * 0.5, ey); c.lineTo(x - r * 0.7, ey + r * 0.6); line(c, 0.1); }
      else if (Math.sin(t * 0.9 + st) > 0.985) { c.beginPath(); c.moveTo(x - r, ey); c.lineTo(x + r, ey); line(c, 0.1); }
      else eye(c, x, ey, r, look, 0.3, b);
      if (boss && !woozy) { c.beginPath(); const d = x === 0 ? 0 : Math.sign(x); c.moveTo(x - r * 0.8, ey - r * (d < 0 ? 1.5 : 1.15)); c.lineTo(x + r * 0.8, ey - r * (d > 0 ? 1.5 : 1.15)); line(c, 0.11); }
    });
    for (const s of [-1, 1]) { oval(c, s * 0.58, ey + 0.38, 0.13, 0.08); c.fillStyle = '#ff5f86aa'; c.fill(); }
    const my = kind === 1 ? 0.1 : 0.2, w = boss ? 0.4 : 0.3;
    if (hurt > 0.35) { oval(c, 0, my + 0.14, 0.15, 0.18); ink(c, 0.07, '#6d1c3c'); }
    else if (woozy) { c.beginPath(); c.moveTo(-w, my + 0.1); for (let i = 1; i < 7; i++) c.lineTo(-w + i * w / 3, my + 0.1 + (i % 2 ? 0.08 : -0.03)); line(c, 0.08); }
    else { c.beginPath(); c.moveTo(-w, my); c.quadraticCurveTo(0, my + 0.1, w, my); c.quadraticCurveTo(w * 0.7, my + 0.36, 0, my + 0.36); c.quadraticCurveTo(-w * 0.7, my + 0.36, -w, my); ink(c, 0.07, '#6d1c3c'); oval(c, 0, my + 0.29, w * 0.42, 0.07); c.fillStyle = '#ff7d9e'; c.fill(); for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * w * 0.72, my + 0.03); c.lineTo(s * w * 0.52, my + 0.17); c.lineTo(s * w * 0.32, my + 0.05); c.closePath(); c.fillStyle = '#fff'; c.fill(); } }
    c.restore();
    if (woozy) for (let i = 0; i < 4; i++) { const q = t * 2.4 + i * Math.PI / 2; star(c, Math.cos(q) * 0.72, -1.06 + Math.sin(q) * 0.16, 0.14, '#ffc928', 0.05, q); }
  }
  // A spotted egg with feet, waiting to hatch; and what's inside.
  function egg(c, t) {
    c.save(); c.rotate(Math.sin(t * 3.4) * 0.09);
    for (const s of [-1, 1]) { oval(c, s * 0.3, 0.86, 0.22, 0.12); ink(c, 0.09, '#ffb02e'); }
    c.beginPath(); c.moveTo(0, -0.95); c.bezierCurveTo(0.62, -0.92, 1.2, 0.8, 0, 0.84); c.bezierCurveTo(-1.2, 0.8, -0.62, -0.92, 0, -0.95); ink(c, 0.12, '#fff7e2');
    [[-0.3, -0.42, 0.14, 0], [0.32, -0.3, 0.1, 1], [0.44, 0.4, 0.14, 3], [-0.46, 0.44, 0.12, 4]].forEach(([x, y, r, i]) => { oval(c, x, y, r, r); c.fillStyle = COL[i][0]; c.fill(); });
    c.beginPath(); c.roundRect(-0.36, -0.12, 0.72, 0.34, 0.17); c.fillStyle = INK; c.fill(); for (const s of [-1, 1]) { oval(c, s * 0.16 + Math.sin(t) * 0.04, 0.05, 0.08, 0.1); c.fillStyle = '#fff'; c.fill(); }
    c.restore();
  }
  function baby(c, t) { for (const s of [-1, 1]) { oval(c, s * 0.3, 0.72, 0.2, 0.1); ink(c, 0.09, '#ff9a2e'); c.save(); c.translate(s * 0.62, 0.1); c.rotate(s * Math.sin(t * 16) * 0.5); oval(c, s * 0.12, 0, 0.26, 0.14); ink(c, 0.09, '#ffd84a'); c.restore(); } oval(c, 0, 0.05, 0.64, 0.64); ink(c, 0.11, '#ffd84a'); eye(c, -0.22, -0.08, 0.17); eye(c, 0.22, -0.08, 0.17); c.beginPath(); c.moveTo(-0.12, 0.14); c.lineTo(0.12, 0.14); c.lineTo(0, 0.32); c.closePath(); ink(c, 0.07, '#ff9a2e'); }
  function frost(c, x, y, w) { c.save(); c.translate(x, y); c.beginPath(); c.roundRect(-w / 2, -w / 2, w, w, w * 0.18); c.fillStyle = '#9be8ff4d'; c.fill(); c.strokeStyle = '#d8f7ff'; c.lineWidth = w * 0.06; c.stroke(); c.beginPath(); c.moveTo(-w * 0.34, -w * 0.12); c.lineTo(-w * 0.12, -w * 0.34); c.moveTo(-w * 0.34, w * 0.08); c.lineTo(-w * 0.2, -w * 0.06); c.moveTo(w * 0.3, w * 0.1); c.lineTo(w * 0.12, w * 0.3); c.strokeStyle = '#ffffffd0'; c.lineWidth = w * 0.055; c.lineCap = 'round'; c.stroke(); c.restore(); }
  function chain(c, x, y, w) { // links around the edge, so you can still see what's inside
    c.save(); c.translate(x, y); c.scale(w / 2, w / 2);
    for (let i = 0; i < 12; i++) { const a = i * TAU / 12 + 0.26; c.save(); c.translate(Math.cos(a) * 0.86, Math.sin(a) * 0.86); c.rotate(a + Math.PI / 2); c.beginPath(); c.ellipse(0, 0, 0.24, i % 2 ? 0.07 : 0.13, 0, 0, TAU); line(c, 0.19); line(c, 0.09, '#d5dcec'); c.restore(); }
    c.translate(0.62, 0.62); c.beginPath(); c.arc(0, -0.1, 0.16, Math.PI, 0); line(c, 0.2); line(c, 0.08, '#d5dcec'); c.beginPath(); c.roundRect(-0.27, -0.1, 0.54, 0.42, 0.1); ink(c, 0.1, '#ffc928'); oval(c, 0, 0.1, 0.07, 0.07); c.fillStyle = INK; c.fill(); c.restore();
  }
  function goo(c, x, y, w, t) { // a wobbly puddle with a face, sitting behind the icon
    const q = Math.sin(t * 2.4 + x) * w * 0.03; c.save(); c.translate(x, y); c.beginPath(); c.moveTo(-w * 0.5, w * 0.1);
    c.bezierCurveTo(-w * 0.56, -w * 0.52 + q, -w * 0.2, -w * 0.56, 0, -w * 0.46 + q); c.bezierCurveTo(w * 0.26, -w * 0.58, w * 0.58, -w * 0.4 - q, w * 0.49, w * 0.08); c.bezierCurveTo(w * 0.56, w * 0.5, w * 0.24, w * 0.52 + q, 0, w * 0.47); c.bezierCurveTo(-w * 0.3, w * 0.55, -w * 0.54, w * 0.46 - q, -w * 0.5, w * 0.1);
    c.fillStyle = '#c8f03c'; c.fill(); c.lineWidth = w * 0.06; c.strokeStyle = '#7fae12'; c.stroke(); for (const s of [-1, 1]) { oval(c, s * w * 0.33, -w * 0.36, w * 0.055, w * 0.07); c.fillStyle = INK; c.fill(); } c.restore();
  }
  function cookie(c) { oval(c, 0, 0, 0.9, 0.86); ink(c, 0.14, '#e0a052'); [[-0.35, -0.3], [0.3, -0.38], [0.42, 0.25], [-0.1, 0.2], [-0.45, 0.35]].forEach(([x, y]) => { oval(c, x, y, 0.15, 0.13); c.fillStyle = '#5c2c12'; c.fill(); }); }
  // Small pictures for the mission chips.
  function badge(c, q) {
    if (q.t === 'collect') ICONS[q.c](c);
    if (q.t === 'eggs') egg(c, 0);
    if (q.t === 'ice') { c.save(); c.rotate(0.12); c.beginPath(); c.roundRect(-0.8, -0.8, 1.6, 1.6, 0.3); ink(c, 0.12, '#8fe3ff'); c.beginPath(); c.moveTo(-0.5, 0); c.lineTo(0, -0.5); c.moveTo(-0.45, 0.4); c.lineTo(-0.1, 0.05); line(c, 0.14, '#fff'); c.restore(); }
    if (q.t === 'chains') chain(c, 0, 0, 1.8);
    if (q.t === 'goo') goo(c, 0, 0, 1.8, 0);
    if (q.t === 'make') { c.scale(0.8, 0.8); ICONS[2](c); special(c, 'h', 0); }
  }

  // ---------- rooms ----------
  const ROOMS = [
    { name: 'Lantern Cave', wall: '#ffbe4d', far: '#f59f2a', floor: '#b5561c', page: '#7a2f5e' },
    { name: 'Sleepy Street', wall: '#56dcc4', far: '#37bda6', floor: '#177a78', page: '#12506b' },
    { name: 'Bubblegum Fair', wall: '#ff9fc4', far: '#f77dab', floor: '#b03a78', page: '#52308f' },
    { name: 'Moon Camp', wall: '#6f86ff', far: '#546be6', floor: '#2f3a9c', page: '#252b6b' },
    { name: 'Monster Castle', wall: '#ff9668', far: '#ee7344', floor: '#97353f', page: '#6b2443' },
  ];
  const world = (st) => Math.floor((st - 1) / 5);
  function scene(c, w, h, st, room, bonus) {
    const R = bonus ? { wall: '#7d5bff', far: '#6341e6', floor: '#2a1470' } : ROOMS[world(st)], fy = h * 0.8, k = bonus ? 9 : world(st);
    c.fillStyle = R.wall; c.fillRect(0, 0, w, h); c.fillStyle = R.far; c.strokeStyle = R.far; c.lineCap = 'round';
    const off = room * w * 0.17;
    if (k === 0) for (let x = -off; x < w + 90; x += 92) { c.lineWidth = 5; c.beginPath(); c.moveTo(x, 0); c.lineTo(x, h * 0.2); c.arc(x + 9, h * 0.2, 9, Math.PI, 0.6, true); c.stroke(); c.beginPath(); c.moveTo(x + 2, h * 0.24); c.bezierCurveTo(x - 26, h * 0.36, x - 24, h * 0.62, x + 6, h * 0.62); c.bezierCurveTo(x + 36, h * 0.62, x + 32, h * 0.36, x + 8, h * 0.24); c.fill(); c.strokeStyle = R.wall; c.lineWidth = 4; for (const q of [0.38, 0.45, 0.52]) { c.beginPath(); c.moveTo(x - 9, h * q); c.lineTo(x + 20, h * q); c.stroke(); } c.strokeStyle = R.far; }
    if (k === 1) for (let x = -off - 20, i = 0; x < w + 60; x += 62, i++) { const q = h * (0.28 + ((i * 37) % 5) * 0.08); c.fillStyle = R.far; c.fillRect(x, q, 54, h); c.fillStyle = R.wall; for (let y = q + 10; y < fy - 14; y += 18) for (const d of [9, 31]) if ((i * 7 + y) % 3 > 0.8) c.fillRect(x + d, y, 13, 9); c.fillStyle = R.far; oval(c, x + 27, q, 27, 9); c.fill(); }
    if (k === 2) { for (let i = 0; i < 5; i++) { c.lineWidth = h * 0.055; c.beginPath(); c.ellipse(w / 2, h * 0.62, w * (0.2 + i * 0.13), h * (0.26 + i * 0.16), 0, Math.PI, 0); c.stroke(); } for (let x = -off + 14; x < w + 30; x += 46) { c.beginPath(); c.moveTo(x - 20, 0); c.lineTo(x, h * 0.17); c.lineTo(x + 20, 0); c.fillStyle = '#fff3d6'; c.fill(); } }
    if (k === 9) for (let i = 0; i < 26; i++) { oval(c, (i * 97) % w, (i * 53) % fy, 6 + (i % 4) * 5, 6 + (i % 4) * 5); c.fillStyle = i % 5 ? R.far : '#ffd23f'; c.fill(); }
    if (k === 3) { // a big moon over some tents
      for (let i = 0; i < 18; i++) star(c, (i * 83 + 20) % w, (i * 47 + 8) % (fy * 0.7), 3 + (i % 3) * 2, '#fff3b0', 0);
      oval(c, w * 0.8 - off * 0.3, h * 0.3, h * 0.19, h * 0.19); c.fillStyle = '#fff3b0'; c.fill(); c.fillStyle = '#ecd98a'; for (const [x, y, q] of [[-0.06, -0.05, 0.045], [0.07, 0.02, 0.03], [-0.02, 0.09, 0.035]]) { oval(c, w * 0.8 - off * 0.3 + h * x, h * 0.3 + h * y, h * q, h * q); c.fill(); }
      for (let x = -off - 10, i = 0; x < w + 60; x += 118, i++) { c.fillStyle = R.far; c.beginPath(); c.moveTo(x, fy + 4); c.lineTo(x + 46, h * (0.42 + (i % 2) * 0.07)); c.lineTo(x + 92, fy + 4); c.fill(); c.fillStyle = '#ffd86b'; c.beginPath(); c.moveTo(x + 34, fy + 4); c.lineTo(x + 46, h * 0.6); c.lineTo(x + 58, fy + 4); c.fill(); }
    }
    if (k === 4) for (let x = -off - 16, i = 0; x < w + 60; x += 84, i++) { // towers and flags
      const y = h * (0.36 + ((i * 3) % 4) * 0.07); c.fillStyle = R.far; c.fillRect(x - 20, h * 0.6, 100, h); c.fillRect(x, y, 48, h);
      for (let q = 0; q < 3; q++) c.fillRect(x - 5 + q * 22, y - 11, 14, 14);
      c.fillRect(x + 22, y - 44, 4, 40); c.fillStyle = COL[(i + 1) % 5][0]; c.beginPath(); c.moveTo(x + 26, y - 44); c.lineTo(x + 50, y - 36); c.lineTo(x + 26, y - 27); c.fill();
      c.fillStyle = '#ffe08a'; c.beginPath(); c.roundRect(x + 16, y + 16, 16, 24, [8, 8, 0, 0]); c.fill();
    }
    c.fillStyle = R.floor; c.beginPath(); c.moveTo(0, fy); for (let x = 0; x <= w; x += w / 8) c.quadraticCurveTo(x + w / 16, fy - 7, x + w / 8, fy); c.lineTo(w, h); c.lineTo(0, h); c.fill();
  }
  return { COL, INK, ROOMS, world, icon, pal, monster, nameOf, scene, star, egg, baby, frost, chain, goo, cookie, badge, oval, ink, eye, clear: () => { cache = new Map(); } };
})();
