from dataclasses import dataclass, field
from enum import Enum

from app_anything.spec.manifest import Manifest
from app_anything.spec.reflect.fields import always, doc
from app_anything.spec.values import Digest, RelPath


class BackendForm(Enum):
    NONE = "none"
    SOURCE = "source"
    PREBUILT = "prebuilt"


@dataclass(frozen=True, slots=True)
class CheckSummary:
    passed: int = field(metadata=doc("Findings that passed during the pack gate."))
    failed: int = field(metadata=doc("Findings that failed during the pack gate."))
    errors: int = field(default=0, metadata=doc("Rules that could not run."))


@dataclass(frozen=True, slots=True)
class PackageManifest:
    package_format: int = field(
        kw_only=True,
        default=1,
        metadata=always(doc("Package layout version, independent of the manifest format.")),
    )
    manifest: Manifest = field(metadata=doc("The resolved manifest: every inherited value made explicit."))
    backend_form: BackendForm = field(metadata=doc("How the backend travels: source, prebuilt or none."))
    files: dict[RelPath, Digest] = field(
        kw_only=True,
        default_factory=dict,
        metadata=doc("Digest of every file in the package, keyed by package-relative path."),
    )
    digest: Digest = field(metadata=doc("Digest over the sorted file digests."))
    created_with: str = field(metadata=doc("Version of app-anything that packed this package."))
    checks: CheckSummary = field(metadata=doc("Summary of the check report bundled with the package."))


def package_identity(manifest: Manifest) -> str:
    return f"{manifest.id}-{manifest.version}"


__all__ = ["BackendForm", "CheckSummary", "PackageManifest", "package_identity"]
