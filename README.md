# app-anything

**Turn any web app into an installable app: one shared app format, an agent kit that ports projects into it, and app creators that build each target from it.**

Status: design (30 November 2026). Nothing is implemented yet. This file summarises the research and the direction; [IMPLEMENTATION.md](IMPLEMENTATION.md) is the end-to-end implementation plan.

## The idea in one picture

ONNX solved "N training frameworks × M runtimes" with one format in the middle: frameworks export to it, runtimes read it. app-anything does the same for apps.

```mermaid
flowchart LR
  subgraph IN["Web projects, any framework"]
    A1["React + Express"]
    A2["Vue, static"]
    A3["Flask / FastAPI"]
    A4["vanilla JS + Python"]
  end
  F["The app-anything format<br/>manifest · icon · runtime contract"]
  P["Package<br/>built, portable, self-contained"]
  subgraph OUT["App creators"]
    C1["Desktop: macOS · Windows · Linux"]
    C2["Web / PWA"]
    C3["Android · iOS"]
  end
  A1 & A2 & A3 & A4 -->|"agent + checker port it"| F
  F -->|pack| P
  P --> C1 & C2 & C3
```

| ONNX | app-anything |
|---|---|
| Training framework | Web framework |
| Exporter (`torch.onnx.export`) | Porting agent, guided by a skill and the checker |
| `.onnx` file | Package |
| Versioned operator set (opset) | Versioned capability set |
| Runtime | App creator |
| "Unsupported operator" | "Capability `backend.process` is not supported by the iOS creator" |
| Backend test suite | Creator and host conformance suites |

The analogy fits unusually well because web frontends are already portable: the same HTML, CSS and JavaScript run in every webview. The format carries the frontend unchanged; the real work is everything around it.

## Scope

- **In:** the format, the porting kit (`init`, `check`, `dev`, skill, MCP wrapper), the packer, the creator interface, reference creators, conformance suites.
- **Out:** distribution. Signing identities, notarization, store accounts and update hosting are the concern of whoever builds and ships an app. Creators produce unsigned artifacts and at most pass the author's own signing credentials through to the platform tooling.

## What the research found

Researched 29–30 November 2026 from primary sources (official docs, release pages, GitHub API). The sourced notes are archived outside the repository; the conclusions that shape the design are below.

### A. What an app needs that a web app gets for free

A web app borrows the user's browser and the developer's server. An app has to bring seven things itself:

| # | Addition | What it replaces | Design consequence |
|---|---|---|---|
| 1 | **Shell**: native window rendering HTML | The browser | Reuse an existing shell (Tauri, Electron, Capacitor). Bundled Chromium is 115–151 MB; system webviews are a few MB but differ across macOS, Windows and Linux |
| 2 | **Origin and bridge** to the backend | Same-origin `https://` | `file://` breaks ES modules (tested: reach fails in Chrome). A loopback backend is reachable by any local process, so it needs `127.0.0.1` only, a free port, a per-launch token |
| 3 | **Backend runtime** inside the app | The server | Python etc. must be bundled per OS and CPU. The child process must be supervised: readiness, logs, shutdown, no orphans. Windows has no SIGTERM |
| 4 | **Data and file access** | Server disk | The installed app folder is read-only; state goes to a per-user data directory. User folders come from a native dialog |
| 5 | **OS integration** | Browser chrome | Icon sets, single instance, "open with", window state, menus |
| 6 | **Packaging and trust** | A URL | Installers per OS, built on that OS. Signing: an app-author concern (out of scope) |
| 7 | **Updates** | Reload | Update client + signed feed: also an app-author concern; the format only declares a feed |

Mobile is a different world: iOS and Android cannot spawn a separate backend process at all. A backend there must run inside the webview (WebAssembly, e.g. Pyodide) or be ported to JavaScript. The format must make this explicit rather than produce broken apps.

### B. What already exists

- **Shells are solved and plentiful.** Electron 45, Tauri 2.13 (Tauri 3 alpha adds optional bundled Chromium), Wails 3, Electrobun 2, pywebview, Capacitor 8. Do not build another.
- **One-command wrappers cover the easy cases.** Pake turns a URL or static folder into a Tauri app. `deno desktop` (Deno 2.9) turns a whole project into a desktop app, but only for JavaScript backends.
- **Agent tooling is per framework.** Skill packs for Tauri (56 skills, 36K installs), Electron and Capacitor (40 skills, 49K installs); MCP servers for testing running Tauri and Electron apps. None ports a project to a framework-neutral format, none checks conformance.
- **The recurring field failures are few and known:** a frozen backend when its stdout pipe fills, macOS quarantine making bundled binaries fail silently, orphaned processes after quit, PID reuse killing unrelated programs, windows loading before the backend is ready, green CI runs shipping un-notarized apps.
- **CLI-Anything** (the name's inspiration, 68K stars) is the model for the agent side: one methodology document, thin per-agent adapters, a fixed artifact shape, validation by running the real software and inspecting its output, `--json` everywhere.
- **Agent interface evidence:** in a 500-run evaluation, a command-line tool taught by a short skill matched an MCP server on correctness at a sixth of the cost on hard tasks. So: CLI first, short skill, MCP as a thin wrapper.
- **Protocol precedents:** every format that wraps arbitrary web apps converges on the same facts: port, health path, data directory, start command, identity, icon. Formats spread when conformance means *adding a file* (Procfile, MCP Bundles, AGENTS.md) and die when it means *redesigning the app* (Sandstorm) or when they standardise one vendor's runtime (W3C MiniApp, discontinued 2026).

**The gap:** nothing free and general takes "frontend folder + backend in any language" to a finished app on several targets, and nothing lets an agent port and verify a project against a neutral format.

## The design in brief

1. **The format**: a folder `app-anything/` with `manifest.json` and one 1024 px `icon.png`, plus values read from files the project already has (`manifest.webmanifest`, `package.json`, `pyproject.toml`).
2. **Capabilities** (`ui.static`, `backend.process`, `backend.wasm`, `fs.user-folder`, …) are versioned like ONNX opsets. Apps declare what they require; creators declare what they support; mismatches are reported before building.
3. **The runtime contract**: seven backend rules (bind the given `PORT` on loopback, answer a health path, never open a browser, write only to `APP_DATA_DIR`, exit on stdin close or SIGTERM, log to stdout, honour `APP_TOKEN`) and five frontend rules (`index.html` at the root, relative URLs, nothing essential from the network, no hard-coded host, strict-CSP compatible).
4. **The package**: the built, platform-independent artifact. The backend travels as source plus lock file; each creator bundles the runtime for its target.
5. **The porting kit**: `init` detects once and writes explicit values; `check` runs static rules and dynamic ones (it actually spawns the backend and probes it); `dev` runs the project exactly as an app would; a short skill teaches the loop.
6. **Creators** are plugins behind one interface (`describe`, `create`), in-process or as external executables in any language. Reference creators: desktop (Tauri), web, mobile (Capacitor).

Reach is the first real project to port: five small changes (port from `PORT`, no browser opening, writes under `APP_DATA_DIR`, relative URLs, project folder from config) make it a desktop app. Its route to mobile is a product decision: run the crawler in the webview or port it to JavaScript.
