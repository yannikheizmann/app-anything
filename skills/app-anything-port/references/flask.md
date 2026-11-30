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
import os, sys, threading
from http import cookies
from flask import Flask, jsonify, request, redirect, make_response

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
    threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=port, use_reloader=False),
        daemon=True,
    ).start()
    sys.stdin.buffer.read()
    os._exit(0)

main()
```

Notes:

- `app.run` inside a thread with `use_reloader=False`; the process exits on
  stdin EOF (AA205), not via KeyboardInterrupt.
- The lock file matters: `requirements.txt` must pin Flask
  (`pip freeze > requirements.txt`), and the manifest declares it as `lock`
  (AA004-class requirements want a lock; `probe` verifies).
- Frontend served *by* the backend → `"served_by": "backend"` in the
  frontend block; a separate static dist uses `"served_by": "host"`.

Then: `check .` → `probe .` → `pack .` → `create <pkg> web web`.
