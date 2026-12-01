# Changelog

## 0.1.0 (2026-12-01)

Initial development release.

- Declarative app format: `app-anything/manifest.json`, capability set 1, runtime contract.
- Porting kit: `init`, `check` (static + dynamic), `explain`, `dev`, `probe`, `doctor`, `describe`, `upgrade`.
- Packer producing portable `.aapkg` packages (backend as source + lock file).
- Creator interface with plugin discovery (entry points, external executables).
- Reference creators: web, desktop (Tauri + Rust runner), mobile (Capacitor).
- Python reference host with a language-neutral conformance suite.
- CLI and MCP adapters generated from typed operations.
- Porting skill for agents.
