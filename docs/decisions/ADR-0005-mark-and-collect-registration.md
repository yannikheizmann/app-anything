# ADR-0005: Mark-and-collect registration, no global registries

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

Extension systems usually grow module-level singleton lists that decorators mutate on import. Import order becomes load-bearing, tests leak state, and no two catalogs can coexist.

## Decision

Decorators (`@rule`, `@detector`, `@runtime`, `@creator`, …) only attach a mark to the object; nothing is registered anywhere at import time. `builtin_contributions()` walks the fixed list of builtin modules and collects marked objects, and the plugin loader collects entry points the same way; both feed a `Catalog` that is frozen before use.

## Consequences

Tests can build a catalog from exactly the contributions they want, duplicate keys fail loudly at freeze time, and import side effects stay zero. The cost is one explicit collection step that must be extended whenever a builtin module is added — a small, reviewable price compared to import-order bugs.
