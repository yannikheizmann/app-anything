import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from app_anything.builtin import build_catalog
from app_anything.checks.engine import CheckOptions
from app_anything.checks.report import Report
from app_anything.checks.rule import Phase, RuleMeta, RuleResult, Severity, Status
from app_anything.creators.base import CreateRequest, Toolchain, real_toolchain
from app_anything.host.process import launcher_for
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import CollectingSink
from app_anything.kernel.ports import real_ports
from app_anything.pack.pipeline import PackOptions, run_pack
from app_anything.project.detect.proposal import DetectorMeta, Facet
from app_anything.project.loader import load
from app_anything.runtimes.provider import RuntimeProvider
from app_anything.sdk.testing import (
    CreatorContract,
    DetectorContract,
    ManifestSourceContract,
    ReporterContract,
    RuntimeProviderContract,
)
from app_anything.spec.targets import parse_target
from app_anything.spec.values import RuleId, RuntimeRequirement
from conftest import FIXTURES


def _named(catalog: Catalog, kind: str, name: str) -> Any:
    for contribution in getattr(catalog, kind):
        if contribution.key == name:
            return contribution.obj
    raise AssertionError(f"no {kind} contribution named {name}")


def _write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def catalog() -> Catalog:
    return build_catalog(plugins=False)


def _passing_report() -> Report:
    root = FIXTURES / "AA101" / "pass"
    project = load(root, build_catalog(plugins=False))
    meta = RuleMeta(id=RuleId("AA999"), title="t", severity=Severity.INFO, phase=Phase.STATIC)
    return Report.with_options(project, (RuleResult(meta, Status.PASS),), CheckOptions())


class _ReporterSuite(ReporterContract):
    identifier = ""

    def make_reporter(self):
        return _named(build_catalog(plugins=False), "reporters", self.identifier)

    def report(self):
        return _passing_report()


class TestTextReporter(_ReporterSuite):
    identifier = "text"


class TestJsonReporter(_ReporterSuite):
    identifier = "json"


class TestMarkdownReporter(_ReporterSuite):
    identifier = "markdown"


class TestSarifReporter(_ReporterSuite):
    identifier = "sarif"


class _ProviderSuite(RuntimeProviderContract):
    def make_provider(self) -> RuntimeProvider:
        raise NotImplementedError


class TestPythonProvider(_ProviderSuite):
    def make_provider(self) -> RuntimeProvider:
        return _named(build_catalog(plugins=False), "runtimes", "python")

    def accepted_requirement(self) -> RuntimeRequirement:
        return RuntimeRequirement("python", ">=3.11")


class TestNodeProvider(_ProviderSuite):
    def make_provider(self) -> RuntimeProvider:
        return _named(build_catalog(plugins=False), "runtimes", "node")

    def accepted_requirement(self) -> RuntimeRequirement:
        return RuntimeRequirement("node", ">=20")


class TestBinaryProvider(_ProviderSuite):
    def make_provider(self) -> RuntimeProvider:
        return _named(build_catalog(plugins=False), "runtimes", "binary")

    def accepted_requirement(self) -> RuntimeRequirement:
        return RuntimeRequirement("binary", "")

    def foreign_requirement(self) -> RuntimeRequirement:
        return RuntimeRequirement("python", ">=3.11")


class _DetectorSuite(DetectorContract):
    identifier = ""
    facet = Facet.FRONTEND

    def make_detector(self):
        return _named(build_catalog(plugins=False), "detectors", self.identifier)

    def meta(self) -> DetectorMeta:
        return DetectorMeta(self.identifier, self.facet)

    def positive_root(self, tmp_path: Path) -> Path:
        return tmp_path


class TestStaticDetector(_DetectorSuite):
    identifier = "static"

    def positive_root(self, tmp_path: Path) -> Path:
        _write(tmp_path, "index.html", "<html></html>")
        return tmp_path


class TestViteDetector(_DetectorSuite):
    identifier = "vite"

    def positive_root(self, tmp_path: Path) -> Path:
        _write(
            tmp_path, "package.json", json.dumps({"name": "x", "version": "1.0.0", "devDependencies": {"vite": "^5"}})
        )
        _write(tmp_path, "vite.config.js", "export default {}")
        return tmp_path


class TestFlaskDetector(_DetectorSuite):
    identifier = "flask"
    facet = Facet.BACKEND

    def positive_root(self, tmp_path: Path) -> Path:
        _write(tmp_path, "package.json", json.dumps({"name": "x", "version": "1.0.0", "dependencies": {"flask": "^3"}}))
        return tmp_path

    def test_entry_prefers_a_main_block_that_honors_port(self, tmp_path: Path) -> None:
        self.positive_root(tmp_path)
        _write(
            tmp_path,
            "app.py",
            'if __name__ == "__main__":\n    Server("127.0.0.1", int(os.environ["PORT"]), app).serve_forever()\n',
        )
        proposal = self.make_detector().detect(tmp_path)
        assert proposal is not None
        assert proposal.values["backend.entry"] == "python app.py"

    def test_entry_falls_back_to_the_cli_without_such_a_main(self, tmp_path: Path) -> None:
        self.positive_root(tmp_path)
        proposal = self.make_detector().detect(tmp_path)
        assert proposal is not None
        assert proposal.values["backend.entry"] == "python -m flask --app app run --host=127.0.0.1"


class TestPythonHttpDetector(_DetectorSuite):
    identifier = "python-http"
    facet = Facet.BACKEND

    def positive_root(self, tmp_path: Path) -> Path:
        _write(tmp_path, "server.py", "from http.server import serve\n")
        return tmp_path


class TestExpressDetector(_DetectorSuite):
    identifier = "express"
    facet = Facet.BACKEND

    def positive_root(self, tmp_path: Path) -> Path:
        _write(
            tmp_path,
            "package.json",
            json.dumps({"name": "x", "version": "1.0.0", "dependencies": {"express": "^4"}}),
        )
        _write(tmp_path, "server.js", "app.listen(port)")
        return tmp_path


class TestPackageMetadataDetector(_DetectorSuite):
    identifier = "package-metadata"
    facet = Facet.IDENTITY

    def positive_root(self, tmp_path: Path) -> Path:
        _write(tmp_path, "package.json", json.dumps({"name": "x", "version": "1.0.0"}))
        return tmp_path


class _SourceSuite(ManifestSourceContract):
    identifier = ""

    def make_source(self):
        return _named(build_catalog(plugins=False), "sources", self.identifier)


class TestAppAnythingSource(_SourceSuite):
    identifier = "app-anything"

    def test_partial_entries_carry_files(self, tmp_path: Path) -> None:
        manifest = FIXTURES / "AA101" / "pass" / "app-anything" / "manifest.json"
        _write(tmp_path, "app-anything/manifest.json", manifest.read_text(encoding="utf-8"))
        super().test_partial_entries_carry_files(tmp_path)


class TestPackageJsonSource(_SourceSuite):
    identifier = "package-json"

    def test_partial_entries_carry_files(self, tmp_path: Path) -> None:
        _write(tmp_path, "package.json", json.dumps({"name": "x", "version": "1.0.0"}))
        super().test_partial_entries_carry_files(tmp_path)


class TestPyprojectSource(_SourceSuite):
    identifier = "pyproject"

    def test_partial_entries_carry_files(self, tmp_path: Path) -> None:
        _write(tmp_path, "pyproject.toml", "[project]\nname = 'x'\nversion = '1.0.0'\n")
        super().test_partial_entries_carry_files(tmp_path)


@pytest.fixture(scope="module")
def package() -> Path:
    base = Path(__file__).parent / "_work"
    base.mkdir(exist_ok=True)
    root = base / "app"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(FIXTURES / "AA101" / "pass", root)
    project = load(root, build_catalog(plugins=False))
    return run_pack(
        project,
        build_catalog(plugins=False),
        PackOptions(out=base / "pkg"),
        real_ports(launcher_for(sys.platform)),
        CollectingSink(),
    )


class TestWebCreator(CreatorContract):
    package_path = Path()

    @pytest.fixture(autouse=True)
    def _bind(self, package: Path) -> None:
        TestWebCreator.package_path = package

    def make_creator(self):
        return _named(build_catalog(plugins=True), "creators", "web")

    def contract_request(self, tmp_path: Path) -> CreateRequest:
        return CreateRequest(
            package_path=self.package_path,
            target=parse_target("web"),
            out_dir=tmp_path / "out",
        )

    def contract_toolchain(self, tmp_path: Path) -> Toolchain:
        return real_toolchain(tmp_path / "cache")
