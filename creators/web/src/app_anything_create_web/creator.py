import json
import shutil
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from PIL import Image

from app_anything.sdk import (
    Artifact,
    CreateRequest,
    CreateResult,
    CreatorError,
    CreatorInfo,
    EventSink,
    HostRequirement,
    SmokeResult,
    Support,
    Toolchain,
    creator,
    offers_of,
)

INFO = CreatorInfo(
    id="web",
    version="0.1.0",
    targets=("web",),
    capability_set=1,
    offers=offers_of(
        {
            "ui.static": (Support.FULL, ""),
            "backend.wasm": (Support.FULL, ""),
            "fs.app-data": (
                Support.PARTIAL,
                "browser storage only; cleared when site data is cleared",
            ),
            "fs.user-folder": (Support.PARTIAL, "File System Access API in Chromium browsers only"),
            "net.outbound": (Support.FULL, ""),
            "os.file-associations": (Support.NONE, "browsers do not register file handlers"),
            "os.url-schemes": (Support.NONE, "browsers do not register protocol handlers"),
            "os.notifications": (Support.PARTIAL, "web notifications after permission prompt"),
            "update.feed": (Support.PARTIAL, "service-worker update, not signed deltas"),
        }
    ),
)


@creator(INFO)
class WebCreator:
    def describe(self) -> CreatorInfo:
        return INFO

    def requirements(self, target: object) -> tuple[HostRequirement, ...]:
        return ()

    def create(self, request: CreateRequest, tools: Toolchain, events: EventSink) -> CreateResult:
        out = request.out_dir / f"{request.target.short}-site"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        frontend = request.package_path / "frontend"
        if not (frontend / "index.html").is_file():
            raise CreatorError("package has no frontend/index.html; the web creator serves static apps only")
        shutil.copytree(frontend, out, dirs_exist_ok=True)
        notes: list[str] = []
        _write_web_manifest(request, out)
        _write_icons(request, out, notes)
        archive = out.with_suffix(".zip")
        _zip(out, archive)
        return CreateResult(
            artifacts=(
                Artifact(out, "web-dir", "web"),
                Artifact(archive, "web-zip", "web"),
            ),
            notes=tuple(notes),
        )

    def smoke(self, artifact: Path) -> SmokeResult:
        handler = partial(_SilentHandler, directory=str(artifact))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            with urlopen(f"http://127.0.0.1:{port}/index.html", timeout=10) as response:
                body = response.read()
                status = response.status
        finally:
            server.shutdown()
            server.server_close()
        if status != 200 or b"<html" not in body.lower():
            return SmokeResult(False, f"smoke got status {status} without html")
        return SmokeResult(True, f"index.html served from {artifact.name}")


def _write_web_manifest(request: CreateRequest, out: Path) -> None:
    package = json.loads((request.package_path / "aapkg.json").read_text(encoding="utf-8"))
    manifest = package.get("manifest", {})
    document = {
        "name": manifest.get("name", "App"),
        "short_name": (manifest.get("window", {}).get("title") or manifest.get("name", "App"))[:12],
        "start_url": ".",
        "display": "standalone",
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    (out / "manifest.webmanifest").write_text(json.dumps(document, sort_keys=True, indent=2), encoding="utf-8")


def _write_icons(request: CreateRequest, out: Path, notes: list[str]) -> None:
    icon = request.package_path / "assets" / "icon.png"
    icons_dir = out / "icons"
    icons_dir.mkdir(exist_ok=True)
    if not icon.is_file():
        notes.append("no icon in the package; the web manifest points at missing icons")
        return
    with Image.open(icon) as image:
        for size in (192, 512):
            resized = image.resize((size, size))
            resized.save(icons_dir / f"icon-{size}.png", format="PNG")


class _SilentHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _zip(source: Path, archive: Path) -> None:
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as target:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            target.write(path, path.relative_to(source).as_posix())


__all__ = ["INFO", "WebCreator"]
