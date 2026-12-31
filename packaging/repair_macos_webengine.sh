#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

OUT="$ROOT/release/macos-arm64"
APP="$OUT/dist/VDL.app"

QT_ROOT="$(.venv/bin/python -c \
'import PySide6; from pathlib import Path; print(Path(PySide6.__file__).parent / "Qt")')"

SOURCE="$QT_ROOT/lib/QtWebEngineCore.framework"

FRAMEWORK="$APP/Contents/Frameworks/PySide6/Qt/lib/QtWebEngineCore.framework"

test -d "$SOURCE/Versions/A"
test -d "$FRAMEWORK"

STAGE="$(mktemp -d "$OUT/webengine-repair.XXXXXX")"
CANDIDATE="$STAGE/QtWebEngineCore.framework"

mkdir -p "$CANDIDATE/Versions"

echo "=== RESTORING ORIGINAL FRAMEWORK ==="

ditto "$SOURCE/Versions/A" \
      "$CANDIDATE/Versions/A"

ln -s A "$CANDIDATE/Versions/Current"

for ITEM in QtWebEngineCore Resources Helpers; do
    test -e "$CANDIDATE/Versions/A/$ITEM"

    ln -s "Versions/Current/$ITEM" \
          "$CANDIDATE/$ITEM"
done

echo "=== VERIFYING BROWSER RESOURCES ==="

test -x "$CANDIDATE/Helpers/QtWebEngineProcess.app/Contents/MacOS/QtWebEngineProcess"

test -f "$CANDIDATE/Resources/qtwebengine_resources.pak"

if [ ! -f "$CANDIDATE/Resources/qtwebengine_locales/en-US.pak" ]; then
    LOCALE="$(find "$QT_ROOT" -type f -name en-US.pak | head -1)"

    test -n "$LOCALE"

    ditto "$(dirname "$LOCALE")" \
        "$CANDIDATE/Resources/qtwebengine_locales"
fi

echo "=== INSTALLING CORRECTED FRAMEWORK ==="

mv "$FRAMEWORK" "$STAGE/original-framework"

mv "$CANDIDATE" "$FRAMEWORK"

HELPER="$FRAMEWORK/Versions/A/Helpers/QtWebEngineProcess.app"

ENTITLEMENTS="$HELPER/Contents/Resources/QtWebEngineProcess.entitlements"

test -f "$ENTITLEMENTS"

echo "=== SIGNING BROWSER HELPER ==="

codesign --force --sign - \
    --entitlements "$ENTITLEMENTS" \
    "$HELPER"

echo "=== SIGNING FRAMEWORK ==="

codesign --force --sign - "$FRAMEWORK"

echo "=== SIGNING VDL APPLICATION ==="

codesign --force --sign - "$APP"

chmod a-w "$FRAMEWORK/Versions"

echo "=== VERIFYING APPLICATION ==="

codesign --verify --deep --strict "$APP"

echo "PASS: Application framework and signatures verified"

echo "Original framework backup: $STAGE"
