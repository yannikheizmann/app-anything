import copy
import json
import shutil
import struct
import zlib
from collections.abc import Mapping
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"

BASE_MANIFEST = {
    "format": "0.1",
    "capabilities_version": 1,
    "id": "com.acme.app",
    "name": "App",
    "version": "1.0.0",
    "frontend": {"dist": "."},
}

BACKEND = {
    "runtime": "python>=3.11",
    "entry": "python server.py",
    "sources": ["server.py"],
    "lock": "requirements.txt",
    "health": "/healthz",
    "start_timeout": 2.0,
    "stop_timeout": 3.0,
}

CLEAN_INDEX = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>App</title>
</head>
<body>
  <main id="app"></main>
  <script src="app.js"></script>
</body>
</html>
"""

CONFORMANT_BACKEND = """
import os
import sys
import threading
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TOKEN = os.environ.get("APP_TOKEN", "")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._respond(200, "text/plain; charset=utf-8", b"ok")
            return
        if parse_qs(urlparse(self.path).query).get("app_token") == [TOKEN]:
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
            self._respond(403, "text/plain; charset=utf-8", b"no token")
            return
        self._respond(200, "text/html; charset=utf-8", b"<html><body>hello</body></html>")

    def _respond(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    port = int(os.environ.get("PORT", "8901"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.buffer.read()
    os._exit(0)


if __name__ == "__main__":
    main()
"""


def png(width: int, height: int, alpha_border: bool) -> bytes:
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            inside = 128 <= x < width - 128 and 128 <= y < height - 128
            if not inside and alpha_border:
                rows.extend((30, 144, 255, 0))
            elif (x // 128 + y // 128) % 2 == 0:
                rows.extend((30, 144, 255, 255))
            else:
                rows.extend((240, 248, 255, 255))

    def chunk(kind: bytes, data: bytes) -> bytes:
        packed = struct.pack(">I", len(data)) + kind + data
        return packed + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    out += chunk(b"IDAT", zlib.compress(bytes(rows), 6))
    out += chunk(b"IEND", b"")
    return out


TRANSPARENT_ICON = png(1024, 1024, True)
OPAQUE_ICON = png(1024, 1024, False)


def write(root: Path, name: str, text: str) -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, encoding="utf-8")


def write_bytes(root: Path, name: str, data: bytes) -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)


def json_text(document: dict[str, object]) -> str:
    return json.dumps(document, sort_keys=True, indent=2)


def apply_manifest(root: Path, changes: Mapping[str, object], base: Mapping[str, object]) -> None:
    merged: dict[str, object] = copy.deepcopy(dict(base))
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            nested = dict(cast_dict(merged[key]))
            nested.update(value)
            merged[key] = nested
        else:
            merged[key] = value
    write(root, "app-anything/manifest.json", json_text(merged))


def cast_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def static_base(root: Path) -> None:
    write_bytes(root, "app-anything/icon.png", TRANSPARENT_ICON)
    write(root, "index.html", CLEAN_INDEX)
    write(root, "app.js", 'console.log("ready");\n')


def backend_base(root: Path, server: str) -> None:
    static_base(root)
    apply_manifest(
        root,
        {},
        BASE_MANIFEST
        | {"frontend": {"dist": ".", "served_by": "backend"}, "requires": ["backend.process"], "backend": BACKEND},
    )
    write(root, "server.py", server)
    write(root, "requirements.txt", "")


STATIC: dict[str, dict[str, object]] = {
    "AA001": {
        "base": BASE_MANIFEST,
        "fail": {
            "backend": BACKEND | {"start_timeout": float("nan")},
            "frontend": {"dist": ".", "served_by": "backend"},
            "requires": ["backend.process"],
        },
    },
    "AA002": {"base": BASE_MANIFEST, "fail": {"format": "99.9"}},
    "AA003": {"base": BASE_MANIFEST, "fail": {"requires": ["no.such.thing"]}},
    "AA004": {
        "base": BASE_MANIFEST,
        "fail": {"backend": BACKEND, "frontend": {"dist": ".", "served_by": "backend"}},
    },
    "AA010": {"base": BASE_MANIFEST, "fail": {"id": "app.example.notes"}},
    "AA101": {"base": BASE_MANIFEST, "fail": {"frontend": {"dist": "missing-dist"}}},
    "AA104": {
        "base": BASE_MANIFEST,
        "fail": {"backend": BACKEND, "requires": ["backend.process"]},
    },
    "AA110": {
        "base": BASE_MANIFEST,
        "fail": {"index": '<!doctype html><html><body><script src="/app.js"></script></body></html>'},
    },
    "AA111": {
        "base": BASE_MANIFEST,
        "fail": {
            "index": ('<!doctype html><html><body><script>fetch("http://localhost:5173/api");</script></body></html>')
        },
    },
    "AA112": {
        "base": BASE_MANIFEST,
        "fail": {
            "index": '<!doctype html><html><body><script src="https://cdn.example.com/x.js"></script></body></html>'
        },
    },
    "AA113": {
        "base": BASE_MANIFEST,
        "fail": {"index": '<!doctype html><html><body><button onclick="alert(1)">x</button></body></html>'},
    },
    "AA114": {
        "base": BASE_MANIFEST,
        "fail": {"index": '<!doctype html><html><body><script src="missing.js"></script></body></html>'},
    },
    "AA501": {"base": BASE_MANIFEST, "fail": {"icon": "missing"}},
    "AA502": {"base": BASE_MANIFEST, "fail": {"icon": "opaque"}},
    "AA601": {
        "base": BASE_MANIFEST,
        "fail": {
            "backend": BACKEND,
            "frontend": {"dist": ".", "served_by": "backend"},
            "requires": ["backend.process"],
        },
    },
    "AA602": {"base": BASE_MANIFEST, "fail": {"requires": ["fs.user-folder"]}},
}

FAIL_201 = "import time\ntime.sleep(60)\n"

FAIL_202 = """
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, format: str, *args: object) -> None:
        return


server = ThreadingHTTPServer(("127.0.0.1", 47654), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
sys.stdin.buffer.read()
"""

FAIL_203 = CONFORMANT_BACKEND.replace('("127.0.0.1", port)', '("0.0.0.0", port)')

FAIL_204 = CONFORMANT_BACKEND.replace(
    '    port = int(os.environ.get("PORT", "8901"))',
    '    webbrowser.open("http://127.0.0.1:1/")\n    port = int(os.environ.get("PORT", "8901"))',
).replace("import os\n", "import os\nimport webbrowser\n")

FAIL_205 = CONFORMANT_BACKEND.replace(
    "    sys.stdin.buffer.read()\n    os._exit(0)",
    "    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n    while True:\n        time.sleep(1)",
).replace("import sys\n", "import signal\nimport sys\nimport time\n")

FAIL_206 = CONFORMANT_BACKEND.replace(
    "    sys.stdin.buffer.read()\n    os._exit(0)",
    '    sys.stdin.buffer.read()\n    subprocess.Popen(["sleep", "120"])\n    os._exit(0)',
).replace("import sys\n", "import subprocess\nimport sys\n")

FAIL_207 = CONFORMANT_BACKEND.replace(
    "    threading.Thread(target=server.serve_forever, daemon=True).start()",
    "    threading.Thread(target=server.serve_forever, daemon=True).start()\n"
    '    sys.stdout.buffer.write(b"\\xff\\xfe\\x00 not utf8")\n'
    "    sys.stdout.flush()",
)

FAIL_301 = CONFORMANT_BACKEND.replace(
    "    sys.stdin.buffer.read()",
    '    open("junk.txt", "w").write("x")\n    sys.stdin.buffer.read()',
)

FAIL_302 = CONFORMANT_BACKEND.replace(
    "    sys.stdin.buffer.read()",
    '    open(os.path.join(os.environ.get("HOME", "/tmp"), "junk.txt"), "w").write("x")\n    sys.stdin.buffer.read()',
)

FAIL_401 = CONFORMANT_BACKEND.replace(
    'if parse_qs(urlparse(self.path).query).get("app_token") == [TOKEN]:', "if False:"
)

FAIL_402 = CONFORMANT_BACKEND.replace(
    '        self.send_header("Content-Type", content_type)',
    '        self.send_header("Access-Control-Allow-Origin", "*")\n'
    '        self.send_header("Content-Type", content_type)',
)

DYNAMIC: dict[str, str] = {
    "AA201": FAIL_201,
    "AA202": FAIL_202,
    "AA203": FAIL_203,
    "AA204": FAIL_204,
    "AA205": FAIL_205,
    "AA206": FAIL_206,
    "AA207": FAIL_207,
    "AA301": FAIL_301,
    "AA302": FAIL_302,
    "AA401": FAIL_401,
    "AA402": FAIL_402,
}


def build_static(rule: str, spec: dict[str, object]) -> None:
    fail = cast_dict(spec["fail"])
    for outcome in ("pass", "fail"):
        root = FIXTURES / rule / outcome
        static_base(root)
        base = cast_dict(spec.get("base", BASE_MANIFEST))
        apply_manifest(root, {}, base)
        if outcome == "pass":
            continue
        icon = fail.get("icon")
        if icon == "missing":
            (root / "app-anything" / "icon.png").unlink()
        elif icon == "opaque":
            write_bytes(root, "app-anything/icon.png", OPAQUE_ICON)
        index = fail.get("index")
        if isinstance(index, str):
            write(root, "index.html", index)
            if rule in ("AA110", "AA114"):
                write(root, "app.js", 'console.log("ready");\n')
        manifest_changes = {key: value for key, value in fail.items() if key not in ("icon", "index")}
        apply_manifest(root, manifest_changes, base)
        if "backend" in manifest_changes:
            write(root, "server.py", CONFORMANT_BACKEND)
            write(root, "requirements.txt", "")


def main() -> None:
    if FIXTURES.exists():
        shutil.rmtree(FIXTURES)
    for rule, spec in STATIC.items():
        build_static(rule, spec)
    for rule, server in DYNAMIC.items():
        backend_base(FIXTURES / rule / "pass", CONFORMANT_BACKEND)
        backend_base(FIXTURES / rule / "fail", server)
    print(f"fixtures written under {FIXTURES}")


if __name__ == "__main__":
    main()
