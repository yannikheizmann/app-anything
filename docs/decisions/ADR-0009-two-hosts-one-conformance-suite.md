# ADR-0009: Two hosts, one language-neutral conformance suite

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The reference host is Python; a second host (the Rust/Tauri runner inside the desktop creator) supervises the same backends in production. If "what a backend must do" is defined by the Python host's behavior, the second host will drift and backends will break only on the desktop.

## Decision

The backend contract is written down as executable cases under `conformance/`, runnable by any host implementation against a fixed list of conformant and non-conformant example backends. The Python host must pass the suite in CI; any other host claims conformance by passing the same cases.

## Consequences

Host behavior differences surface as failing cases instead of user bug reports. The suite must stay language-neutral (processes and HTTP, no Python-specific hooks), which forbids convenient shortcuts like importing the backend or sharing state.
