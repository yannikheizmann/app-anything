#!/bin/sh
# Vikunja launcher for the app-anything backend-process contract (ours, written
# from scratch; contains no upstream code).
#
# The host starts this script with the contract environment:
#   PORT          - the port the backend must listen on
#   HOST          - the interface to bind (127.0.0.1)
#   APP_DATA_DIR  - the only writable directory (sqlite db, file uploads, logs)
#   APP_TOKEN     - host session token (Vikunja's public /api/v1/info needs none)
#   APP_PARENT_PID
#
# We translate those into Vikunja's own VIKUNJA_* configuration variables and
# exec the release binary. `exec` keeps us in the host's process group so
# SIGTERM reaches Vikunja directly and no orphan is left behind.
set -eu

data_dir="${APP_DATA_DIR:-$PWD/data}"
port="${PORT:-3456}"
host="${HOST:-127.0.0.1}"

mkdir -p "$data_dir" "$data_dir/files" "$data_dir/logs"

# Listen only on the host-assigned loopback interface and port.
export VIKUNJA_SERVICE_INTERFACE="$host:$port"

# Keep every writable location under APP_DATA_DIR.
export VIKUNJA_SERVICE_ROOTPATH="$data_dir"
export VIKUNJA_DATABASE_TYPE=sqlite
export VIKUNJA_DATABASE_PATH="$data_dir/vikunja.db"
export VIKUNJA_FILES_BASEPATH="$data_dir/files"
export VIKUNJA_LOG_PATH="$data_dir/logs"

# The backend serves the frontend itself, so no cross-origin access is needed;
# disabling CORS also avoids the wildcard Access-Control-Allow-Origin rule
# (Vikunja otherwise requires service.publicurl when CORS is on).
export VIKUNJA_CORS_ENABLE=false

exec ./bin/vikunja web
