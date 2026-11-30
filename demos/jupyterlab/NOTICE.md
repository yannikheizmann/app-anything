# NOTICE — JupyterLab app-anything demo recipe

## What this recipe is

This directory contains **only files authored for this demo recipe**:

- `manifest.json` — the app-anything manifest (our file)
- `icon.png` — the app icon, generated for this demo (our file)
- `prepare.sh` — assembles the wrapper project and runs `check`/`pack` (our file)
- `requirements.txt` — a one-line pip pin, written by us (our file)
- `aa-jupyter.py` — a small host-contract wrapper script around the JupyterLab server (our file)
- `static/index.html` — a one-line redirect page to `/lab` (our file)
- `NOTICE.md` — this file

**No upstream source code, assets, or artwork is distributed here.** The
`prepare.sh` script assembles a thin wrapper project; the user's machine
pip-installs JupyterLab itself from PyPI (`pip install
jupyterlab==4.6.6`) into an app-anything-cached virtualenv at first run.
Nothing is cloned from GitHub and nothing upstream is copied into this
repository.

## Upstream

- Project: **JupyterLab** — https://jupyterlab.org
- Source repository: https://github.com/jupyterlab/jupyterlab
- Pinned release: **v4.6.6** — https://github.com/jupyterlab/jupyterlab/releases/tag/v4.6.6
  (PyPI package `jupyterlab==4.6.6`, the version `requirements.txt` pins)
- License: **BSD-3-Clause** (SPDX license identifier: `BSD-3-Clause`) —
  https://github.com/jupyterlab/jupyterlab/blob/v4.6.6/LICENSE

## Where the BSD-3-Clause obligations sit

The BSD-3-Clause license applies to the JupyterLab software that the user
downloads from PyPI and to the Jupyter frontend served at runtime. It does
**not** apply to the files in this recipe directory, which are ours. Because
this recipe never redistributes upstream binaries or source, the BSD-3
clause-1 (copyright notice) and clause-4 (attribution) obligations are
discharged by the package the user installs: the JupyterLab distribution
itself carries its full copyright and license text, and this NOTICE.md
additionally names the upstream project, the pinned version, and the license.
If you redistribute a built `.aapkg` (which contains only our wrapper files
plus the pin), keep this NOTICE.md with it.

## Recipe notes

- The real UI is **Jupyter's own frontend, served by the jupyter-server
  backend at `/lab`** — `/` redirects to `/lab` once the server is up. The
  manifest's `frontend.dist` points at `static/`, whose one-line
  `index.html` (our file) simply refreshes to `/lab`; it exists to satisfy
  the format's frontend-dist requirements (AA101). No upstream frontend
  files are copied into the recipe.
- `aa-jupyter.py` reads the app-anything host contract environment
  (`PORT`, `HOST`, `APP_TOKEN`, `APP_DATA_DIR`, `APP_PARENT_PID`) and points
  **every writable Jupyter directory** (`JUPYTER_CONFIG_DIR`,
  `JUPYTER_DATA_DIR`, `JUPYTER_RUNTIME_DIR`, `IPYTHONDIR`, `MPLCONFIGDIR`,
  plus `--ServerApp.root_dir`) into `APP_DATA_DIR`, so dynamic rules
  AA301 (no writes in the project tree) and AA302 (no writes outside
  `APP_DATA_DIR`) pass: the sandboxed run keeps all Jupyter state inside
  the host-granted data directory. One extra trap found while testing:
  jupyter-lsp shells out to `npm prefix -g` at startup and npm writes a
  debug log under `$HOME/.npm/_logs` — the wrapper sets
  `NPM_CONFIG_CACHE=$APP_DATA_DIR/npm` (and disables LSP autodetection)
  so that write also stays inside `APP_DATA_DIR`.
- **Token auth is disabled for the demo** (`--ServerApp.token=`) because the
  dynamic probe's health request carries no token and the health path must
  answer 2xx without auth. This is why dynamic rule **AA401** ("API rejects
  requests without the token") reports a **warning**: the rule's severity is
  warning-level and the default check gate (`--fail-on error`) does not fail
  on it; it only becomes an error under `check --release`. A production
  integration would map `APP_TOKEN` to `ServerApp.token` (or the server's
  identity provider) and hand it to the UI via the documented
  `/?app_token=` handshake.
- Health path: `/api` — verified to return HTTP 200 without authentication
  as soon as the server is ready.
- `start_timeout` is 600s: inside a desktop .app the first start builds a
  private venv under `APP_DATA_DIR` from the bundled `requirements.txt`
  (a plain host `python3` has no jupyterlab); later starts reuse it and take
  a few seconds. Under `check`/`dev` the runtime provider's own venv already
  has jupyterlab, so no install happens there.
- The entry is `python3 aa-jupyter.py` (not `python`): a Finder-launched
  .app sees only the system PATH, where `python` does not exist but
  `python3` does. The provider rewrites the entry to its own venv
  interpreter for `check`/`dev`, so the two contexts never conflict.
- **Host note:** an earlier version of the Python runtime provider copied
  the interpreter when building dependency venvs, which crashed
  (`SIGABRT` in `ensurepip`) with uv-managed python-build-standalone
  interpreters. The provider now symlinks on POSIX (mirroring
  `python -m venv`) and builds this recipe's venv unattended; the cache
  slot at `~/Library/Caches/app-anything/venvs/` (keyed by the
  `requirements.txt` hash) is rebuilt from scratch if missing.
- `create`: the **web** creator refuses backend-process apps by design —
  `app-anything create <pkg> web` exits with E150 ("creator web cannot
  build web: missing backend.process") because a web target has no local
  backend process. The **desktop** creator needs the Rust toolchain, which
  is not installed on this machine — `app-anything create <pkg> desktop
  macos` exits with E131 ("the desktop creator needs cargo (Rust 1.90 or
  newer)"; `app-anything doctor` confirms Rust/Tauri CLI are missing). So
  no installable artifact was created here; both refusals are properties
  of the environment and of the format, not of the recipe.
