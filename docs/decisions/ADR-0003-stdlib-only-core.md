# ADR-0003: Stdlib-only core

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The compiler and reference host need to run anywhere a project is developed: corporate laptops, CI images, offline machines. A runtime dependency tree would have to be installed before the first `app-anything init`, and every dependency is also an attack surface and an upgrade liability.

## Decision

`app-anything` (the core) imports only the standard library and itself. Plugins may depend on what they need: creators pull in Pillow, the desktop creator pulls in a Rust toolchain, the MCP adapter may require `mcp`. A meta-test walks the AST of every core module and fails on any third-party import; the single exception is `sdk/testing.py`, which may import pytest because it exists only for test suites.

## Consequences

`uv run app-anything` works on a bare interpreter, and the dependency story of the whole system is: core zero, plugins explicit. The cost is hand-rolled infrastructure (HTTP probing with urllib, process supervision with subprocess) that libraries would otherwise provide; the host and kernel ports keep that code behind small protocols so it stays testable.
