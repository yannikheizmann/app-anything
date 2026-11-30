import json
from dataclasses import dataclass
from pathlib import Path

from app_anything.kernel.errors import PackageError
from app_anything.pack.digest import file_digest, tree_digest
from app_anything.spec.constants import PACKAGE_MANIFEST_NAME
from app_anything.spec.manifest import Manifest
from app_anything.spec.package import PackageManifest
from app_anything.spec.reflect.decode import decode


@dataclass(frozen=True, slots=True)
class PackageView:
    root: Path
    manifest: Manifest
    package: PackageManifest

    def read(self, relative: str) -> bytes:
        path = self.root / relative
        if not path.is_file():
            raise PackageError(f"package file {relative} does not exist")
        return path.read_bytes()

    def frontend_dir(self) -> Path:
        return self.root / "frontend"

    def backend_source_dir(self) -> Path:
        return self.root / "backend" / "source"

    def assets_dir(self) -> Path:
        return self.root / "assets"

    def reports_dir(self) -> Path:
        return self.root / "reports"

    def identity(self) -> str:
        return f"{self.manifest.id}-{self.manifest.version}"


def open_package(path: Path, *, verify: bool = True) -> PackageView:
    if not path.is_dir():
        raise PackageError(f"package {path} is not a directory")
    document_path = path / PACKAGE_MANIFEST_NAME
    if not document_path.is_file():
        raise PackageError(f"package is missing {PACKAGE_MANIFEST_NAME}")
    document = json.loads(document_path.read_text(encoding="utf-8"))
    package = _decode_package(document)
    if verify:
        _verify(path, package)
    return PackageView(path, package.manifest, package)


def _decode_package(document: object) -> PackageManifest:
    return decode(PackageManifest, document)  # type: ignore[arg-type]


def _verify(root: Path, package: PackageManifest) -> None:
    actual: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative == PACKAGE_MANIFEST_NAME:
            continue
        actual[relative] = str(file_digest(path))
    declared = {str(key): str(value) for key, value in package.files.items()}
    extra = sorted(set(actual) - set(declared))
    missing = sorted(set(declared) - set(actual))
    if extra or missing:
        raise PackageError(f"package files do not match the manifest (extra: {extra[:3]}, missing: {missing[:3]})")
    for relative, expected in declared.items():
        if expected != actual[relative]:
            raise PackageError(f"digest mismatch for {relative}")
    if str(tree_digest(actual)) != str(package.digest):
        raise PackageError("tree digest mismatch")


__all__ = ["PackageView", "open_package"]
