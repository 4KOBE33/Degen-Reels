# The leaderboard

`fn/board.mjs` is the Netlify function behind `/api/frost`, bundled from the other files here. Times are kept in Netlify Blobs, one entry for each run.

- Test: `node test.mjs`
- Rebuild after a change: `npm install && npm run build`
- Public page: `/board.html`. Owner's page: `/board.html#owner`, which asks for the value of the `FROST_KEY` environment variable set on Netlify (scope: Functions). Without that variable the owner's page stays shut.
- Release: change the text in `../RELEASE` and push. Other pushes do not rebuild the site.
