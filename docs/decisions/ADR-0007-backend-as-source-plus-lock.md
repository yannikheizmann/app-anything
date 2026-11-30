# ADR-0007: The package carries the backend as source plus lock

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

A package that will run on several platforms needs to decide between shipping prebuilt backend binaries for every target triple — heavy, platform-coupled, hard to keep honest — or shipping interpretable source and letting the host install it.

## Decision

The default backend form in a `.aapkg` is `source`: the entry point, the source files and the lock file (`requirements.txt`, `package-lock.json`, …). Runtime providers install from the lock at dev and create time; a `prebuilt` backend may carry per-triple binaries instead, but source-plus-lock is the conformant default.

## Consequences

One package runs everywhere a runtime provider exists, and lock files pin exact versions so the host reproduces what the developer checked. The costs are install latency on first run and the requirement that backends stay lock-friendly; the conformance suite checks the install/lock story rather than pretending it does not exist.
