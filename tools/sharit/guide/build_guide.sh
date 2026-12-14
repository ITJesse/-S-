#!/bin/sh
# -=S=- guide: rebuilds the icon map, S-Guide.html and S-Guide.pdf in doc/ipad/guide/.
# Edit the chapters (doc/ipad/guide/0*.md) by hand; run this after, on a Mac with Python 3,
# Xcode's swift and Google Chrome. The icon map's rows are in icon_rows.json (the pies are read
# from the app's source by rows.py), what each icon does in meanings.py, its opening text in
# icon_map_intro.md.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
GUIDE=$(cd "$HERE/../../../doc/ipad/guide" && pwd)
WORK=$(mktemp -d -t sharit_guide)
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

python3 -c "import sys; sys.path.insert(0, sys.argv[1]); from rows import all_rows; print('\\n'.join(sorted({r['image'].split()[-1] for r in all_rows() if r['image'].startswith('SF')})))" \
  "$HERE" > "$WORK/sf.txt"
swift "$HERE/sf_tiles.swift" "$WORK/sf.txt" "$WORK/sf"
python3 "$HERE/gen_icons.py" "$GUIDE" "$WORK/sf"
python3 "$HERE/build.py" "$GUIDE"
if [ -x "$CHROME" ]; then
  "$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
    --print-to-pdf="$GUIDE/S-Guide.pdf" "file://$GUIDE/S-Guide.html" 2>/dev/null
  echo "S-Guide.pdf written"
else
  echo "Google Chrome not found: S-Guide.pdf not rebuilt"
fi
