#!/bin/zsh
# -=S=-: package a built iPad app as an unsigned .ipa for sideloading.
#
# Usage: release/ios/tools/package_ipa.sh <path/to/Blender.app> <out.ipa>
#
# The result carries no signature, no provisioning profile and no signer's name: whoever installs
# it signs it with their own Apple ID (Sideloadly, AltStore, SideStore, or Xcode's codesign).
# Every Mach-O file in the bundle (the app, its dylibs and Python's extension modules) is left
# unsigned, so the signing tool must sign all of them; see docs/INSTALL_IPAD.md.
set -euo pipefail

APP_IN=${1:?usage: package_ipa.sh <Blender.app> <out.ipa>}
OUT=${2:?usage: package_ipa.sh <Blender.app> <out.ipa>}
[[ -d "$APP_IN" && -f "$APP_IN/Info.plist" ]] || { echo "not an app bundle: $APP_IN" >&2; exit 2; }

STAGE=$(mktemp -d -t s-ipa)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/Payload"
ditto "$APP_IN" "$STAGE/Payload/$(basename "$APP_IN")"
APP="$STAGE/Payload/$(basename "$APP_IN")"

# The builder's profile names their team and devices: it never ships.
rm -f "$APP/embedded.mobileprovision"

# Python's build-time folder (config-3.13-*: Makefile, libpython .a, python.o) is only for compiling
# extensions, which the iPad never does. Its python.o is a Mach-O OBJECT file, and AltStore and
# SideStore's signer (ldid) stops on it: "ldid.cpp(869): _assert(): ... MH_EXECUTE || MH_DYLIB ||
# MH_DYLINKER || MH_BUNDLE" (GitHub issues 23, 31, 35, 36, 38; Sideloadly skips such files).
find "$APP" -type d -name 'config-3.*' -path '*/python*/lib/python3.*/*' -prune -exec rm -rf {} +

# Signatures name the signer's certificate (and so their Apple ID): remove every one.
echo "==> Removing signatures"
find "$APP" -type d -name _CodeSignature -prune -exec rm -rf {} +
find "$APP" -type f -print0 | while IFS= read -r -d '' f; do
  file -b "$f" | grep -q 'Mach-O' || continue
  codesign --remove-signature "$f" 2>/dev/null || true
done

# Anything left that names a signer is a fault: stop rather than publish it.
if find "$APP" -name embedded.mobileprovision -o -name _CodeSignature | grep -q .; then
  echo "a profile or signature folder is still in the bundle" >&2; exit 3
fi
left=0
while IFS= read -r -d '' f; do
  file -b "$f" | grep -q 'Mach-O' || continue
  if codesign -d "$f" > /dev/null 2>&1; then echo "still signed: ${f#$STAGE/}" >&2; left=1; fi
done < <(find "$APP" -type f -print0)
(( left == 0 )) || exit 3

# Every Mach-O must be a kind a sideloading signer signs: ldid (AltStore, SideStore) accepts only
# executables, dylibs, the dynamic linker and bundles, and refuses the whole .ipa otherwise.
bad=0
while IFS= read -r -d '' f; do
  file -b "$f" | grep -q 'Mach-O' || continue
  t=$(otool -hv "$f" 2>/dev/null | awk '/MH_MAGIC/ { print $5; exit }')
  case "$t" in EXECUTE|DYLIB|DYLINKER|BUNDLE) ;; *) echo "a Mach-O the sideloaders cannot sign ($t): ${f#$STAGE/}" >&2; bad=1 ;; esac
done < <(find "$APP" -type f -print0)
(( bad == 0 )) || exit 3

# Sideloading signers (AltStore and SideStore's AltSign) sign the app's executable, Frameworks/ and
# PlugIns/ only: a Mach-O anywhere else stays unsigned and dyld stops the app at launch (beta 1.05's
# first .ipa, made from the raw bin/Release app with 36 dylibs in Assets/lib and 59 loose Python .so).
# Give this the PACKAGED app (release/ios/tools/package_testflight.py's output), never bin/Release.
EXE=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$APP/Info.plist")
loose=0
while IFS= read -r -d '' f; do
  file -b "$f" | grep -q 'Mach-O' || continue
  r=${f#$APP/}
  [[ "$r" == "$EXE" || "$r" == Frameworks/* || "$r" == PlugIns/* ]] && continue
  (( loose < 5 )) && echo "a Mach-O outside Frameworks/ (the sideloaders leave it unsigned): $r" >&2
  loose=$((loose + 1))
done < <(find "$APP" -type f -print0)
(( loose == 0 )) || { echo "$loose Mach-O files outside Frameworks/: package the app with package_testflight.py first" >&2; exit 3; }
[[ -d "$APP/Frameworks" ]] || { echo "no Frameworks/ folder: package the app with package_testflight.py first" >&2; exit 3; }

# AltStore's re-pack turns a symlink into a small file holding the link's text: dyld then finds a
# file that is not Mach-O and stops the app at launch (beta 1.05's first .ipa: Assets/lib/libz.1.dylib,
# "slice is not valid mach-o file"). No symlinks anywhere in the app.
links=$(find "$APP" -type l)
[[ -z "$links" ]] || { echo "symlinks in the app (sideloaders break them):" >&2; echo "$links" | head -5 | sed "s#^$APP/#  #" >&2; exit 3; }

echo "==> Zipping"
mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
(cd "$STAGE" && zip -qry -X "$OUT:A" Payload)
echo "ipa: $OUT ($(du -h "$OUT" | cut -f1))"
