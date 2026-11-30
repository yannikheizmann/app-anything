# ADR-0010: Creators as plugins

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The compiler must turn packages into artifacts for platforms it has no opinion about — web sites, Tauri bundles, Xcode projects — each with heavy, unrelated toolchains. Compiling all of that into the core would couple every release to every toolchain.

## Decision

Creators are separate packages discovered through entry points. They receive the package through the sdk and report what they produced over a small event protocol; the core never imports a creator. A creator missing its toolchain is reported as an environment problem (exit code 3), not a crash.

## Consequences

`uv run app-anything` works without Rust, Xcode or the Android SDK, and creators release on their own schedules. The cost is an external JSON protocol to keep honest (each creator's outputs are validated), and the web/desktop/mobile creators ship in this repository only as a convenience, not as a core dependency.
