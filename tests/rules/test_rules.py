import sys
from pathlib import Path

import pytest

from app_anything.checks.report import Report
from app_anything.checks.rule import PhaseSelection, Status
from app_anything.host.health import local_addresses
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.ports import Ports
from app_anything.spec.targets import parse_target
from app_anything.spec.values import RuleId
from conftest import copy_fixture, run_check

STATIC_RULES = (
    "AA001",
    "AA002",
    "AA003",
    "AA004",
    "AA010",
    "AA101",
    "AA104",
    "AA110",
    "AA111",
    "AA112",
    "AA113",
    "AA114",
    "AA501",
    "AA502",
    "AA601",
    "AA602",
)

DYNAMIC_RULES = (
    "AA201",
    "AA202",
    "AA203",
    "AA204",
    "AA205",
    "AA206",
    "AA207",
    "AA301",
    "AA302",
    "AA401",
    "AA402",
)

TARGET_RULES = ("AA601", "AA602")
NOTE_RULES = ("AA602",)


def _result(report: Report, rule: str):
    matches = [result for result in report.results if str(result.meta.id) == rule]
    assert len(matches) == 1
    return matches[0]


def _options(rule: str, phase: PhaseSelection) -> dict[str, object]:
    options: dict[str, object] = {"phase": phase, "rules": (RuleId(rule),)}
    if rule in TARGET_RULES:
        options["target"] = parse_target("web")
    return options


def _assert_triggered(rule: str, report: Report) -> None:
    result = _result(report, rule)
    if rule in NOTE_RULES:
        assert any(finding.status is Status.NOTE for finding in result.findings)
    else:
        assert result.status is Status.FAIL
        assert report.failed_ids() == {rule}


@pytest.mark.parametrize("rule", STATIC_RULES)
def test_static_fail_fixture_triggers_exactly_the_rule(
    rule: str, catalog: Catalog, ports: Ports, tmp_path: Path
) -> None:
    root = copy_fixture(rule, "fail", tmp_path)
    report = run_check(root, catalog, ports, **_options(rule, PhaseSelection.STATIC_ONLY))
    _assert_triggered(rule, report)


@pytest.mark.parametrize("rule", STATIC_RULES)
def test_static_pass_fixture_passes(rule: str, catalog: Catalog, ports: Ports, tmp_path: Path) -> None:
    root = copy_fixture(rule, "pass", tmp_path)
    report = run_check(root, catalog, ports, **_options(rule, PhaseSelection.STATIC_ONLY))
    assert report.failed_ids() == set()
    assert _result(report, rule).status is Status.PASS


@pytest.mark.dynamic
@pytest.mark.parametrize("rule", DYNAMIC_RULES)
def test_dynamic_fail_fixture_triggers_exactly_the_rule(
    rule: str, catalog: Catalog, ports: Ports, tmp_path: Path
) -> None:
    # why: three violations are structurally unobservable on windows — the
    # why: browser shim cannot exec, job objects guarantee orphans die with
    # why: the backend, and terminate_tree is a hard kill that still reports
    # why: clean, so their fail fixtures cannot fire there
    if sys.platform == "win32" and rule in {"AA204", "AA205", "AA206"}:
        pytest.skip("the violation cannot be observed on windows")
    # why: the loopback-leak rule measures through a non-loopback interface;
    # why: without one the rule honestly notes "not measured" and its fail
    # why: fixture cannot fire
    if rule == "AA203" and not local_addresses():
        pytest.skip("no non-loopback interface to measure through")
    root = copy_fixture(rule, "fail", tmp_path)
    report = run_check(root, catalog, ports, **_options(rule, PhaseSelection.ALL))
    _assert_triggered(rule, report)


@pytest.mark.dynamic
@pytest.mark.parametrize("rule", DYNAMIC_RULES)
def test_dynamic_pass_fixture_passes_the_whole_catalog(
    rule: str, catalog: Catalog, ports: Ports, tmp_path: Path
) -> None:
    root = copy_fixture(rule, "pass", tmp_path)
    report = run_check(root, catalog, ports, phase=PhaseSelection.ALL)
    assert report.failed_ids() == set()
    assert report.internals() == ()
