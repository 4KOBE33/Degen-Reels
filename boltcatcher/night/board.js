// The world's fastest times. The server hands out a ticket when a run starts and stamps it on the way; without a connection the game simply plays on.
const HOME = 'https://boltcatcher.netlify.app', here = /(^|\.)netlify\.app$/.test(location.hostname) || !!window.__boardHere, ROOT = here ? location.origin : HOME, URL_ = ROOT + '/api/frost';
export function makeBoard() {
  let ticket = null, wait = [], busy = false, code = '', run = 0, up = false;
  const ask = async (q, ms = 9000) => { const c = new AbortController(), k = setTimeout(() => c.abort(), ms); try { const r = await fetch(URL_, q ? {method: 'POST', body: JSON.stringify(q), signal: c.signal} : {signal: c.signal}), o = await r.json(); if (!r.ok && r.status < 500 && r.status !== 429 && r.status !== 404) o.refused = true; else if (!r.ok) throw new Error(r.status); up = true; return o } finally { clearTimeout(k) } };
  async function pump() { if (busy) return; busy = true; const mine = run; let bad = 0; try { while (wait.length && mine === run) { const s = wait[0]; try { const r = await ask(s === 'start' ? {op: 'start'} : {op: 'mark', ticket, stage: s}); if (mine !== run) break; if (r.refused) { ticket = null; wait = []; break } ticket = r.ticket; code = r.code || code; wait.shift(); bad = 0 } catch { if (s === 'start' && !up) { wait = []; break } if (++bad > 40) break; await new Promise(f => setTimeout(f, Math.min(20000, 1500 * bad))) } } } finally { busy = false; if (mine !== run && wait.length) pump() } }
  return {
    root: ROOT, get code() { return code }, get running() { return !!ticket || wait.length > 0 },
    start() { run++; ticket = null; code = ''; wait = ['start']; pump() },
    mark(s) { if (ticket || wait.length) { wait.push(s); pump() } },
    /** Everything stamped? Waits a little for a slow line. */
    async ready() { for (let i = 0; i < 40 && wait.length; i++) { pump(); await new Promise(f => setTimeout(f, 300)) } return !!ticket && !wait.length },
    post: o => ask({op: 'post', ticket, ...o}), list: () => ask(null, 6000)};
}
