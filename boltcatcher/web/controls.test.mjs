// node controls.test.mjs
import assert from 'node:assert'; import {clean, bind, canBind, keyName} from './controls.js';
let o = clean(null); assert.equal(o.scope, 'hold'); assert.equal(o.keys.scope, 'KeyQ'); o = clean({pad: true}); assert.equal(o.scope, 'tap'); assert.equal(o.look, 1.5);
o = clean({look: 'x', zoom: 99, scope: 'bad', keys: {fire: 'KeyW', vent: 7, crouch: 'KeyX'}}); assert.equal(o.look, 1); assert.equal(o.zoom, 4); assert.equal(o.scope, 'hold'); assert.equal(o.keys.fire, 'KeyV'); assert.equal(o.keys.crouch, 'KeyX');
o = clean({keys: {fire: 'KeyR'}}); assert.equal(o.keys.vent, 'KeyR'); assert.equal(o.keys.fire, 'KeyV');
const k = clean().keys; assert(bind(k, 'scope', 'KeyC')); assert.equal(k.crouch, 'KeyQ'); assert(!bind(k, 'scope', 'Space')); assert.equal(new Set(Object.values(k)).size, 7); for (const c of ['KeyW', 'ShiftLeft', 'F5', 'MetaLeft', 'ControlLeft', 'Escape']) assert(!canBind(c)); assert.equal(keyName('Digit4'), '4'); console.log('controls ok');
