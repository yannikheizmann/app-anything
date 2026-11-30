#!/bin/sh
# Prepare the Memos app-anything demo project.
#
# Usage: prepare.sh [build-dir]        (default: ./build)
#
# Flow:
#   1. create <build-dir>/memos/
#   2. download the pinned upstream release binary for the current
#      platform into <build-dir>/memos/bin/ and verify its sha256
#      against the release checksums file
#   3. copy this recipe's overlay files (manifest.json, icon.png,
#      aa-run.sh, placeholder frontend) into <build-dir>/memos/app-anything/
#   4. run `app-anything check` and `app-anything pack` on the project
#
# Re-runnable: an existing bin/memos is kept, overlay copies overwrite
# cleanly and pack rebuilds its output directory from scratch.
#
# Upstream code and binaries never land inside the app-anything
# repository; they stay inside the build directory.
set -eu

RECIPE_DIR=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
AA=/Users/yannikheizmann/github/app-anything/.venv/bin/app-anything
BUILD_DIR=${1:-./build}

# Pinned upstream release (https://github.com/usememos/memos/releases).
TAG=26.11.3
VERSION=26.11.3

case "$(uname -s)/$(uname -m)" in
  Darwin/arm64)  ASSET="memos_${VERSION}_darwin_arm64.tar.gz" ;;
  Darwin/x86_64) ASSET="memos_${VERSION}_darwin_amd64.tar.gz" ;;
  Linux/x86_64)  ASSET="memos_${VERSION}_linux_amd64.tar.gz" ;;
  Linux/aarch64) ASSET="memos_${VERSION}_linux_arm64.tar.gz" ;;
  *)
    echo "error: unsupported platform $(uname -s)/$(uname -m)" >&2
    exit 1
    ;;
esac

BASE_URL="https://github.com/usememos/memos/releases/download/${TAG}"
PROJECT="$BUILD_DIR/memos"
mkdir -p "$PROJECT/bin"

if [ ! -x "$PROJECT/bin/memos" ]; then
  ARCHIVE="$PROJECT/bin/$ASSET"
  echo "==> downloading $BASE_URL/$ASSET"
  curl -fSL --retry 3 --max-time 600 -o "$ARCHIVE" "$BASE_URL/$ASSET"
  echo "==> verifying checksum against the release checksums file"
  curl -fsSL --retry 3 --max-time 120 -o "$ARCHIVE.checksums" "$BASE_URL/checksums.txt"
  expected=$(awk -v f="$ASSET" '$2 == f {print $1}' "$ARCHIVE.checksums")
  actual=$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')
  if [ -z "$expected" ] || [ "$expected" != "$actual" ]; then
    echo "error: checksum mismatch for $ASSET" >&2
    echo "  expected: $expected" >&2
    echo "  actual:   $actual" >&2
    exit 1
  fi
  echo "==> unpacking into $PROJECT/bin/"
  tar -xzf "$ARCHIVE" -C "$PROJECT/bin"
  rm "$ARCHIVE" "$ARCHIVE.checksums"
else
  echo "==> reusing existing $PROJECT/bin/memos"
fi
chmod +x "$PROJECT/bin/memos"

echo "==> overlaying the app-anything recipe files"
mkdir -p "$PROJECT/app-anything/frontend"
cp "$RECIPE_DIR/manifest.json" "$PROJECT/app-anything/manifest.json"
cp "$RECIPE_DIR/icon.png" "$PROJECT/app-anything/icon.png"
cp "$RECIPE_DIR/aa-run.sh" "$PROJECT/app-anything/aa-run.sh"
cp "$RECIPE_DIR/frontend/index.html" "$PROJECT/app-anything/frontend/index.html"
chmod +x "$PROJECT/app-anything/aa-run.sh"

echo "==> app-anything check $PROJECT"
"$AA" check "$PROJECT"

echo "==> app-anything pack $PROJECT"
"$AA" pack "$PROJECT"

echo "==> done: package at $PROJECT/dist/"
