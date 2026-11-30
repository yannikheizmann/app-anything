from pathlib import Path
from typing import Protocol, cast

from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import ProjectError
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.project import Project, Provenance
from app_anything.project.sources.base import (
    PartialManifest,
    SourceMeta,
    build_tree,
    merge_partials,
)
from app_anything.spec.manifest import Manifest, validate
from app_anything.spec.migrations import Migration
from app_anything.spec.reflect.decode import decode
from app_anything.spec.values import FormatVersion
from app_anything.spec.versions import current_format


class SourceReader(Protocol):
    def read(self, root: Path) -> PartialManifest | None: ...


def load(root: Path, catalog: Catalog) -> Project:
    root = root.resolve()
    if not root.is_dir():
        raise ProjectError(f"project root {root} does not exist")
    tree, provenance = merged_document(root, catalog)
    manifest = decode(Manifest, tree)
    validate(manifest)
    return Project(root, manifest, provenance, tree)


def merged_document(root: Path, catalog: Catalog) -> tuple[dict[str, JsonValue], dict[str, Provenance]]:
    partials = _read_partials(root, catalog)
    if not partials:
        raise ProjectError(
            f"no manifest information found in {root}",
            hint="run `app-anything init` to create one, or add app-anything/manifest.json",
        )
    merged, raw_provenance = merge_partials(partials)
    provenance = {path: Provenance(source, file, pointer) for path, (source, file, pointer) in raw_provenance.items()}
    return _upgrade(build_tree(merged), catalog), provenance


def migrations_of(catalog: Catalog) -> tuple[Migration, ...]:
    return tuple(
        sorted(
            (cast(Migration, contribution.meta) for contribution in catalog.migrations),
            key=lambda migration: _version_order(migration.source),
        )
    )


def _read_partials(root: Path, catalog: Catalog) -> list[tuple[SourceMeta, PartialManifest]]:
    partials: list[tuple[SourceMeta, PartialManifest]] = []
    for contribution in catalog.sources:
        meta = cast(SourceMeta, contribution.meta)
        reader = cast(SourceReader, contribution.obj)
        partial = reader.read(root)
        if partial:
            partials.append((meta, partial))
    return partials


def _upgrade(tree: dict[str, JsonValue], catalog: Catalog) -> dict[str, JsonValue]:
    declared = tree.get("format")
    if isinstance(declared, str) and FormatVersion(declared) == current_format():
        return tree
    return _upgrade_with(tree, migrations_of(catalog))


def _upgrade_with(tree: dict[str, JsonValue], migrations: tuple[Migration, ...]) -> dict[str, JsonValue]:
    document = tree
    for migration in migrations:
        if FormatVersion(str(document.get("format", "0.0"))) == migration.source:
            document = dict(migration.apply(document))
    return document


def _version_order(version: FormatVersion) -> tuple[int, ...]:
    return tuple(int(part) for part in str(version).split("."))


__all__ = ["SourceReader", "load", "migrations_of"]
