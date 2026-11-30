# Vikunja demo recipe — NOTICE

This directory is an app-anything **demo recipe** that turns the upstream
project *Vikunja* into an app-anything package using the **binary runtime**
(the prebuilt release binary; no Go toolchain involved).

## Upstream

- **Project:** Vikunja — the self-hosted to-do / kanban manager
- **Repository:** <https://github.com/go-vikunja/vikunja>
- **Homepage:** <https://vikunja.io>
- **Pinned release:** [`v2.8.0`](https://github.com/go-vikunja/vikunja/releases/tag/v2.8.0)
  (latest stable at the time of writing)
- **Binary asset used (macOS, arm64):**
  `vikunja-v2.8.0-darwin-10.15-arm64-full.zip` — the *full* build, which
  embeds the Vue frontend in the Go binary and serves it at `/`. The binary
  is fetched from the release download URL at prepare time; its published
  SHA-256 is `02b0b3966ab201c3bea40edfe32a1c470214671cba99383cb262d36012acc000`
  (also shipped in the release as `…-arm64.sha256`).
- **License:** AGPL-3.0 — SPDX id `AGPL-3.0-only` per upstream's choice of
  license text (the release ships the AGPL-3.0 `LICENSE` file); see
  <https://www.gnu.org/licenses/agpl-3.0.html> and
  <https://spdx.org/licenses/AGPL-3.0-only.html>.

## What this recipe ships — and what it does not

This recipe ships **only our own files**, written from scratch for this demo:

- `manifest.json` — the app-anything manifest
- `icon.png` — our generated icon
- `aa-run.sh` — our launcher wrapper (a handful of `export` lines + `exec`)
- `public/index.html` — our one-page placeholder
- `prepare.sh` — our build script
- `NOTICE.md` — this file

It **never distributes upstream code or binaries**. No upstream source file,
build artifact, license text or configuration sample is copied into this
repository or into the package. `prepare.sh` downloads the pinned release
binary **from upstream's own release page at prepare time**, on behalf of the
user, directly into the build directory *outside* this repository
(`build/vikunja/bin/vikunja` by default). Users obtain the binary from
upstream themselves; nothing of Vikunja's is redistributed by this recipe.

### AGPL note

Vikunja is licensed under the AGPL-3.0. The user runs the app **for
themselves**, unmodified, from **their own download** of the published
release binary — ordinary AGPL source-available use, no conveyance of
upstream code by us. Our recipe files carry **no upstream code**; the only
files this recipe contributes are the ones listed above, all authored for
this demo. Anyone can fetch the corresponding sources from
<https://github.com/go-vikunja/vikunja> at tag `v2.8.0`.

## Implementation notes

### Frontend

The pinned release ships a single self-contained binary — the Vue frontend
is **embedded** in the binary (verified: `GET /` returns the app's HTML with
no `public/` folder on disk). app-anything's format requires an
`index.html` in `frontend.dist`, so the overlay ships a one-line
**ours-only** placeholder at `public/index.html`, with
`frontend.served_by: "backend"` (the Vikunja binary serves the real frontend
at `/`).

### Prebuilt map

All four triples in `backend.prebuilt`
(`aarch64-apple-darwin`, `x86_64-apple-darwin`, `x86_64-unknown-linux-gnu`,
`x86_64-pc-windows-msvc`) point at the same relative path `bin/vikunja`:
`prepare.sh` downloads the correct binary **for the machine it runs on**,
so there is only ever one binary file present. Consequence: a package built
on this macOS/arm64 host carries the arm64 binary even though the manifest
names the other triples; rebuild on each target platform. (On Windows the
runtime would expect `bin/vikunja` to be the `vikunja.exe` PE binary; note
that `prepare.sh`'s wrapper script also relies on a POSIX shell, so the
non-Windows triples are the realistic targets of this demo.)

### Wrapper (`aa-run.sh`)

The host starts the backend with `PORT`, `HOST=127.0.0.1`, `APP_TOKEN`,
`APP_DATA_DIR` (the only writable directory) and `APP_PARENT_PID`. The
wrapper translates the contract into Vikunja's own `VIKUNJA_*` env vars and
`exec`s the binary:

| Contract                 | Vikunja env                                            |
| ------------------------ | ------------------------------------------------------ |
| `HOST` + `PORT`          | `VIKUNJA_SERVICE_INTERFACE=127.0.0.1:$PORT`            |
| `APP_DATA_DIR` (storage) | `VIKUNJA_SERVICE_ROOTPATH=$APP_DATA_DIR`               |
| sqlite database          | `VIKUNJA_DATABASE_TYPE=sqlite`, `VIKUNJA_DATABASE_PATH=$APP_DATA_DIR/vikunja.db` |
| file uploads             | `VIKUNJA_FILES_BASEPATH=$APP_DATA_DIR/files`           |
| log files                | `VIKUNJA_LOG_PATH=$APP_DATA_DIR/logs`                  |
| CORS                     | `VIKUNJA_CORS_ENABLE=false` (same-origin frontend; Vikunja otherwise requires `service.publicurl` when CORS is on, and an over-broad policy could trip the wildcard-CORS rule) |

Verified behaviour (manual run + `app-anything check`): the binary listens on
`127.0.0.1:$PORT`, returns **200** on the health path `/api/v1/info` (a
public info endpoint — confirmed `200 OK` with no `Access-Control-Allow-Origin`
header), writes only under `APP_DATA_DIR` (sqlite db + wal/shm), and exits
cleanly on SIGTERM with no orphans.

### Known warnings and limitations

- **AA401 (token handshake) is WARNING-only by design.** Vikunja's
  `/api/v1/info` is a public, unauthenticated info endpoint, so the probe
  reports the token as "absent". `app-anything check` still exits 0; the
  rule escalates to an error only under `--release`, which is not used here.
- **`create` for web is refused** for backend-process apps by design:
  `app-anything create <pkg> web` exits 1 with
  `E150: creator web cannot build web: missing backend.process` — the web
  creator does not handle apps whose frontend is served by a local backend
  process.
- **`create` for desktop** is blocked on this machine by the missing Rust
  toolchain: `app-anything create <pkg> desktop macos` exits 3 with
  `E131: the desktop creator needs cargo (Rust 1.90 or newer)` (see
  `app-anything doctor`). So no installable desktop artifact was produced in
  this demo run; the pipeline through `pack` (`.aapkg`) is green.
