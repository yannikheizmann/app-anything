#!/bin/sh
# Memos app-anything launcher.
#
# Our file, written from scratch for this demo recipe: it is not part of
# upstream Memos and contains no upstream code.
#
# It maps the app-anything host contract onto Memos' environment:
#   PORT        -> MEMOS_PORT      (the host owns the port)
#   HOST        -> MEMOS_ADDR      (the contract host is 127.0.0.1; Memos
#                                  must not bind every interface)
#   APP_DATA_DIR-> MEMOS_DATA      (the only writable directory; Memos
#                                  keeps its sqlite database there)
#
# Memos does not watch stdin, so this wrapper owns shutdown (contract B5):
# when the host closes stdin, or sends SIGTERM, the binary is stopped
# before the wrapper exits with status 0.
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)

export MEMOS_PORT="${PORT:-8081}"
export MEMOS_ADDR="${HOST:-127.0.0.1}"
export MEMOS_DATA="${APP_DATA_DIR:?the host must set APP_DATA_DIR}"
export MEMOS_CONFIG_DIR="${MEMOS_DATA}/config"
mkdir -p "${MEMOS_CONFIG_DIR}"

child=

shutdown() {
  trap - TERM INT
  if [ -n "$child" ]; then
    kill -TERM "$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
  fi
  exit 0
}

trap shutdown TERM INT

"$here/bin/memos" &
child=$!

# Contract B5: the host closes stdin to stop the backend.
while IFS= read -r _ignored; do
  :
done

shutdown
