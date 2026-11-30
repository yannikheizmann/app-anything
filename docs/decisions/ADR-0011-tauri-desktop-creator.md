# ADR-0011: Tauri for the desktop creator, bundled runner, resources over externalBin

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The desktop creator needs a webview shell that can also supervise a backend process. Tauri provides the webview, bundling and updater plumbing without an Electron-sized runtime. The backend, however, is an ordinary executable that the shell must start and stop.

## Decision

The desktop creator ships a small Rust runner crate as a bundled resource (`bundle.resources`), not as an `externalBin` sidecar: the shell locates the resource, runs it as a child process, and the runner — not the shell — supervises the backend (spawn, logs, restart policy, orphan cleanup). Navigation is restricted to app origins, and an unhealthy backend shows an error overlay in the webview instead of a blank window.

## Consequences

One binary tree per app (shell plus runner plus backend), no sidecar signing quirks, and the runner stays independently testable with plain Rust tests. The cost is that the runner must be built before `create` succeeds on a machine, which is exactly the ToolchainMissing (exit 3) path.
