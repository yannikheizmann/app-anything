from dataclasses import dataclass
from pathlib import Path

from app_anything.kernel.jsonvalue import JsonObject, JsonValue
from app_anything.spec.constants import FORMAT_DIR, ICON_NAME
from app_anything.spec.manifest import Manifest


@dataclass(frozen=True, slots=True)
class Provenance:
    source: str
    file: str
    pointer: str


@dataclass(frozen=True, slots=True)
class Project:
    root: Path
    manifest: Manifest
    provenance: dict[str, Provenance]
    document: JsonObject

    def format_dir(self) -> Path:
        return self.root / FORMAT_DIR

    def icon_path(self) -> Path:
        return self.format_dir() / ICON_NAME

    def frontend_dist(self) -> Path:
        return self.root / str(self.manifest.frontend.dist)

    def effective(self) -> dict[str, JsonValue]:
        flattened: dict[str, JsonValue] = {}
        _flatten("", self.document, flattened)
        return flattened


def _flatten(prefix: str, value: JsonValue, out: dict[str, JsonValue]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _flatten(f"{prefix}.{key}" if prefix else str(key), item, out)
    else:
        out[prefix] = value


def project_identity(manifest: Manifest) -> str:
    return f"{manifest.id}-{manifest.version}"


__all__ = ["Project", "Provenance", "project_identity"]
