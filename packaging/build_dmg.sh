#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/release/macos-arm64"

APP="$OUT/dist/VDL.app"
DMG="$OUT/VDL-2.0.0-macOS-arm64.dmg"

codesign --verify --deep --strict "$APP"

STAGE="$(mktemp -d "${TMPDIR:-/tmp}/vdl-dmg.XXXXXX")"
cleanup() {
    VERSIONS="$STAGE/VDL.app/Contents/Frameworks/PySide6/Qt/lib/QtWebEngineCore.framework/Versions"

    if [ -d "$VERSIONS" ]; then
        chmod u+w "$VERSIONS"
    fi

    rm -rf "$STAGE"
}

trap cleanup EXIT

ditto "$APP" "$STAGE/VDL.app"

ln -s /Applications "$STAGE/Applications"

codesign --verify --deep --strict "$STAGE/VDL.app"

hdiutil create \
    -volname "VDL 2.0.0" \
    -srcfolder "$STAGE" \
    -format UDZO \
    "$DMG"

hdiutil verify "$DMG"

cd "$OUT"

shasum -a 256 "$(basename "$DMG")" \
    > "$(basename "$DMG").sha256"

ls -lh "$DMG"

echo "PASS: VDL Mac disk image created"
