from pathlib import Path

from app_anything.kernel.jsonvalue import JsonObject, JsonValue
from app_anything.project.sources.base import PartialManifest, read_json_file, source


@source("web-manifest", 50)
class WebManifestSource:
    def read(self, root: Path) -> PartialManifest | None:
        document = read_json_file(root / "manifest.webmanifest")
        if not isinstance(document, dict):
            return None
        partial: PartialManifest = {}
        _entry(partial, "name", document.get("name"))
        _entry(partial, "window.title", document.get("short_name"))
        _entry(partial, "integration.url_schemes", _schemes(document.get("protocol_handlers")))
        _entry(partial, "integration.file_types", _file_types(document.get("file_handlers")))
        return partial


def _entry(partial: PartialManifest, path: str, value: JsonValue | None) -> None:
    if value is not None:
        partial[path] = (value, "manifest.webmanifest", f"$.{path.replace('.', '.')}")


def _schemes(handlers: JsonValue) -> list[str] | None:
    if not isinstance(handlers, list):
        return None
    schemes = []
    for handler in handlers:
        protocol = handler.get("protocol") if isinstance(handler, dict) else None
        if isinstance(protocol, str):
            schemes.append(protocol.rstrip(":"))
    return schemes or None


def _file_types(handlers: JsonValue) -> list[JsonObject] | None:
    if not isinstance(handlers, list):
        return None
    types: list[JsonObject] = []
    for handler in handlers:
        accept = handler.get("accept") if isinstance(handler, dict) else None
        if not isinstance(accept, dict):
            continue
        extensions = [ext for ext in accept.values() if isinstance(ext, str)]
        types.append({"extensions": extensions, "description": ""})
    return types or None


__all__ = ["WebManifestSource"]
