#!/bin/bash
# Fetch luci-theme-argon (2.3.x line for LuCI 23.05) and add the WrtMax logo.
set -euo pipefail

TOP=$(realpath "$1")
LOGO=$(realpath "$(dirname "$0")/../assets/logo.png")
SRC=$(mktemp -d)
PKG="$TOP/package/luci-theme-argon"

git clone --depth 1 --branch v2.3.1 \
  https://github.com/jerrykuku/luci-theme-argon.git "$SRC"

rm -rf "$PKG"
cp -r "$SRC" "$PKG"
rm -rf "$PKG/.git"
sed -i 's|^include .*luci\.mk|include $(TOPDIR)/feeds/luci/luci.mk|' "$PKG/Makefile"

STATIC="$PKG/htdocs/luci-static/argon"

if [ -f "$STATIC/img/argon.svg" ]; then
  {
    printf '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">'
    printf '<image width="256" height="256" href="data:image/png;base64,%s"/></svg>\n' "$(base64 -w0 "$LOGO")"
  } > "$STATIC/img/argon.svg"
else
  echo "::warning::argon.svg not found, login logo was not replaced"
fi

while IFS= read -r -d '' icon; do
  size=$(identify -format '%wx%h' "$icon[0]")
  convert "$LOGO" -resize "$size" -background none -gravity center -extent "$size" "$icon"
done < <(find "$STATIC" \( -iname '*favicon*.png' -o -iname '*icon*.png' -o -iname 'favicon.ico' \) -print0)

find "$PKG" \( -name '*.htm' -o -name '*.ut' \) -exec sed -i 's| - LuCI</title>| - WrtMax</title>|g' {} +
