# Bonk Pack

A cute match-three game for phones. Swap icons so your pack of five creatures bonks silly monsters, and finish each room's missions while you do it. It's separate from Beat the House and shares no code with it.

Open `bonk-pack/index.html` in a browser to play. There's nothing to install or build.

| File | What's in it |
|---|---|
| `logic.js` | The rules: matching, special pieces, missions, powers, difficulty settings (`T`) |
| `art.js` | Every picture, drawn in code: icons, the pack, monsters, worlds |
| `sound.js` | All the music and sound, made in code: a tune for each world, the drums, the voices |
| `index.html` | The screens, animation and touch controls |
| `bots.js` | Bots that play every stage to check the difficulty: `node bonk-pack/bots.js` |
| `test.js` | Plays thousands of random turns looking for dead ends and stuck stages: `node bonk-pack/test.js` |
