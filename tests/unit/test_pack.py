import json
import shutil
import sys
from pathlib import Path
from typing import Any

from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import CollectingSink
from app_anything.kernel.ports import Ports
from app_anything.pack.pipeline import PackOptions, run_pack
from app_anything.project.loader import load
from conftest import FIXTURES


def _pack_static(base: Path, catalog: Catalog, ports: Ports) -> Path:
    root = base / "app"
    shutil.copytree(FIXTURES / "AA101" / "pass", root)
    project = load(root, catalog)
    options = PackOptions(out=base / "package", zip=True)
    return run_pack(project, catalog, options, ports, CollectingSink())


def test_pack_writes_the_shared_layout(tmp_path: Path, catalog: Catalog, ports: Ports) -> None:
    package = _pack_static(tmp_path, catalog, ports)
    assert (package / "aapkg.json").is_file()
    for name in ("aapkg.json", "reports/check.json", "assets/icon.png", "frontend/index.html"):
        assert (package / name).is_file(), name


def test_pack_zip_is_deterministic(tmp_path: Path, catalog: Catalog, ports: Ports) -> None:
    first = _pack_static(tmp_path / "one", catalog, ports)
    second = _pack_static(tmp_path / "two", catalog, ports)
    left = first.with_suffix(".aapkg.zip").read_bytes()
    right = second.with_suffix(".aapkg.zip").read_bytes()
    assert left == right


def _binary_runtime(catalog: Catalog) -> Any:
    for contribution in catalog.runtimes:
        if contribution.key == "binary":
            return contribution.obj
    raise AssertionError("no binary runtime registered")


def test_binary_runtime_collect_includes_sources(tmp_path: Path, catalog: Catalog) -> None:
    root = tmp_path / "app"
    (root / "bin").mkdir(parents=True)
    (root / "static").mkdir(parents=True)
    (root / "app-anything").mkdir()
    binary = root / "bin" / "tool"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    binary.chmod(0o755)
    wrapper = root / "aa-run.sh"
    wrapper.write_text("#!/bin/sh\nexec ./bin/tool\n", encoding="utf-8")
    wrapper.chmod(0o755)
    (root / "static" / "index.html").write_text("<html></html>", encoding="utf-8")
    manifest = {
        "format": "0.1",
        "capabilities_version": 1,
        "id": "acme.binary.demo",
        "name": "binary-demo",
        "version": "1.0.0",
        "requires": ["ui.static", "backend.process", "fs.app-data"],
        "frontend": {"dist": "static", "served_by": "backend"},
        "backend": {
            "runtime": "binary",
            "entry": "./aa-run.sh",
            "sources": ["bin/**", "aa-run.sh"],
            "health": "/healthz",
            "prebuilt": {"aarch64-apple-darwin": "bin/tool"},
        },
    }
    (root / "app-anything" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    project = load(root, catalog)
    dest = tmp_path / "collected"
    collected = _binary_runtime(catalog).collect(project, project.manifest.backend, dest)
    assert "bin/tool" in collected.files
    assert "aa-run.sh" in collected.files
    assert (dest / "bin" / "tool").is_file()
    assert (dest / "aa-run.sh").is_file()
    # why: only posix filesystems carry the executable bit the wrapper needs
    if sys.platform != "win32":
        assert (dest / "aa-run.sh").stat().st_mode & 0o111, "the wrapper must stay executable in the package"
