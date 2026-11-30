# ADR-0006: Registries only at the listed extension points

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

A registration mechanism is a promise: once third parties can register a rule or a creator, removing that seam breaks them. Sprinkling registries everywhere makes every internal seam public.

## Decision

Exactly eight kinds are pluggable: rules, facts, detectors, manifest sources, runtime providers, creators, reporters and migrations. Nothing else registers. A meta-test lists the registry kinds and fails when a new kind appears without an accompanying ADR.

## Consequences

The public surface stays small and documented, and internal refactors stay internal. When a genuinely new extension point is needed, the decision must be argued in an ADR first — friction on purpose, because extension points are forever.
