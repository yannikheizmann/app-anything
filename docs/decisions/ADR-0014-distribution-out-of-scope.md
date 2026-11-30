# ADR-0014: Distribution out of scope, signing pass-through

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

Signing keys, stores and update servers are organizational assets, not compiler features. Building them in would pull key management, trusted timestamps and vendor policies into a project whose scope is compiling one codebase to many targets.

## Decision

The `update` block in the manifest is pass-through: the compiler records the feed the developer declares and creators forward it to the platform's own update mechanism. The tool never generates keys, signs artifacts or hosts a feed.

## Consequences

Teams bring the trust story they already have (Apple's notarization, an internal update server, a static site). The tool stays honest about what it verifies — checks, digests and package integrity — and nothing it claims is unverifiable. The cost is that "signed deltas" appear as creator capability notes rather than as a feature this project guarantees.
