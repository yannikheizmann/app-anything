---
name: app-anything-port
description: Port an existing web or Python app to the app-anything runtime contract and build it for web, desktop and mobile targets. Use when the user asks to port, package, ship or make installable an existing app, or when fixing `check` failures or rule IDs like AA101.
---

# Port an app to app-anything

You turn an existing project into a package that builds for every target. The
tool (`app-anything`) owns all domain knowledge — rule texts, contracts,
capabilities — so never restate it: read it with `explain` instead.

## The loop

Run from the project root. Every step reports problems by rule ID; fix and
re-run until clean.

1. `app-anything init .`
   Answer identity questions yourself (name, version) — but see "Stop and ask"
   below. `init` proposes a manifest from detectors; review what it wrote.
2. `app-anything check --format json .`
   Fix every finding, one rule at a time: `app-anything explain <rule-id>`
   gives the rationale, the fix and the contract clause. Apply the fix in the
   project, not in the manifest, unless the manifest is genuinely wrong.
3. `app-anything probe .`
   One live session against the real backend. If it fails, the report says
   which contract clause broke (start, health, token, exits, orphans, stdout).
4. `app-anything check --target web .` (then `--target macos` and the others)
   Confirms the targets the user wants are actually buildable from the
   declared capabilities.
5. `app-anything pack .`
   Builds `dist/<id>-<version>.aapkg`. Re-run `check` if packing gates fail.
6. `app-anything create <dist/<id>-<version>.aapkg> <creator> <target>`
   Choose the creator with `app-anything doctor .` — it lists what each target
   needs. Missing toolchains exit with code 3: report that to the human, do
   not improvise.

## The backend contract in one paragraph

The host picks the port and passes it in `PORT`; read `PORT`, never hardcode
one. Serve HTTP, answer 2xx on the declared health path, accept the one-time
token on `/?app_token=<APP_TOKEN>` by redirecting and setting the `app_token`
cookie, and exit on stdin EOF. Bind `127.0.0.1`, write only inside
`APP_DATA_DIR`, never open a browser or write to stdout. When the host closes
stdin, stop your children and exit. A backend that follows this runs on every
host unchanged.

## Stop and ask the human

- App identity: the `id` (reverse DNS), the display name, the version to ship.
- Signing or distribution: what update feed to declare, if any.
- Target choice: when capabilities rule out a target the user asked for
  (a process backend cannot run on the web), present the trade-off, do not
  pick silently.
- Deleting or rewriting anything `init` did not create.

## References

Per-stack recipes with before/after diffs live in `references/`:

- `python-http.md` — stdlib `http.server`
- `flask.md` — Flask (see also `examples/flask-notes`)
- `express.md` — Express (see also `examples/express-api`)
- `vite-static.md` — Vite static builds (see also `examples/vite-react`)

Each recipe mirrors an example project that the repository's test suite
checks, so the recipe and reality cannot drift far.
