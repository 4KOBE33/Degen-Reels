// Bonk Pack: the rules, with no drawing. Turns are generators so the page can animate each step
// and the test bots can run flat out.
const Bonk = (() => {
  const N = 7, STAGES = 25, ROOMS = 3;
  // Difficulty knobs, tuned with bots.
  const T = { hp: 70, grow: 1.08, room: [0.75, 1, 1.45], first: 12, more: 9, extra: 0 };
  const EGG = -2; // rides along until it reaches the floor; never matches, never bursts
  const xy = (k) => [k % N, Math.floor(k / N)], at = (x, y) => y * N + x, on = (x, y) => x >= 0 && y >= 0 && x < N && y < N;
  const rnd = (n) => Math.floor(Math.random() * n);
  const power = (lv) => 1 + 0.25 * (lv - 1);
  const kinds = (S) => (S.bonus || S.stage <= 2 ? 4 : 5);
  const roomHp = (stage, room) => Math.round(T.hp * T.grow ** (stage - 1) * T.room[room] * (stage <= 2 ? 1.25 : 1));
  // Every room has a monster to bonk and one or two missions to finish while you do it. They're fixed
  // per stage, so trying again is the same puzzle.
  // Worlds 4 and 5 bring in chains and goo.
  const KINDS = ['collect', 'ice', 'eggs', 'make'], LATE = ['chains', 'ice', 'goo', 'make', 'eggs', 'collect'];
  function missions(stage, room) {
    const late = stage > 15, list = late ? LATE : KINDS, w = late ? 8 + (stage - 15) * 0.6 + room : stage + room, two = stage > 3 && (room === 2 || (stage > 8 && room === 1));
    return Array.from({ length: two ? 2 : 1 }, (_, i) => {
      const t = list[(stage - 1 + room + i * (late ? 3 : 2) + (late ? 3 : 0)) % list.length], h = i ? 0.6 : 1;
      if (t === 'collect') return { t, c: (stage * 2 + room) % (stage <= 2 ? 4 : 5), n: Math.round((10 + w * 0.8 + T.extra) * h), got: 0 };
      if (t === 'ice') return { t, n: Math.round((7 + w * 0.7 + T.extra) * h), got: 0 };
      if (t === 'eggs') return { t, n: Math.max(1, Math.round((w < 6 ? 1 : w < 12 ? 2 : 3) * h)), got: 0 };
      if (t === 'chains') return { t, n: Math.round((4 + w * 0.35) * h), got: 0 };
      if (t === 'goo') return { t, n: i ? 3 : 5, got: 0 };
      return { t, n: Math.max(1, Math.round((2 + w / 6) * h)), got: 0 };
    });
  }
  function setRoom(S) {
    S.hp = S.max = roomHp(S.stage, S.room); S.tasks = missions(S.stage, S.room); S.ice = []; S.goo = []; S.g.forEach((p) => { delete p.l; });
    const ice = S.tasks.find((q) => q.t === 'ice'), eggs = S.tasks.find((q) => q.t === 'eggs');
    // Ice sits in a neat patch in the middle of the board.
    if (ice) S.ice = Array.from({ length: N * N }, (_, k) => k).sort((a, b) => far(a) - far(b)).slice(0, ice.n);
    if (eggs) putEggs(S, eggs.n);
    const chains = S.tasks.find((q) => q.t === 'chains'), goo = S.tasks.find((q) => q.t === 'goo');
    if (chains) chains.n -= lock(S, chains.n);
    if (!moves(S).length) deal(S); // an egg can land on the last possible swap
    if (goo) S.goo = [at(0, N - 1), at(N - 1, N - 1), at(1, N - 1), at(N - 2, N - 1), at(0, N - 2)].slice(0, goo.n);
  }
  // Chained icons can't be swapped, but matching them breaks them free.
  function lock(S, n) {
    const free = S.g.map((p, k) => k).filter((k) => S.g[k].c >= 0 && !S.g[k].s && k >= N).sort(() => Math.random() - 0.5);
    for (const k of free) { if (!n) break; S.g[k].l = 1; if (moves(S).length > 3) n--; else delete S.g[k].l; }
    return n; // how many wouldn't fit
  }
  const far = (k) => Math.hypot(k % N - 3, Math.floor(k / N) - 3) + ((k * 7) % 5) * 0.01;
  function putEggs(S, n) { [3, 1, 5].slice(0, n).forEach((x) => { S.g[at(x, 1)] = gem(S, EGG); }); }
  const eggsLeft = (S) => { const e = !S.bonus && S.tasks && S.tasks.find((q) => q.t === 'eggs'); return e ? e.n - e.got : 0; };
  const score = (S, t, n) => { const q = !S.bonus && S.tasks.find(t); if (q && q.got < q.n) q.got = Math.min(q.n, q.got + n); };
  const done = (S) => S.hp <= 0 && S.tasks.every((q) => q.got >= q.n);
  const gem = (S, c = rnd(kinds(S)), s = 0) => ({ id: S.uid++, c, s });

  function deal(S) {
    do {
      S.g = [];
      for (let k = 0; k < N * N; k++) {
        const [x, y] = xy(k); let p;
        do p = gem(S); while ((x > 1 && S.g[k - 1].c === p.c && S.g[k - 2].c === p.c) || (y > 1 && S.g[k - N].c === p.c && S.g[k - 2 * N].c === p.c));
        S.g.push(p);
      }
      if (eggsLeft(S)) putEggs(S, eggsLeft(S));
      const ch = !S.bonus && S.tasks && S.tasks.find((q) => q.t === 'chains'); if (ch && ch.got < ch.n) ch.n -= lock(S, ch.n - ch.got);
    } while (!moves(S).length);
  }
  function fresh(stage, lv) {
    const S = { stage, room: 0, lv: [...lv], charge: [0, 0, 0, 0, 0], left: T.first, uid: 1, bonus: null, trap: null, loot: 0, helped: false, end: null };
    deal(S); setRoom(S);
    return S;
  }

  // Lines of three or more, joined up where they cross.
  function matches(g) {
    const runs = [];
    for (const [dx, dy] of [[1, 0], [0, 1]]) for (let k = 0; k < N * N; k++) {
      const [x, y] = xy(k), c = g[k] ? g[k].c : -1;
      if (c < 0 || (on(x - dx, y - dy) && g[at(x - dx, y - dy)] && g[at(x - dx, y - dy)].c === c)) continue;
      const run = [k];
      for (let i = 1; on(x + dx * i, y + dy * i) && g[at(x + dx * i, y + dy * i)] && g[at(x + dx * i, y + dy * i)].c === c; i++) run.push(at(x + dx * i, y + dy * i));
      if (run.length > 2) runs.push({ c, cells: run, h: dx, v: dy, len: run.length });
    }
    const out = [];
    for (const r of runs) {
      const hit = out.filter((o) => o.c === r.c && o.cells.some((k) => r.cells.includes(k)));
      hit.forEach((o) => { out.splice(out.indexOf(o), 1); r.cells = [...new Set([...r.cells, ...o.cells])]; r.h |= o.h; r.v |= o.v; r.len = Math.max(r.len, o.len); });
      out.push(r);
    }
    return out;
  }
  const swapped = (g, a, b) => { const q = g.slice(); [q[a], q[b]] = [q[b], q[a]]; return q; };
  // Every swap that does something, with how many gems it takes.
  function moves(S) {
    const out = [];
    for (let k = 0; k < N * N; k++) for (const b of [k % N < N - 1 ? k + 1 : -1, k + N < N * N ? k + N : -1]) {
      if (b < 0 || S.g[k].l || S.g[b].l) continue;
      const hot = (S.g[k].s ? 8 : 0) + (S.g[b].s ? 8 : 0);
      const n = matches(swapped(S.g, k, b)).reduce((t, m) => t + m.cells.length + (m.len > 3 || (m.h && m.v) ? 3 : 0), 0);
      if (hot || n) out.push({ a: k, b, n: n + hot });
    }
    return out;
  }

  function reach(S, k, s, c) {
    const [x, y] = xy(k), out = [];
    const box = (r) => { for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) if (on(x + i, y + j)) out.push(at(x + i, y + j)); };
    const lines = (h, v, w) => { for (let i = 0; i < N; i++) for (let d = -w; d <= w; d++) { if (h && on(i, y + d)) out.push(at(i, y + d)); if (v && on(x + d, i)) out.push(at(x + d, i)); } };
    if (s === 'h') lines(1, 0, 0); if (s === 'v') lines(0, 1, 0); if (s === 'b') box(1);
    if (s === 'cross') lines(1, 1, 0); if (s === 'fat') lines(1, 1, 1); if (s === 'big') box(2);
    if (s === 'all') for (let i = 0; i < N * N; i++) out.push(i);
    if (s === 'e') {
      if (c === undefined || c < 0) { const n = [0, 0, 0, 0, 0]; S.g.forEach((p) => { if (p && p.c >= 0) n[p.c]++; }); c = n.indexOf(Math.max(...n)); }
      S.g.forEach((p, i) => { if (p && p.c === c) out.push(i); }); out.push(k);
    }
    return out;
  }
  // Clear these cells, setting off any specials caught in it.
  function* clear(S, cells, fired, made, chain) {
    const gone = new Set(cells.filter((k) => S.g[k] && S.g[k].c !== EGG)), todo = [...gone], used = new Set(fired.map((f) => f.k));
    while (todo.length) {
      const k = todo.pop(), p = S.g[k];
      if (!p || !p.s || used.has(k)) continue;
      used.add(k); fired.push({ k, s: p.s });
      for (const q of reach(S, k, p.s)) if (!gone.has(q) && S.g[q] && S.g[q].c !== EGG) { gone.add(q); todo.push(q); }
    }
    const popped = [...gone].filter((k) => S.g[k]).map((k) => ({ k, p: S.g[k] }));
    let dmg = 0;
    for (const { p } of popped) { dmg += p.c < 0 ? 2 : power(S.lv[p.c]); if (p.c >= 0 && !S.bonus) S.charge[p.c] = Math.min(CHARGE, S.charge[p.c] + 1); }
    dmg = Math.round(dmg * (1 + 0.25 * (chain - 1)));
    gone.forEach((k) => { S.g[k] = null; });
    made.forEach((m) => { S.g[m.k] = gem(S, m.c, m.s); });
    if (S.bonus) { S.loot = Math.min(LOOT, S.loot + popped.length); dmg = 0; } else S.hp = Math.max(0, S.hp - dmg);
    // The trapdoor cracks a little each time something pops on or beside it.
    let crack = false;
    if (S.trap && !S.bonus && S.trap.hits < 3) {
      const [tx, ty] = xy(S.trap.k);
      if (popped.some(({ k }) => { const [x, y] = xy(k); return Math.abs(x - tx) + Math.abs(y - ty) < 2; })) { S.trap.hits++; crack = true; }
    }
    const thawed = S.bonus ? [] : S.ice.filter((k) => gone.has(k));
    if (thawed.length) { S.ice = S.ice.filter((k) => !gone.has(k)); score(S, (q) => q.t === 'ice', thawed.length); }
    popped.forEach(({ p }) => score(S, (q) => q.t === 'collect' && q.c === p.c, 1));
    if (!S.bonus) {
      score(S, (q) => q.t === 'chains', popped.filter(({ p }) => p.l).length);
      const mopped = S.goo.filter((k) => gone.has(k)); if (mopped.length) { S.goo = S.goo.filter((k) => !gone.has(k)); S.mopped = true; score(S, (q) => q.t === 'goo', mopped.length); }
    }
    if (made.length) score(S, (q) => q.t === 'make', made.length);
    yield { t: 'pop', popped, fired, made, chain, dmg, crack, thawed };
    yield* drop(S);
  }
  // Fill the gaps from the top, then hatch any egg that made it to the floor.
  function* drop(S) {
    const born = [];
    for (let x = 0; x < N; x++) {
      const col = []; for (let y = N - 1; y >= 0; y--) if (S.g[at(x, y)]) col.push(S.g[at(x, y)]);
      for (let i = 0; i < N; i++) { if (!col[i]) { col[i] = gem(S); born.push({ id: col[i].id, x, up: N - i }); } S.g[at(x, N - 1 - i)] = col[i]; }
    }
    yield { t: 'fall', born };
    const home = []; if (!S.bonus) for (let x = 0; x < N; x++) if (S.g[at(x, N - 1)].c === EGG) home.push(at(x, N - 1));
    if (home.length) { const out = home.map((k) => ({ k, p: S.g[k] })); home.forEach((k) => { S.g[k] = null; }); score(S, (q) => q.t === 'eggs', home.length); yield { t: 'hatch', out }; yield* drop(S); }
  }
  function* cascade(S, chain, moved = []) {
    for (;;) {
      const ms = matches(S.g);
      if (!ms.length) break;
      chain++;
      const made = [], cells = [];
      for (const m of ms) {
        cells.push(...m.cells);
        const s = m.len > 4 ? 'e' : m.h && m.v ? 'b' : m.len === 4 ? (m.h ? 'v' : 'h') : 0;
        if (s) { const spot = moved.find((k) => m.cells.includes(k)); made.push({ k: spot === undefined ? m.cells[Math.floor(m.cells.length / 2)] : spot, c: s === 'e' ? -1 : m.c, s }); }
      }
      yield* clear(S, cells, [], made, chain); moved = [];
    }
    yield* finish(S);
  }
  // Goo creeps into one more square on any turn that doesn't clean some up.
  function* creep(S) {
    if (S.bonus || !S.goo.length || S.mopped) { S.mopped = false; return; }
    const next = S.goo.flatMap((k) => { const [x, y] = xy(k); return [[x + 1, y], [x - 1, y], [x, y - 1], [x, y + 1]].filter(([u, v]) => on(u, v)).map(([u, v]) => at(u, v)); }).filter((k) => !S.goo.includes(k));
    if (!next.length || S.goo.length > 13) return;
    const k = next[rnd(next.length)]; S.goo.push(k); S.tasks.find((q) => q.t === 'goo').n++;
    yield { t: 'creep', k };
  }
  function* finish(S) {
    if (S.turn) { S.turn = false; if (!done(S)) yield* creep(S); }
    if (S.bonus) {
      if (S.bonus.left <= 0) { S.g = S.bonus.g; S.bonus = null; S.trap = null; yield { t: 'up' }; }
    } else if (done(S)) {
      if (S.room === ROOMS - 1) { S.end = 'win'; yield { t: 'dead', last: true }; return; }
      yield { t: 'dead' };
      S.room++; S.left += T.more; setRoom(S);
      S.trap = S.room === 1 ? { k: at(2 + rnd(3), 2 + rnd(3)), hits: 0 } : null;
      yield { t: 'room' };
    } else if (S.trap && S.trap.hits >= 3) {
      S.bonus = { g: S.g, left: 4 }; deal(S); yield { t: 'down' };
    } else if (S.left <= 0) { S.end = 'lose'; yield { t: 'lose' }; return; }
    if (!moves(S).length) { deal(S); yield { t: 'shuffle' }; }
  }
  const spend = (S) => { if (S.bonus) S.bonus.left--; else { S.left--; S.turn = true; S.mopped = false; } };

  function* swap(S, a, b) {
    if (S.g[a].l || S.g[b].l) { yield { t: 'stuck', k: S.g[a].l ? a : b }; return; }
    S.g = swapped(S.g, a, b);
    yield { t: 'swap', a, b };
    const p = S.g[b], q = S.g[a]; // p is the one you dragged, now at b
    if (!p.s && !q.s) {
      if (!matches(S.g).length) { S.g = swapped(S.g, a, b); yield { t: 'nope', a, b }; return; }
      spend(S); yield* cascade(S, 0, [b, a]); return;
    }
    spend(S);
    const cells = [a, b], fired = [];
    const fire = (k, s, c) => { fired.push({ k, s }); cells.push(...reach(S, k, s, c)); };
    if (p.s && q.s) {
      if (p.s === 'e' && q.s === 'e') fire(b, 'all');
      else if (p.s === 'e' || q.s === 'e') {
        const o = p.s === 'e' ? q : p; fired.push({ k: a, s: 'e' }, { k: b, s: 'e' });
        S.g.forEach((r, k) => { if (r.c === o.c) fire(k, o.s === 'b' ? 'b' : Math.random() < 0.5 ? 'h' : 'v'); });
      } else fire(b, p.s === 'b' && q.s === 'b' ? 'big' : p.s === 'b' || q.s === 'b' ? 'fat' : 'cross');
      fired.push({ k: a, s: 0 });
    } else {
      const k = p.s ? b : a; fire(k, S.g[k].s, S.g[k === a ? b : a].c);
      matches(S.g).forEach((m) => cells.push(...m.cells));
    }
    yield* clear(S, cells, fired, [], 1); yield* cascade(S, 1);
  }
  // Tapping a special sets it off where it stands.
  function* tap(S, k) { spend(S); yield* clear(S, [k], [], [], 1); yield* cascade(S, 1); }

  const CHARGE = 16, LOOT = 60; // most cookies one secret level can hold
  const PACK = [
    { name: 'Fang', power: 'Giant bonk' },
    { name: 'Peeper', power: 'Turns 8 icons into eyes' },
    { name: 'Bones', power: 'Fires 3 lines' },
    { name: 'Ooze', power: '3 more moves' },
    { name: 'Flap', power: 'Drops 2 bombs' },
  ];
  function* use(S, h) {
    if (S.charge[h] < CHARGE || S.end) return;
    S.charge[h] = 0;
    yield { t: 'power', h };
    const some = (n) => S.g.map((p, k) => k).filter((k) => !S.g[k].s && !S.g[k].l && S.g[k].c !== EGG).sort(() => Math.random() - 0.5).slice(0, n);
    if (h === 0) { const dmg = Math.round(16 * power(S.lv[0])); if (S.bonus) S.loot = Math.min(LOOT, S.loot + 10); else S.hp = Math.max(0, S.hp - dmg); yield { t: 'bonk', dmg }; yield* finish(S); }
    if (h === 1) { some(8).forEach((k) => { S.g[k] = { ...S.g[k], c: 1 }; }); yield { t: 'morph' }; yield* cascade(S, 0); }
    if (h === 3) { S.left += 3; yield { t: 'moves' }; }
    if (h === 2 || h === 4) {
      const ks = some(h === 2 ? 3 : 2); ks.forEach((k, i) => { S.g[k] = { ...S.g[k], s: h === 4 ? 'b' : i % 2 ? 'v' : 'h' }; });
      yield { t: 'morph' }; yield* clear(S, ks, [], [], 1); yield* cascade(S, 1);
    }
  }
  function help(S) { S.helped = true; S.end = null; S.left += 5; }
  const stars = (S) => (S.helped ? 1 : S.left >= 9 ? 3 : S.left >= 4 ? 2 : 1);
  const pay = (S) => 20 + S.stage * 4 + S.left * 2 + S.loot;
  const cost = (lv) => 30 + 25 * (lv - 1);
  return { matches, swapped, missions, EGG, N, STAGES, ROOMS, T, PACK, CHARGE, LOOT, fresh, swap, tap, use, moves, help, stars, pay, cost, power };
})();
if (typeof module !== 'undefined') module.exports = Bonk;
