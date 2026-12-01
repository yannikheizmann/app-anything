# Porting a Flask backend

Mirrors `examples/flask-notes`.

## Before

```python
# app.py
from flask import Flask, jsonify
app = Flask(__name__)

@app.get("/api/notes")
def notes():
    return jsonify(read_notes())

if __name__ == "__main__":
    app.run(port=5000)          # hardcoded port, dev server
```

## After

Keep Flask; change only the parts the contract cares about.

```python
import os, sys, threading, socketserver
from http import cookies
from flask import Flask, jsonify, request, redirect, make_response
from werkzeug.serving import ThreadedWSGIServer

TOKEN = os.environ.get("APP_TOKEN", "")

app = Flask(__name__)

@app.get("/healthz")
def health():
    return "ok"

@app.get("/")
def index():
    if request.args.get("app_token") == TOKEN:
        response = make_response(redirect("/"))
        response.set_cookie("app_token", TOKEN, httponly=True, samesite="Strict")
        return response
    incoming = cookies.SimpleCookie(request.headers.get("Cookie", ""))
    if "app_token" not in incoming or incoming["app_token"].value != TOKEN:
        return "no token", 403
    return app.send_static_file("index.html")

@app.get("/api/notes")
def notes():
    return jsonify(read_notes())

def main():
    port = int(os.environ["PORT"])

    class Server(ThreadedWSGIServer):
        # skip HTTPServer's reverse-DNS lookup at bind (macOS can hang it)
        def server_bind(self):
            socketserver.TCPServer.server_bind(self)
            host, p = self.server_address[:2]
            self.server_name = host
            self.server_port = p

    server = Server("127.0.0.1", port, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.buffer.read()
    os._exit(0)

main()
```

Notes:

- `ThreadedWSGIServer` with a `server_bind` override: the inherited
  `HTTPServer.server_bind` does a reverse-DNS lookup of the bound host, and an
  unresponsive mDNSResponder (macOS) can hang that for minutes. Skip it.
- The server runs in a thread without the reloader; the process exits on
  stdin EOF (AA205), not via KeyboardInterrupt.
- The lock file matters: `requirements.txt` must pin Flask
  (`pip freeze > requirements.txt`), and the manifest declares it as `lock`
  (AA004-class requirements want a lock; `probe` verifies).
- Frontend served *by* the backend → `"served_by": "backend"` in the
  frontend block; a separate static dist uses `"served_by": "host"`.

Then: `check .` → `probe .` → `pack .` → `create <pkg> web web`.
