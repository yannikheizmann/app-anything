#!/usr/bin/env bash
# Assemble the app-anything wrapper project for JupyterLab, run the
# app-anything check pipeline against it and build the .aapkg package.
#
# Usage: ./prepare.sh [build-dir]   (default: ./build)
#
# Re-runnable: the project dir is rebuilt from scratch on every run.
set -euo pipefail

RECIPE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AA="/Users/yannikheizmann/github/app-anything/.venv/bin/app-anything"
UPSTREAM_TAG="v4.6.6"
UPSTREAM_VERSION="4.6.6"

BUILD_DIR="${1:-./build}"
PROJECT="$BUILD_DIR/jupyterlab-project"

mkdir -p "$PROJECT"

if [ ! -x "$AA" ]; then
  echo "app-anything CLI not found at: $AA" >&2
  exit 1
fi

rm -rf "$PROJECT"
mkdir -p "$PROJECT/app-anything" "$PROJECT/static"

cp "$RECIPE_DIR/manifest.json"      "$PROJECT/app-anything/manifest.json"
cp "$RECIPE_DIR/icon.png"           "$PROJECT/app-anything/icon.png"
cp "$RECIPE_DIR/requirements.txt"   "$PROJECT/requirements.txt"
cp "$RECIPE_DIR/aa-jupyter.py"      "$PROJECT/aa-jupyter.py"
cp "$RECIPE_DIR/static/index.html"  "$PROJECT/static/index.html"

echo "==> assembled project at $PROJECT (JupyterLab $UPSTREAM_VERSION, upstream tag $UPSTREAM_TAG)"
echo "==> running app-anything check (first run pip-installs jupyterlab into a cached venv; this can take several minutes)"
"$AA" check "$PROJECT"

echo "==> running app-anything pack"
"$AA" pack "$PROJECT"

echo "==> done"
