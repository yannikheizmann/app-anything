from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.sources.base import PartialManifest, read_json_file, source
from app_anything.spec.constants import FORMAT_DIR, MANIFEST_NAME


@source("app-anything", 100)
class AppAnythingSource:
    def read(self, root: Path) -> PartialManifest | None:
        document = read_json_file(root / FORMAT_DIR / MANIFEST_NAME)
        if not isinstance(document, dict):
            return None
        relative = f"{FORMAT_DIR}/{MANIFEST_NAME}"
        partial: PartialManifest = {}
        _collect("", document, relative, partial)
        return partial


def _collect(prefix: str, value: JsonValue, relative: str, out: PartialManifest) -> None:
    if not isinstance(value, dict):
        key = prefix or ""
        if key:
            out[key] = (value, relative, "$." + key.replace(".", "."))
        return
    for name, item in value.items():
        path = f"{prefix}.{name}" if prefix else str(name)
        if path.startswith("extensions."):
            out[path] = (item, relative, f"$.{path}")
            continue
        _collect(path, item, relative, out)


__all__ = ["AppAnythingSource"]
