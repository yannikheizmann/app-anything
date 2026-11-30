from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.sources.base import PartialManifest, read_json_file, source


@source("package-json", 40)
class PackageJsonSource:
    def read(self, root: Path) -> PartialManifest | None:
        document = read_json_file(root / "package.json")
        if not isinstance(document, dict):
            return None
        partial: PartialManifest = {}
        _entry(partial, "name", _display_name(document.get("name")))
        _entry(partial, "version", document.get("version"))
        scripts = document.get("scripts")
        if isinstance(scripts, dict):
            _entry(partial, "frontend.build", scripts.get("build"))
        return partial


def _display_name(value: JsonValue) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.replace("-", " ").replace("_", " ").strip()
    return cleaned or None


def _entry(partial: PartialManifest, path: str, value: JsonValue) -> None:
    if value is not None:
        partial[path] = (value, "package.json", f"$.{path.replace('.', '.')}")


__all__ = ["PackageJsonSource"]
