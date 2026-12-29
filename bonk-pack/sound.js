// Bonk Pack: all the music and sound, made in code. No audio files.
//
// Each world has its own tune. The game's sounds play notes from whatever chord the tune is on, so
// matching always sounds like part of the song.
const Sound = (() => {
  // ---------- the tunes ----------
  // One bar is eight steps. Tunes are written as steps of the scale (1 is home, 8 is home an octave
  // up), a dot is a rest and a dash holds the note. 'chords' names the scale step each bar sits on.
  const MAJOR = [0, 2, 4, 5, 7, 9, 11], DORIAN = [0, 2, 3, 5, 7, 9, 10], MINOR = [0, 2, 3, 5, 7, 8, 10];
  const SONGS = {
    cave: { bpm: 112, root: 60, scale: MAJOR, swing: 0.16, lead: 'marimba', comp: 'uke', chords: [1, 6, 4, 5, 1, 6, 4, 5],
      a: ['3 . 5 . 8 . 5 .', '6 . 8 6 10 . 8 .', '6 . 4 6 8 . 6 .', '7 . 5 4 2 . . .', '3 . 5 . 8 . 10 .', '8 . 6 8 10 9 8 .', '6 . 8 . 11 . 8 6', '7 8 9 . 5 . . .'],
      b: ['5 - - . 3 . 1 .', '6 - - . 3 . 1 .', '4 . 6 . 8 - - .', '7 - . 5 9 - . .', '5 - - . 8 . 5 .', '6 - - . 10 . 8 .', '8 . 6 . 4 . 6 .', '5 . 7 . 9 - - .'], drums: 'bounce' },
    street: { bpm: 88, root: 62, scale: DORIAN, swing: 0.24, lead: 'whistle', comp: 'keys', chords: [1, 4, 1, 4, 3, 7, 4, 1],
      a: ['5 - . 3 1 . 3 .', '4 - - . 6 - . .', '5 - . 8 5 . 3 .', '6 - - . 4 - . .', '3 - . 5 7 - . .', '7 - . 9 7 . 4 .', '6 - . 4 8 . 6 .', '5 - - - 1 - . .'],
      b: ['8 - . . 5 - . .', '6 . 8 . 11 - - .', '10 - . 8 5 - . .', '8 . 6 . 4 - - .', '7 - . 5 3 - . .', '4 . 7 . 9 - - .', '8 - . 6 4 - . .', '3 . 5 . 8 - - .'], drums: 'lazy' },
    fair: { bpm: 126, root: 67, scale: MAJOR, swing: 0, lead: 'organ', comp: 'oompah', chords: [1, 1, 5, 5, 4, 1, 5, 1],
      a: ['5 3 1 3 5 . 5 .', '3 . 5 . 8 - . .', '7 5 2 5 7 . 7 .', '5 . 7 . 9 - . .', '8 6 4 6 8 . 6 .', '5 . 3 . 5 . 3 .', '2 . 4 . 7 . 5 .', '8 . 5 . 1 - . .'],
      b: ['1 . 3 . 5 . 8 .', '10 - 8 . 5 - . .', '9 - 7 . 5 - . .', '2 . 4 . 7 . 9 .', '6 - 4 . 8 - 6 .', '5 - 3 . 8 - . .', '7 . 9 . 7 . 5 .', '8 . 8 . 8 - . .'], drums: 'polka' },
    moon: { bpm: 94, root: 57, scale: MINOR, swing: 0.1, lead: 'bell', comp: 'pad', chords: [1, 6, 3, 7, 1, 6, 4, 5], echo: 0.34,
      a: ['5 - . 8 10 - . .', '8 - . 6 10 - . .', '7 - . 5 10 - . .', '9 - . 7 4 - . .', '8 . 10 . 12 - . .', '10 - . 8 6 - . .', '8 - . 6 4 . 6 .', '7 - . 9 5 - . .'],
      b: ['12 - - . 10 . 8 .', '10 - - . 8 . 6 .', '12 - - . 10 . 7 .', '11 - - . 9 . 7 .', '8 - . . 5 - . .', '6 - . . 3 - . .', '4 . 6 . 8 . 11 .', '9 - . . 12 - . .'], drums: 'soft' },
    castle: { bpm: 118, root: 62, scale: MINOR, swing: 0, lead: 'kazoo', comp: 'stab', chords: [1, 1, 6, 7, 1, 4, 5, 1],
      a: ['1 . 1 3 5 . 3 .', '5 . 5 8 5 . . .', '6 . 6 8 10 . 8 .', '7 . 7 9 11 . . .', '8 . 5 . 3 . 5 .', '4 . 6 . 8 . 6 .', '7 . 5 . 9 . 7 .', '8 . 5 3 1 - . .'],
      b: ['8 - . 5 8 - . .', '10 - . 8 5 - . .', '10 . 8 . 6 - - .', '11 . 9 . 7 - - .', '10 9 8 . 5 - . .', '11 10 8 . 6 - . .', '9 . 7 . 5 . 7 .', '8 - . . 1 - . .'], drums: 'march' },
    secret: { bpm: 140, root: 72, scale: MAJOR, swing: 0, lead: 'bell', comp: 'arp', chords: [1, 4, 6, 5],
      a: ['1 3 5 8 5 3 5 8', '4 6 8 11 8 6 8 11', '6 8 10 13 10 8 10 8', '5 7 9 12 9 7 9 7'], b: ['8 . 5 . 3 . 5 .', '8 . 6 . 4 . 6 .', '10 . 8 . 6 . 8 .', '9 . 7 . 5 . 7 .'], drums: 'soft' },
  };
  const WORLDS = ['cave', 'street', 'fair', 'moon', 'castle'];
  const DRUMS = { // k kick, s snap, h shaker, one character a half-step
    bounce: ['k . . . s . . . k . k . s . . .', '. . h . . . h . . . h . . . h h'], lazy: ['k . . . . . s . . . k . . . s .', '. . h . . . h . . . h . . . h .'],
    polka: ['k . . . s . . . k . . . s . . .', 'h . h . h . h . h . h . h . h .'], soft: ['k . . . . . . . . . k . . . . .', '. . . . h . . . . . . . h . . .'],
    march: ['k . . k s . . . k . k . s . s s', 'h . . . h . . . h . . . h . . .'],
  };

  let ac = null, out = null, musicBus = null, fxBus = null, echo = null, noise = null;
  let musicOn = true, fxOn = true, song = null, step = 0, nextAt = 0, timer = 0, heat = 0, boss = false, danger = false, chordNow = 1, songKey = '', soft = false;
  const hz = (m) => 440 * 2 ** ((m - 69) / 12);
  const pitch = (s, deg) => { const d = Math.round(deg) - 1, n = s.scale.length; return s.root + s.scale[((d % n) + n) % n] + 12 * Math.floor(d / n); };

  // Everything runs into one limiter, so piles of sound never crackle.
  function build(ctx) {
    ac = ctx; const lim = ac.createDynamicsCompressor(); lim.threshold.value = -9; lim.knee.value = 6; lim.ratio.value = 14; lim.attack.value = 0.002; lim.release.value = 0.16;
    out = ac.createGain(); out.gain.value = 0.82; lim.connect(out).connect(ac.destination);
    musicBus = ac.createGain(); musicBus.gain.value = MUSIC; musicBus.connect(lim); fxBus = ac.createGain(); fxBus.gain.value = FX; fxBus.connect(lim);
    echo = ac.createGain(); const d = ac.createDelay(1), fb = ac.createGain(), lp = ac.createBiquadFilter(); d.delayTime.value = 0.27; fb.gain.value = 0.34; lp.type = 'lowpass'; lp.frequency.value = 2400;
    echo.connect(d); d.connect(lp); lp.connect(fb).connect(d); lp.connect(musicBus);
    noise = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const q = noise.getChannelData(0); let seed = 7; for (let i = 0; i < q.length; i++) { seed = (seed * 16807) % 2147483647; q[i] = seed / 1073741823.5 - 1; }
  }
  const MUSIC = 0.66, FX = 1.1;

  // ---------- building blocks ----------
  function env(t, a, len, vol, to) { const g = ac.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(vol, t + a); g.gain.exponentialRampToValueAtTime(0.0008, t + a + len); g.connect(to); return g; }
  function osc(type, f, t, len, to, slide) { const o = ac.createOscillator(); o.type = type; o.frequency.setValueAtTime(Math.max(20, f), t); if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(20, slide), t + len * 0.9); o.connect(to); o.start(t); o.stop(t + len + 0.05); return o; }
  function hiss(t, len, vol, type, f, q, to, slide) { const s = ac.createBufferSource(), b = ac.createBiquadFilter(), g = env(t, 0.002, len, vol, to); s.buffer = noise; b.type = type; b.Q.value = q; b.frequency.setValueAtTime(f, t); if (slide) b.frequency.exponentialRampToValueAtTime(slide, t + len); s.connect(b).connect(g); s.start(t, (t * 7.3) % 0.8, len + 0.05); }
  function wobble(o, t, len, rate, depth) { const l = ac.createOscillator(), g = ac.createGain(); l.frequency.value = rate; g.gain.value = depth; l.connect(g).connect(o.detune); l.start(t); l.stop(t + len + 0.05); }

  const PLAY = {
    marimba(m, t, len, v, to) { osc('sine', hz(m), t, 0.45, env(t, 0.003, 0.42, v, to)); osc('sine', hz(m) * 3.93, t, 0.09, env(t, 0.001, 0.08, v * 0.4, to)); },
    whistle(m, t, len, v, to) { const l = Math.max(0.2, len * 0.9), o = osc('sine', hz(m + 12) * 0.97, t, l, env(t, 0.04, l, v * 0.7, to)); o.frequency.exponentialRampToValueAtTime(hz(m + 12), t + 0.05); wobble(o, t, l, 5.5, 16); osc('triangle', hz(m), t, l, env(t, 0.03, l, v * 0.35, to)); },
    organ(m, t, len, v, to) { const l = Math.max(0.12, len * 0.8); [[1, 0.7], [2, 0.75], [3, 0.24], [4, 0.26]].forEach(([k, w]) => osc('triangle', hz(m) * k, t, l, env(t, 0.008, l, v * w, to))); },
    bell(m, t, len, v, to) { osc('sine', hz(m + 12), t, 0.9, env(t, 0.003, 0.85, v * 0.6, to)); osc('sine', hz(m + 12) * 2.76, t, 0.3, env(t, 0.002, 0.25, v * 0.13, to)); osc('triangle', hz(m), t, 0.5, env(t, 0.004, 0.45, v * 0.28, to)); },
    kazoo(m, t, len, v, to) { const l = Math.max(0.13, len * 0.85), f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 1100; f.Q.value = 0.8; f.connect(env(t, 0.015, l, v * 1.25, to)); wobble(osc('sawtooth', hz(m), t, l, f), t, l, 6, 14); osc('square', hz(m) * 1.004, t, l, f); },
    bass(m, t, len, v, to) { const l = Math.max(0.16, len); osc('triangle', hz(m), t, l, env(t, 0.006, l, v, to)); osc('sine', hz(m) * 2, t, l * 0.6, env(t, 0.004, l * 0.55, v * 0.3, to)); osc('triangle', hz(m) * 4, t, l * 0.5, env(t, 0.003, l * 0.4, v * 0.16, to)); }, // the top part is what a phone speaker can play
    pluck(m, t, len, v, to) { const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.setValueAtTime(2600, t); f.frequency.exponentialRampToValueAtTime(500, t + 0.18); f.connect(env(t, 0.003, len, v, to)); osc('sawtooth', hz(m), t, len, f); },
    pad(m, t, len, v, to) { const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 900; f.connect(env(t, len * 0.25, len, v, to)); osc('sawtooth', hz(m) * 0.997, t, len * 1.2, f); osc('sawtooth', hz(m) * 1.003, t, len * 1.2, f); },
  };
  const kick = (t, v, to) => { osc('sine', 150, t, 0.17, env(t, 0.002, 0.16, v, to), 46); };
  const snap = (t, v, to) => { hiss(t, 0.09, v, 'bandpass', 1900, 0.9, to); osc('triangle', 210, t, 0.06, env(t, 0.001, 0.05, v * 0.5, to), 140); };
  const shaker = (t, v, to) => hiss(t, 0.035, v, 'highpass', 7200, 0.7, to);

  // ---------- the band: plays one half-step at a time ----------
  // The form is A A B A, so a tune takes about a minute to come round.
  function beat(s, i, t) {
    const L = 60 / (s.bpm * (boss ? 1.1 : 1)) / 4, bars = s.a.length, bar = Math.floor(i / 16) % bars, turn = Math.floor(i / 16 / bars) % 4, q = i % 16, part = turn === 2 ? s.b : s.a, deg = s.chords[bar], to = musicBus;
    t += (q % 4 === 2 ? s.swing * L * 2 : 0); chordNow = deg;
    const tri = [deg, deg + 2, deg + 4], busy = heat > 0.45 || boss;
    // tune
    if (q % 2 === 0) {
      const row = part[bar].split(' '), k = q / 2, n = row[k];
      if (n !== '.' && n !== '-') { let hold = 1; while (row[k + hold] === '-') hold++; const m = pitch(s, +n), v = (soft ? 0.13 : 0.2) * (k % 4 === 0 ? 1.12 : 0.92), len = hold * 2 * L; PLAY[s.lead](m, t, len, v, to); if (s.echo || soft) PLAY[s.lead](m, t, len, v * (s.echo || 0.22), echo); if (turn === 3 && k % 4 === 0) PLAY.marimba(m + 12, t, len, v * 0.3, to); }
    }
    // bass
    const low = (d) => pitch(s, d) - (s.root > 64 ? 36 : 24);
    if (s.comp === 'oompah' ? q % 8 === 0 : q === 0 || q === 10 || (busy && q === 6)) PLAY.bass(low(s.comp === 'oompah' && q === 8 ? deg + 4 : q === 10 ? deg + 4 : deg), t, L * 3.4, 0.34, to);
    // chords
    const chord = (v, len, voice = 'pluck') => tri.forEach((d, j) => { let m = pitch(s, d) - (s.root > 64 ? 12 : 0); if (m > 72) m -= 12; PLAY[voice](m, t + (voice === 'pluck' ? j * 0.012 : 0), len, v, to); });
    if (s.comp === 'uke' && (q === 4 || q === 7 || q === 12 || (busy && q === 14))) chord(0.055, 0.2);
    if (s.comp === 'keys' && (q === 0 || q === 6)) chord(0.05, q ? 0.5 : 0.8);
    if (s.comp === 'oompah' && q % 8 === 4) chord(0.06, 0.13);
    if (s.comp === 'pad' && q === 0) chord(0.032, L * 15, 'pad');
    if (s.comp === 'stab' && (q === 0 || q === 6 || q === 12)) chord(0.06, 0.11);
    if (s.comp === 'arp' && q % 2 === 0) PLAY.pluck(pitch(s, tri[(q / 2) % 3]) - 12, t, 0.14, 0.05, to);
    // drums, which come in with the action
    if (!soft) {
      const [a, b] = DRUMS[s.drums].map((r) => r.split(' ')); if (a[q] === 'k') kick(t, 0.42, to); if (a[q] === 's') snap(t, 0.13, to);
      if (b[q] === 'h' || (busy && q % 2 === 0)) shaker(t, busy ? 0.05 : 0.036, to); if (boss && q % 8 === 0) kick(t, 0.3, to);
      if (danger && q % 4 === 0) osc('square', q % 8 ? 1300 : 1700, t, 0.03, env(t, 0.001, 0.03, 0.035, to)); // a clock when moves run low
    }
    heat = Math.max(0, heat - 0.006);
    return L;
  }
  function pump() { if (!song || !ac || ac.state !== 'running') return; if (nextAt < ac.currentTime - 0.3) nextAt = ac.currentTime + 0.05; while (nextAt < ac.currentTime + 0.22) { nextAt += beat(song, step, nextAt); step++; } }

  // ---------- game sounds ----------
  // A note from the chord the tune is on right now, climbing with n.
  const inTune = (n) => { const s = song || SONGS.cave, d = [0, 2, 4, 7, 9, 11, 14, 16][Math.max(0, Math.min(7, n))]; let m = pitch(s, chordNow + d); while (m > 74 + n * 2) m -= 12; while (m < 62 + n * 2) m += 12; return m; };
  // Monster and creature voices: a buzz pushed through a mouth shape.
  function voice(t, f0, f1, len, v, mouth = [700, 1100], to = fxBus) { const g = env(t, 0.015, len, v * 2.9, to), o = ac.createOscillator(); o.type = 'sawtooth'; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + len); mouth.forEach((f, i) => { const b = ac.createBiquadFilter(); b.type = 'bandpass'; b.Q.value = 5; b.frequency.setValueAtTime(f, t); b.frequency.linearRampToValueAtTime(f * (i ? 0.8 : 0.6), t + len); o.connect(b).connect(g); }); wobble(o, t, len, 13, 45); o.start(t); o.stop(t + len + 0.05); }
  const run = (t, ns, gap, v, inst = 'marimba') => ns.forEach((n, i) => PLAY[inst](inTune(n), t + i * gap, 0.2, v, fxBus));
  const home = (t, degs, gap, v, inst) => { const s = song || SONGS.cave; degs.forEach((d, i) => { let r = pitch(s, d); while (r < 60) r += 12; PLAY[inst](r, t + i * gap, i === degs.length - 1 ? 0.5 : 0.18, v, fxBus); }); };
  const FXS = {
    tap: (t) => { osc('sine', 620, t, 0.05, env(t, 0.002, 0.05, 0.32, fxBus), 880); },
    swap: (t) => { hiss(t, 0.09, 0.26, 'bandpass', 700, 1.2, fxBus, 1900); osc('sine', 480, t, 0.07, env(t, 0.004, 0.07, 0.3, fxBus), 760); },
    nope: (t) => { voice(t, 230, 190, 0.09, 0.4, [500, 900]); voice(t + 0.12, 190, 150, 0.12, 0.4, [450, 800]); },
    // Bubbles popping up the chord: bigger matches run further, longer chains start higher.
    pop: (t, { n = 3, chain = 1 }) => { const k = Math.min(5, Math.max(3, Math.round(n / 1.6))); for (let i = 0; i < k; i++) { const u = t + i * 0.045, m = inTune(chain - 1 + i); PLAY.marimba(m, u, 0.2, 0.26, fxBus); osc('sine', hz(m) * 0.7, u, 0.05, env(u, 0.002, 0.045, 0.16, fxBus), hz(m) * 1.8); } },
    special: (t) => { run(t, [2, 4, 5, 7], 0.05, 0.16, 'bell'); },
    blast: (t, { n = 1 }) => { osc('sine', 170, t, 0.32, env(t, 0.003, 0.3, 0.6, fxBus), 38); hiss(t, 0.28, 0.2 + Math.min(3, n) * 0.04, 'lowpass', 2600, 0.8, fxBus, 200); run(t + 0.04, [3, 5, 7], 0.03, 0.1, 'bell'); },
    bonk: (t, { p = 0.3 }) => { osc('sine', 330 - p * 120, t, 0.13, env(t, 0.002, 0.12, 0.55 + p * 0.25, fxBus), 85); osc('triangle', 1000 - p * 250, t, 0.1, env(t, 0.001, 0.09, 0.4, fxBus), 380); osc('sine', 640 - p * 120, t + 0.03, 0.14, env(t + 0.03, 0.004, 0.13, 0.2, fxBus), 980); hiss(t, 0.03, 0.2, 'bandpass', 1500, 1, fxBus); },
    ouch: (t, { size = 1, p = 0.3 }) => { const f = 330 / size; voice(t, f * 1.5, f * (0.8 - p * 0.2), 0.16 + p * 0.12, 0.42, [850 / size ** 0.4, 1300 / size ** 0.4]); },
    hello: (t, { size = 1 }) => { const f = 210 / size; [[1, 1.35], [1.35, 0.9], [1.1, 1.7]].forEach(([a, b], i) => voice(t + i * 0.15, f * a, f * b, i === 2 ? 0.26 : 0.12, 0.4, i % 2 ? [450, 850] : [750, 1200])); },
    bye: (t, { size = 1 }) => { const f = 330 / size; voice(t, f, f * 3.4, 0.62, 0.36, [900, 1500]); osc('sine', 300, t, 0.6, env(t, 0.02, 0.58, 0.14, fxBus), 1700); },
    chirp: (t, { who = 0 }) => { const [f, a, b, len] = [[190, 0.9, 1.9, 0.26], [420, 1.2, 0.9, 0.2], [260, 1, 0.75, 0.24], [170, 1.5, 0.7, 0.34], [620, 1, 1.8, 0.16]][who]; voice(t, f * a, f * b, len, 0.46, [800, 1400]); voice(t + len * 0.75, f * b * 0.9, f * b * 1.25, len * 0.7, 0.4, [900, 1500]); },
    ready: (t) => { run(t, [3, 5], 0.09, 0.15, 'bell'); },
    morph: (t) => { run(t, [0, 1, 2, 3, 4, 5, 6, 7], 0.035, 0.12, 'marimba'); },
    moves: (t) => { run(t, [1, 3, 5], 0.09, 0.2, 'marimba'); },
    ice: (t, { n = 1 }) => { for (let i = 0; i < Math.min(4, n + 1); i++) { const u = t + i * 0.035, f = 2300 + ((i * 617) % 900); osc('sine', f, u, 0.13, env(u, 0.001, 0.12, 0.08, fxBus)); hiss(u, 0.04, 0.05, 'highpass', 5000, 0.7, fxBus); } },
    chains: (t) => { [0, 0.05, 0.11].forEach((d, i) => { osc('square', 1450 + i * 380, t + d, 0.06, env(t + d, 0.001, 0.06, 0.09, fxBus)); osc('sine', 2900 + i * 510, t + d, 0.12, env(t + d, 0.001, 0.11, 0.12, fxBus)); }); },
    rattle: (t) => { [0, 0.06].forEach((d) => { osc('square', 980, t + d, 0.03, env(t + d, 0.001, 0.03, 0.14, fxBus), 800); hiss(t + d, 0.03, 0.2, 'bandpass', 3000, 2, fxBus); }); },
    goo: (t) => { [0, 0.09, 0.2].forEach((d, i) => osc('sine', 150 + i * 30, t + d, 0.1, env(t + d, 0.01, 0.09, 0.32, fxBus), 620 + i * 110)); hiss(t, 0.22, 0.1, 'lowpass', 500, 6, fxBus, 1300); },
    mop: (t) => { osc('sine', 520, t, 0.13, env(t, 0.005, 0.12, 0.4, fxBus), 260); hiss(t, 0.1, 0.1, 'lowpass', 1400, 6, fxBus, 300); },
    hatch: (t) => { hiss(t, 0.04, 0.16, 'bandpass', 2400, 1, fxBus); [0.09, 0.2, 0.29].forEach((d, i) => osc('sine', 1500 + i * 200, t + d, 0.08, env(t + d, 0.005, 0.075, 0.2, fxBus), 2300 + i * 260)); },
    crack: (t, { n = 1 }) => { hiss(t, 0.07, 0.26, 'bandpass', 1200, 1.2, fxBus, 500); osc('triangle', 260 - n * 35, t, 0.12, env(t, 0.002, 0.11, 0.4, fxBus), 90); osc('square', 700 - n * 90, t, 0.04, env(t, 0.001, 0.04, 0.12, fxBus), 300); run(t + 0.05, [n], 0, 0.12, 'bell'); },
    down: (t) => { osc('sine', 900, t, 0.5, env(t, 0.01, 0.5, 0.26, fxBus), 110); },
    up: (t) => { osc('sine', 180, t, 0.42, env(t, 0.01, 0.42, 0.34, fxBus), 1300); },
    mission: (t) => { home(t, [1, 3, 5, 8], 0.085, 0.22, 'bell'); },
    room: (t) => { home(t, [5, 5, 8], 0.13, 0.26, 'organ'); },
    boss: (t) => { const s = song || SONGS.cave; [1, 1, 1, 5].forEach((d, i) => { const m = pitch(s, d) - (s.root > 64 ? 24 : 12); PLAY.kazoo(m, t + i * 0.17, i === 3 ? 0.55 : 0.13, 0.3, fxBus); PLAY.bass(m - 12, t + i * 0.17, 0.2, 0.34, fxBus); }); },
    win: (t) => { home(t, [1, 3, 5, 8, 5, 8], 0.12, 0.24, 'organ'); home(t + 0.72, [8, 10, 12], 0, 0.15, 'bell'); [0, 0.36, 0.72].forEach((d) => { kick(t + d, 0.4, fxBus); snap(t + d, 0.15, fxBus); }); },
    lose: (t) => { home(t, [5, 4, 3, 1], 0.24, 0.2, 'whistle'); },
    star: (t, { i = 0 }) => { home(t, [[5], [8], [12]][i], 0, 0.3, 'bell'); hiss(t, 0.12, 0.05, 'highpass', 6000, 0.7, fxBus); },
    levelup: (t) => { home(t, [1, 5, 8, 10, 12], 0.06, 0.2, 'marimba'); },
  };
  let last = {}; // the same sound twice in a blink just gets loud, so skip the second
  function fx(name, o = {}) { if (!ac || !fxOn || (ac.state !== 'running' && Date.now() - woke > 600)) return; const now = ac.currentTime; if (last[name] && now - last[name] < 0.05 && !o.late) return; last[name] = now; FXS[name](now + 0.005 + (o.late || 0), o); if (o.duck) duck(o.duck); }
  // Big moments push the music down for a second.
  function duck(len) { const g = musicBus.gain, t = ac.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(MUSIC * 0.3, t, 0.03); g.setTargetAtTime(MUSIC, t + len, 0.25); }

  // The first touch switches sound on; browsers don't allow it any sooner.
  let woke = 0;
  function wake() { try { if (!ac) { if (navigator.audioSession) navigator.audioSession.type = 'ambient'; build(new (window.AudioContext || window.webkitAudioContext)()); woke = Date.now(); } if (ac.state !== 'running') ac.resume().catch(() => {}); if (!timer) timer = setInterval(pump, 60); } catch (e) { ac = null; } }
  // name: a world number, or 'secret'. Asking for what's already playing carries on.
  function music(name, o = {}) {
    const key = name === 'secret' ? name : WORLDS[name]; soft = !!o.soft; boss = !!o.boss; if (!musicOn) { song = null; songKey = key; return; }
    if (songKey === key && song) return; songKey = key; song = SONGS[key]; step = 0; chordNow = 1; if (ac) nextAt = ac.currentTime + 0.12;
  }
  function set(m, f) { fxOn = f; if (m !== musicOn) { musicOn = m; if (!m) song = null; else if (songKey) { const k = songKey; songKey = ''; music(k === 'secret' ? k : WORLDS.indexOf(k), { soft, boss }); } } }
  if (typeof document !== 'undefined') document.addEventListener('visibilitychange', () => { if (!ac) return; if (document.hidden) ac.suspend().catch(() => {}); else ac.resume().catch(() => {}); });

  // For checking: play into any audio context at full speed, with no clock.
  function record(ctx, what, o = {}) {
    const was = { ac, out, musicBus, fxBus, echo, noise, song, boss, heat, danger, soft, chordNow }; build(ctx);
    if (SONGS[what]) { song = SONGS[what]; boss = !!o.boss; danger = !!o.danger; soft = !!o.soft; heat = 0; let t = 0.05; for (let i = 0; t < o.len; i++) { if (o.busy) heat = 1; t += beat(song, i, t); } (o.also || []).forEach(([at, name, q]) => FXS[name](at, q || {})); } else { song = SONGS[o.song || 'cave']; chordNow = 1; FXS[what](0.02, o); }
    ({ ac, out, musicBus, fxBus, echo, noise, song, boss, heat, danger, soft, chordNow } = was);
  }
  return { wake, music, fx, set, record, SONGS, FXS, state: () => ({ playing: songKey, on: !!song, step, boss, soft, danger, ac: ac && ac.state }), heat: (n) => { heat = Math.min(1, heat + n); }, danger: (d) => { danger = d; } };
})();
if (typeof module !== 'undefined') module.exports = Sound;
