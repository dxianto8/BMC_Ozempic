#!/bin/sh
# Rebuild the web version and copy it into public/ (what Vercel serves).
# Run this after changing anything in game/, then commit public/.
set -e
python3 -m pip install --quiet pygbag==0.9.3 2>/dev/null || true
python3 -m pygbag --build game
mkdir -p public
cp game/build/web/index.html game/build/web/game.apk game/build/web/game.tar.gz game/build/web/favicon.png public/
echo "Done: public/ is ready to commit."
