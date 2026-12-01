import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from app_anything.builtin import build_catalog
from app_anything.host.probe import ProbeResult, probe_backend
from app_anything.host.process import launcher_for
from app_anything.kernel.events import BackendFailed, BackendSpawned, CollectingSink, HealthPolled
from app_anything.kernel.ports import real_ports
from app_anything.project.loader import load

REPO = Path(__file__).parent.parent.parent
CONFORMANCE = REPO / "conformance" / "host"
CASES = sorted((CONFORMANCE / "cases").glob("*.json"))


def _build_case(case: dict[str, Any], tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    for name in case["manifest"]["sources"]:
        shutil.copy2(CONFORMANCE / "backends" / name, root / name)
    (root / "requirements.txt").write_text("", encoding="utf-8")
    manifest = {
        "format": "0.1",
        "capabilities_version": 1,
        "id": "com.acme.conformance",
        "name": "Conformance",
        "version": "1.0.0",
        "frontend": {"dist": "."},
        "requires": ["backend.process"],
        "backend": case["manifest"],
    }
    (root / "app-anything").mkdir()
    (root / "app-anything" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def _os_key() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _merged_expectations(case: dict[str, Any]) -> dict[str, Any]:
    expect = dict(case["expect"])
    # why: some contract semantics are OS primitives — windows has no SIGTERM,
    # why: its tree-kill reaches the grandchild, and the POSIX browser shim
    # why: cannot exec — so cases may patch expectations per OS
    for key, value in case.get("expect_by_os", {}).get(_os_key(), {}).items():
        expect.pop(key, None)
        expect.pop(f"{key}_min", None)
        expect.pop(f"{key}_max", None)
        expect[key] = value
    return expect


def _diagnostics(sink: CollectingSink, result: ProbeResult) -> str:
    # why: without the poll errors and the backend's own output, a failed
    # why: conformance case on a CI image is undiagnosable
    spawned = sink.of_type(BackendSpawned)
    argv = " ".join(spawned[0].argv) if spawned else "?"
    polls = sink.of_type(HealthPolled)
    poll_line = "; ".join(f"#{poll.attempt}:{poll.status or poll.error}" for poll in polls[-3:])
    failures = sink.of_type(BackendFailed)
    tails = " | ".join(" ".join(failed.tail[-3:]) for failed in failures)
    return (
        f"argv[{argv}] polls[{poll_line}] backend[{tails}] "
        f"started={result.started} start_seconds={result.start_seconds} error={result.error!r}"
    )


def _assert_expectation(result: ProbeResult, expect: dict[str, Any], context: str = "") -> None:
    by_name = {
        "started": result.started,
        "ready": result.ready,
        "health_status": result.health_status,
        "token_status": result.token_status,
        "stop_kind": result.stop_kind,
        "survivors": len(result.survivors),
        "stdout_lines": result.stdout_lines,
        "browser_opened": result.browser_opened,
        "wildcard_cors": result.wildcard_cors,
        "project_writes": len(result.project_writes),
        "home_writes": result.home_writes,
    }
    for key, value in expect.items():
        if key.endswith("_min"):
            assert by_name[key[:-4]] >= value, f"{key[:-4]} = {by_name[key[:-4]]!r} < {value}; {context}"
        elif key.endswith("_max"):
            assert by_name[key[:-4]] <= value, f"{key[:-4]} = {by_name[key[:-4]]!r} > {value}; {context}"
        elif isinstance(value, list):
            # why: some semantics legitimately differ between conforming hosts
            # why: on an OS (windows has no signals), so a case may accept a
            # why: set of outcomes
            assert by_name[key] in value, f"{key} = {by_name[key]!r}, expected one of {value!r}; {context}"
        else:
            assert by_name[key] == value, f"{key} = {by_name[key]!r}, expected {value!r}; {context}"


@pytest.mark.dynamic
@pytest.mark.parametrize("case_path", CASES, ids=lambda path: path.stem)
def test_host_passes_every_conformance_case(case_path: Path, tmp_path: Path) -> None:
    case = json.loads(case_path.read_text(encoding="utf-8"))
    assert case["schema"] == "app-anything/conformance-case@1", f"{case_path.name}: unknown schema"
    root = _build_case(case, tmp_path)
    catalog = build_catalog(plugins=False)
    sink = CollectingSink()
    result = probe_backend(load(root, catalog), catalog, real_ports(launcher_for(sys.platform)), sink)
    _assert_expectation(result, _merged_expectations(case), _diagnostics(sink, result))


def test_every_case_file_has_a_backend_script() -> None:
    for case_path in CASES:
        case = json.loads(case_path.read_text(encoding="utf-8"))
        for name in case["manifest"]["sources"]:
            assert (CONFORMANCE / "backends" / name).is_file(), f"{case_path.name}: missing backend {name}"
        assert case["expect"], f"{case_path.name}: empty expectations"
