#!/bin/sh
# prepare.sh — build the Vikunja app-anything demo project (recipe, ours).
#
# Usage: prepare.sh [build-dir]   (default: ./build)
#
# Downloads the PINNED prebuilt Vikunja release binary for the CURRENT
# platform into <build-dir>/vikunja/bin/, overlays our own recipe files
# (manifest, icon, wrapper, placeholder frontend) and runs the
# app-anything pipeline (check + pack). Safe to re-run.
#
# Upstream artifacts never land in the app-anything repository; everything
# is downloaded and assembled inside the build dir.
set -eu

REPO_TAG="v2.8.0"
RELEASE_API="https://api.github.com/repos/go-vikunja/vikunja/releases/tags/${REPO_TAG}"
AA="${AA:-/Users/yannikheizmann/github/app-anything/.venv/bin/app-anything}"
RECIPE_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="${1:-./build}"
PROJECT="$BUILD_DIR/vikunja"

os="$(uname -s)"
arch="$(uname -m)"
case "$os/$arch" in
  Darwin/arm64)   platform="darwin-10.15-arm64" ;;
  Darwin/x86_64)  platform="darwin-10.15-amd64" ;;
  Linux/aarch64)  platform="linux-arm64" ;;
  Linux/x86_64)   platform="linux-amd64" ;;
  *) echo "unsupported platform: $os/$arch" >&2; exit 1 ;;
esac

echo "==> preparing $PROJECT (upstream $REPO_TAG, asset platform: $platform)"
rm -rf "$PROJECT"
mkdir -p "$PROJECT/bin" "$PROJECT/app-anything" "$PROJECT/public" "$BUILD_DIR/tmp"

echo "==> resolving release asset via the GitHub API"
url="$(curl -fsSL --max-time 60 "$RELEASE_API" | python3 -c '
import json, sys
release = json.load(sys.stdin)
wanted = sys.argv[1]
for asset in release["assets"]:
    name = asset["name"]
    if name.startswith("vikunja-") and wanted in name and name.endswith("-full.zip"):
        print(asset["browser_download_url"])
        break
else:
    raise SystemExit(f"no vikunja *{wanted}* full.zip asset in release")
' "$platform")"
[ -n "$url" ] || { echo "could not resolve asset url" >&2; exit 1; }
echo "    $url"

echo "==> downloading and unpacking"
zip="$BUILD_DIR/tmp/vikunja-$platform.zip"
curl -fsSL --max-time 600 -o "$zip" "$url"
unzip -oq "$zip" -d "$BUILD_DIR/tmp/unpack-$platform"
bin_src="$(find "$BUILD_DIR/tmp/unpack-$platform" -type f -name "vikunja*" ! -name "*.sha256" -print -quit)"
[ -n "$bin_src" ] || { echo "no binary found in the archive" >&2; exit 1; }
cp "$bin_src" "$PROJECT/bin/vikunja"
chmod +x "$PROJECT/bin/vikunja"
rm -rf "$BUILD_DIR/tmp/unpack-$platform" "$zip"

echo "==> overlaying the recipe (ours only)"
cp "$RECIPE_DIR/manifest.json" "$PROJECT/app-anything/manifest.json"
cp "$RECIPE_DIR/icon.png" "$PROJECT/app-anything/icon.png"
cp "$RECIPE_DIR/aa-run.sh" "$PROJECT/aa-run.sh"
cp "$RECIPE_DIR/public/index.html" "$PROJECT/public/index.html"
chmod +x "$PROJECT/aa-run.sh"

echo "==> app-anything check"
"$AA" check "$PROJECT"

echo "==> app-anything pack"
"$AA" pack "$PROJECT"

echo "==> done: $PROJECT"
