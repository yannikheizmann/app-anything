# Porting a Vite static frontend

Mirrors `examples/vite-react`.

## The one rule that bites

A Vite app built with default settings references its assets with absolute
paths (`/assets/index.js`). Hosted from a directory (file:// in the desktop
webview, a sub-path on the web) those break, which is what AA110 exists to
prevent.

## Before

```js
// vite.config.js — default: absolute asset paths
import { defineConfig } from "vite";

export default defineConfig({});
```

## After

```js
// vite.config.js — relative asset paths
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
});
```

## The loop for a pure frontend

1. `npm install && npm run build` — the manifest declares the build command
   and the dist directory (`dist` by default). `check` runs the static
   phase against the *built* output only if you pack from it; for `pack`,
   the packer runs the declared build command itself.
2. `app-anything init .` → review the proposed `frontend.dist`.
3. `app-anything check .` → fix by rule ID (`explain` tells you how).
4. `app-anything check --target web .`
5. `app-anything pack .`
6. `app-anything create <dist/...aapkg> web web`

## Static means static

- No `fetch("http://localhost:5173/...")` in served files (AA111); during
  the port, replace dev-server URLs with relative API paths or move data
  access into a backend and declare `backend.process`.
- Routing must work without a server rewrite: prefer hash routing, or keep
  `base: "./"` and avoid pushState routes that break on refresh.
- The icon: a transparent-margined PNG is required (AA501/AA502). If the
  project has none, ask the human rather than shipping a stretched logo.
