import {getStore} from '@netlify/blobs';
import {makeHandler} from './handler.mjs';
let go = null; const env = k => globalThis.Netlify?.env.get(k) ?? process.env[k];
const store = () => { const s = getStore({name: 'dead-frost', consistency: 'strong'}); return {get: k => s.get(k), set: (k, v) => s.set(k, v), add: async (k, v) => (await s.set(k, v, {onlyIfNew: true})).modified, del: k => s.delete(k), list: async p => (await s.list({prefix: p})).blobs.map(b => b.key)} };
export default req => (go ??= makeHandler({store: store(), secret: env('FROST_SECRET'), key: env('FROST_KEY')}))(req);
export const config = {path: '/api/frost', rateLimit: {action: 'rate_limit', aggregateBy: ['ip', 'domain'], windowSize: 60, windowLimit: 60}};
