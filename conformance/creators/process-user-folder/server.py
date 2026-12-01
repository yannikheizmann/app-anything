import json
import os
import socketserver
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

FRONTEND = Path(__file__).parent / "static"
TOKEN = os.environ.get("APP_TOKEN", "")


class Server(ThreadingHTTPServer):
    # why: the stdlib server_bind does a reverse-DNS lookup of the bound host
    # why: and macOS mDNSResponder can hang that lookup for minutes
    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = int(port)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._plain("ok")
            return
        if self.path.startswith("/api/"):
            self._json({"notes": [{"id": 1, "text": "hello from stdlib"}]})
            return
        if parse_qs(urlparse(self.path).query).get("app_token") == [TOKEN]:
            self._handshake()
            return
        if not self._token_ok():
            self._unauthorized()
            return
        target = FRONTEND / self.path.lstrip("/")
        if self.path == "/" or not target.is_file():
            target = FRONTEND / "index.html"
        self._file(target)

    def _handshake(self) -> None:
        cookie = cookies.SimpleCookie()
        cookie["app_token"] = TOKEN
        cookie["app_token"]["HttpOnly"] = True
        cookie["app_token"]["SameSite"] = "Strict"
        self.send_response(302)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", cookie["app_token"].OutputString())
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _token_ok(self) -> bool:
        cookie = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        if "app_token" in cookie and cookie["app_token"].value == TOKEN:
            return True
        auth = self.headers.get("Authorization", "")
        return auth == f"Bearer {TOKEN}"

    def _unauthorized(self) -> None:
        self.send_response(403)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _plain(self, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, document: dict[str, object]) -> None:
        body = json.dumps(document).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, target: Path) -> None:
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    import sys
    import threading

    port = int(os.environ.get("PORT", "8000"))
    server = Server(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.buffer.read()
    os._exit(0)
