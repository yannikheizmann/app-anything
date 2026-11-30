# ADR-0001: Record architecture decisions

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The project makes many small choices (formats, layering, tooling) whose reasons are easy to lose. A decision remembered only in conversation is a decision that will be re-litigated, or silently reversed, months later.

## Decision

Every choice with a real alternative gets a short ADR in `docs/decisions/`. An ADR is immutable once accepted; changing a decision means writing a new ADR that supersedes the old one. A meta-test checks the format (status, date, sections).

## Consequences

History stays auditable: the git-less reader can still follow why the code looks the way it does. Superseding costs a file instead of an edit, which keeps the trail honest but requires reviewers to look for the newest ADR on a topic.
