# Dead Frost as a desktop app

The same game as on the web, in its own window, with no internet needed except for the world leaderboard.

- Once: `npm install`
- Play it: `npm start`
- Make a folder to hand out: `npm run pack:win`, `npm run pack:mac` or `npm run pack:linux`. It lands in `out/`.

`build.mjs` puts the whole game into a few small files and closes off the handle the checks use. `KEEP=1 npm run build` leaves it open. F11 or Alt+Enter switches full screen.

Still to do for Steam: an icon, a signed Mac build, achievements and the Steam overlay, which need a Steamworks account.
