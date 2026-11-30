# ADR-0008: Host-chosen PORT, HTTP health polling, cookie token handshake

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

A creator must know when the backend it just spawned is actually serving, and must not present a half-started app to the user. Backends, in turn, must not fight the host over ports in dev, tests or production.

## Decision

The host picks a free port and passes it through the `PORT` environment variable; backends listen there. Readiness is an HTTP GET on the declared health path. Before the host serves the backend to the browser, it performs a token handshake: it fetches the frontend with a one-time token parameter, the backend answers with a redirect and sets a scoped cookie, and only then is the session considered ready. Backends may harden this into enforcing the cookie on every request.

## Consequences

Port collisions disappear and parallel test suites coexist. The probe can answer every "is it up, is it safe, did it leak" question (AA201–AA207, AA401/AA402) over plain HTTP without any backend-specific knowledge. Backends pay for a slightly more careful startup contract, which the conformance examples demonstrate is a few dozen lines.
