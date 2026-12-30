// Keeps the game smooth: watches the time between frames and picks how sharp the picture can be.
/** level: effects (2 full, 1 lighter, 0 lightest), pr: most drawn pixels per screen pixel, sun: redraw the sun's shadows every n frames */
export const GEARS = [{level: 2, pr: 1.75, sun: 2}, {level: 2, pr: 1.4, sun: 2}, {level: 1, pr: 1.25, sun: 2}, {level: 1, pr: 1, sun: 3}, {level: 0, pr: .9, sun: 3}, {level: 0, pr: .7, sun: 4}, {level: 0, pr: .55, sun: 4}];
export function makePace(start = 3, now = 0) {
  let gear = start, best = 0, got = [], good = 0, rest = 12, before = 0, dull = 0, held = false, mid = 0, quiet = 0, hitch = false;
  const to = g => { gear = g; got = []; rest = 12; good = 0 };
  return {get gear() { return gear }, get ms() { return mid }, set(g) { to(g); held = false; before = dull = best = 0 },
    /** Tell it how long the last frame took. True when the gear changed. */
    tick(ms) {
      if (ms > 400 && !hitch) { hitch = true; got = []; return false } hitch = ms > 400;      // one long gap is a hitch or a hidden tab; several in a row is a slow machine
      ms = Math.min(ms, 1500); if (rest > 0) { rest -= ms > 100 ? 6 : 1; return false } got.push(ms); quiet += ms;
      if (got.length < 24 && !(got.length >= 3 && got.reduce((a, b) => a + b) > 600)) return false;
      const s = got.sort((a, b) => a - b); mid = s[s.length >> 1]; const rough = s[s.length * .85 | 0]; got = [];
      if (mid > 21 && !held) {
        // two steps down that change nothing: the screen or the browser sets the pace, not the picture. Go back up and stay.
        if (before && mid < 40 && mid > before * .92) { if (++dull >= 2) { held = true; const up = Math.max(0, gear - dull); to(up); return true } } else dull = 0;
        before = mid; best = Math.max(best, gear + 1); quiet = 0; if (gear >= GEARS.length - 1) return false; to(Math.min(GEARS.length - 1, gear + (mid > 45 && !dull ? 2 : 1))); return true;
      }
      if (mid <= 21) { before = 0; dull = 0; if (held && mid < 18) held = false; good = rough < 21 ? good + 1 : 0; if (quiet > 90000 && best > 0) { best--; quiet = 0 } if (good >= 6 && gear > best) { to(gear - 1); return true } } return false;
    }};
}
