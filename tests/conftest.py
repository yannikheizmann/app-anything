import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from app_anything.builtin import build_catalog
from app_anything.checks.engine import CheckOptions, run_checks
from app_anything.checks.report import Report
from app_anything.checks.rule import Severity
from app_anything.creators.selection import entries
from app_anything.host.process import launcher_for
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import CollectingSink
from app_anything.kernel.ports import Ports, real_ports
from app_anything.project.loader import load

FIXTURES = Path(__file__).parent / "rules" / "fixtures"


@pytest.fixture(scope="session")
def catalog() -> Catalog:
    return build_catalog(plugins=True)


@pytest.fixture(scope="session")
def ports() -> Ports:
    return real_ports(launcher_for(sys.platform))


def run_check(root: Path, catalog: Catalog, ports: Ports, **options: object) -> Report:
    overrides: dict[str, Any] = {"fail_on": Severity.INFO}
    overrides.update(options)
    project = load(root, catalog)
    return run_checks(project, catalog, CheckOptions(**overrides), ports, CollectingSink())


def copy_fixture(rule: str, outcome: str, tmp_path: Path) -> Path:
    target = tmp_path / rule / outcome
    shutil.copytree(FIXTURES / rule / outcome, target)
    return target


@pytest.fixture
def aa_creator(request: pytest.FixtureRequest, catalog: Catalog):
    creator_id = request.config.getoption("--aa-creator")
    if creator_id is None:
        pytest.skip("pass --aa-creator=<id> to run the creator conformance samples")
    for identifier, found in entries(catalog):
        if identifier == creator_id:
            return found
    found = _external_fixture_creator(creator_id)
    if found is not None:
        return found
    known = ", ".join(identifier for identifier, _ in entries(catalog)) or "none"
    pytest.skip(f"creator {creator_id!r} is not installed (known: {known})")


def _external_fixture_creator(creator_id: str) -> object | None:
    fixture_dir = Path(__file__).parent / "fixtures" / "creators"
    executable = fixture_dir / f"app-anything-create-{creator_id}"
    if sys.platform == "win32" or not executable.is_file():
        return None
    os.environ["PATH"] = str(fixture_dir) + os.pathsep + os.environ.get("PATH", "")
    catalog = build_catalog(plugins=True)
    for identifier, found in entries(catalog):
        if identifier == creator_id:
            return found
    return None
