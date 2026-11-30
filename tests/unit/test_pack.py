import shutil
from pathlib import Path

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
