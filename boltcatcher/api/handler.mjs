import {makeBoard, Refused} from './core.mjs';
// The game may run on other sites (itch.io, say), so any page may ask. Bodies are sent as plain text, which needs no second request.
const say = (o, status = 200, more = {}) => new Response(JSON.stringify(o), {status, headers: {'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'no-store', ...more}});
export const makeHandler = opts => { const board = makeBoard(opts), CAN = ['start', 'mark', 'post', 'admin'];
  return async req => { try {
    if (req.method === 'GET') return say(await board.list(), 200, {'cache-control': 'public, max-age=10', 'netlify-cdn-cache-control': 'public, s-maxage=15, stale-while-revalidate=60'});
    if (req.method !== 'POST') return say({error: 'no'}, 405); const s = await req.text(); if (s.length > 4000) return say({error: 'too long'}, 413); let q; try { q = JSON.parse(s) } catch { return say({error: 'unreadable'}, 400) }
    if (!q || !CAN.includes(q.op)) return say({error: 'unknown'}, 400); return say(await board[q.op](q));
  } catch (e) { if (e instanceof Refused) return say({error: e.message}, 403); console.error(e); return say({error: 'the board is not answering'}, 500) } } };
