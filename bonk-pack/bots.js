// Bots that play every stage, to check the difficulty and catch stages that never end.
// Run: node bonk-pack/bots.js [settings as JSON] [how many full playthroughs]
const P = require('./logic.js'); Object.assign(P.T, JSON.parse(process.argv[2] || '{}'));
const out = []; let cap = 0;
// How a person sizes up a swap: gems taken, plus how much it helps the missions.
const want = (S, m) => { let v = m.n; if (S.bonus) return v; for (const g of P.matches(P.swapped(S.g, m.a, m.b))) { for (const q of S.tasks) { if (q.got >= q.n) continue; if (q.t === 'collect' && g.c === q.c) v += 5; if (q.t === 'ice') v += 3 * g.cells.filter((k) => S.ice.includes(k)).length; if (q.t === 'chains') v += 5 * g.cells.filter((k) => S.g[k].l).length; if (q.t === 'goo') v += 6 * g.cells.filter((k) => S.goo.includes(k)).length; if (q.t === 'make' && (g.len > 3 || (g.h && g.v))) v += 9; if (q.t === 'eggs') v += 3 * g.cells.filter((k) => S.g.some((p, e) => p.c === P.EGG && e % 7 === k % 7 && e < k)).length; } } return v; };
// skill = how often the player spots the best move rather than any move
for (const skill of [0.4, 0.8]) {
  const tries = Array(P.STAGES + 1).fill(0), stars = Array(P.STAGES + 1).fill(0), used = Array(P.STAGES + 1).fill(0); let trap = 0, wins = 0; const C = +process.argv[3] || 8;
  for (let r = 0; r < C; r++) { const lv = [1, 1, 1, 1, 1]; let coins = 0;
    for (let st = 1; st <= P.STAGES; st++) for (let n = 0; n < 12; n++) {
      const S = P.fresh(st, lv); tries[st]++; let mv = 0, saw = false; cap = 0;
      while (!S.end) { if (++cap > 400) { console.log('LOOP', JSON.stringify({ st, r: S.room, left: S.left, end: S.end, helped: S.helped, bonus: S.bonus && S.bonus.left, ch: S.charge, lv: S.lv, hp: S.hp, tasks: S.tasks, coins })); process.exit(); }
        const h = S.charge.findIndex((c) => c >= P.CHARGE);
        if (h >= 0) { for (const e of P.use(S, h)) if (e.t === 'down') saw = true; if (S.end) { if (S.end === 'lose' && !S.helped) { P.help(S); continue; } break; } continue; }
        const m = P.moves(S); const x = Math.random() < skill ? m.sort((a, b) => want(S, b) - want(S, a))[0] : m[Math.floor(Math.random() * m.length)];
        for (const e of P.swap(S, x.a, x.b)) if (e.t === 'down') saw = true; mv++;
        if (S.g.some((p) => !p) || S.g.length !== 49) throw new Error('hole in board');
        if (S.end === 'lose' && !S.helped) P.help(S);
      }
      if (S.end === 'win') { wins++; if (saw) trap++; used[st] += mv; stars[st] += P.stars(S); coins += P.pay(S); for (;;) { const i = lv.indexOf(Math.min(...lv)); if (coins < P.cost(lv[i])) break; coins -= P.cost(lv[i]); lv[i]++; } break; }
    } }
  out.push(`skill ${skill} tries/stage ` + tries.slice(1).map((t) => (t / C).toFixed(1)).join(' ') + ` | stars ` + stars.slice(1).map((t) => (t / C).toFixed(1)).join(' ') + ` | swaps ` + used.slice(1).map((t) => Math.round(t / C)).join(' ') + ` | trapdoor found ${Math.round(100 * trap / wins)}%`);
}
console.log(process.argv[2], '\n' + out.join('\n'));
