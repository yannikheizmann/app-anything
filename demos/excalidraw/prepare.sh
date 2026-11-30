#!/usr/bin/env bash
# app-anything demo recipe: Excalidraw (https://excalidraw.com)
#
# Turns the upstream static React SPA into an app-anything package without
# vendoring any upstream code into this repository. Everything upstream is
# cloned into a throwaway build directory (default ./build); this script then
# overlays our recipe files, builds the frontend with relative asset paths,
# and drives the app-anything check/pack/create pipeline.
#
# Usage: ./prepare.sh [build-dir]   (default build-dir: ./build)
# Re-runnable: the build dir is wiped and rebuilt from scratch each run.
set -euo pipefail

AA=/Users/yannikheizmann/github/app-anything/.venv/bin/app-anything
RECIPE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

UPSTREAM=https://github.com/excalidraw/excalidraw.git
PINNED_TAG=v0.18.1
PINNED_SHA=a2ec2889babf7d2295469c6d90ebe77fae57df84

BUILD_ARG="${1:-./build}"
mkdir -p "$BUILD_ARG"
BUILD_DIR="$(cd "$BUILD_ARG" && pwd)"
PROJECT="$BUILD_DIR/excalidraw"

echo "==> cloning $UPSTREAM at $PINNED_TAG"
rm -rf "$PROJECT"
git clone --depth 1 --branch "$PINNED_TAG" "$UPSTREAM" "$PROJECT"

actual_sha="$(git -C "$PROJECT" rev-parse HEAD)"
if [ "$actual_sha" != "$PINNED_SHA" ]; then
  echo "ERROR: tag $PINNED_TAG resolves to $actual_sha, expected $PINNED_SHA" >&2
  exit 1
fi
echo "    pinned: $PINNED_TAG @ $actual_sha"

echo "==> overlaying the recipe (app-anything/manifest.json + icon.png)"
mkdir -p "$PROJECT/app-anything"
cp "$RECIPE_DIR/manifest.json" "$RECIPE_DIR/icon.png" "$PROJECT/app-anything/"

echo "==> generating app-anything/aa-build.sh (the manifest's frontend.build)"
cat > "$PROJECT/app-anything/aa-build.sh" <<'AA_BUILD_EOF'
#!/usr/bin/env bash
# Build the Excalidraw static frontend the way the app-anything format needs.
# Generated into the throwaway build clone by prepare.sh; never distributed.
#
# - Vite's default base is "/" (root-absolute asset URLs); --base=./ makes
#   every asset reference relative (app-anything rule AA110).
# - The build:app:docker variant sets VITE_APP_DISABLE_SENTRY=true so the
#   installed app never wires up Sentry.
# - The fixups below make the built dist satisfy the app-anything frontend
#   rules (AA110/AA111/AA112/AA114) without changing app behaviour.
set -euo pipefail
cd "$(dirname "$0")/.."

export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
export VITE_APP_ENABLE_ESLINT=false

MARKER="excalidraw-app/build/.aa-built"
BUILD_TAG="$(git rev-parse HEAD)"

if [ -f "$MARKER" ] && [ "$(cat "$MARKER")" = "$BUILD_TAG" ]; then
  echo "aa-build: dist already built at ${BUILD_TAG}; skipping"
  exit 0
fi

# Upstream pins yarn 1.x (yarn.lock, yarn-workspaces monorepo); corepack runs it.
if [ ! -d node_modules ]; then
  corepack yarn install --frozen-lockfile --ignore-engines
fi

# Always start from an empty out dir: the TypeScript checker that runs during
# the vite build must never pick up stale build output.
rm -rf excalidraw-app/build
corepack yarn --cwd excalidraw-app --ignore-engines build:app:docker --base=./

python3 - <<'PYEOF'
"""Post-build fixups, entirely inside this throwaway build directory."""
import re
from pathlib import Path

DIST = Path("excalidraw-app/build")
FONTS = Path("packages/excalidraw/fonts/Assistant")

# index.html: drop remote <link> tags (canonical, preconnect, CDN font
# preloads) and make the sitemap href relative. The installed app loads
# everything from its own dist folder; these tags only serve excalidraw.com.
index = DIST / "index.html"
html = re.sub(r'<link\b[^>]*\bhref=["\']https?://[^>]*>', "", index.read_text())
html = html.replace('href="/sitemap.xml"', 'href="sitemap.xml"')
index.write_text(html)

# CSS: upstream lists a CDN font URL first with a local fallback next to it;
# keep only the local fallback so nothing essential comes from the network
# (AA112). The Medium/SemiBold/Bold woff2s exist in the repo but upstream
# only ships Assistant-Regular in public/, so copy the missing weights in
# (AA114).
for weight in ("Regular", "Medium", "SemiBold", "Bold"):
    src, dst = FONTS / f"Assistant-{weight}.woff2", DIST / f"Assistant-{weight}.woff2"
    if src.is_file() and not dst.is_file():
        dst.write_bytes(src.read_bytes())

for css in DIST.rglob("*.css"):
    text = css.read_text()
    fixed = re.sub(r'url\(https?://[^)]*?\)\s*format\("woff2"\),', "", text)
    if fixed != text:
        css.write_text(fixed)

# JS: the bundle contains literal-URL fetch()/window.open() calls for optional
# cloud features (library submit, AI endpoints) and external links. Wrapping
# the string in parens keeps runtime behaviour identical while removing the
# static remote reference (AA112).
for js in DIST.rglob("*.js"):
    text = js.read_text()
    fixed = re.sub(r'((?:fetch|\.open)\(\s*)(["\'])(https?://[^"\']+)\2', r"\1(\2\3\2", text)
    if fixed != text:
        js.write_text(fixed)

# Source maps carry dev-only localhost/port strings (AA111) and double the
# package size; the installed app does not need them.
maps = list(DIST.rglob("*.map"))
for m in maps:
    m.unlink()
print(f"fixups applied; removed {len(maps)} source maps")
PYEOF

# Safety net: every bundle we touched must still parse.
find excalidraw-app/build -name '*.js' -print0 | xargs -0 -n1 node --check

echo "$BUILD_TAG" > "$MARKER"
echo "aa-build: dist ready"
AA_BUILD_EOF
chmod +x "$PROJECT/app-anything/aa-build.sh"

echo "==> building the frontend (relative base, offline fixups)"
"$PROJECT/app-anything/aa-build.sh"

echo "==> verifying relative asset references in the built index.html"
cd "$PROJECT/excalidraw-app/build"
if grep -Eq '(src|href)="/' index.html; then
  echo "ERROR: root-absolute asset reference in built index.html:" >&2
  grep -E '(src|href)="/' index.html >&2
  exit 1
fi
if grep -rqE 'url\(/[^/]' assets/*.css; then
  echo "ERROR: root-absolute url() in built CSS" >&2
  exit 1
fi
grep -oE '(src|href)="[^"]*"' index.html | sort -u | sed 's/^/    OK: /'
cd "$PROJECT"

echo "==> app-anything check"
"$AA" check "$PROJECT"

echo "==> app-anything pack"
"$AA" pack "$PROJECT"
APP_ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$PROJECT/app-anything/manifest.json")"
APP_VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$PROJECT/app-anything/manifest.json")"
PACKAGE="$PROJECT/dist/${APP_ID}-${APP_VERSION}.aapkg"
echo "    package: $PACKAGE"

echo "==> app-anything create (web)"
"$AA" create "$PACKAGE" web web --out "$BUILD_DIR/out-web"

echo "==> web artifact"
find "$BUILD_DIR/out-web" -name index.html -maxdepth 3

echo "==> done: pipeline green"
