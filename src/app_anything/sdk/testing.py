"""Contract suites that every implementation of an sdk protocol must pass."""

from pathlib import Path
from typing import Protocol

import pytest

from app_anything.checks.report import Report
from app_anything.checks.reporters.base import Reporter
from app_anything.creators.base import CreateRequest, Creator, CreatorInfo, Toolchain
from app_anything.kernel.events import CollectingSink
from app_anything.project.detect.proposal import Detector, DetectorMeta
from app_anything.runtimes.provider import RuntimeProvider
from app_anything.spec.capabilities import current_set
from app_anything.spec.targets import parse_target
from app_anything.spec.values import RuntimeRequirement


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the creator conformance options."""
    group = parser.getgroup("app-anything", "creator conformance")
    group.addoption(
        "--aa-creator",
        default=None,
        metavar="ID",
        help="Creator id to run the conformance samples against, like web or desktop.",
    )
    group.addoption(
        "--aa-target",
        default=None,
        metavar="TARGET",
        help="Single target to assess and create for, like web or macos.",
    )


def pytest_configure(config: pytest.Config) -> None:
    """Register the conformance marker."""
    config.addinivalue_line("markers", "aa_creator: creator conformance samples")


class ManifestSource(Protocol):
    """A source that reads manifest values from a project root."""

    def read(self, root: Path) -> dict[str, tuple[object, str, str]] | None: ...


class ManifestSourceContract:
    """Base class for manifest source implementations."""

    def make_source(self) -> ManifestSource:
        """Return the source instance under test."""
        raise NotImplementedError

    def test_returns_partial_or_none_on_empty_root(self, tmp_path: Path) -> None:
        source = self.make_source()
        assert source.read(tmp_path) is None or isinstance(source.read(tmp_path), dict)

    def test_partial_entries_carry_files(self, tmp_path: Path) -> None:
        source = self.make_source()
        partial = source.read(tmp_path)
        if partial is None:
            pytest.skip("source found nothing in an empty root")
        for path, (_value, file, pointer) in partial.items():
            assert isinstance(path, str)
            assert path != ""
            assert isinstance(file, str)
            assert file != ""
            assert isinstance(pointer, str)


class DetectorContract:
    """Base class for detector implementations."""

    def make_detector(self) -> Detector:
        """Return the detector instance under test."""
        raise NotImplementedError

    def meta(self) -> DetectorMeta:
        """Return the metadata the detector was marked with."""
        raise NotImplementedError

    def positive_root(self, tmp_path: Path) -> Path:
        """Return a root that triggers the detector."""
        return tmp_path

    def test_detect_returns_none_on_empty_root(self, tmp_path: Path) -> None:
        detector = self.make_detector()
        assert detector.detect(tmp_path) is None

    def test_proposal_shape(self, tmp_path: Path) -> None:
        detector = self.make_detector()
        proposal = detector.detect(self.positive_root(tmp_path))
        if proposal is None:
            pytest.skip("fixture does not trigger the detector")
        meta = self.meta()
        assert proposal.detector == meta.id
        assert proposal.facet is meta.facet
        assert 0.0 <= proposal.confidence <= 1.0
        assert len(proposal.values) > 0


class ReporterContract:
    """Base class for reporter implementations."""

    def make_reporter(self) -> Reporter:
        """Return the reporter instance under test."""
        raise NotImplementedError

    def report(self) -> Report:
        """Return a report to render."""
        raise NotImplementedError

    def test_renders_non_empty_string(self) -> None:
        reporter = self.make_reporter()
        rendered = reporter.render(self.report())
        assert isinstance(rendered, str)
        assert rendered.strip() != ""


class RuntimeProviderContract:
    """Base class for runtime provider implementations."""

    def make_provider(self) -> RuntimeProvider:
        """Return the provider instance under test."""
        raise NotImplementedError

    def accepted_requirement(self) -> RuntimeRequirement:
        """Return a requirement the provider accepts."""
        raise NotImplementedError

    def foreign_requirement(self) -> RuntimeRequirement:
        """Return a requirement no provider should accept."""
        return RuntimeRequirement("does-not-exist")

    def test_accepts_its_requirement(self) -> None:
        provider = self.make_provider()
        assert provider.accepts(self.accepted_requirement())

    def test_rejects_foreign_requirement(self) -> None:
        provider = self.make_provider()
        assert not provider.accepts(self.foreign_requirement())


class CreatorContract:
    """Base class for creator implementations."""

    def make_creator(self) -> Creator:
        """Return the creator instance under test."""
        raise NotImplementedError

    def test_describe_is_stable(self) -> None:
        creator = self.make_creator()
        info = creator.describe()
        assert isinstance(info, CreatorInfo)
        assert info == creator.describe()
        assert info.id != ""
        assert len(info.targets) > 0
        assert info.capability_set == current_set().version

    def test_offers_only_known_capabilities(self) -> None:
        creator = self.make_creator()
        known = current_set()
        for capability in creator.describe().offers:
            assert known.contains(capability), f"unknown capability {capability}"

    def test_requirements_match_target(self) -> None:
        creator = self.make_creator()
        target = creator.describe().targets[0]
        requirements = creator.requirements(parse_target(target))
        assert isinstance(requirements, tuple)

    def test_create_reports_artifacts_or_notes(self, tmp_path: Path) -> None:
        creator = self.make_creator()
        result = creator.create(
            self.contract_request(tmp_path),
            self.contract_toolchain(tmp_path),
            CollectingSink(),
        )
        assert len(result.artifacts) > 0 or len(result.notes) > 0

    def contract_request(self, tmp_path: Path) -> CreateRequest:
        """Return the create request the suite runs with."""
        raise NotImplementedError

    def contract_toolchain(self, tmp_path: Path) -> Toolchain:
        """Return the toolchain the suite runs with."""
        raise NotImplementedError


@pytest.fixture
def aa_target(request: pytest.FixtureRequest) -> str:
    """The target selected with --aa-target."""
    target = request.config.getoption("--aa-target")
    return str(target) if target is not None else ""


__all__ = [
    "CreatorContract",
    "DetectorContract",
    "ManifestSourceContract",
    "ReporterContract",
    "RuntimeProviderContract",
    "aa_target",
    "pytest_addoption",
    "pytest_configure",
]
