# ADR-0012: Detection only in init; the compiler never guesses

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

Detectors (flask, express, vite, static sites, …) propose manifest fragments from project files. Letting the same guessing run inside `check`, `pack` or `create` would make builds depend on heuristics that change between runs.

## Decision

Detectors run only in `init`, which writes an explicit, reviewable manifest. From then on the manifest is the single truth: checks, packing and creators read declared values and never re-detect.

## Consequences

Builds are reproducible and a manifest diff says exactly what changed. The cost is a small honesty requirement on `init`: it may propose, but the developer owns the file — and `upgrade` migrates the format version in place, never re-detecting.
