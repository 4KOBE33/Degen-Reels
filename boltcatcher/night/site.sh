#!/bin/sh
# Puts the whole night game in one folder: the shared files from ../web, with this folder's files over them.
set -e
here=$(cd "$(dirname "$0")" && pwd); out=${1:-$here/../web/dist}
rm -rf "$out"; mkdir -p "$out"
cp "$here"/../web/*.js "$here"/../web/*.json "$out"/
rm -f "$out"/*.test.* "$out"/package*.json
for e in js json webp bin css woff2; do
  for f in "$here"/*.$e; do if [ -e "$f" ]; then cp "$f" "$out"/; fi; done
done
cp "$here"/index.html "$here"/board.html "$out"/
