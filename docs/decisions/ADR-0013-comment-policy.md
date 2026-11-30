# ADR-0013: Comment policy

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

Comments rot faster than code, and most comments in a reflective, well-named codebase restate what the code already says. Docstrings duplicated by the generated reference drift from it silently.

## Decision

The core, creators and tests carry no comments except `# why:` lines (for reasoning the code cannot express) and tool pragmas (`# noqa`, `# type: ignore`, …). Docstrings exist only in `app_anything/sdk/` — the public surface — where each is one line; everything else is documented by the generated pages, which a freshness test keeps equal to the code.

## Consequences

A meta-test tokenizes every Python file and fails on any other comment, so the policy is mechanical, not aspirational. The cost is that historical context lives in ADRs and commit messages instead of inline; contributors must actively choose between `# why:`, an ADR, or a better name.
