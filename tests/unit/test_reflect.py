from pathlib import Path
from typing import Any, cast

import pytest

from app_anything.kernel.errors import DecodeError
from app_anything.spec.manifest import Manifest
from app_anything.spec.package import BackendForm, PackageManifest
from app_anything.spec.reflect.decode import decode
from app_anything.spec.reflect.encode import canonical_json, encode
from app_anything.spec.reflect.schema import schema

MANIFEST_DOCUMENT = {
    "format": "0.1",
    "capabilities_version": 1,
    "id": "com.acme.app",
    "name": "App",
    "version": "1.0.0",
    "frontend": {"dist": "."},
    "requires": ["backend.process"],
    "backend": {
        "runtime": "python>=3.11",
        "entry": "python server.py",
        "sources": ["server.py"],
        "lock": "requirements.txt",
        "health": "/healthz",
    },
    "config": {"notes": {"type": "string", "title": "Notes", "access": "read"}},
    "window": {"width": 1200, "height": 800},
}


def test_manifest_decodes_and_round_trips() -> None:
    manifest = decode(Manifest, MANIFEST_DOCUMENT)
    assert str(manifest.id) == "com.acme.app"
    assert decode(Manifest, encode(manifest)) == manifest


def test_encode_omits_defaults_but_keeps_format_markers(tmp_path: Path) -> None:
    manifest = decode(Manifest, MANIFEST_DOCUMENT)
    encoded = encode(manifest)
    assert isinstance(encoded, dict)
    assert encoded["format"] == "0.1"
    assert "capabilities_version" in encoded
    assert "update" not in encoded


def test_decode_rejects_unknown_kind() -> None:
    with pytest.raises(DecodeError):
        decode(Manifest, MANIFEST_DOCUMENT | {"frontend": {"dist": ".", "served_by": "nonsense"}})


def test_schema_covers_required_fields() -> None:
    document = cast("dict[str, Any]", schema(Manifest))
    assert document["title"] == "Manifest"
    assert set(document["required"]) == {"id", "name", "version", "frontend"}
    assert set(document["properties"]) >= {"id", "backend", "frontend", "window", "config"}


def test_canonical_json_is_sorted_and_stable(tmp_path: Path) -> None:
    manifest = decode(Manifest, MANIFEST_DOCUMENT)
    assert canonical_json(manifest) == canonical_json(manifest)
    assert canonical_json(manifest).startswith("{\n  ")


def test_package_manifest_decodes() -> None:
    document = {
        "package_format": 1,
        "manifest": MANIFEST_DOCUMENT,
        "backend_form": "source",
        "digest": "sha256:" + "ab" * 32,
        "created_with": "0.1.0",
        "checks": {"passed": 12, "failed": 0},
    }
    package = decode(PackageManifest, document)
    assert str(package.manifest.id) == "com.acme.app"
    assert package.backend_form is BackendForm.SOURCE
    assert package.checks.passed == 12
