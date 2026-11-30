from dataclasses import dataclass, field
from enum import Enum

from app_anything.spec.constants import CAPABILITIES_VERSION, FORMAT_VERSION
from app_anything.spec.reflect.fields import always, doc
from app_anything.spec.values import (
    AppId,
    AppVersion,
    CapabilityId,
    Command,
    EnvName,
    FormatVersion,
    Glob,
    RelPath,
    RuntimeRequirement,
    UrlPath,
)


class ServedBy(Enum):
    HOST = "host"
    BACKEND = "backend"


class ConfigType(Enum):
    DIRECTORY = "directory"
    FILE = "file"
    STRING = "string"
    BOOLEAN = "boolean"


class ConfigAccess(Enum):
    READ = "read"
    READ_WRITE = "read-write"


@dataclass(frozen=True, slots=True)
class Frontend:
    dist: RelPath = field(metadata=doc("Folder containing index.html, relative to the project root."))
    build: Command | None = field(
        default=None,
        metadata=doc("Command that produces `dist`; run by `pack` when present."),
    )
    served_by: ServedBy = field(
        default=ServedBy.HOST,
        metadata=doc("`host` serves the files itself; `backend` means the backend serves them at `/`."),
    )


@dataclass(frozen=True, slots=True)
class Backend:
    runtime: RuntimeRequirement = field(metadata=doc("Runtime the backend needs, like `python>=3.11` or `node>=20`."))
    entry: Command = field(metadata=doc("Command that starts the backend, like `python -m server`."))
    sources: tuple[Glob, ...] = field(
        metadata=doc("Globs copied into the package relative to the project root, like `('src/**', 'server.py')`."),
    )
    lock: RelPath | None = field(
        default=None,
        metadata=doc("Lock file that pins backend dependencies, like `uv.lock` or `package-lock.json`."),
    )
    health: UrlPath = field(default=UrlPath("/healthz"), metadata=doc("Path returning 2xx once the backend is ready."))
    start_timeout: float = field(default=30.0, metadata=doc("Seconds to wait for the health path before failing."))
    stop_timeout: float = field(
        default=5.0,
        metadata=doc("Seconds to wait after stdin closes or SIGTERM before the process tree is killed."),
    )
    prebuilt: dict[str, RelPath] = field(
        default_factory=dict,
        metadata=doc("Escape hatch: per-triple prebuilt binaries, like `{'aarch64-apple-darwin': 'bin/reach-macos'}`."),
    )


@dataclass(frozen=True, slots=True)
class ConfigField:
    type: ConfigType = field(metadata=doc("Kind of value: directory, file, string or boolean."))
    title: str = field(metadata=doc("Human-readable question shown by the app when the value is missing."))
    required: bool = field(default=True, metadata=doc("Whether the app can run without this value."))
    env: EnvName | None = field(
        default=None,
        metadata=doc("Environment variable the backend reads the value from; defaults to `APP_CONFIG_<NAME>`."),
    )
    access: ConfigAccess = field(
        default=ConfigAccess.READ,
        metadata=doc("`read` for files, `read-write` for directories the app may change."),
    )


@dataclass(frozen=True, slots=True)
class Window:
    title: str | None = field(default=None, metadata=doc("Window title; defaults to the app name."))
    width: int = field(default=1200, metadata=doc("Initial window width in pixels."))
    height: int = field(default=800, metadata=doc("Initial window height in pixels."))
    min_width: int = field(default=480, metadata=doc("Minimum window width in pixels."))
    min_height: int = field(default=320, metadata=doc("Minimum window height in pixels."))
    resizable: bool = field(default=True, metadata=doc("Whether the window can be resized."))


@dataclass(frozen=True, slots=True)
class FileType:
    extensions: tuple[str, ...] = field(metadata=doc("Extensions the app opens, like `('.md',)`."))
    description: str = field(default="", metadata=doc("Shown by the OS in open-with dialogs."))


@dataclass(frozen=True, slots=True)
class Integration:
    file_types: tuple[FileType, ...] = field(
        default_factory=tuple,
        metadata=doc("File types the app registers as able to open."),
    )
    url_schemes: tuple[str, ...] = field(
        default_factory=tuple,
        metadata=doc("URL schemes the app registers, like `('reach',)`."),
    )


@dataclass(frozen=True, slots=True)
class UpdateFeed:
    url: str = field(metadata=doc("URL of the signed update feed."))
    public_key: str = field(metadata=doc("Public key the feed is signed with."))
    channel: str = field(default="stable", metadata=doc("Update channel to track."))


@dataclass(frozen=True, slots=True)
class Manifest:
    format: FormatVersion = field(
        kw_only=True,
        default=FormatVersion(FORMAT_VERSION),
        metadata=always(doc("Format version this manifest was written for.")),
    )
    capabilities_version: int = field(
        kw_only=True,
        default=CAPABILITIES_VERSION,
        metadata=always(doc("Capability set the `requires` list refers to.")),
    )
    id: AppId = field(metadata=doc("Reverse-dns app id, like `com.example.app`."))
    name: str = field(metadata=doc("Human-readable app name."))
    version: AppVersion = field(metadata=doc("App version, semantic."))
    requires: tuple[CapabilityId, ...] = field(
        kw_only=True,
        default_factory=tuple,
        metadata=doc("Capabilities the app needs, like `('ui.static', 'fs.app-data')`."),
    )
    frontend: Frontend = field(metadata=doc("Where the frontend lives and how it is built."))
    backend: Backend | None = field(
        kw_only=True,
        default=None,
        metadata=doc("Backend process contract; absent for static or wasm-only apps."),
    )
    config: dict[str, ConfigField] = field(
        kw_only=True,
        default_factory=dict,
        metadata=doc("Values the app asks the user for, like a notes folder."),
    )
    window: Window = field(
        kw_only=True,
        default_factory=Window,
        metadata=doc("Initial window geometry."),
    )
    integration: Integration = field(
        kw_only=True,
        default_factory=Integration,
        metadata=doc("OS integration the app registers for."),
    )
    update: UpdateFeed | None = field(
        kw_only=True,
        default=None,
        metadata=doc("Author-run update feed; distribution stays the author's concern."),
    )
    extensions: dict[str, dict[str, object]] = field(
        kw_only=True,
        default_factory=dict,
        metadata=doc("Opaque `x-<creator>` blocks; the core only checks the key prefix."),
    )


def validate(manifest: Manifest) -> None:
    invalid = [key for key in manifest.extensions if not key.startswith("x-")]
    if invalid:
        raise ValueError(f"extension keys must start with 'x-': {invalid}")


def window_title(manifest: Manifest) -> str:
    return manifest.window.title or manifest.name


__all__ = [
    "Backend",
    "ConfigAccess",
    "ConfigField",
    "ConfigType",
    "FileType",
    "Frontend",
    "Integration",
    "Manifest",
    "ServedBy",
    "UpdateFeed",
    "Window",
    "validate",
    "window_title",
]
