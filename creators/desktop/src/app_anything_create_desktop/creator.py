import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from app_anything.sdk import (
    Artifact,
    CreateRequest,
    CreateResult,
    CreatorError,
    CreatorInfo,
    EventSink,
    HostRequirement,
    Support,
    Toolchain,
    ToolchainMissing,
    creator,
    offers_of,
)

INFO = CreatorInfo(
    id="desktop",
    version="0.1.0",
    targets=("macos", "windows", "linux"),
    capability_set=1,
    offers=offers_of(
        {
            "ui.static": (Support.FULL, ""),
            "backend.process": (Support.FULL, "the runner supervises the backend process"),
            "backend.wasm": (Support.PARTIAL, "wasm runs inside the webview, without the host APIs"),
            "fs.app-data": (Support.FULL, ""),
            "fs.user-folder": (Support.FULL, ""),
            "net.outbound": (Support.FULL, ""),
            "os.file-associations": (Support.FULL, ""),
            "os.url-schemes": (Support.FULL, ""),
            "os.notifications": (Support.PARTIAL, "forwarded to the OS notification center"),
            "update.feed": (Support.PARTIAL, "signed deltas through the updater plugin"),
        }
    ),
)


@creator(INFO)
class DesktopCreator:
    def describe(self) -> CreatorInfo:
        return INFO

    def requirements(self, target: object) -> tuple[HostRequirement, ...]:
        return (
            HostRequirement("rust", "Rust toolchain 1.90 or newer", "cargo"),
            HostRequirement("tauri-cli", "Tauri CLI", "cargo-tauri"),
        )

    def create(self, request: CreateRequest, tools: Toolchain, events: EventSink) -> CreateResult:
        _require_toolchain(tools)
        app = _App.of(request)
        workspace = request.out_dir / f"{app.slug}-desktop"
        _reset(workspace)
        _copy_runner(workspace)
        _copy_resources(request, app, workspace)
        _write_tauri_conf(app, workspace)
        _copy_icon(request, workspace)
        _build(workspace, tools)
        bundles = _bundles(workspace)
        return CreateResult(
            artifacts=tuple(Artifact(path, "desktop-bundle", request.target.short) for path in bundles),
            notes=(f"built {len(bundles)} bundle(s) with the aa-runner crate",),
        )


def _require_toolchain(tools: Toolchain) -> None:
    code, _output = tools.execute(("cargo", "--version"))
    if code != 0:
        raise ToolchainMissing(
            "the desktop creator needs cargo (Rust 1.90 or newer)",
            hint="install Rust from https://rustup.rs and run `cargo install tauri-cli`",
        )
    code, _output = tools.execute(("cargo", "tauri", "--version"))
    if code != 0:
        raise ToolchainMissing(
            "the desktop creator needs the Tauri CLI",
            hint="run `cargo install tauri-cli`",
        )


def _reset(workspace: Path) -> None:
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True)


@dataclass(frozen=True, slots=True)
class _App:
    manifest: dict[str, object]

    @classmethod
    def of(cls, request: CreateRequest) -> "_App":
        document = json.loads((request.package_path / "aapkg.json").read_text(encoding="utf-8"))
        manifest = document.get("manifest")
        if not isinstance(manifest, dict):
            raise CreatorError("package manifest is missing from aapkg.json")
        return cls(manifest)

    @property
    def id(self) -> str:
        return str(self.manifest.get("id", "app.unknown"))

    @property
    def name(self) -> str:
        return str(self.manifest.get("name", "App"))

    @property
    def version(self) -> str:
        return str(self.manifest.get("version", "0.0.0"))

    @property
    def slug(self) -> str:
        return f"{self.id}-{self.version}"


def _copy_runner(workspace: Path) -> None:
    for candidate in _runner_sources():
        if (candidate / "Cargo.toml").is_file():
            shutil.copytree(candidate, workspace / "src-tauri")
            return
    raise CreatorError(
        "the aa-runner crate was not found",
        hint="reinstall app-anything-create-desktop; the crate ships inside the wheel",
    )


def _runner_sources() -> tuple[Path, ...]:
    package_dir = Path(__file__).resolve().parent
    return (
        package_dir / "runner",
        package_dir.parent.parent / "runner",
    )


def _copy_resources(request: CreateRequest, app: _App, workspace: Path) -> None:
    resources = workspace / "resources"
    resources.mkdir()
    frontend = request.package_path / "frontend"
    if not (frontend / "index.html").is_file():
        raise CreatorError("package has no frontend/index.html; desktop apps need a frontend")
    shutil.copytree(frontend, resources / "frontend")
    backend = request.package_path / "backend" / "source"
    if backend.is_dir():
        shutil.copytree(backend, resources / "backend")
    shutil.copy2(request.package_path / "aapkg.json", resources / "manifest.json")


def _write_tauri_conf(app: _App, workspace: Path) -> None:
    window = app.manifest.get("window")
    if not isinstance(window, dict):
        window = {}
    conf = {
        "productName": app.name,
        "version": app.version,
        "identifier": app.id,
        "build": {"frontendDist": "../resources/frontend"},
        "app": {
            "windows": [
                {
                    "title": str(window.get("title") or app.name),
                    "width": int(window.get("width", 1200)),
                    "height": int(window.get("height", 800)),
                    "minWidth": int(window.get("min_width", 480)),
                    "minHeight": int(window.get("min_height", 320)),
                    "resizable": bool(window.get("resizable", True)),
                }
            ],
        },
        "bundle": {
            "active": True,
            "resources": ["../resources/*"],
            "icon": ["icons/icon.png"],
            "targets": "all",
        },
    }
    (workspace / "src-tauri" / "tauri.conf.json").write_text(
        json.dumps(conf, sort_keys=True, indent=2), encoding="utf-8"
    )


def _copy_icon(request: CreateRequest, workspace: Path) -> None:
    icons = workspace / "src-tauri" / "icons"
    icons.mkdir(exist_ok=True)
    icon = request.package_path / "assets" / "icon.png"
    if icon.is_file():
        shutil.copy2(icon, icons / "icon.png")
    elif not (icons / "icon.png").is_file():
        raise CreatorError(
            "the aa-runner crate ships no icon.png",
            hint="reinstall app-anything-create-desktop",
        )


def _build(workspace: Path, tools: Toolchain) -> None:
    code, output = tools.execute(("cargo", "tauri", "build"), cwd=workspace / "src-tauri")
    if code != 0:
        raise CreatorError(f"cargo tauri build failed (exit {code}): {output[-2000:]}")


def _bundles(workspace: Path) -> tuple[Path, ...]:
    release = workspace / "src-tauri" / "target" / "release" / "bundle"
    found = tuple(sorted(path for path in release.rglob("*") if path.is_file())) if release.is_dir() else ()
    if not found:
        raise CreatorError("cargo tauri build produced no bundles")
    return found


__all__ = ["INFO", "DesktopCreator"]
