#!/usr/bin/env bash
# Void AI Studios · tools directory + AIwood · 19 Nov 2026 (updated 4 Dec 2026)
# On the server:  cd /root && unzip -o voidai-aiwood-20261204.zip -d aiwood-deploy && bash aiwood-deploy/install.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SITE="${1:-/var/www/voidai.studio}"
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
[ -f "$SITE/index.html" ] || { echo "No site at $SITE"; exit 1; }

echo "== 1/3 backup of the website"
BAK="$SITE.bak.$(date +%Y%m%d-%H%M%S)"
cp -a "$SITE" "$BAK"
echo "   $BAK"

echo "== 2/3 the API service (accounts, tools directory, AIwood)"
bash "$HERE/voidtools-server/install.sh"

echo "== 2b/3 the voice engine (Void Voice Studio)"
bash "$HERE/voidtools-server/install_voice.sh" || echo "   !! the voice engine had a problem (the rest of the site is fine). Paste the lines above to Claude."

echo "== 3/3 website pages"
python3 "$HERE/patch_site.py" "$SITE"
python3 "$HERE/patch_analytics.py" "$SITE"

echo
echo "All done. Open https://voidai.studio/aiwood/"
echo "Undo the website part:  rm -rf $SITE && mv $BAK $SITE"
echo "Stop the API:           systemctl disable --now voidtools"
