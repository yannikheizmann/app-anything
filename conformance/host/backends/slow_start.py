import os
import socketserver
import time
import sys
import threading
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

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
    def serve_later() -> None:
        time.sleep(8)
        port = int(os.environ.get("PORT", "8901"))
        server = Server(("127.0.0.1", port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()

    threading.Thread(target=serve_later, daemon=True).start()

    server = Server(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    sys.stdin.buffer.read()
    os._exit(0)


main()
