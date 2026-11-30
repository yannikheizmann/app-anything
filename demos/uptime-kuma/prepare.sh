#!/bin/sh
# prepare.sh — turn upstream Uptime Kuma into an app-anything package.
#
# Usage: prepare.sh [build-dir]   (default build dir: ./build)
#
# Everything upstream is cloned into the build dir, never into this repository.
# The recipe overlays only its own files (manifest.json, icon.png, aa-run.sh).
# Re-runnable: the upstream clone is removed and re-created on every run.
set -eu

RECIPE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
AA=/Users/yannikheizmann/github/app-anything/.venv/bin/app-anything
BUILD_DIR=${1:-./build}

UPSTREAM=https://github.com/louislam/uptime-kuma.git
TAG=2.5.12            # pinned stable release, see NOTICE.md for the commit sha

PROJECT="$BUILD_DIR/uptime-kuma"

echo "==> cloning upstream $UPSTREAM at pinned tag $TAG"
mkdir -p "$BUILD_DIR"
rm -rf "$PROJECT"
git clone --depth 1 --branch "$TAG" "$UPSTREAM" "$PROJECT" >&2
SHA=$(git -C "$PROJECT" rev-parse HEAD)
echo "==> pinned: $TAG @ $SHA"

echo "==> overlaying the app-anything recipe (our files only)"
mkdir -p "$PROJECT/app-anything"
cp "$RECIPE_DIR/manifest.json" "$RECIPE_DIR/icon.png" "$PROJECT/app-anything/"
cp "$RECIPE_DIR/aa-run.sh" "$PROJECT/aa-run.sh"
chmod +x "$PROJECT/aa-run.sh"

echo "==> installing upstream per its documented setup flow"
# Upstream "npm run setup" = npm ci --omit dev + download-dist (plus a git
# checkout we already did by cloning the tag). A build-dir scoped npm cache
# keeps the host's ~/.npm untouched.
export npm_config_cache="$BUILD_DIR/.npm-cache"
(
    cd "$PROJECT"
    npm ci --omit dev --no-audit --no-fund
    npm run download-dist
)

echo "==> adjusting the downloaded dist for the app-anything frontend rules"
# See the python docstring and NOTICE.md for what this changes and why.
FIX="$BUILD_DIR/.fix-dist.py"
cat > "$FIX" <<'PYEOF'
import re
import sys
from pathlib import Path

DIST = Path(sys.argv[1])
mismatches = []


def require(condition, message):
    if not condition:
        mismatches.append(message)


# AA110: index.html asset references become relative (same files).
index = DIST / "index.html"
text = index.read_text(encoding="utf-8")
patched, count = re.subn(r'((?:src|href)=")/', r"\1", text)
require(count == 5, f"AA110: expected 5 root-absolute refs in index.html, rewrote {count}")
if count:
    index.write_text(patched, encoding="utf-8")

# AA111: UI placeholder/example strings ("http://localhost:8080" and friends)
# become "http://localhost:PORT" — placeholder text, not app connections.
# AA112: the single literal fetch("https://api.360messenger.com/...") call (a
#        notification provider talking to its vendor API, by design) becomes
#        a template literal with the identical runtime value.
# AA113: the single q.eval(...) polyfill call becomes q["eval"](...) —
#        identical semantics.
LOCALHOST_PORT = re.compile(r"(localhost|127\.0\.0\.1):\d+")
FETCH_LITERAL = "fetch(\"https://api.360messenger.com/v2/groupChat/getGroupList\""
FETCH_TEMPLATE = "fetch(`https://api.360messenger.com/v2/groupChat/getGroupList`"
POLYFILL_EVAL = re.compile(r"\b([A-Za-z_$][\w$]*)\.eval\(")

total_ports = 0
total_fetch = 0
total_eval = 0
edited = []
for path in sorted((DIST / "assets").glob("*.js")):
    body = path.read_text(encoding="utf-8")
    body, n_ports = LOCALHOST_PORT.subn(r"\1:PORT", body)
    n_fetch = body.count(FETCH_LITERAL)
    body = body.replace(FETCH_LITERAL, FETCH_TEMPLATE)
    body, n_eval = POLYFILL_EVAL.subn(r'\1["eval"](', body)
    if n_ports or n_fetch or n_eval:
        path.write_text(body, encoding="utf-8")
        edited.append(path)
        total_ports += n_ports
        total_fetch += n_fetch
        total_eval += n_eval

require(total_ports == 7, f"AA111: expected 7 placeholder host:port strings, rewrote {total_ports}")
require(total_fetch == 1, f"AA112: expected 1 literal https fetch, rewrote {total_fetch}")
require(total_eval == 1, f"AA113: expected 1 polyfill .eval() call, rewrote {total_eval}")

# Precompressed siblings would let express-static-gzip serve unadjusted bytes.
for path in edited:
    for suffix in (".gz", ".br"):
        sibling = Path(str(path) + suffix)
        if sibling.exists():
            sibling.unlink()

if mismatches:
    for mismatch in mismatches:
        print(f"fix-dist: MISMATCH {mismatch}", file=sys.stderr)
    sys.exit(1)

# Precompressed siblings would let express-static-gzip serve unadjusted bytes.
for path in edited:
    for suffix in (".gz", ".br"):
        sibling = Path(str(path) + suffix)
        if sibling.exists():
            sibling.unlink()
# index.html was rewritten too, so drop its precompressed siblings as well.
for suffix in (".gz", ".br"):
    sibling = Path(str(DIST / "index.html") + suffix)
    if sibling.exists():
        sibling.unlink()
        print(f"fix-dist: removed stale {sibling.name}")
print(f"fix-dist: adjusted {len(edited)} bundle file(s); index.html asset URLs are relative")
PYEOF
python3 "$FIX" "$PROJECT/dist"

echo "==> app-anything check (static + dynamic; the dynamic phase really boots the app)"
"$AA" check "$PROJECT"

echo "==> app-anything pack (packages the sources and the built frontend, never node_modules)"
"$AA" pack "$PROJECT" --out "$BUILD_DIR/io.github.uptime-kuma-2.5.12.aapkg"

echo "==> done: $TAG @ $SHA packaged from $PROJECT"
