# Demos: your GitHub stars, on your desktop

These recipes turn five of the most-starred self-hosted webapps on GitHub into
app-anything packages — one recipe per app, each pinned to an exact upstream
release. Together they cover **every runtime the format supports** and read as
one engineer's workday:

> **Maya's Monday.** 9:00 — she opens the **Uptime Kuma** app from her dock;
> everything is green, no terminal involved. 9:15 standup — she sketches the
> new event pipeline in **Excalidraw**. 11:00 — sprint planning in **Vikunja**.
> 14:00 — churn analysis in **JupyterLab**, notebooks saved in a local folder.
> 16:00 — a memo in **Memos** before the day wraps up.
>
> Before: five IDE windows, four terminal tabs, two `docker compose` files, a
> page of `npm run dev` commands to type every morning. After: five icons in
> the dock. Zero ports to remember. Her tools behave like tools again — they're
> just *apps*.

## The recipes

Every recipe below has been run end to end (`prepare.sh` → `check` → `pack` →
`create`) on a real Mac with the pinned release, and every packaged app was
then built into a real macOS `.app` bundle, smoke-tested, and installed from
`~/Applications` — with one (Memos) launched end to end: its backend answered
`/healthz` inside the bundle and quit without leaving a process behind.

| Recipe | Upstream | Pinned | License | Stack | app-anything profile |
|---|---|---|---|---|---|
| [`excalidraw/`](excalidraw/) | [excalidraw/excalidraw](https://github.com/excalidraw/excalidraw) | `v0.18.1` | MIT | Static React SPA | `ui.static` only |
| [`uptime-kuma/`](uptime-kuma/) | [louislam/uptime-kuma](https://github.com/louislam/uptime-kuma) | `2.5.12` | MIT | Node backend + Vue | `backend.process` (node), `fs.app-data` |
| [`jupyterlab/`](jupyterlab/) | [jupyterlab/jupyterlab](https://github.com/jupyterlab/jupyterlab) | `4.6.6` | BSD-3-Clause | Python backend | `backend.process` (python), `fs.app-data` |
| [`memos/`](memos/) | [usememos/memos](https://github.com/usememos/memos) | `26.11.3` | MIT | Go binary + React | `backend.process` (binary), `fs.app-data` |
| [`vikunja/`](vikunja/) | [go-vikunja/vikunja](https://github.com/go-vikunja/vikunja) | `v2.8.0` | AGPL-3.0 | Go binary + Vue | `backend.process` (binary), `fs.app-data` |

Static frontend only, a Node.js backend, a Python backend, and a prebuilt
binary — plus three frontend framework families (React, Vue, and JupyterLab's
TypeScript frontend). One format, many stacks.

## Run one

Every recipe folder is self-contained and re-runnable:

```console
$ cd demos/uptime-kuma
$ ./prepare.sh            # clones the pinned upstream release, builds, checks, packs
$ cd build/uptime-kuma
$ ls dist/                # the .aapkg package
```

The static recipe also builds a web target:

```console
$ cd demos/excalidraw
$ ./prepare.sh
$ ls build/out-web        # a self-contained web app folder
```

Backend recipes produce a package that app-anything's desktop creator turns
into a native desktop app (the build needs a Rust toolchain; `app-anything
create dist/<package>.aapkg desktop <target>` — see the reference docs). The
resulting `.app` supervises the backend on a loopback port, serves the token
handshake, and kills the whole process tree on quit.

To simply *look inside* an app without installing anything:

```console
$ app-anything dev <build>/<project>   # runs it under the contract in a browser
```

## Licensing model — read this

Each recipe ships **only files we wrote**: an `app-anything/manifest.json`, an
icon we generated ourselves (not the upstream logo), and where needed a tiny
wrapper script and a `NOTICE.md`. **No upstream code, binaries, or artwork is
distributed in this repository.** `prepare.sh` clones or downloads the upstream
project for you, at an exact pinned release.

That keeps everyone's obligations where they belong:

- **MIT / BSD-3-Clause apps** (Excalidraw, Uptime Kuma, Memos, JupyterLab):
  your clone keeps their license file untouched; the recipe never modifies it.
- **AGPL-3.0 apps** (Vikunja): you are building and running the app for
  yourself from your own download — ordinary source-available use under their
  license. Since this repository distributes none of their code, no AGPL
  obligations attach to the recipe files.
- The per-recipe `NOTICE.md` records the pinned release, the upstream license,
  and exactly which files are ours.

The demo icons are our own artwork, drawn by `demos/icon.py` in the style of the app-anything
mark; upstream logos are trademarks of their projects and are not used here.
