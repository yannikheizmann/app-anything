# Porting a Python `http.server` backend

Mirrors `examples/python-http`, which the test suite keeps conformant.

## Before

```python
# serve.py — a typical tiny stdlib server
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/notes":
            body = json.dumps(load_notes()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

HTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
```

Problems: hardcoded port 8000, no health path, no token handshake, never
exits, and it writes data next to the script.

## After

```python
import json, os, sys, threading
import socketserver
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TOKEN = os.environ.get("APP_TOKEN", "")
DATA_DIR = os.environ.get("APP_DATA_DIR", ".")

class Server(ThreadingHTTPServer):
    # bind must not wait on reverse DNS (macOS mDNSResponder can hang it)
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = host
        self.server_port = port

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            self._reply(200, b"ok")
            return
        query = parse_qs(urlparse(self.path).query)
        if query.get("app_token") == [TOKEN]:
            cookie = cookies.SimpleCookie()
            cookie["app_token"] = TOKEN
            cookie["app_token"]["HttpOnly"] = True
            cookie["app_token"]["SameSite"] = "Strict"
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", cookie["app_token"].OutputString())
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        incoming = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        if "app_token" not in incoming or incoming["app_token"].value != TOKEN:
            self._reply(403, b"no token")
            return
        if self.path == "/api/notes":
            self._reply(200, read_notes().encode())
            return
        self._reply(404, b"not found")

    def _reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        return

def main():
    port = int(os.environ["PORT"])                # host-chosen, never yours
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.buffer.read()                       # host closes stdin to stop
    os._exit(0)

main()
```

## Manifest

`init` proposes this shape; keep it:

```json
"backend": {
  "runtime": "python>=3.11",
  "entry": "python serve.py",
  "sources": ["serve.py"],
  "lock": "requirements.txt",
  "health": "/healthz"
}
```

Then: `check .` → `probe .` → `check --target web .` → `pack .`.
