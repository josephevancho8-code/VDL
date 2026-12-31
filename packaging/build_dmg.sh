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

SUCCESS=0

for ATTEMPT in 1 2 3; do
    echo "=== DMG attempt $ATTEMPT ==="

    if hdiutil create \\
        -ov \\
        -volname "VDL 2.0.0" \\
        -fs HFS+ \\
        -srcfolder "$STAGE" \\
        -format UDZO \\
        "$DMG" && hdiutil verify "$DMG"
    then
        SUCCESS=1
        break
    fi

    rm -f "$DMG"
    sleep 5
done

cd "$OUT"

if [ "$SUCCESS" -eq 1 ]; then
    shasum -a 256 "$(basename "$DMG")" \\
        > "$(basename "$DMG").sha256"
else
    ZIP="$OUT/VDL-2.0.0-macOS-arm64.zip"

    echo "WARNING: DMG creation unavailable; preserving application."

    ditto -c -k --sequesterRsrc --keepParent \\
        "$STAGE/VDL.app" "$ZIP"

    mkdir -p "$STAGE/verify"
    ditto -x -k "$ZIP" "$STAGE/verify"

    codesign --verify --deep --strict \\
        "$STAGE/verify/VDL.app"

    chmod u+w \\
        "$STAGE/verify/VDL.app/Contents/Frameworks/PySide6/Qt/lib/QtWebEngineCore.framework/Versions"

    shasum -a 256 "$(basename "$ZIP")" \\
        > "$(basename "$ZIP").sha256"

    ls -lh "$ZIP"

    echo "PASS: Verified Mac application ZIP created"
    exit 0
fi

ls -lh "$DMG"

echo "PASS: VDL Mac disk image created"
