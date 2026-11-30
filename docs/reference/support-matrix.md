# Support matrix

Generated from the registered creators; do not edit. Run `app-anything docs` to refresh.

| capability | desktop | mobile | web |
|---|---|---|---|
| ui.static | full | full | full |
| backend.process | full | none | none |
| backend.wasm | partial | full | full |
| fs.app-data | full | full | partial |
| fs.user-folder | full | partial | partial |
| net.outbound | full | full | full |
| os.file-associations | full | none | none |
| os.url-schemes | full | none | none |
| os.notifications | partial | partial | partial |
| update.feed | partial | none | partial |

## desktop

version 0.1.0, capability set 1, targets: linux, macos, windows

- `backend.process`: full — the runner supervises the backend process
- `backend.wasm`: partial — wasm runs inside the webview, without the host APIs
- `fs.app-data`: full
- `fs.user-folder`: full
- `net.outbound`: full
- `os.file-associations`: full
- `os.notifications`: partial — forwarded to the OS notification center
- `os.url-schemes`: full
- `ui.static`: full
- `update.feed`: partial — signed deltas through the updater plugin

## mobile

version 0.1.0, capability set 1, targets: android, ios

- `backend.wasm`: full
- `fs.app-data`: full
- `fs.user-folder`: partial — scoped pickers only
- `net.outbound`: full
- `os.notifications`: partial — local notifications; push needs a service
- `ui.static`: full

## web

version 0.1.0, capability set 1, targets: web

- `backend.wasm`: full
- `fs.app-data`: partial — browser storage only; cleared when site data is cleared
- `fs.user-folder`: partial — File System Access API in Chromium browsers only
- `net.outbound`: full
- `os.file-associations`: none — browsers do not register file handlers
- `os.notifications`: partial — web notifications after permission prompt
- `os.url-schemes`: none — browsers do not register protocol handlers
- `ui.static`: full
- `update.feed`: partial — service-worker update, not signed deltas

