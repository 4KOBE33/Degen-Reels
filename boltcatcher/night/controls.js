// Controls: tap-or-hold scope and crouch, look speeds and your own keys. Remembered on this device.
const KEYS = {scope: 'KeyQ', crouch: 'KeyC', fire: 'KeyV', vent: 'KeyR', melee: 'KeyF', grenade: 'KeyG', light: 'KeyL', sight: 'KeyT'};
const NAMES = {scope: 'Scope', crouch: 'Crouch', fire: 'Shoot', vent: 'Vent heat', melee: 'Smash, catch, blast', grenade: 'Grenade', light: 'Flashlight', sight: 'Change scope'};
const TAKEN = /^(Key[WASDPM]|Shift|Space|Escape|Tab|Enter|Meta|Control|Alt|Arrow|F\d|CapsLock|ContextMenu)/;
const SETS = {mouse: {pad: false, scope: 'hold', crouch: 'tap', look: 1, zoom: .6}, trackpad: {pad: true, scope: 'tap', crouch: 'tap', look: 1.5, zoom: .7}};
export const keyName = c => ({Semicolon: ';', Quote: "'", Comma: ',', Period: '.', Slash: '/', Backslash: '\\', BracketLeft: '[', BracketRight: ']', Backquote: '`', Minus: '-', Equal: '='})[c] || c.replace(/^(Key|Digit)/, '').replace(/^Numpad/, 'Pad ');
export const canBind = c => !TAKEN.test(c);
/** Settings from storage, with anything odd replaced by the normal value. */
export function clean(s) {
  s = s && typeof s === 'object' ? s : {}; const base = SETS[s.pad ? 'trackpad' : 'mouse'], num = (v, d) => Number.isFinite(v) ? Math.min(4, Math.max(.2, v)) : d, pick = (v, d) => v === 'tap' || v === 'hold' ? v : d, o = {pad: !!s.pad, scope: pick(s.scope, base.scope), crouch: pick(s.crouch, base.crouch), look: num(s.look, base.look), zoom: num(s.zoom, base.zoom), keys: {...KEYS}};
  const used = new Set(); for (const a in KEYS) { const k = s.keys?.[a]; if (typeof k === 'string' && k.length < 24 && canBind(k)) o.keys[a] = k } for (const a in KEYS) { if (used.has(o.keys[a])) { o.keys = {...KEYS}; break } used.add(o.keys[a]) } return o;
}
/** Give a key to an action; whoever had it takes the old one. */
export function bind(keys, a, code) { if (!canBind(code)) return false; const old = keys[a]; for (const b in keys) if (keys[b] === code) keys[b] = old; keys[a] = code; return true }
export function makeControls() {
  let opt; try { opt = clean(JSON.parse(localStorage.getItem('bc-night-controls'))) } catch { opt = clean() }
  const save = () => { try { localStorage.setItem('bc-night-controls', JSON.stringify(opt)) } catch {} }, box = document.querySelector('#ctl'), open = document.querySelector('#ctlopen'); let wait = null;
  const el = (t, p = {}, ...kids) => { const e = Object.assign(document.createElement(t), p); e.append(...kids); return e };
  function draw(focus) {
    const pick = (label, key, list) => el('div', {className: 'row'}, el('span', {textContent: label}), el('div', {className: 'seg', role: 'group', ariaLabel: label}, ...list.map(([v, t]) => { const b = el('button', {textContent: t, id: `c-${key}-${v}`, onclick() { if (key === 'pad') Object.assign(opt, SETS[v ? 'trackpad' : 'mouse']); else opt[key] = v; save(); draw(b.id) }}); b.setAttribute('aria-pressed', opt[key] === v); return b })));
    const slide = (label, key, lo, hi) => { const out = el('output', {textContent: opt[key].toFixed(2)}); return el('label', {className: 'row'}, el('span', {textContent: label}), el('span', {className: 'sl'}, el('input', {type: 'range', min: lo, max: hi, step: .05, value: opt[key], oninput() { opt[key] = +this.value; out.textContent = opt[key].toFixed(2); save() }}), out)) };
    const keys = el('div', {className: 'keys'}, ...Object.keys(KEYS).map(a => { const b = el('button', {id: 'k-' + a, onclick() { wait = a; draw(b.id) }}, el('span', {textContent: NAMES[a]}), el('b', {textContent: wait === a ? 'Press a key' : keyName(opt.keys[a])})); return b }));
    box.replaceChildren(el('h2', {textContent: 'Controls'}), el('p', {className: 'how', textContent: document.body.classList.contains('touch') ? 'Drag on the left to walk, all the way up to run. Drag on the right to look.' : 'W A S D to walk, Shift to run, Space to jump. Click to shoot, right click for the scope. M for the map, Esc to pause.'}), pick('I play with', 'pad', [[false, 'Mouse'], [true, 'Trackpad']]), pick('Scope', 'scope', [['tap', 'Tap on and off'], ['hold', 'Hold']]), pick('Crouch', 'crouch', [['tap', 'Tap on and off'], ['hold', 'Hold']]), slide('Look speed', 'look', .3, 3), slide('Look speed in scope', 'zoom', .2, 1.5), el('p', {textContent: 'Click a key to change it.'}), keys, el('div', {className: 'row'}, el('button', {textContent: 'Back', id: 'cdone', onclick: close}), el('button', {textContent: 'Reset', id: 'creset', onclick() { opt = Object.assign(opt, clean({pad: opt.pad})); save(); draw('creset') }})));
    if (focus) box.querySelector('#' + focus)?.focus(); help();
  }
  const help = () => { for (const a in KEYS) document.querySelectorAll(`[data-key=${a}]`).forEach(e => e.textContent = keyName(opt.keys[a])) };
  const set = document.querySelector('#set'), setopen = document.querySelector('#setopen'), sights = document.querySelector('#sights'), sightopen = document.querySelector('#sightopen'), close = () => { wait = null; const was = !box.hidden ? open : !set.hidden ? setopen : !sights.hidden ? sightopen : null; box.hidden = set.hidden = sights.hidden = true; box.parentNode.classList.remove('ctl'); was?.focus() }; setopen.onclick = () => { set.hidden = false; box.parentNode.classList.add('ctl'); set.querySelector('button').focus() };
  open.onclick = () => { box.hidden = false; box.parentNode.classList.add('ctl'); draw('c-pad-' + opt.pad) };
  addEventListener('keydown', e => { if (box.hidden && set.hidden && sights.hidden) return; if (wait) { e.preventDefault(); e.stopImmediatePropagation(); const a = wait; if (e.code === 'Escape') wait = null; else if (bind(opt.keys, a, e.code)) { wait = null; save() } draw('k-' + a) } else if (e.code === 'Escape') { e.stopImmediatePropagation(); close() } }, true);
  help(); return {get opt() { return opt }, close, act: code => Object.keys(opt.keys).find(a => opt.keys[a] === code)};
}
