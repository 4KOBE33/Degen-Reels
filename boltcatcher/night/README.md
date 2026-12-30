# Dead Frost (the night version, in progress)

Always night, a flashlight, melee, and waves of the dead on an open plain. These files go over a copy of `../web`; everything else is shared.

- `outposts.js` builds the nine places beyond the mine and the crags between them.
- `tasks.js` holds the task you get each round, its reward, and the station it brings back to life; `map.js` draws the mini map.
- `scope.js` is the sight: the housing (`optic.json`, `optic_*.webp`, modelled and baked in Blender with `tools/optic_*.py`), the closer view in the glass and the blur around it.
- `tools/` sculpts, paints and thins the zombie bodies: `all.sh 2048`, then `far.py`, then `join.py`. The paths in it are from the build machine.
- `checks/` holds the browser checks. `train.cjs` runs rings with a horde behind it and measures how tightly it bunches.
