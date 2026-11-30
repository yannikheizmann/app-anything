import pytest

from app_anything.spec.values import (
    AppId,
    AppVersion,
    CapabilityId,
    Glob,
    RelPath,
    RuntimeRequirement,
    StrValue,
    command_from_string,
)


def test_app_id_requires_reverse_dns() -> None:
    assert str(AppId("com.acme.app")) == "com.acme.app"
    with pytest.raises(ValueError):
        AppId("Acme App")


def test_app_version_build_number_is_ordered() -> None:
    assert AppVersion("1.2.3").build_number() == 1_002_003
    with pytest.raises(ValueError):
        AppVersion("1.2")


def test_capability_id_allows_vendor_prefix() -> None:
    assert str(CapabilityId("x-acme.bluetooth")) == "x-acme.bluetooth"
    with pytest.raises(ValueError):
        CapabilityId("Not A Capability")


def test_command_round_trips_through_shlex() -> None:
    assert command_from_string("python -m server --host 127.0.0.1").argv == (
        "python",
        "-m",
        "server",
        "--host",
        "127.0.0.1",
    )


def test_rel_path_rejects_parent_hops() -> None:
    assert str(RelPath("webapp")) == "webapp"
    with pytest.raises(ValueError):
        RelPath("../escape")


def test_glob_accepts_stars() -> None:
    assert str(Glob("src/**/*.py")) == "src/**/*.py"


def test_runtime_requirement_renders() -> None:
    assert RuntimeRequirement("python", ">=3.11").render() == "python>=3.11"


def test_str_value_subclasses_are_str() -> None:
    assert isinstance(AppId("com.acme.app"), str)
    assert isinstance(AppId("com.acme.app"), StrValue)
