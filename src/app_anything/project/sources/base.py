import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.kernel.marks import ContributionKind, marked


@dataclass(frozen=True, slots=True)
class SourceMeta:
    id: str
    precedence: int


@dataclass(frozen=True, slots=True)
class SourceRead:
    values: dict[str, JsonValue]
    file: str


PartialManifest = dict[str, tuple[JsonValue, str, str]]

S = TypeVar("S")


def source(identifier: str, precedence: int) -> Callable[[type], object]:
    def apply(cls: type) -> object:
        instance = cls()
        return marked(ContributionKind.SOURCE, SourceMeta(identifier, precedence))(instance)

    return apply


def merge_partials(
    partials: list[tuple[SourceMeta, PartialManifest]],
) -> tuple[dict[str, JsonValue], dict[str, tuple[str, str, str]]]:
    merged: dict[str, JsonValue] = {}
    provenance: dict[str, tuple[str, str, str]] = {}
    for meta, partial in sorted(partials, key=lambda pair: pair[0].precedence):
        for path, (value, file, pointer) in partial.items():
            merged[path] = value
            provenance[path] = (meta.id, file, pointer)
    return merged, provenance


def build_tree(merged: dict[str, JsonValue]) -> dict[str, JsonValue]:
    tree: dict[str, JsonValue] = {}
    for path, value in merged.items():
        if path.startswith("extensions."):
            key = path[len("extensions.") :]
            extensions = tree.setdefault("extensions", {})
            if isinstance(extensions, dict):
                extensions[key] = value
            continue
        parts = path.split(".")
        node: dict[str, JsonValue] = tree
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value
    return tree


def read_json_file(path: Path) -> JsonValue | None:
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        return json.load(handle)


__all__ = [
    "PartialManifest",
    "SourceMeta",
    "SourceRead",
    "build_tree",
    "merge_partials",
    "read_json_file",
    "source",
]
