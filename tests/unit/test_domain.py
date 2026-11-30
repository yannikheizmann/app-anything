from dataclasses import FrozenInstanceError

import pytest

from app_anything.host.states import SessionState, Transition, Trigger, all_transitions, transition
from app_anything.kernel.errors import ERROR_CLASSES, AppAnythingError, ProjectError, UsageError
from app_anything.kernel.events import Event
from app_anything.spec.targets import Platform, Target, parse_target
from app_anything.spec.values import CapabilityId, RuleId, TargetTriple


def test_error_codes_are_unique() -> None:
    codes = [cls.code for cls in ERROR_CLASSES]
    assert len(codes) == len(set(codes))
    assert all(isinstance(cls.code, str) for cls in ERROR_CLASSES)


def test_usage_error_is_app_anything_error() -> None:
    assert issubclass(UsageError, AppAnythingError)


def test_event_subclasses_exist() -> None:
    assert len(Event.__subclasses__()) >= 8


def test_state_machine_reaches_ready_and_stops() -> None:
    state = transition(SessionState.PREPARED, Trigger.SPAWN)
    assert state is SessionState.STARTING
    state = transition(state, Trigger.HEALTH_OK)
    assert state is SessionState.READY
    state = transition(state, Trigger.STOP)
    assert state is SessionState.STOPPING


def test_all_transitions_contain_the_happy_path() -> None:
    happy = Transition(SessionState.PREPARED, Trigger.SPAWN, SessionState.STARTING)
    assert happy in all_transitions()


def test_parse_target_accepts_platforms_and_triples() -> None:
    assert parse_target("web").platform is Platform.WEB
    macos = parse_target("aarch64-apple-darwin")
    assert macos.platform is Platform.MACOS
    assert macos.triple == TargetTriple("aarch64-apple-darwin")
    assert parse_target("macos").short == "macos"
    with pytest.raises(ProjectError):
        parse_target("nope")


def test_rule_id_pattern_is_three_digits() -> None:
    assert str(RuleId("AA101")) == "AA101"
    with pytest.raises(ValueError):
        RuleId("AA1")


def test_capability_id_round_trips() -> None:
    assert CapabilityId("ui.static") == "ui.static"


def test_target_is_frozen() -> None:
    with pytest.raises(FrozenInstanceError):
        Target(Platform.WEB).platform = Platform.IOS  # type: ignore[misc]
