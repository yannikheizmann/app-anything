# Capability sets

Generated from `spec/capabilities.py`; do not edit. Run `app-anything docs` to refresh.

Released sets never change; new capabilities go into the next set.

## Set 1

| Id | Summary | Since |
|---|---|---|
| `ui.static` | Frontend folder rendered in a window | 1 |
| `backend.process` | Local process serving HTTP on the given port | 1 |
| `backend.wasm` | Backend logic running inside the webview | 1 |
| `fs.app-data` | Private writable data directory | 1 |
| `fs.user-folder` | Folder chosen by the user | 1 |
| `net.outbound` | Requests to the internet | 1 |
| `os.file-associations` | Open declared file types from the OS | 1 |
| `os.url-schemes` | Open scheme:// links | 1 |
| `os.notifications` | Native notifications | 1 |
| `update.feed` | Self-update from an author-run feed | 1 |
