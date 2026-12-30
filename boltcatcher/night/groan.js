// The voices of the frozen: a slack throat, made from a buzzing source and three moving vowel bands. Each one comes from where the body stands.
export function makeGroans(cam, on) {
  let ac = null, noise = null, live = 0; const rnd = (a, b) => a + Math.random() * (b - a);
  // kind: 0 idle, 1 waking, 2 attack, 3 death
  return (r, kind) => { try {
    if (!on() || live > 6) return; ac ??= new (window.AudioContext || window.webkitAudioContext)(); if (ac.state === 'suspended') ac.resume(); if (!noise) { noise = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1 }
    const e = cam.matrixWorld.elements, dx = r.p.x - cam.position.x, dz = r.p.z - cam.position.z, far = Math.hypot(dx, dz), loud = [.30, .34, .62, .5][kind] / (1 + (far / 7) ** 1.5); if (loud < .012) return;
    const t = ac.currentTime + .01, len = [rnd(1.1, 2.4), rnd(1.4, 2.2), rnd(.5, .8), rnd(.8, 1.3)][kind], big = r.kind === 'brute' ? .62 : r.kind === 'run' ? 1.35 : 1, f0 = rnd(68, 96) * big * (kind === 2 ? 1.7 : 1), src = ac.createOscillator(), sub = ac.createOscillator(), air = ac.createBufferSource(), mix = ac.createGain(), airG = ac.createGain(), env = ac.createGain(), cut = ac.createBiquadFilter(), pan = ac.createStereoPanner ? ac.createStereoPanner() : ac.createGain();
    src.type = 'sawtooth'; sub.type = 'square'; air.buffer = noise; air.loop = true; airG.gain.value = kind === 2 ? .55 : .32;
    for (const o of [src, sub]) { const f = o === sub ? f0 * .503 : f0; o.frequency.setValueAtTime(f * .85, t); for (let k = 1; k < 9; k++) o.frequency.linearRampToValueAtTime(f * (1 + .22 * Math.sin(k / 9 * Math.PI)) * rnd(.90, 1.10) * (kind === 3 ? 1.15 - k * .07 : 1), t + len * k / 8) }
    const bend = [[320, 520, 380], [880, 1240, 980], [2350, 2500, 2300]]; bend.forEach((v, i) => { const b = ac.createBiquadFilter(), g = ac.createGain(); b.type = 'bandpass'; b.Q.value = [5, 8, 9][i]; g.gain.value = [1.1, .55, .16][i]; const k = rnd(.86, 1.14) * (big > 1 ? 1.12 : big < 1 ? .8 : 1); b.frequency.setValueAtTime(v[0] * k, t); b.frequency.linearRampToValueAtTime(v[1] * k * (kind === 2 ? 1.35 : 1), t + len * .45); b.frequency.linearRampToValueAtTime(v[2] * k, t + len); mix.connect(b).connect(g).connect(env) });
    src.connect(mix); sub.connect(mix); air.connect(airG).connect(mix); env.gain.setValueAtTime(0, t); env.gain.linearRampToValueAtTime(loud, t + (kind === 2 ? .06 : len * .3)); env.gain.linearRampToValueAtTime(loud * .7, t + len * .7); env.gain.linearRampToValueAtTime(0, t + len);
    cut.type = 'lowpass'; cut.frequency.value = 700 + 5200 / (1 + far / 6); if (pan.pan) pan.pan.value = Math.max(-1, Math.min(1, (dx * e[0] + dz * e[2]) / (far || 1) * .85)); env.connect(cut).connect(pan).connect(ac.destination); live++; for (const o of [src, sub, air]) { o.start(t); o.stop(t + len + .05) } src.onended = () => { live--; pan.disconnect() };
  } catch {} };
}
