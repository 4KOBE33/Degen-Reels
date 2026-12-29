// Plays every stage at random and checks the board after every turn: no holes, always a move left,
// nothing that runs forever, and every mission can really be finished. Run: node bonk-pack/test.js
const P = require('./logic.js');
const bad = (why, S) => { console.error('FAIL', why, JSON.stringify({ stage: S.stage, room: S.room, left: S.left, tasks: S.tasks, bonus: S.bonus && S.bonus.left })); process.exit(1); };
const saw = {}, end = Date.now() + 15000; let games = 0, turns = 0;
const check = (S) => {
  if (S.g.length !== 49 || S.g.some((p) => !p)) bad('hole in the board', S);
  if (S.end) return;
  if (!P.moves(S).length) bad('no moves left', S);
  if (S.bonus) return;
  for (const q of S.tasks) {
    const need = q.n - q.got;
    if (q.t === 'eggs' && S.g.filter((p) => p.c === P.EGG).length !== need) bad('egg count', S);
    if (q.t === 'ice' && S.ice.length !== need) bad('ice count', S);
    if (q.t === 'goo' && S.goo.length !== need) bad('goo count', S);
    if (q.t === 'chains' && S.g.filter((p) => p.l).length !== need) bad('chain count', S);
    if (q.n < 1) bad('empty mission', S);
  }
};
for (let st = 1; Date.now() < end && games < P.STAGES * 15; st = st % P.STAGES + 1, games++) {
  const S = P.fresh(st, [3, 3, 3, 3, 3]); check(S); let n = 0;
  while (!S.end) {
    if (++n > 400) bad('never ends', S);
    const h = S.charge.findIndex((c) => c >= P.CHARGE), sp = S.g.findIndex((p) => p.s && !p.l), all = P.moves(S), m = all[Math.floor(Math.random() * all.length)];
    let steps = 0; for (const e of h >= 0 ? P.use(S, h) : sp >= 0 && Math.random() < 0.3 ? P.tap(S, sp) : P.swap(S, m.a, m.b)) { saw[e.t] = (saw[e.t] || 0) + 1; if (++steps > 900) bad('turn never ends', S); }
    check(S); turns++;
    if (S.end === 'lose' && !S.helped) P.help(S);
  }
}
console.log(`ok: ${games} games, ${turns} turns`, JSON.stringify(saw));
