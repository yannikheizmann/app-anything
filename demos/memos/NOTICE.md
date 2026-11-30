# NOTICE — Memos demo recipe for app-anything

This directory is a *recipe*: it packages the upstream project Memos as an
app-anything app using the `binary` runtime. It contains **only files we
wrote ourselves**:

- `manifest.json` — our app-anything manifest
- `icon.png` — our generated icon (square 1024x1024 PNG)
- `prepare.sh` — our build script (downloads the pinned upstream binary
  at prepare time, overlays our files, runs `app-anything check` and
  `app-anything pack`)
- `aa-run.sh` — our launcher wrapper, written from scratch
- `frontend/index.html` — our one-page placeholder (see below)
- `NOTICE.md` — this file

Nothing from upstream is copied into this repository — no upstream source
code, no upstream assets, no upstream binaries. The Memos release binary
is downloaded **by the user** when `prepare.sh` runs, and it stays inside
the build directory (default `./build`), outside this repo.

## Upstream

- Project: Memos — https://github.com/usememos/memos
- Homepage: https://usememos.com
- Pinned release: `26.11.3`
  (https://github.com/usememos/memos/releases/tag/26.11.3)
- Binary asset used on this machine (macOS, arm64):
  `memos_26.11.3_darwin_arm64.tar.gz`, verified against the release
  `checksums.txt`. `prepare.sh` selects the matching asset for
  darwin/arm64, darwin/x86_64, linux/amd64 and linux/arm64.
- License: MIT — SPDX-License-Identifier: `MIT` —
  https://github.com/usememos/memos/blob/main/LICENSE

## Where the MIT obligations sit

Memos is MIT-licensed. This recipe does not distribute any Memos code or
binaries, so the MIT obligations are not triggered *here*: they attach to
the act of redistributing Memos itself. If you redistribute the `.aapkg`
built by `prepare.sh` — which contains the downloaded Memos binary — you
are distributing Memos and must include its MIT copyright and permission
notice with your distribution. The clean options are: share only this
recipe (nothing to include) or share the package together with the
upstream MIT notice.

## How the recipe works

- `prepare.sh [build-dir]` creates `<build-dir>/memos/`, downloads and
  checksum-verifies the pinned release binary for the current platform
  into `<build-dir>/memos/bin/memos`, copies our overlay into
  `<build-dir>/memos/app-anything/`, then runs
  `app-anything check` and `app-anything pack`. It is re-runnable.
- `aa-run.sh` maps the app-anything contract environment onto Memos:
  `PORT` → `MEMOS_PORT`, `HOST` → `MEMOS_ADDR` (so it binds loopback
  only), `APP_DATA_DIR` → `MEMOS_DATA` (all writes — the sqlite database
  and the declarative config dir — stay under the one writable
  directory the host grants). Memos does not watch stdin, so the
  wrapper owns shutdown: on stdin EOF (contract B5) or SIGTERM it stops
  the binary and exits.
- The manifest's `frontend.dist` points at `app-anything/frontend`,
  which contains our placeholder `index.html`. Memos embeds its own
  React frontend inside the release binary and serves it at `/`, so
  there is no frontend build to ship; the placeholder exists only to
  satisfy the format and documents that the UI comes from the backend.
- `backend.prebuilt` maps every target triple to the same relative path
  `bin/memos`: `prepare.sh` normalizes whichever platform binary it
  downloaded to that path. The package built on this machine therefore
  contains the binary for the machine that ran `prepare.sh`; packaging
  for another platform means running `prepare.sh` (and `pack`) there.
  On Windows the binary would additionally need to be named
  `bin/memos.exe` and the shell wrapper replaced — this recipe targets
  macOS and Linux hosts.
- Known gap, honestly noted: the `binary` runtime provider currently
  copies only the `prebuilt` entries into the package, so the `.aapkg`
  carries `backend/source/bin/memos` but not the `aa-run.sh` wrapper.
  `check` and `pack` are green; installing from the package needs the
  wrapper shipped alongside (or the packer gaining overlay support).

## Check results

- `app-anything check`: 24 rules pass, 2 skipped (target rules), 1
  warning — check exits 0.
- The warning is `AA401` (token handshake): Memos does not implement the
  `APP_TOKEN` cookie handshake, so its API answers requests without a
  token. `AA401` is warning-severity by design and does not fail the
  check; it would only fail under `--release`. All other dynamic rules
  pass: loopback-only bind (`AA203`), clean stop on stdin close
  (`AA205`), no orphans (`AA206`), writes only under `APP_DATA_DIR`
  (`AA301`, `AA302`), no wildcard CORS (`AA402`).
- `app-anything pack`: exit 0; package at
  `dist/app.memos.desktop-26.11.3.aapkg` (~83 MB, dominated by the
  upstream binary) with `backend/source/bin/memos`,
  `frontend/index.html`, `assets/icon.png` and `reports/check.json`.

## Creating installable apps

- `create … web web` is refused by design (E150): the web creator cannot
  host an app that requires `backend.process`.
- `create … desktop macos` needs the Rust toolchain (1.90 or newer) and
  the Tauri CLI (E131); neither is installed on this machine, so no
  desktop artifact was built here.
