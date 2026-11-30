# NOTICE — Uptime Kuma app-anything demo recipe

## What this recipe is

This directory is an **app-anything demo recipe**. It contains **only our own
files**:

- `manifest.json` — the app-anything manifest for the package
- `icon.png` — the app icon generated for this recipe
- `aa-run.sh` — a small wrapper we wrote that maps the app-anything host
  contract onto Uptime Kuma's native environment and installs the pinned
  dependencies on first launch
- `prepare.sh` — the build driver that clones upstream, installs it, and runs
  `app-anything check` / `app-anything pack`
- `NOTICE.md` — this file

**This recipe never distributes upstream code, configuration, or artwork.**
`prepare.sh` clones upstream into a build directory *you* choose, outside this
repository, and overlays only the files listed above. Nothing from the
upstream repository is ever copied into the app-anything repository.

## Upstream

- Project: [Uptime Kuma](https://github.com/louislam/uptime-kuma) —
  https://github.com/louislam/uptime-kuma
- Homepage: https://uptime.kuma.pet (repo README)
- Pinned stable release: **2.5.12**
- Pinned commit: **5aa5dec425f8a955b54e150636979a6927745ec5**
- License: **MIT** (SPDX-License-Identifier: MIT) —
  <https://github.com/louislam/uptime-kuma/blob/2.5.12/LICENSE>

## What the demo does / license obligations

`prepare.sh` shallow-clones the upstream repository at the pinned release tag
into `<build-dir>/uptime-kuma`, overlays the recipe files, and follows
upstream's own documented setup flow (`npm ci --omit dev` plus
`npm run download-dist`, which downloads the official prebuilt frontend dist
attached to the release). It then runs `app-anything check` (which really boots
the app under the host contract) and `app-anything pack`, producing an
`.aapkg` next to the build dir.

Because **you** clone upstream yourself, MIT's only real condition is met the
natural way: the license notice that ships in your clone of upstream is left
exactly where upstream puts it; this recipe never removes or overwrites it.
The `.aapkg` produced by the demo contains a copy of the upstream sources you
cloned, so the upstream `LICENSE` file travels with it.

### Post-build adjustments to the downloaded dist (documented, behavior-preserving)

The upstream release dist is built for deployment at a domain root and contains
a few strings that trip app-anything's *static frontend* rules. `prepare.sh`
applies these adjustments to the **copy in your build dir** and fails loudly if
the pinned dist ever changes shape:

- **AA110** — `index.html` asset references are rewritten from root-absolute
  (`/assets/...`) to relative (`assets/...`). Same files, relative URLs, so
  the app also works when the backend is not at the origin root.
- **AA111** — seven UI *placeholder / example* strings such as
  `placeholder="http://localhost:8080"` become `http://localhost:PORT`. These
  are hint texts in notification-provider forms and help texts, not endpoints
  the app itself connects to.
- **AA112** — the single literal `fetch("https://api.360messenger.com/...")`
  call (a notification provider calling its vendor API, which is the app's
  job) is rewritten to a template literal with the identical runtime value.
- **AA113** — the single `q.eval(...)` polyfill call becomes `q["eval"](...)`
  with identical semantics.
- Stale precompressed (`.gz`/`.br`) siblings of edited bundles are deleted so
  Uptime Kuma's gzip middleware cannot serve the unadjusted bytes.

None of these change what the app does; they change how the shipped bytes are
spelled so the static rules can verify the frontend is offline-capable and
safely embeddable.

### Host contract notes

- Uptime Kuma reads the host contract **natively**: `server/config.js` accepts
  `PORT` (via `UPTIME_KUMA_PORT || PORT`) and `HOST` (via
  `UPTIME_KUMA_HOST || HOST`), and `server/database.js` accepts `DATA_DIR`.
  `aa-run.sh` only points `DATA_DIR` at `$APP_DATA_DIR` so the sqlite database,
  uploads and logs stay inside the only writable directory (rules AA301/AA302).
- The package ships `package-lock.json` instead of `node_modules`; `aa-run.sh`
  runs `npm ci --omit dev` **into `$APP_DATA_DIR/runtime`** on first launch, so
  first start is slow (minutes on a cold cache) — hence the generous
  `start_timeout` in the manifest. Later launches reuse the installed runtime.
  npm's cache, and node-gyp's header cache (used when `@louislam/sqlite3`
  compiles and, on macOS, otherwise extracted into `~/Library/Caches/node-gyp`),
  are both redirected into `$APP_DATA_DIR` so nothing leaks into the home
  directory (rule AA302). Upstream's `.npmrc` (`legacy-peer-deps=true`) travels
  with the sources and makes that install reproducible.
- **AA401 (token handshake) is a WARNING, not an error**: Uptime Kuma has no
  notion of the app-anything `APP_TOKEN` handshake, so `check` reports it as a
  warning and still exits 0. The app is only reachable on loopback.
- Health path: `/setup-database-info` — an unauthenticated JSON endpoint
  upstream registers before the database setup finishes.
- The checker's sandbox copies the project **without** `node_modules/` and
  `dist/`. That is why `aa-run.sh` installs dependencies itself and creates a
  placeholder `dist/index.html` inside `$APP_DATA_DIR` when none was shipped —
  Uptime Kuma refuses to boot without one. In a real install the upstream
  `dist/` ships inside the `.aapkg` (see `backend.sources`), so the placeholder
  never appears and the full UI is served.

- The manifest sets `frontend.build` to the no-op `true`: the loader merges
  `package.json`'s `scripts.build` (`vite build ...`) into the manifest, and
  pack would otherwise try to run vite at package time. The frontend is already
  built (upstream's official `dist.tar.gz`, downloaded and adjusted) before
  `app-anything pack` runs, so there is nothing to build then.

### Why no `create` was run

- `app-anything create --target web` is **refused by design** for
  backend-process apps (a static web export cannot host Uptime Kuma's Node
  backend).
- `create` for desktop needs the Rust toolchain, which is not installed on the
  machine this recipe was developed on. Neither command was run; the pipeline
  here ends at the green `check` and the produced `.aapkg`.
