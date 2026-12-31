// The Dead Frost leaderboard. The server keeps the time: a run is a signed ticket that is stamped at every checkpoint,
// so a finished run cannot be sent in without having spent that long playing. Store: get, set, add (create once), list, del.
import {createHmac, randomBytes, timingSafeEqual} from 'node:crypto';

const STAGES = ['1', '2', '3', '6', '7', '8'], LEAST = 240, GAP = {7: 45, 8: 15}, SLACK = 5, LONGEST = 12 * 3600;
const LETTERS = '23456789ABCDEFGHJKMNPQRSTUVWXYZ', newId = () => [...randomBytes(12)].map(b => LETTERS[b % LETTERS.length]).join('');
const pack = o => Buffer.from(JSON.stringify(o)).toString('base64url'), unpack = s => JSON.parse(Buffer.from(s, 'base64url').toString());
const RUDE = /n[i1!]gg|f[a4@]gg?[o0]t|k[i1]ke|ch[i1]nk|sp[i1]c(?!e)|tr[a4]nny|r[e3]t[a4]rd|h[i1]tler|^r[a4]p(?:[e3]|ist)|c[u]nt|f+u+c+k|sh[i1]t|p[o0]rn|p[e3]n[i1]s|https?|www\./i;

/** A name fit to show: no odd characters, sixteen at most, nothing rude. */
export function clean(s) { const n = String(s ?? '').normalize('NFKC').replace(/[^\p{L}\p{N} _.\-!?']/gu, '').replace(/\s+/g, ' ').trim(), c = [...n].slice(0, 16).join('').trim(); return !c || RUDE.test(c.replace(/[\s_.\-']/g, '')) ? 'Nameless' : c }

export class Refused extends Error {}
export function makeBoard({store, secret, key, now = Date.now}) {
  let salt = null; const getSalt = async () => salt ??= secret || await (async () => { const have = await store.get('meta/secret'); if (have) return have; await store.add('meta/secret', randomBytes(32).toString('hex')); return store.get('meta/secret') })();
  const sign = async o => { const p = pack(o); return p + '.' + createHmac('sha256', await getSalt()).update(p).digest('base64url') };
  const read = async t => { const [p, s] = String(t).split('.'), a = Buffer.from(s || ''), b = Buffer.from(createHmac('sha256', await getSalt()).update(p || '').digest('base64url')); if (a.length !== b.length || !timingSafeEqual(a, b)) throw new Refused('bad ticket'); return unpack(p) };
  const parse = k => { const [, ms, id, rest] = k.split('/'); return {id, t: +ms / 1000, ...unpack(rest)} };
  async function rows() { const [r, h, v] = await Promise.all([store.list('r/'), store.list('h/'), store.list('v/')]), hid = new Set(h.map(k => k.slice(2))), ok = new Set(v.map(k => k.slice(2))); return r.map(parse).map(o => ({...o, hidden: hid.has(o.id), proven: ok.has(o.id)})).sort((a, b) => a.t - b.t || a.d - b.d) }
  const boss = k => { const a = Buffer.from(String(k || '')), b = Buffer.from(key || ''); if (!key || a.length !== b.length || !timingSafeEqual(a, b)) throw new Refused('wrong key') };
  return {
    async start() { return {ticket: await sign({id: newId(), at: [now()]})} },
    async mark({ticket, stage}) { const o = await read(ticket); if (String(stage) !== STAGES[o.at.length - 1]) throw new Refused('out of order'); const gap = GAP[stage]; if (gap && now() - o.at.at(-1) < (gap - SLACK) * 1000) throw new Refused('too soon'); o.at.push(now()); return {ticket: await sign(o), code: o.id.slice(0, 6)} },
    async post({ticket, name, t, wave, kills}) {
      const o = await read(ticket), spent = (o.at.at(-1) - o.at[0]) / 1000; t = Math.round(+t * 10) / 10;
      if (o.at.length !== STAGES.length + 1) throw new Refused('not finished'); if (!(t >= LEAST) || t > spent + SLACK || spent > LONGEST) throw new Refused('time does not fit');
      const int = (v, m) => Math.min(m, Math.max(0, Math.round(+v) || 0)), k = `r/${String(Math.round(t * 1000)).padStart(9, '0')}/${o.id}/${pack({n: clean(name), w: int(wave, 999), k: int(kills, 99999), d: o.at.at(-1), e: Math.round(spent)})}`;
      // one place for each run; sending it again (a lost answer) changes nothing
      if (!await store.add('u/' + o.id, k)) await store.set(await store.get('u/' + o.id), '1'); else await store.set(k, '1');
      const l = (await rows()).filter(r => !r.hidden), i = l.findIndex(r => r.id === o.id), first = l.every(r => r.d >= o.at.at(-1)); return {place: i + 1, of: l.length, first, code: o.id.slice(0, 6), name: l[i]?.n, top: l.slice(0, 5).map(show)} },
    async list() { const l = (await rows()).filter(r => !r.hidden), f = l.reduce((a, r) => !a || r.d < a.d ? r : a, null); return {of: l.length, first: f && show(f), top: l.slice(0, 100).map(show)} },
    async admin({key: k, act, id}) { boss(k); if (act && !(await store.get('u/' + id))) throw new Refused('no such run'); if (act === 'hide') await store.set('h/' + id, '1'); if (act === 'show') await store.del('h/' + id); if (act === 'prove') await store.set('v/' + id, '1'); if (act === 'doubt') await store.del('v/' + id); return {all: (await rows()).slice(0, 300).map(r => ({...r, code: r.id.slice(0, 6)}))} },
  };
}
const show = r => ({n: r.n, t: r.t, w: r.w, d: r.d, p: r.proven});
