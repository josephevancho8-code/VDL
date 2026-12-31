#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="$ROOT/.venv/bin/python"
OUT="$ROOT/release/macos-arm64"

mkdir -p "$OUT"

STAGE="$(mktemp -d "${TMPDIR:-/tmp}/vdl-build.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

echo "=== PREPARING APPLICATION RESOURCES ==="

"$PYTHON" - "$STAGE" <<'PY'
import shutil
import sys
from pathlib import Path

stage = Path(sys.argv[1])

ignore = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.backup*",
    "*.before*",
    "*.pre_*",
    ".DS_Store",
    ".git",
    ".venv",
    "build"
)

for name in ("vdl", "assets", "tests"):
    shutil.copytree(
        name,
        stage / name,
        ignore=ignore,
        symlinks=True
    )

(stage / "workspace").mkdir()

for name in ("os", "bus", "plane", "ship", "valet"):
    shutil.copytree(
        Path("workspace") / name,
        stage / "workspace" / name,
        ignore=ignore,
        symlinks=True
    )

for name in ("README.md", "LICENSE"):
    shutil.copy2(name, stage / name)

if any(path.is_symlink() for path in stage.rglob("*")):
    raise ValueError("Unexpected symbolic link in package resources.")

print("PASS: Clean package resources prepared")
PY

echo "=== CREATING MAC APPLICATION ICON ==="

mkdir -p "$STAGE/VDL.iconset"

for SIZE in 16 32 128 256 512; do
    DOUBLE=$((SIZE * 2))

    sips -z "$SIZE" "$SIZE" assets/vdl-studio.png \
        --out "$STAGE/VDL.iconset/icon_${SIZE}x${SIZE}.png" \
        >/dev/null

    sips -z "$DOUBLE" "$DOUBLE" assets/vdl-studio.png \
        --out "$STAGE/VDL.iconset/icon_${SIZE}x${SIZE}@2x.png" \
        >/dev/null
done

iconutil -c icns "$STAGE/VDL.iconset" \
    -o "$STAGE/VDL.icns"

echo "=== BUILDING VDL APPLICATION ==="

"$PYTHON" -m PyInstaller \
    --noconfirm \
    --clean \
    --onedir \
    --windowed \
    --name VDL \
    --target-arch arm64 \
    --osx-bundle-identifier com.dovely.vdl \
    --icon "$STAGE/VDL.icns" \
    --paths "$ROOT" \
    --collect-submodules vdl \
    --hidden-import AVFoundation \
    --hidden-import Foundation \
    --hidden-import unittest.mock \
    --add-data "$STAGE/vdl:vdl" \
    --add-data "$STAGE/assets:assets" \
    --add-data "$STAGE/workspace:workspace" \
    --add-data "$STAGE/tests:tests" \
    --add-data "$STAGE/README.md:." \
    --add-data "$STAGE/LICENSE:." \
    --distpath "$OUT/dist" \
    --workpath "$OUT/work" \
    --specpath "$OUT" \
    "$ROOT/vdl/main.py" \
    2>&1 | tee "$OUT/build.log"

bash "$ROOT/packaging/repair_macos_webengine.sh"

echo "=== APPLICATION BUILD COMPLETE ==="

du -sh "$OUT/dist/VDL.app"

echo "$OUT/dist/VDL.app"
