# Notice — Excalidraw app-anything demo recipe

## Upstream project

- **App:** Excalidraw — a virtual collaborative whiteboard (static React SPA)
- **Upstream repository:** https://github.com/excalidraw/excalidraw
- **Homepage:** https://excalidraw.com
- **Pinned release tag:** `v0.18.1`
- **Pinned commit SHA:** `a2ec2889babf7d2295469c6d90ebe77fae57df84`
- **Upstream license:** MIT — SPDX License Identifier: [`MIT`](https://spdx.org/licenses/MIT.html) — license text: https://github.com/excalidraw/excalidraw/blob/v0.18.1/LICENSE (also mirrored at https://opensource.org/licenses/MIT)

## What this recipe distributes

This demo recipe ships **only files we authored ourselves**:

- `manifest.json` — the app-anything manifest describing the packaged app
- `icon.png` — an icon generated for this demo package
- `prepare.sh` — the build recipe script
- `NOTICE.md` — this attribution notice

It **never distributes, commits, or vendors any upstream Excalidraw source
code, configuration, or artwork**. There is no upstream content in this
repository, and the `.aapkg` produced by this recipe is built by you, on your
machine, from a clone you make yourself.

## How the upstream code enters the picture

`prepare.sh` shallow-clones `excalidraw/excalidraw` at the pinned tag
`v0.18.1` (commit `a2ec2889babf7d2295469c6d90ebe77fae57df84`) into a local
build directory you choose (default `./build`, i.e. outside this repository),
overlays our `app-anything/manifest.json` and `app-anything/icon.png` into
that throwaway clone, builds the static frontend there, and runs the
app-anything `check` / `pack` / `create` pipeline against it. The build
directory is disposable; deleting it removes all upstream code from your
machine.

## Your MIT obligations

Because *you* clone and build the upstream code yourself, the MIT license's
obligations for the bundled Excalidraw code sit with the artifacts **you**
produce locally (the build clone and the `.aapkg` / web bundle created from
it):

- The MIT license permits use, copying, modification, and redistribution,
  including commercially, provided that the copyright notice and permission
  notice are preserved in all copies or substantial portions of the software.
- When you keep or redistribute a package built with this recipe, keep the
  upstream `LICENSE` file (retrievable from the pinned tag URL above) together
  with it, and credit the Excalidraw authors and contributors accordingly.
- This recipe's own files (manifest, icon, scripts, this notice) carry no
  upstream copyright; the icon was generated for this demo package.
