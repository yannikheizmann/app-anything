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
    id="mobile",
    version="0.1.0",
    targets=("android", "ios"),
    capability_set=1,
    offers=offers_of(
        {
            "ui.static": (Support.FULL, ""),
            "backend.wasm": (Support.FULL, ""),
            "fs.app-data": (Support.FULL, ""),
            "fs.user-folder": (Support.PARTIAL, "scoped pickers only"),
            "net.outbound": (Support.FULL, ""),
            "os.notifications": (Support.PARTIAL, "local notifications; push needs a service"),
        }
    ),
)


@creator(INFO)
class MobileCreator:
    def describe(self) -> CreatorInfo:
        return INFO

    def requirements(self, target: object) -> tuple[HostRequirement, ...]:
        return (
            HostRequirement("node", "Node.js 20 or newer", "node"),
            HostRequirement("npm", "npm package manager", "npm"),
        )

    def create(self, request: CreateRequest, tools: Toolchain, events: EventSink) -> CreateResult:
        _require_toolchain(tools)
        app = _App.of(request)
        project = request.out_dir / f"{app.slug}-mobile"
        _reset(project)
        _copy_frontend(request, project)
        _write_package_json(app, project)
        _write_capacitor_config(app, project, request)
        notes = _install(tools, project, request)
        return CreateResult(
            artifacts=(
                Artifact(project, "capacitor-project", request.target.short),
                Artifact(project / "www", "capacitor-www", request.target.short),
            ),
            notes=notes,
        )


def _require_toolchain(tools: Toolchain) -> None:
    for tool, message, hint in (
        ("node", "the mobile creator needs Node.js 20 or newer", "install Node.js from https://nodejs.org"),
        ("npm", "the mobile creator needs npm", "npm ships with Node.js"),
    ):
        code, _output = tools.execute((tool, "--version"))
        if code != 0:
            raise ToolchainMissing(message, hint=hint)


def _reset(project: Path) -> None:
    if project.exists():
        shutil.rmtree(project)
    project.mkdir(parents=True)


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


def _copy_frontend(request: CreateRequest, project: Path) -> None:
    frontend = request.package_path / "frontend"
    if not (frontend / "index.html").is_file():
        raise CreatorError("package has no frontend/index.html; mobile apps need a frontend")
    shutil.copytree(frontend, project / "www")


def _write_package_json(app: _App, project: Path) -> None:
    document = {
        "name": app.id,
        "version": app.version,
        "private": True,
        "dependencies": {
            "@capacitor/core": "^6.0.0",
            "@capacitor/cli": "^6.0.0",
        },
    }
    (project / "package.json").write_text(json.dumps(document, sort_keys=True, indent=2), encoding="utf-8")


def _write_capacitor_config(app: _App, project: Path, request: CreateRequest) -> None:
    window = app.manifest.get("window")
    if not isinstance(window, dict):
        window = {}
    config = {
        "appId": app.id,
        "appName": app.name,
        "webDir": "www",
        "bundledWebRuntime": False,
        "window": {
            "title": str(window.get("title") or app.name),
        },
        "android": {"allowMixedContent": False},
        "ios": {"contentInset": "always"},
    }
    _ = request
    (project / "capacitor.config.json").write_text(json.dumps(config, sort_keys=True, indent=2), encoding="utf-8")


def _install(tools: Toolchain, project: Path, request: CreateRequest) -> tuple[str, ...]:
    code, output = tools.execute(("npm", "install", "--no-audit", "--no-fund"), cwd=project)
    if code != 0:
        raise CreatorError(f"npm install failed (exit {code}): {output[-2000:]}")
    notes = [
        "capacitor project is ready",
        f"run `npx cap add {request.target.short}` inside {project} to add the native shell",
    ]
    return tuple(notes)


__all__ = ["INFO", "MobileCreator"]
