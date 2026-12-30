#!/bin/sh
# Puts the whole night game in one folder: the shared files from ../web, with this folder's files over them.
set -e
here=$(cd "$(dirname "$0")" && pwd); out=${1:-$here/../web/dist}
rm -rf "$out"; mkdir -p "$out"
cp "$here"/../web/*.js "$here"/../web/*.json "$out"/
rm -f "$out"/*.test.* "$out"/package*.json
cp "$here"/*.js "$here"/*.json "$here"/*.webp "$here"/index.html "$out"/
