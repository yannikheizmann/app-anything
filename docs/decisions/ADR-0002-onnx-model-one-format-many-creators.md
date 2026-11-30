# ADR-0002: ONNX model, one format, many creators

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

One app must reach the web, the desktop and mobile phones. Each platform has native packaging formats that encode overlapping information (entry points, assets, capabilities, icons) in incompatible ways. Generating each format from its own description multiplies drift and test surface.

## Decision

The compiler produces one intermediate representation — the `.aapkg` package with its `aapkg.json` manifest, the "ONNX model" of this project. Every creator (web, desktop, mobile, future ones) consumes the same package through the same sdk; platform formats are only final renderings.

## Consequences

Adding a creator never changes the compiler, and a packed app is testable and inspectable before any platform toolchain runs. Creators must translate rather than reinterpret, which occasionally costs fidelity to platform-specific extras; those extras belong in creator options, not in the model.
