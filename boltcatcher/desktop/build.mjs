// Makes app/: the whole game in one folder that needs no internet. The code becomes a few small files without names or comments.
import {build} from 'esbuild'; import {execFileSync} from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import {fileURLToPath} from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), raw = path.join(here, '.raw'), out = path.join(here, 'app'), from = process.argv[2] || raw;
if (from === raw) execFileSync('sh', [path.join(here, '../night/site.sh'), raw], {stdio: 'inherit'});
fs.rmSync(out, {recursive: true, force: true}); fs.mkdirSync(out, {recursive: true});
// The checks drive the game through window.game. Players must not: in a real build it stays inside the file. KEEP=1 leaves it open.
const shut = {name: 'shut', setup(b) { b.onLoad({filter: /[\\/]game\.js$/}, a => { const s = fs.readFileSync(a.path, 'utf8'); return {contents: process.env.KEEP ? s : 'let inner_ = null;\n' + s.replace(/window\.game\b/g, 'inner_'), loader: 'js'} }) }};
await build({logOverride: {'duplicate-object-key': 'silent'}, plugins: [shut], entryPoints: [path.join(from, 'game.js')], bundle: true, minify: true, legalComments: 'none', splitting: true, format: 'esm', target: 'es2022', outdir: out, nodePaths: [path.join(here, 'node_modules')], external: ['*.webp', '*.woff2']});
for (const f of fs.readdirSync(from)) if (/\.(json|webp|bin|woff2|css)$/.test(f)) fs.copyFileSync(path.join(from, f), path.join(out, f));
let html = fs.readFileSync(path.join(from, 'index.html'), 'utf8'); const cut = html.replace(/<script type="importmap">.*?<\/script>\s*/s, ''); if (cut === html) throw new Error('index.html has no import map to remove'); if (/https?:\/\/(?!www\.w3\.org)/.test(cut)) throw new Error('index.html still loads something from the internet'); fs.writeFileSync(path.join(out, 'index.html'), cut);
if (from === raw) fs.rmSync(raw, {recursive: true, force: true});
console.log('app/', (fs.readdirSync(out).reduce((n, f) => n + fs.statSync(path.join(out, f)).size, 0) / 1e6).toFixed(1), 'MB');
