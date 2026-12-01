<p align="center">
  <img src="demos/uptime-kuma/icon.png" width="56" alt="Uptime Kuma demo icon">
  <img src="demos/excalidraw/icon.png" width="56" alt="Excalidraw demo icon">
  <img src="demos/vikunja/icon.png" width="56" alt="Vikunja demo icon">
  <img src="demos/jupyterlab/icon.png" width="56" alt="JupyterLab demo icon">
  <img src="demos/memos/icon.png" width="56" alt="Memos demo icon">
</p>

<h1 align="center">app-anything</h1>

<p align="center"><b>Any web app. A real app.</b></p>

<p align="center">
  One versioned app format in the middle, many creators around it.<br>
  Describe a web project once, check it against a rule catalogue,<br>
  and build installable desktop, web and mobile apps from the same package.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-6965DB?style=flat-square&labelColor=16131F"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-6965DB?style=flat-square&labelColor=16131F">
  <img alt="Runtime dependencies: 0" src="https://img.shields.io/badge/runtime%20deps-0-6965DB?style=flat-square&labelColor=16131F">
  <a href="https://github.com/yannikheizmann/app-anything/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/yannikheizmann/app-anything/actions/workflows/ci.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="https://yannikheizmann.github.io/app-anything/">Website</a> ·
  <a href="https://yannikheizmann.github.io/app-anything/trailer.html">Trailer</a> ·
  <a href="https://yannikheizmann.github.io/app-anything/docs/">Documentation</a> ·
  <a href="demos/">Demos</a> ·
  <a href="spec/format.md">Format specification</a>
</p>

<p align="center">
  <a href="https://yannikheizmann.github.io/app-anything/trailer.html"><img src="site/assets/trailer-poster.jpg" width="900" alt="app-anything trailer, the Excalidraw scene: at 9:15 Maya sketches an events, queue, workers, warehouse pipeline in Excalidraw, opened from a dock of five app icons. The trailer follows her Monday through Uptime Kuma, Excalidraw, Vikunja, JupyterLab and Memos."></a>
  <br>
  <a href="https://yannikheizmann.github.io/app-anything/trailer.html"><b>▶ Watch the trailer — plays in your browser</b></a>
</p>

---

Five of the most-starred self-hosted web apps on GitHub, each pinned to an
exact upstream release, packed with app-anything and built into real macOS
`.app` bundles. Installed to `~/Applications`. Launched from the dock. No
terminal, no `docker compose`, no port to remember.

| | App | Pinned release | License | Stack |
|---|---|---|---|---|
| <img src="demos/uptime-kuma/icon.png" width="32" alt=""> | **Uptime Kuma** | `2.5.12` | MIT | Node backend + Vue |
| <img src="demos/excalidraw/icon.png" width="32" alt=""> | **Excalidraw** | `v0.18.1` | MIT | Static React SPA |
| <img src="demos/vikunja/icon.png" width="32" alt=""> | **Vikunja** | `v2.8.0` | AGPL-3.0 | Go binary + Vue |
| <img src="demos/jupyterlab/icon.png" width="32" alt=""> | **JupyterLab** | `4.6.6` | BSD-3-Clause | Python backend |
| <img src="demos/memos/icon.png" width="32" alt=""> | **Memos** | `26.11.3` | MIT | Go binary + React |

Static frontend only, a Node.js backend, a Python backend and a prebuilt Go
binary: every runtime the format supports, one format for all of them.
The recipes are in [`demos/`](demos/).

## What it is

A web app borrows two things it never has to think about: the user's browser
and the developer's server. An installable app has to bring both itself, plus
a supervised backend process, a data directory, an icon, and a clean exit.
app-anything puts **one format** between web projects and platforms, the way
ONNX sits between training frameworks and runtimes. Many kinds of project fan
in, one package sits in the middle, and many creators fan out:

<p align="center">
  <img src="site/assets/funnel.png" width="800" alt="Diagram: five kinds of web project (React SPA, Node API, Python server, Go binary, static site) converge through init and check into one .aapkg package; create fans that package out to a desktop .app for macOS, Windows and Linux, a web app in the browser, and a mobile app for Android and iOS.">
</p>

- **The format** is a frozen, versioned manifest contract: an
  `app-anything/manifest.json`, a 1024 px icon, a declared set of
  capabilities (`ui.static`, `backend.process`, `fs.app-data`, …) and a
  runtime contract every backend and every host must obey.
- **`check`** runs a catalogue of 27 conformance rules, static and dynamic:
  it actually starts your backend on a host-chosen port, polls its health
  path, performs the token handshake, closes stdin and counts survivors.
- **`pack`** writes a deterministic `.aapkg` package: the built frontend, the
  backend as source plus lock file, and the check report.
- **`create`** hands the package to a **creator**, a plugin that builds one
  platform. Reference creators: desktop (Tauri, macOS · Windows · Linux),
  web, and mobile (Capacitor, Android · iOS). A creator that cannot honour a
  required capability says so *before* building, by rule ID.

## Quickstart

app-anything needs Python 3.11+ and [uv](https://docs.astral.sh/uv/). The
core package has zero runtime dependencies.

```console
$ git clone https://github.com/yannikheizmann/app-anything.git
$ cd app-anything
$ uv sync
$ uv run app-anything --version
app-anything 0.1.0
```

Port the bundled Python example. Copy it first; `init` writes the manifest:

```console
$ cp -r examples/python-http notes && cd notes
$ uv run app-anything init --answer id=dev.maya.notes --answer name=Notes --answer version=0.1.0 .
wrote app-anything/manifest.json

$ uv run app-anything check .
25 passed, 0 failed, 2 skipped, 0 internal

$ uv run app-anything probe .
started: True ready: True stop: clean survivors: 0
health: 200 external: False token: handshake browser: False wildcard-cors: False
writes: project=0 home=0 stdout-lines=0

$ uv run app-anything pack .
packed …/notes/dist/dev.maya.notes-0.1.0.aapkg
```

The web creator cannot host a process backend, and the checker tells you
before any build work happens:

```console
$ uv run app-anything check --target web .
FAIL  AA601 A creator can build the requested target with every required capability [error]
        -: web cannot build web: missing backend.process
```

The desktop creator can. With a Rust toolchain and the Tauri CLI installed
(`app-anything doctor` reports what is missing):

```console
$ uv run app-anything create dist/dev.maya.notes-0.1.0.aapkg desktop macos
```

The ten-minute [tutorial](docs/tutorials/port-your-first-app.md) walks the
whole loop, `init → check → probe → check --target → pack → create`, and is
executed by the test suite so it cannot silently rot.

## For agents

Everything above is built to be driven by a coding agent as much as by a
person. The repository ships two entry points, and the rule catalogue gives
the agent a way to prove its work.

**The porting skill.** [`skills/app-anything-port/SKILL.md`](skills/app-anything-port/SKILL.md)
is an installable agent skill: copy the `skills/app-anything-port/` folder into
your agent's skills directory. It walks the agent through the loop (`init`,
`check --format json`, fix one rule at a time, `probe`, `check --target`,
`pack`, `create`), tells it to read each rule's rationale and fix with
`app-anything explain <rule-id>` instead of guessing, and lists when to stop
and ask a human: the app's identity, signing and update feeds, a target the
declared capabilities rule out, and deleting anything `init` did not create.
Per-stack recipes in [`references/`](skills/app-anything-port/references/)
cover Python `http.server`, Flask, Express and Vite static builds, each
mirroring an example project the test suite checks.

**The MCP server.** `app-anything-mcp` is a stdio MCP server, standard library
only like the rest of the core. Its tools are generated from the same typed
operations as the CLI, so the two cannot drift: `init`, `check`, `probe`,
`pack`, `create`, `explain`, `describe`, `doctor` and `upgrade` (`dev` and
`docs` stay CLI-only). Tool results use the same `app-anything/result@1`
JSON envelope as the CLI's `--format json` output. Point an MCP client at it,
for example:

```json
{
  "mcpServers": {
    "app-anything": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/app-anything", "app-anything-mcp"]
    }
  }
}
```

**Verifiable results.** `check --format json` reports every rule by ID with a
`pass`, `fail` or `skipped` status, a severity, and for failures the message
and the fix; the command exits non-zero when an error-level rule fails. An
agent can therefore port an app and *show* that it conforms, instead of
claiming it. Excerpt for the notes example above:

```console
$ uv run app-anything check --format json --target web .
```
```json
{
  "schema": "app-anything/result@1",
  "operation": "check",
  "ok": false,
  "result": {
    "summary": { "pass": 26, "fail": 1, "skipped": 0, "internal": 0 },
    "results": [
      …,
      {
        "id": "AA601",
        "status": "fail",
        "severity": "error",
        "title": "A creator can build the requested target with every required capability",
        "findings": [
          {
            "message": "web cannot build web: missing backend.process",
            "fix": "Drop the unsupported capability, or install a creator that offers it for this target."
          }
        ]
      }
    ]
  }
}
```

The operations behind both surfaces are listed in
[docs/reference/operations.md](docs/reference/operations.md); every rule is in
the generated [rule catalogue](spec/generated/rules.md).

## Maya's Monday

> **9:00**: she opens the **Uptime Kuma** app from her dock; everything is
> green, no terminal involved. **9:15** standup: she sketches the new event
> pipeline in **Excalidraw**. **11:00**: sprint planning in **Vikunja**.
> **14:00**: churn analysis in **JupyterLab**, notebooks saved in a local
> folder. **16:00**: a memo in **Memos** before the day wraps up.
>
> Before: five IDE windows, four terminal tabs, two `docker compose` files,
> a page of `npm run dev` commands to type every morning. After: five icons
> in the dock. Zero ports to remember. Her tools behave like tools again.
> They're just *apps*.

The full story and the recipes behind it are in
[`demos/README.md`](demos/README.md); the
[trailer](https://yannikheizmann.github.io/app-anything/trailer.html) tells
it in about a minute.

## The proof

Every recipe in [`demos/`](demos/) was run end to end on a real Mac with its
pinned release: `prepare.sh` → `check` → `pack` → `create`. Every package was
then built by the desktop creator into a real macOS `.app` bundle,
smoke-tested, and installed to `~/Applications`. Memos was launched end to
end: its backend answered `/healthz` inside the bundle, and quitting the app
left zero surviving processes.

The recipes distribute **only files we wrote**: the manifest, a `NOTICE.md`,
a small wrapper script where needed, and an icon we drew ourselves. The five
icons are one family in the style of the app-anything mark, drawn by
[`demos/icon.py`](demos/icon.py); they are not the projects' logos.
No upstream code, binaries or artwork is in this repository; `prepare.sh`
fetches each project at its exact pinned release. Read the
[licensing model](demos/README.md#licensing-model--read-this) before
building one.

## How it works

The core is a stdlib-only Python package in which `spec` is the single source
of truth: the manifest is described once as frozen dataclasses, and the JSON
Schema, the CLI arguments and the reference docs are all generated from it
(CI fails if they drift). Creators are plugins that import only the public
`app_anything.sdk`. Inside desktop bundles, a **Rust runner** supervises the
packaged backend: it picks a loopback port, passes `PORT`, `APP_TOKEN` and
`APP_DATA_DIR`, waits for the health path, serves the token handshake, and
on quit stops it in order (close stdin, SIGTERM the process group, SIGKILL
the group), cleaning up the whole process tree. On macOS the backend is
spawned into its own process group atomically, so there is no race window.
The Python reference host and the Rust runner implement the
[runtime contract](spec/contract.md) independently and must pass the same
conformance cases. Details: [architecture](docs/explanation/architecture.md),
[two hosts, one contract](docs/explanation/two-hosts-one-contract.md).

## Honest limits

- **Version 0.1.0, unreleased.** Install from source as shown above; there is
  no published package yet.
- **The five demo apps were verified on macOS.** The CI workflow runs the
  desktop creator through its conformance samples on macOS, Windows and
  Linux, but the demo apps themselves have only been built and installed on
  a Mac.
- **Artifacts are unsigned.** Signing, notarization, store accounts and
  update hosting are the app author's concern and out of scope
  ([ADR-0014](docs/decisions/ADR-0014-distribution-out-of-scope.md)).
- **Mobile cannot run a process backend.** iOS and Android do not allow it;
  the mobile and web creators support `ui.static` and `backend.wasm`, not
  `backend.process`. The checker refuses rather than producing a broken app.
  See the [support matrix](docs/reference/support-matrix.md).
- **Building desktop apps needs a Rust toolchain and the Tauri CLI.**
  `app-anything doctor` reports what your machine is missing.
- **Porting is not always zero-change.** A backend must obey the
  [runtime contract](spec/contract.md): bind the given port on loopback,
  answer a health path, write only to its data directory, exit on stdin
  close. Some demos need a small wrapper script for that.

## Documentation

| | |
|---|---|
| **Start** | [Port your first app](docs/tutorials/port-your-first-app.md) · [Web and desktop from one package](docs/tutorials/web-and-desktop-from-one-package.md) |
| **Agents** | [Porting skill](skills/app-anything-port/SKILL.md) · [Operations (CLI and MCP)](docs/reference/operations.md) |
| **Specification** | [Format](spec/format.md) · [Runtime contract](spec/contract.md) · [Package](spec/package.md) · [Creator protocol](spec/creator-protocol.md) · [Rules](spec/generated/rules.md) · [Capabilities](spec/generated/capabilities.md) |
| **Reference** | [CLI](docs/reference/cli.md) · [Support matrix](docs/reference/support-matrix.md) · [Errors](docs/reference/errors.md) · [SDK](docs/reference/sdk.md) |
| **Extend** | [Write a creator](docs/how-to/write-a-creator.md) · [Add a rule](docs/how-to/add-a-rule.md) · [Run the conformance suite](docs/how-to/run-the-conformance-suite.md) |
| **Why** | [Architecture](docs/explanation/architecture.md) · [Security model](docs/explanation/security-model.md) · [Decisions (ADRs)](docs/decisions/) |

The full map is in [`docs/README.md`](docs/README.md), and every page is also
rendered on the [documentation site](https://yannikheizmann.github.io/app-anything/docs/). The original research
and implementation plan is [IMPLEMENTATION.md](IMPLEMENTATION.md).

## License

[Apache-2.0](LICENSE). The demo recipes wrap third-party projects that keep
their own licenses; see each recipe's `NOTICE.md`.
