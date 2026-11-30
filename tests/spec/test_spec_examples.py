import json
import re
from pathlib import Path
from typing import Any

import pytest

from app_anything.spec.manifest import Manifest
from app_anything.spec.package import PackageManifest
from app_anything.spec.reflect.decode import decode

REPO = Path(__file__).parent.parent.parent
SPEC = REPO / "spec"


def _json_blocks(path: Path) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"```json\n(.*?)```", re.S)
    for match in pattern.finditer(text):
        try:
            block: dict[str, Any] = json.loads(match.group(1))
        except json.JSONDecodeError as error:
            raise AssertionError(f"{path.name}: invalid JSON example: {error}") from None
        blocks.append(block)
    for match in re.finditer(r"```jsonl\n(.*?)```", text, re.S):
        for line in match.group(1).splitlines():
            if not line.strip():
                continue
            try:
                parsed: dict[str, Any] = json.loads(line)
            except json.JSONDecodeError as error:
                raise AssertionError(f"{path.name}: invalid JSONL example: {error}") from None
            blocks.append(parsed)
    return blocks


def _blocks_of(name: str, key: str) -> list[Any]:
    return [block[key] for block in _json_blocks(SPEC / name) if key in block]


def _block_with(name: str, key: str) -> dict[str, Any]:
    for block in _json_blocks(SPEC / name):
        if key in block:
            return block
    raise AssertionError(f"{name}: no example block contains {key!r}")


@pytest.mark.parametrize("page", sorted(SPEC.glob("*.md")), ids=lambda path: path.name)
def test_every_spec_page_has_a_json_example(page: Path) -> None:
    assert _json_blocks(page), f"{page.name} has no json examples"


def test_format_page_manifest_examples_decode() -> None:
    examples = _blocks_of("format.md", "backend")
    assert examples
    for backend in examples:
        document = {
            "format": "0.1",
            "id": "acme.notes",
            "name": "Notes",
            "version": "1.0.0",
            "frontend": {"dist": "."},
            "requires": ["backend.process"],
            "backend": backend,
        }
        assert decode(Manifest, document).backend is not None


def test_package_page_example_decodes() -> None:
    (example,) = _blocks_of("package.md", "checks")
    (block,) = _json_blocks(SPEC / "package.md")
    document = {
        "package_format": block["package_format"],
        "manifest": {
            "format": "0.1",
            "id": "acme.app",
            "name": "App",
            "version": "1.0.0",
            "frontend": {"dist": "."},
        },
        "backend_form": block["backend_form"],
        "digest": block["digest"],
        "created_with": block["created_with"],
        "checks": example,
    }
    package = decode(PackageManifest, document)
    assert package.checks.passed == 25


def test_creator_protocol_examples_have_the_required_fields() -> None:
    (describe,) = _blocks_of("creator-protocol.md", "offers")
    assert describe["ui.static"]["level"] == "full"
    assert describe["fs.app-data"]["level"] == "partial"
    payload = _block_with("creator-protocol.md", "out_dir")
    assert {key: payload[key] for key in ("package", "target", "options", "signing")} == {
        "package": "dist/acme.app-1.0.0.aapkg",
        "target": "web",
        "options": {},
        "signing": None,
    }
    events = _blocks_of("creator-protocol.md", "event")
    assert events == ["log"]
    results = _blocks_of("creator-protocol.md", "result")
    assert results
    assert results[0]["artifacts"][0]["kind"] == "site"
    tools = _blocks_of("creator-protocol.md", "tool")
    assert tools == ["cargo"]


def test_contract_page_environment_example_has_every_variable() -> None:
    (env,) = _json_blocks(SPEC / "contract.md")
    assert set(env) == {"PORT", "HOST", "APP_TOKEN", "APP_DATA_DIR", "APP_PARENT_PID"}
