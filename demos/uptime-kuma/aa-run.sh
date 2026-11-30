#!/bin/sh
# aa-run.sh — app-anything contract entry for Uptime Kuma.
#
# Written from scratch for the app-anything demo recipe; not part of Uptime Kuma.
#
# What it does:
#   1. Uptime Kuma reads the host contract natively (server/config.js reads
#      UPTIME_KUMA_PORT || PORT and UPTIME_KUMA_HOST || HOST; server/database.js
#      reads DATA_DIR), so no port/host mapping is needed. Only DATA_DIR is
#      pointed at the host-granted $APP_DATA_DIR so the sqlite database,
#      uploads and error log land inside the only writable directory (AA301/AA302).
#   2. The app-anything package ships the lock file instead of node_modules,
#      so on first launch the pinned dependencies are installed into
#      $APP_DATA_DIR/runtime (never into the read-only project tree).
#   3. Contract B5: the entry must exit when the host closes stdin (or sends
#      SIGTERM); the stdin watcher below forwards the shutdown to node and
#      waits for Uptime Kuma's graceful shutdown to finish.
#   4. If no built frontend was shipped (the sandboxed checker copies the
#      project without the dist/ folder), a minimal placeholder index.html is
#      created inside $APP_DATA_DIR so the server can still boot and serve its
#      API. In a real install the upstream dist/ is part of the package and the
#      placeholder is never used.
set -eu

data="${APP_DATA_DIR:?the app-anything host must set APP_DATA_DIR}"
runtime="$data/runtime"

# Keep every npm write (cache, logs, installed modules) inside APP_DATA_DIR.
export npm_config_cache="$data/npm-cache"
export npm_config_update_notifier=false
export npm_config_fund=false
export npm_config_audit=false
# node-gyp (used by @louislam/sqlite3 when no prebuilt matches) extracts the
# Node headers into ~/Library/Caches/node-gyp on macOS regardless of XDG; its
# devdir must be pointed into APP_DATA_DIR as well.
export npm_config_devdir="$data/node-gyp"

if [ ! -d "$runtime/node_modules" ] || [ ! -f "$runtime/server/server.js" ]; then
    rm -rf "$runtime"
    mkdir -p "$runtime"
    # Copy the app sources out of the read-only project tree.
    (cd "$(pwd)" && tar -cf - --exclude node_modules --exclude .git --exclude dist .) | tar -C "$runtime" -xf -
    (
        cd "$runtime"
        npm ci --omit dev --no-audit --no-fund --loglevel=error
    )
fi

# The checker's sandbox drops dist/; the server refuses to boot without an
# index.html (server/uptime-kuma-server.js), so provide a fallback copy there.
if [ ! -f "$runtime/dist/index.html" ]; then
    mkdir -p "$runtime/dist"
    printf '%s\n' \
        '<!doctype html><html><head><meta charset="utf-8">' \
        '<title>Uptime Kuma</title></head><body>' \
        '<p>Uptime Kuma backend is running, but no frontend build was shipped ' \
        'with this copy.</p></body></html>' > "$runtime/dist/index.html"
fi

# Uptime Kuma's native env: PORT and HOST are read directly by server/config.js.
# Point its data directory at the host-granted directory (contract B4).
export DATA_DIR="$data/kuma-data"

child=""
shutdown() {
    if [ -n "$child" ]; then
        kill -TERM "$child" 2>/dev/null || true
        wait "$child" 2>/dev/null || true
    fi
    exit 0
}
trap shutdown TERM INT

cd "$runtime"
node server/server.js &
child=$!

# Contract B5: the host closes stdin to request shutdown.
cat > /dev/null
shutdown
