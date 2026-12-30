# Night version (in progress)

Always night, a flashlight, melee, and waves of the dead on an open plain. These files go over a copy of `../web`; everything else is shared.

- `outposts.js` builds the nine places beyond the mine and the crags between them.
- `tasks.js` holds the task you get each round, its reward, and the beams, rings and markers that lead to the lamps.
- `tools/` sculpts, paints and thins the zombie bodies: `all.sh 2048`, then `far.py`, then `join.py`. The paths in it are from the build machine.
- `checks/` holds the browser checks. `train.cjs` runs rings with a horde behind it and measures how tightly it bunches.
