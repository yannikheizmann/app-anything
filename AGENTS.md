# AGENTS.md

Rules for coding agents working on this repository. Human rules are in `docs/`; this file is operational.

## The quality bar

Code explains **what** through names and types. Tests explain **behaviour**. Docs explain **why**.
Inline comments are only for constraints imposed from outside (an OS quirk, a spec clause, an upstream bug), written as `# why: <reason> (<link>)`. Anything else fails `tests/meta/test_comment_policy.py`. Docstrings live only in `src/app_anything/sdk/`, one line each.

## Commands that must pass before any change is done

```
uv run ruff format --check src tests creators
uv run ruff check src tests creators
uv run pyright
uv run lint-imports
uv run pytest -m "not e2e"
uv run app-anything docs && git diff --exit-code -- spec/generated docs/reference
```

If you added or changed anything generated (rules, capabilities, operations, errors, events, sdk surface), run `uv run app-anything docs` and commit the result — the freshness test fails otherwise.

## Checklists

### Add a check rule

1. Pick the next free `AA` id in the rule group you need (`checks/rules/*.py`).
2. Write the rule function with `@rule(RuleMeta(...))` — no I/O inside; read facts via `ctx.fact(...)`.
3. Add a pass and a fail fixture under `tests/rules/fixtures/AA###/` — the meta-test requires both and the fail fixture must trigger exactly that rule.
4. Add the rule to the group module's `__all__`-style export list in `builtin.py` collection order (alphabetical by id within the module is enough).
5. Regenerate docs.

### Add a creator

1. New package `creators/<id>/` (or an external executable `app-anything-create-<id>`).
2. Implement the `Creator` protocol from `app_anything.sdk` — never import anything else from the core.
3. Declare targets and capability support truthfully; `tests/contract/test_creators.py` and the conformance suite do the rest.
4. Add samples to `conformance/creators/` only if you introduce a new capability profile.

### Add a runtime provider, detector, manifest source, reporter

Same shape: implement the protocol from `app_anything.sdk`, mark it with the sdk decorator, and add the module to `builtin.py`. Contract suites live in `app_anything.sdk.testing`.

## Architecture in one paragraph

`kernel` (registry, errors, events, ports) is imported by `spec` (the format as code). Services (`project`, `checks`, `host`, `runtimes`, `pack`, `creators`, `docgen`) build on those. `operations` are typed use cases over services; `adapters` (CLI, MCP) translate only. Plugins import `app_anything.sdk` only. Decorators *mark*, `builtin.py` collects, `Catalog` holds; no module-level registries.

## Non-negotiables

- The core package has zero runtime dependencies.
- `spec` is the single source of truth; JSON Schema and reference docs are generated from it.
- No new registry kind without an ADR.
- Released capability sets never change; new capabilities go in the next set.
- `reach/` (outside this repository) is a reference project; never modify it.
