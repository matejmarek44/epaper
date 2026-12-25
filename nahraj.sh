#!/usr/bin/env bash
# Uloží obrázek do samostatné větve "obraz" (vždy jen poslední verze, bez historie).
set -euo pipefail
dir=$(mktemp -d)
cp out/obrazovka.png "$dir/"
git --work-tree="$dir" checkout -q --orphan obraz-tmp
git rm -rq --cached . 
git --work-tree="$dir" add -f obrazovka.png
git -c user.name=obrazovka -c user.email=obrazovka@users.noreply.github.com --work-tree="$dir" commit -q -m obrazovka
git push -q --force origin obraz-tmp:obraz
echo "nahráno"
