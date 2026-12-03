#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

app="Telegram Round.app"
rm -rf "$app"
osacompile -o "$app" macos/droplet.applescript
cp tg-round.sh "$app/Contents/Resources/"
codesign --force --deep -s - "$app" 2>/dev/null
echo "Built $PWD/$app"
